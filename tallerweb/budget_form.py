"""New budget on the editable document: edit, review (writes nothing) and issue.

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
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.http import require_http_methods
from reportlab.platypus.doctemplate import LayoutError

from tallerweb import budgets, identity, part_ops
from tallerweb.budget_section import render_budget_section, section_url
from tallerweb.models import OBSERVATION_MAX_LENGTH, Budget, Vehicle, normalize_plate

logger = logging.getLogger(__name__)

# (field, label, required) in the order the operator fills them.
VEHICLE_FIELDS = (
    ("make", "Marca", True),
    ("model", "Modelo", True),
    ("customer_type", "Tipo de cliente", True),
    ("customer_name", "Nombre del cliente", True),
    ("customer_phone", "Teléfono del cliente", True),
    ("color", "Color", False),
    ("customer_address", "Dirección del cliente", False),
    ("customer_cuit", "CUIT del cliente", False),
)
VEHICLE_LIMITS = {**budgets.REQUIRED_VEHICLE_LIMITS, **budgets.OPTIONAL_VEHICLE_LIMITS}
MISSING_VEHICLE_DATA = {
    "make": "Escribe la marca.",
    "model": "Escribe el modelo.",
    "customer_type": "Elige el tipo de cliente.",
    "customer_name": "Escribe el nombre del cliente.",
    "customer_phone": "Escribe el teléfono del cliente.",
}
TEXT_FIELDS = ("plate", *(field for field, _, _ in VEHICLE_FIELDS),
               "description", "labor_amount", "labor_observation")
ROW_FIELDS = ("description", "quantity", "unit_price", "observation")
DESCRIPTION_MAX_LENGTH = 2000
MAX_QUANTITY = 2147483647


def _display(field, value):
    if field == "customer_type" and value in Vehicle.CustomerType.values:
        return Vehicle.CustomerType(value).label
    return value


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


class BudgetForm:
    """The operator's submission, its validation and everything the review shows."""

    def __init__(self, values, rows, key, *, lock_vehicle=False):
        self.values = values
        self.rows = rows
        self.key = key
        self.errors = {}
        self.general_errors = []
        self.validated = None
        plate = normalize_plate(values["plate"])
        vehicles = Vehicle.objects.select_for_update() if lock_vehicle else Vehicle.objects.all()
        self.vehicle = vehicles.filter(normalized_plate=plate).first() if plate else None

    @classmethod
    def blank(cls, plate=""):
        values = dict.fromkeys(TEXT_FIELDS, "")
        values["plate"] = plate.strip()[:20]
        form = cls(values, [], str(uuid.uuid4()))
        form.load_vehicle()
        return form

    @classmethod
    def from_post(cls, post, *, lock_vehicle=False):
        values = {field: _form_text(post.get(field, "")) for field in TEXT_FIELDS}
        columns = {field: [_form_text(value) for value in post.getlist(f"item_{field}")] for field in ROW_FIELDS}
        rows = []
        for index in range(max(len(column) for column in columns.values())):
            row = {field: column[index] if index < len(column) else "" for field, column in columns.items()}
            # A row the operator left without part, price or observation is not a part.
            if any(row[field].strip() for field in ("description", "unit_price", "observation")) or (
                row["quantity"].strip() not in ("", "1")
            ):
                rows.append(row)
        return cls(values, rows, post.get("confirmation_key", ""), lock_vehicle=lock_vehicle)

    def load_vehicle(self):
        """Fill the vehicle and customer fields with the registered data."""
        if self.vehicle:
            for field, _, _ in VEHICLE_FIELDS:
                self.values[field] = getattr(self.vehicle, field)

    # --- validation -------------------------------------------------------------------------------------

    def is_valid(self):
        self._validate()
        return self.validated is not None

    def _validate(self):
        errors = self.errors
        plate = self.values["plate"].strip()
        if not plate:
            errors["plate"] = "Escribe la patente."
        elif not normalize_plate(plate):
            errors["plate"] = "La patente debe incluir al menos una letra o un número."
        elif len(plate.upper()) > VEHICLE_LIMITS["plate"]:
            errors["plate"] = f"La patente admite hasta {VEHICLE_LIMITS['plate']} caracteres."
        vehicle_values = self.vehicle_values()
        for field, label, required in VEHICLE_FIELDS:
            value = vehicle_values[field]
            if self.vehicle and getattr(self.vehicle, field) == value:
                continue
            if field == "customer_type":
                if value not in Vehicle.CustomerType.values:
                    errors[field] = MISSING_VEHICLE_DATA[field]
            elif required and not value:
                errors[field] = MISSING_VEHICLE_DATA[field]
            elif len(value) > VEHICLE_LIMITS[field]:
                errors[field] = f"{label} admite hasta {VEHICLE_LIMITS[field]} caracteres."
            elif field == "customer_cuit" and value:
                try:
                    budgets.validate_cuit(value)
                except ValueError as error:
                    errors[field] = str(error)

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
        data = {"confirmation_key": uuid.UUID(self.key), "description": description, "labor_amount": labor,
                "labor_observation": labor_observation, "items": items}
        if self.vehicle:
            data["vehicle"] = self.vehicle
            updates = {change["field"]: vehicle_values[change["field"]] for change in self.vehicle_changes()}
            if updates:
                data["vehicle_updates"] = updates
        else:
            data["vehicle"] = None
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
            {"field": field, "label": label, "before": _display(field, getattr(self.vehicle, field)),
             "after": _display(field, values[field]), "added": not getattr(self.vehicle, field)}
            for field, label, _ in VEHICLE_FIELDS if getattr(self.vehicle, field) != values[field]
        ]

    def vehicle_inputs(self):
        notes = {change["field"]: change for change in self.vehicle_changes()}
        return [{"field": field, "label": label, "required": required, "value": self.values[field],
                 "error": self.errors.get(field, ""), "change": notes.get(field)}
                for field, label, required in VEHICLE_FIELDS]

    def changed_registered_data(self):
        return [change for change in self.vehicle_changes() if not change["added"]]

    def display_rows(self, catalog):
        """Rows with the internal information of each part. Never part of the PDF."""
        rows = self.rows or [{"description": "", "quantity": "1", "unit_price": "", "observation": ""}]
        for row in rows:
            row.setdefault("errors", {})
            quantity, price = _quantity_or_none(row["quantity"]), _price_or_none(row["unit_price"])
            row["info"] = self._row_info(row["description"], price, catalog)
            row["subtotal"] = budgets.money(quantity * price) if quantity and price is not None else None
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
    return {vehicle.normalized_plate: {"plate": vehicle.plate, **{
        field: getattr(vehicle, field) for field, _, _ in VEHICLE_FIELDS
    }} for vehicle in Vehicle.objects.all()}


