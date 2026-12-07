"""Editable budget document: prepare, review (writes nothing) and issue.

The browser script only adds comfort (autocomplete, warnings, live total).
Everything shown in the review and everything issued is recalculated here and
issued through the shared module, exactly like the bot.
"""

import json
import logging
import uuid
from decimal import Decimal
from time import sleep

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.serializers.json import DjangoJSONEncoder
from django.db import IntegrityError, OperationalError, transaction
from django.http import HttpResponseBadRequest, QueryDict
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.http import require_http_methods
from reportlab.platypus.doctemplate import LayoutError

from tallerweb import budgets, identity, part_ops, vehicles
from tallerweb.budget_section import render_budget_section, section_url
from tallerweb.models import OBSERVATION_MAX_LENGTH, Budget, Vehicle, normalize_plate

logger = logging.getLogger(__name__)

VEHICLE_FIELDS = vehicles.VEHICLE_FIELDS[1:]
TEXT_FIELDS = ("plate", *(field for field, _, _ in VEHICLE_FIELDS),
               "description", "labor_amount", "labor_observation")
ROW_FIELDS = ("description", "quantity", "unit_price", "observation")
DESCRIPTION_MAX_LENGTH = 2000
MAX_QUANTITY = 2147483647
EDITOR_ROUTES = {"new": "budget_new", "correct": "budget_correct", "duplicate": "budget_duplicate"}


def _price_or_none(value):
    try:
        return part_ops.clean_price(value) if str(value).strip() else None
    except ValueError:
        return None


def _quantity_or_none(value):
    try:
        quantity = int(str(value).strip())
    except ValueError:
        return None
    return quantity if 0 < quantity <= MAX_QUANTITY else None


def _form_text(value):
    # Browsers can submit line breaks differently in a textarea and in a hidden field.
    return value.replace("\r\n", "\n").replace("\r", "\n")


def _posted_plate_id(value):
    if not value:
        return None
    try:
        return int(value)
    except ValueError:
        return 0  # Invalid submitted IDs must fail the comparison.