def _catalog_entries(catalog):
    return [{"name": part.description, "key": part_ops.normalize_name(part.description),
              "sale": str(part.suggested_unit_price),
             "purchase": str(part.purchase_unit_price) if part.purchase_unit_price else None}
            for part in catalog.values()]


def render_editor(request, form, *, effects=None, notice=""):
    editor = {"form": form, "review": effects is not None, "notice": notice,
              "number": budgets.next_budget_number(), "customer_types": Vehicle.CustomerType.choices}
    if effects is not None:
        editor.update(preview=form.preview(), effects=effects, fingerprint=form.fingerprint(effects),
                      pdf_logo=identity.PDF_LOGO_STATIC_PATH)
    else:
        catalog = part_ops.exact_catalog()
        rows = form.display_rows(catalog)
        editor.update(rows=rows, totals=form.totals(rows),
                      vehicles=_registered_vehicles(), catalog=_catalog_entries(catalog))
    return render_budget_section(request, editor=editor)


def _issue_from_review(request, key):
    with transaction.atomic():
        issued = Budget.objects.filter(confirmation_key=key).first()
        if issued:
            return issued, None, None
        form = BudgetForm.from_post(request.POST, lock_vehicle=True)
        if not form.is_valid():
            return None, form, None
        effects = form.effects(part_ops.exact_catalog())
        if not constant_time_compare(request.POST.get("revision", ""), form.fingerprint(effects)):
            return None, form, effects
        return budgets.issue_budget(form.validated), None, None


def _emit(request, key):
    try:
        try:
            issued, form, effects = _issue_from_review(request, key)
        except (OperationalError, IntegrityError):
            # SQLite can refuse to promote a read transaction while another request writes.
            # Retry with fresh reads, including the idempotency key and the reviewed effects.
            sleep(0.1)
            issued, form, effects = _issue_from_review(request, key)
    except (ValueError, OperationalError, IntegrityError, OSError, LayoutError):
        logger.exception("Could not issue web budget")
        form = BudgetForm.from_post(request.POST)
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
def budget_new(request):
    if request.method == "GET":
        return render_editor(request, BudgetForm.blank(request.GET.get("patente", "")))
    try:
        key = uuid.UUID(request.POST.get("confirmation_key", ""))
    except ValueError:
        return HttpResponseBadRequest("Falta la clave del presupuesto. Vuelve a empezar desde «Nuevo presupuesto».")
    action = request.POST.get("accion")
    if action == "emitir":
        return _emit(request, key)
    form = BudgetForm.from_post(request.POST)
    if action == "revisar" and form.is_valid():
        return render_editor(request, form, effects=form.effects(part_ops.exact_catalog()))
    if action == "cargar":
        form.load_vehicle()
    return render_editor(request, form)