class BudgetForm:
    """The operator's submission, its validation and everything the review shows."""

    def __init__(self, values, rows, key, *, source=None, mode="new", released_previous_plate_id=None,
                 plate_action="", seen_previous_plate_id=None):
        self.values = values
        self.rows = rows
        self.key = key
        self.source = source
        self.mode = mode
        self.errors = {}
        self.general_errors = []
        self.validated = None
        self.vehicle = None
        self.pending_plate = None
        self.reclaimed_plate = None
        if self.correcting:
            self.vehicle = source.vehicle
            if normalize_plate(values["plate"]) != self.vehicle.normalized_plate:
                self.errors["plate"] = "La patente no se cambia en una corrección."
            self.values["plate"] = self.vehicle.plate
        else:
            self._select_vehicle(released_previous_plate_id, plate_action, seen_previous_plate_id)

    def _select_vehicle(self, released_previous_plate_id, action, seen_previous_plate_id):
        match = vehicles.resolve_plate(self.values["plate"])
        previous_id = match.previous_id if match else None
        if action in {"patente_actual", "otro_auto"} and (not previous_id or seen_previous_plate_id != previous_id):
            self.errors["plate"] = vehicles.STALE_PLATE_CHOICE
        elif released_previous_plate_id is not None and released_previous_plate_id != previous_id and action != "cargar":
            self.errors["plate"] = vehicles.STALE_PLATE_CHOICE
        if previous_id:
            if action == "patente_actual" and "plate" not in self.errors:
                self.vehicle = match.vehicle
                self.values["plate"] = self.vehicle.plate
                self.load_vehicle()
            elif (action == "otro_auto" and "plate" not in self.errors) or released_previous_plate_id == previous_id:
                self.reclaimed_plate = match
                if action == "otro_auto" and self.mode == "duplicate":
                    for field, _, _ in VEHICLE_FIELDS:
                        if self.values[field].strip() == getattr(self.source.vehicle, field):
                            self.values[field] = ""
            else:
                self.pending_plate = match
        elif match:
            self.vehicle = match.vehicle

    @property
    def released_previous_plate_id(self):
        return self.reclaimed_plate.previous_id if self.reclaimed_plate else ""

    @property
    def correcting(self):
        return self.mode == "correct"

    @property
    def version(self):
        return self.source.version + 1 if self.correcting else 1

    @property
    def title(self):
        if self.correcting:
            return f"Corregir {self.source.number}"
        if self.mode == "duplicate":
            return f"Duplicar {self.source.number}"
        return "Nuevo presupuesto"

    @classmethod
    def blank(cls, plate=""):
        values = dict.fromkeys(TEXT_FIELDS, "")
        values["plate"] = plate.strip()[:20]
        form = cls(values, [], str(uuid.uuid4()))
        form.load_vehicle()
        return form

    @classmethod
    def from_budget(cls, source, mode):
        values = dict.fromkeys(TEXT_FIELDS, "")
        values.update(plate=source.vehicle.plate, description=source.description,
                      labor_amount=str(source.labor_amount), labor_observation=source.labor_observation)
        catalog = part_ops.exact_catalog() if mode == "duplicate" else {}
        rows = []
        for original_part in source.items.all():
            catalog_part = catalog.get(part_ops.normalize_name(original_part.description))
            price = catalog_part.suggested_unit_price if catalog_part is not None else original_part.unit_price
            rows.append({"description": original_part.description, "quantity": str(original_part.quantity),
                         "unit_price": str(price), "observation": original_part.observation,
                         "original_part_id": str(original_part.pk)})
        form = cls(values, rows, str(uuid.uuid4()), source=source, mode=mode)
        form.load_vehicle()
        return form

    @classmethod
    def from_post(cls, post, *, source=None, mode="new"):
        values = {field: _form_text(post.get(field, "")) for field in TEXT_FIELDS}
        columns = {field: [_form_text(value) for value in post.getlist(f"item_{field}")] for field in ROW_FIELDS}
        original_part_ids = post.getlist("item_original_part_id") if mode == "duplicate" else []
        rows = []
        for index in range(max(len(column) for column in columns.values())):
            row = {field: column[index] if index < len(column) else "" for field, column in columns.items()}
            # A row the operator left without part, price or observation is not a part.
            if any(row[field].strip() for field in ("description", "unit_price", "observation")) or (
                row["quantity"].strip() not in ("", "1")
            ):
                if index < len(original_part_ids):
                    row["original_part_id"] = original_part_ids[index]
                rows.append(row)
        return cls(values, rows, post.get("confirmation_key", ""), source=source, mode=mode,
                   released_previous_plate_id=_posted_plate_id(post.get("released_previous_plate_id")),
                   plate_action=post.get("accion", ""),
                   seen_previous_plate_id=_posted_plate_id(post.get("seen_previous_plate_id")))

    def confirmation_key(self):
        key = uuid.UUID(self.key)
        # A replay belongs to this operation and source, even when duplication leaves no version link.
        return uuid.uuid5(key, f"budget-web:{self.mode}:{self.source.pk}") if self.source else key

    def load_vehicle(self):
        """Fill the vehicle and customer fields with the registered data."""
        if self.vehicle:
            for field, _, _ in VEHICLE_FIELDS:
                self.values[field] = getattr(self.vehicle, field)
        elif self.mode == "duplicate":
            for field, _, _ in VEHICLE_FIELDS:
                self.values[field] = ""

    # --- validation -------------------------------------------------------------------------------------

    def is_valid(self):
        self._validate()
        return self.validated is not None

    def _validate(self):
        errors = self.errors
        plate = self.values["plate"].strip()
        vehicle_values = self.vehicle_values()
        if self.pending_plate:
            errors.setdefault("plate", "Elige si es ese vehículo o si es otro auto.")
        for field, error in vehicles.vehicle_errors({"plate": plate, **vehicle_values}, registered=self.vehicle).items():
            errors.setdefault(field, error)

        description = self.values["description"].strip()
        if not description:
            errors["description"] = "Escribe la descripción del trabajo."
        elif len(description) > DESCRIPTION_MAX_LENGTH:
            errors["description"] = f"La descripción admite hasta {DESCRIPTION_MAX_LENGTH} caracteres."

        items = []
        for row in self.rows:
            row_errors = row["errors"] = {}
            name = row["description"].strip()
            if not name:
                row_errors["description"] = "Escribe el repuesto."
            elif len(name) > part_ops.MAX_NAME_LENGTH:
                row_errors["description"] = f"El repuesto admite hasta {part_ops.MAX_NAME_LENGTH} caracteres."
            quantity = _quantity_or_none(row["quantity"])
            if quantity is None:
                row_errors["quantity"] = "La cantidad debe ser un número entero mayor que 0."
            price = None
            if not row["unit_price"].strip():
                row_errors["unit_price"] = "Escribe el precio unitario."
            else:
                try:
                    price = part_ops.clean_price(row["unit_price"])
                except ValueError as error:
                    row_errors["unit_price"] = str(error)
            observation = row["observation"].strip()
            if len(observation) > OBSERVATION_MAX_LENGTH:
                row_errors["observation"] = f"La observación admite hasta {OBSERVATION_MAX_LENGTH} caracteres."
            if not row_errors:
                items.append({"description": name, "quantity": quantity, "unit_price": price,
                              "observation": observation})

        labor = None
        if not self.values["labor_amount"].strip():
            errors["labor_amount"] = "Escribe la mano de obra (puede ser 0)."
        else:
            try:
                labor = part_ops.clean_price(self.values["labor_amount"])
            except ValueError:
                errors["labor_amount"] = ("La mano de obra debe ser un número no negativo, "
                                          "con hasta dos decimales.")
        labor_observation = self.values["labor_observation"].strip()
        if len(labor_observation) > OBSERVATION_MAX_LENGTH:
            errors["labor_observation"] = f"La observación admite hasta {OBSERVATION_MAX_LENGTH} caracteres."

        if errors or any(row["errors"] for row in self.rows):
            return
        data = {"confirmation_key": self.confirmation_key(), "description": description, "labor_amount": labor,
                "labor_observation": labor_observation, "items": items}
        if self.vehicle:
            data["vehicle"] = self.vehicle
            updates = {change["field"]: vehicle_values[change["field"]] for change in self.vehicle_changes()}
            if updates:
                data["vehicle_updates"] = updates
        else:
            data["vehicle"] = None
            data["require_previous_plate_choice"] = True
            if self.reclaimed_plate:
                data["released_previous_plate_id"] = self.released_previous_plate_id
            data["vehicle_data"] = {"plate": plate, **{
                field: vehicle_values[field] for field, _, required in VEHICLE_FIELDS
                if required or vehicle_values[field]
            }}
        try:
            self.validated = budgets.validate_budget_data(data)
        except ValueError as error:
            self.general_errors.append(str(error))
            return

    # --- what the operator sees -------------------------------------------------------------------------

    def error_summary(self):
        """Every error in Spanish, in the order of the form, for the summary above it."""
        labels = {"plate": "Patente", **{field: label for field, label, _ in VEHICLE_FIELDS},
                  "description": "Trabajo", "labor_amount": "Mano de obra",
                  "labor_observation": "Observación de la mano de obra"}
        summary = list(self.general_errors)
        summary += [f"{labels[field]}: {self.errors[field]}" for field in TEXT_FIELDS
                    if field in self.errors and field not in ("labor_amount", "labor_observation")]
        for number, row in enumerate(self.rows, start=1):
            summary += [f"Repuesto {number}: {message}" for message in row.get("errors", {}).values()]
        summary += [f"{labels[field]}: {self.errors[field]}" for field in ("labor_amount", "labor_observation")
                    if field in self.errors]
        return summary

    def vehicle_values(self):
        return {field: self.values[field].strip() for field, _, _ in VEHICLE_FIELDS}

    def vehicle_changes(self):
        """Registered vehicle data the operator changed, with the value it had."""
        if not self.vehicle:
            return []
        values = self.vehicle_values()
        return [
            {"field": field, "label": label, "before": vehicles.display_value(field, getattr(self.vehicle, field)),
             "after": vehicles.display_value(field, values[field]), "added": not getattr(self.vehicle, field)}
            for field, label, _ in VEHICLE_FIELDS if getattr(self.vehicle, field) != values[field]
        ]

    def vehicle_inputs(self):
        notes = {change["field"]: change for change in self.vehicle_changes()}
        return [{"field": field, "label": label, "required": required, "value": self.values[field],
                 "error": self.errors.get(field, ""), "change": notes.get(field),
                 "group": "customer" if field.startswith("customer_") else "vehicle"}
                for field, label, required in VEHICLE_FIELDS]

    def changed_registered_data(self):
        return [change for change in self.vehicle_changes() if not change["added"]]

    def display_rows(self, catalog):
        """Rows with the internal information of each part. Never part of the PDF."""
        rows = self.rows or [{"description": "", "quantity": "1", "unit_price": "", "observation": ""}]
        originals = (
            {str(part.pk): part for part in self.source.items.all()} if self.mode == "duplicate" else {}
        )
        for row in rows:
            row.setdefault("errors", {})
            quantity, price = _quantity_or_none(row["quantity"]), _price_or_none(row["unit_price"])
            row["info"] = self._row_info(row["description"], price, catalog)
            row["subtotal"] = budgets.money(quantity * price) if quantity and price is not None else None
            original = originals.get(row.get("original_part_id"))
            if original is not None:
                original_name = part_ops.normalize_name(original.description)
                part = catalog.get(original_name)
                if part is not None and part.suggested_unit_price != original.unit_price:
                    row["original_name"] = original_name
                    row["original_price"] = original.unit_price
                    row["original_part_matches"] = part_ops.normalize_name(row["description"]) == original_name
        return rows

    @staticmethod
    def _row_info(name, price, catalog):
        name = name.strip()
        if not name:
            return None
        part = catalog.get(part_ops.normalize_name(name))
        if part is None:
            return {"new": True}
        purchase = part.purchase_unit_price if part.purchase_unit_price and part.purchase_unit_price > 0 else None
        return {
            "new": False, "catalog_price": part.suggested_unit_price, "purchase_price": purchase,
            "margin": part_ops.profit_margin(price, purchase) if price is not None else None,
            "price_changes": price is not None and price != part.suggested_unit_price, "price": price,
        }

    def totals(self, rows):
        parts = sum((row["subtotal"] for row in rows if row["subtotal"] is not None), Decimal("0"))
        labor = _price_or_none(self.values["labor_amount"]) or Decimal("0")
        return {"parts": budgets.money(parts), "labor": budgets.money(labor), "total": budgets.money(parts + labor)}

    def effects(self, catalog):
        """What issuing will do. Only for a valid form."""
        return {
            "new_vehicle": self.vehicle is None,
            "released_from": self.reclaimed_plate.vehicle.plate if self.reclaimed_plate else "",
            "vehicle_changes": self.vehicle_changes(),
            "catalog_changes": budgets.catalog_changes(self.validated["items"], catalog),
        }

    def fingerprint(self, effects):
        """Bind the confirmation to what was reviewed, including the proposed vehicle and catalog changes."""
        data = {**self.validated, "vehicle": self.vehicle.pk if self.vehicle else None}
        snapshot = [data, self.preview(), effects]
        # Number and date are assigned when issuing, independently of the review.
        snapshot[1].pop("date")
        return salted_hmac("budget-web-review", json.dumps(snapshot, cls=DjangoJSONEncoder, sort_keys=True),
                           algorithm="sha256").hexdigest()

    def preview(self):
        """The budget as it will be issued, for the review document."""
        values = self.vehicle_values()
        return {
            "date": timezone.now().date(),
            "plate": self.vehicle.plate if self.vehicle else self.values["plate"].strip().upper(),
            "vehicle": values, "description": self.validated["description"], "items": self.validated["items"],
            "labor_amount": self.validated["labor_amount"], "labor_observation": self.validated["labor_observation"],
            "total": self.validated["total"],
        }


def _registered_vehicles():
    current, previous = {}, {}
    for vehicle in Vehicle.objects.prefetch_related("previous_plates"):
        current[vehicle.normalized_plate] = {"plate": vehicle.plate, "edit_url": reverse("vehicle_edit", args=[vehicle.pk]),
                                             **{field: getattr(vehicle, field) for field, _, _ in VEHICLE_FIELDS}}
        for previous_plate in vehicle.previous_plates.all():
            match = vehicles.PlateMatch(vehicle, previous_plate.pk, previous_plate.normalized_plate)
            previous[previous_plate.normalized_plate] = {
                "id": previous_plate.pk, "plate": vehicle.plate, "question": match.question,
            }
    return current, previous


def _catalog_entries(catalog):
    return [{"name": part.description, "key": part_ops.normalize_name(part.description),
              "sale": str(part.suggested_unit_price),
             "purchase": str(part.purchase_unit_price) if part.purchase_unit_price else None}
            for part in catalog.values()]


def render_editor(request, form, *, effects=None, notice="", conflict=None):
    source = form.source
    editor = {"form": form, "review": effects is not None, "notice": notice,
              "action": reverse(EDITOR_ROUTES[form.mode], args=[source.pk] if source else []),
              "cancel_url": section_url(QueryDict("historicas=1"), "documento", source.pk)
              if source else reverse("budget_section"),
              "blocked": conflict is not None,
               "number": budgets.next_budget_number(), "customer_types": Vehicle.CustomerType.choices}
    if effects is not None:
        editor.update(preview=form.preview(), effects=effects, fingerprint=form.fingerprint(effects),
                      pdf_logo=identity.PDF_LOGO_STATIC_PATH)
    else:
        if conflict is not None:
            form.general_errors.append(str(conflict))
        catalog = part_ops.exact_catalog()
        rows = form.display_rows(catalog)
        current, previous = _registered_vehicles()
        editor.update(rows=rows, totals=form.totals(rows),
                      vehicles=current, previous_plates=previous, catalog=_catalog_entries(catalog))
    response = render_budget_section(request, editor=editor)
    if conflict is not None:
        response.status_code = 409
    return response


def _issue_from_review(request, source, mode):
    with transaction.atomic():
        vehicles.reserve_plate_write()
        if mode == "correct":
            source = get_object_or_404(Budget.objects.select_for_update(), pk=source.pk)
        form = BudgetForm.from_post(request.POST, source=source, mode=mode)
        fingerprint = request.POST.get("revision", "")
        key = form.confirmation_key()
        if form.correcting:
            # Replaying the same review is safe; a different review from the same editor
            # must still be rejected if the source has since become historical.
            key = uuid.uuid5(key, fingerprint)
        issued = Budget.objects.filter(confirmation_key=key).first()
        if issued:
            return issued, None, None
        if form.correcting:
            budgets.check_revision_available(source)
        if not form.is_valid():
            return None, form, None
        effects = form.effects(part_ops.exact_catalog())
        if not constant_time_compare(fingerprint, form.fingerprint(effects)):
            return None, form, effects
        if form.correcting:
            return budgets.issue_revision(source.pk, {**form.validated, "confirmation_key": key}), None, None
        return budgets.issue_budget(form.validated), None, None


def _emit(request, source, mode):
    try:
        try:
            issued, form, effects = _issue_from_review(request, source, mode)
        except (OperationalError, IntegrityError):
            # SQLite can refuse to promote a read transaction while another request writes.
            # Retry with fresh reads, including the idempotency key and the reviewed effects.
            sleep(0.1)
            issued, form, effects = _issue_from_review(request, source, mode)
    except budgets.RevisionConflict as error:
        form = BudgetForm.from_post(request.POST, source=source, mode=mode)
        return render_editor(request, form, conflict=error)
    except (ValueError, OperationalError, IntegrityError, OSError, LayoutError):
        logger.exception("Could not issue web budget")
        form = BudgetForm.from_post(request.POST, source=source, mode=mode)
        form.general_errors.append("No se pudo emitir el presupuesto. Lo que cargaste se conserva; vuelve a revisar.")
        return render_editor(request, form)
    if issued:
        messages.success(request, f"Se emitió el presupuesto {issued.number}.")
        return redirect(section_url(QueryDict(), "documento", issued.pk))
    return render_editor(request, form, effects=effects, notice=(
        "Algo cambió desde que revisaste, o falta la revisión. Revisa de nuevo lo que va a pasar antes de emitir."
        if effects is not None else ""
    ))


@login_required
@require_http_methods(["GET", "POST"])
def budget_editor(request, pk=None, mode="new"):
    source = get_object_or_404(Budget.objects.select_related("vehicle").prefetch_related("items"), pk=pk) if pk else None
    if request.method == "GET":
        form = BudgetForm.from_budget(source, mode) if source else BudgetForm.blank(request.GET.get("patente", ""))
    else:
        try:
            uuid.UUID(request.POST.get("confirmation_key", ""))
        except ValueError:
            return HttpResponseBadRequest("Falta la clave del presupuesto. Vuelve a abrir el formulario desde Presupuestos.")
        if request.POST.get("accion") == "emitir":
            return _emit(request, source, mode)
        form = BudgetForm.from_post(request.POST, source=source, mode=mode)

    if form.correcting:
        try:
            budgets.check_revision_available(source)
        except budgets.RevisionConflict as error:
            return render_editor(request, form, conflict=error)
    action = request.POST.get("accion")
    if action == "revisar" and form.is_valid():
        return render_editor(request, form, effects=form.effects(part_ops.exact_catalog()))
    if action == "cargar" and not form.correcting:
        form.load_vehicle()
    return render_editor(request, form)
