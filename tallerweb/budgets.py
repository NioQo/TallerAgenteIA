"""Budget issuing shared by the Telegram bot and the web.

Synchronous and free of Telegram: validates the data and issues new budgets
and corrections (versions), updating the vehicle, the price catalog and the
PDF in one transaction. New budgets are idempotent by confirmation key.
"""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction

from tallerweb import part_ops, vehicles
from tallerweb.models import OBSERVATION_MAX_LENGTH, Budget, BudgetItem, Vehicle, normalize_plate
from tallerweb.pdf import budget_pdf
from tallerweb.vehicles import VEHICLE_LIMITS, validate_cuit

CENT = Decimal("0.01")
MAX_AMOUNT = Decimal("9999999999.99")
REQUIRED_VEHICLE_FIELDS = tuple(field for field, _, required in vehicles.VEHICLE_FIELDS if required)
OPTIONAL_VEHICLE_FIELDS = tuple(field for field, _, required in vehicles.VEHICLE_FIELDS if not required)
# Registered data the operator may change while issuing. The plate is never
# changed here: that is editing the vehicle, not issuing a budget.
UPDATABLE_VEHICLE_FIELDS = (*REQUIRED_VEHICLE_FIELDS[1:], *OPTIONAL_VEHICLE_FIELDS)
# Keys of the issuing data that are not Budget fields.
NON_BUDGET_KEYS = {"items", "vehicle_data", "ai_source_draft", "optional_vehicle_updates",
                   "optional_replacement_confirmed", "labor_only", "vehicle_updates", "released_previous_plate_id",
                   "require_previous_plate_choice"}


def money(value):
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def format_money(value):
    return f"ARS {money(value):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def budget_total(draft):
    """Total = Σ(cantidad × precio unitario) + mano de obra, rounded to cents."""
    return money(sum((money(Decimal(item["quantity"]) * Decimal(item["unit_price"]))
                      for item in draft["items"]), Decimal("0")) + Decimal(draft["labor_amount"]))


def update_catalog_prices(items):
    """Persist confirmed item prices as the latest historical catalog suggestions."""
    for item in items:
        exact, _ = part_ops.find_matches(item["description"])
        part = exact[0] if exact else None
        if part:
            part.suggested_unit_price = item["unit_price"]
            part.save(update_fields=["suggested_unit_price", "updated_at"])
        else:
            part_ops.create_part(item["description"], item["unit_price"])


def catalog_changes(items, catalog):
    """Preview, without writing, what update_catalog_prices would change.

    Follows the same rules in the same order: an exact name match gets the
    item's price (the last item wins) and an unknown part is created with the
    first name written. Returns dicts with kind "precio" or "nuevo".
    """
    pending = {}
    for item in items:
        key = part_ops.normalize_name(item["description"])
        if key not in pending:
            part = catalog.get(key)
            pending[key] = {"part": part, "name": part.description if part else part_ops.clean_name(item["description"]),
                            "before": part.suggested_unit_price if part else None}
        pending[key]["after"] = money(item["unit_price"])
    changes = []
    for change in pending.values():
        if change["part"] is None:
            changes.append({"kind": "nuevo", "name": change["name"], "after": change["after"]})
        elif change["before"] != change["after"]:
            changes.append({"kind": "precio", "name": change["name"], "before": change["before"],
                            "after": change["after"]})
    return changes


def _validate_vehicle_updates(updates):
    if not isinstance(updates, dict):
        raise ValueError("Los datos del vehículo o del cliente no son válidos.")
    if "plate" in updates:
        raise ValueError("La patente no se cambia al emitir un presupuesto: edita el vehículo.")
    for field, value in updates.items():
        if field not in UPDATABLE_VEHICLE_FIELDS or not isinstance(value, str):
            raise ValueError("Los datos del vehículo o del cliente no son válidos.")
        value = value.strip()
        if field in OPTIONAL_VEHICLE_FIELDS:
            if len(value) > VEHICLE_LIMITS[field]:
                raise ValueError("Los datos opcionales del vehículo o cliente no son válidos.")
            if field == "customer_cuit":
                validate_cuit(value)
        elif field == "customer_type":
            if value not in Vehicle.CustomerType.values:
                raise ValueError("Faltan datos válidos del vehículo o del cliente.")
        elif not value or len(value) > VEHICLE_LIMITS[field]:
            raise ValueError("Faltan datos válidos del vehículo o del cliente.")


def validate_budget_data(data):
    """Validate and deterministically total a budget before any domain write."""
    description = data.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 2000:
        raise ValueError("Falta una descripción válida del trabajo.")
    vehicle_data = data.get("vehicle_data") or {}
    if data.get("vehicle") is None:
        if (not isinstance(vehicle_data, dict)
                or any(not isinstance(vehicle_data.get(field), str) or not vehicle_data[field].strip()
                       for field in REQUIRED_VEHICLE_FIELDS)
                or vehicle_data.get("customer_type") not in Vehicle.CustomerType.values):
            raise ValueError("Faltan datos válidos del vehículo o del cliente.")
        if (vehicles.plate_error(vehicle_data["plate"].strip())
                or any(len(vehicle_data[field].strip()) > VEHICLE_LIMITS[field]
                       for field in REQUIRED_VEHICLE_FIELDS[1:])):
            raise ValueError("Los datos del vehículo o del cliente exceden los límites permitidos.")
        if data.get("vehicle_updates"):
            raise ValueError("Solo se actualizan datos de un vehículo registrado.")
    if data.get("vehicle_updates"):
        _validate_vehicle_updates(data["vehicle_updates"])
    optional_updates = dict(data.get("optional_vehicle_updates") or {})
    if data.get("vehicle") is None:
        optional_updates.update({
            field: vehicle_data[field] for field in OPTIONAL_VEHICLE_FIELDS if vehicle_data.get(field)
        })
    for field, value in optional_updates.items():
        if (field not in OPTIONAL_VEHICLE_FIELDS or not isinstance(value, str)
                or len(value.strip()) > VEHICLE_LIMITS[field]):
            raise ValueError("Los datos opcionales del vehículo o cliente no son válidos.")
        if field == "customer_cuit":
            validate_cuit(value)
    source_draft = data.get("ai_source_draft")
    if source_draft:
        if source_draft.get("uncertainties"):
            raise ValueError("Quedan aclaraciones pendientes en el borrador IA.")
        vehicle = data.get("vehicle")
        reference = vehicle if vehicle is not None else data.get("vehicle_data", {})
        for field in REQUIRED_VEHICLE_FIELDS:
            proposed = source_draft.get(field)
            registered = getattr(reference, field, None) if vehicle is not None else reference.get(field)
            if proposed and registered and (normalize_plate(proposed) != normalize_plate(registered)
                                            if field == "plate" else proposed != registered):
                raise ValueError("El borrador IA contradice los datos del vehículo o cliente.")
        if any(item.get("unit_price") is None for item in source_draft.get("items", [])):
            raise ValueError("Cada repuesto del borrador IA requiere precio unitario explícito.")
    try:
        labor = Decimal(str(data["labor_amount"]))
        if not labor.is_finite() or labor < 0 or labor.as_tuple().exponent < -2 or labor > MAX_AMOUNT:
            raise InvalidOperation
    except (KeyError, InvalidOperation, ValueError, TypeError):
        raise ValueError("La mano de obra debe ser válida, no negativa y tener hasta dos decimales.")

    items = data.get("items")
    if not isinstance(items, list):
        raise ValueError("La lista de repuestos no es válida.")
    normalized_items = []
    total = labor
    for item in items:
        try:
            item_description = item["description"]
            quantity = item["quantity"]
            quantity_number = Decimal(str(quantity))
            unit_price = Decimal(str(item["unit_price"]))
            if (not isinstance(item_description, str) or not item_description.strip()
                    or len(item_description) > 200 or not quantity_number.is_finite()
                    or quantity_number <= 0 or quantity_number != quantity_number.to_integral_value()
                    or quantity_number > 2147483647 or not unit_price.is_finite() or unit_price < 0
                    or unit_price.as_tuple().exponent < -2 or unit_price > MAX_AMOUNT):
                raise InvalidOperation
        except (KeyError, InvalidOperation, ValueError, TypeError):
            raise ValueError("Cada repuesto requiere descripción, cantidad positiva y precio unitario válido.")
        quantity = int(quantity_number)
        subtotal = money(unit_price * quantity)
        total += subtotal
        observation = str(item.get("observation") or "").strip()
        if len(observation) > OBSERVATION_MAX_LENGTH:
            raise ValueError(f"La observación puede tener como máximo {OBSERVATION_MAX_LENGTH} caracteres.")
        normalized_items.append({"description": item_description.strip(), "quantity": quantity,
                                 "unit_price": unit_price, "subtotal": subtotal,
                                 "observation": observation})
    labor_observation = str(data.get("labor_observation") or "").strip()
    if len(labor_observation) > OBSERVATION_MAX_LENGTH:
        raise ValueError(f"La observación puede tener como máximo {OBSERVATION_MAX_LENGTH} caracteres.")
    if total > MAX_AMOUNT:
        raise ValueError("El total está fuera del rango permitido.")
    result = dict(data)
    result.update({"description": description.strip(), "labor_amount": labor,
                   "labor_observation": labor_observation,
                   "items": normalized_items, "total": money(total)})
    return result


def apply_optional_vehicle_updates(vehicle, updates, replacement_confirmed=False):
    """Apply already-validated optional details, refusing unconfirmed replacement."""
    changed = []
    for field, value in updates.items():
        current = getattr(vehicle, field)
        if current and current != value and not replacement_confirmed:
            raise ValueError(f"El dato {field} ya existe y requiere confirmación.")
        setattr(vehicle, field, value.strip())
        changed.append(field)
    if changed:
        vehicle.save(update_fields=changed)


def update_vehicle_data(vehicle, updates):
    """Overwrite already-validated registered vehicle data (never the plate).

    Unlike optional updates, no confirmation is asked here: the web shows the
    changed data to the operator before issuing.
    """
    changed = [field for field, value in updates.items() if getattr(vehicle, field) != value.strip()]
    for field in changed:
        setattr(vehicle, field, updates[field].strip())
    if changed:
        vehicle.save(update_fields=changed)


def next_budget_number(*, lock=False):
    """Provisional number for a review, or the next number inside an issuing transaction."""
    records = Budget.objects.select_for_update() if lock else Budget.objects.all()
    last = records.order_by("-pk").first()
    return f"P-{(last.pk if last else 0) + 1:06d}"


def _save_items_catalog_and_pdf(budget, items):
    BudgetItem.objects.bulk_create([BudgetItem(budget=budget, **item) for item in items])
    update_catalog_prices(items)
    budget.pdf.save(f"{budget.number}.pdf", ContentFile(budget_pdf(budget)), save=True)


def _resolve_vehicle(data):
    """Return the registered vehicle, registering it from vehicle_data if needed."""
    vehicle = data.get("vehicle")
    if vehicle is not None:
        registered = Vehicle.objects.filter(pk=vehicle.pk).first()
        if registered is None:
            # Unified into another vehicle meanwhile: the operator must choose again (Q31).
            raise vehicles.PlateConflict(f"El vehículo {vehicle.plate} se unificó con otro y ya no está registrado.")
        return registered
    vehicle_data = data.get("vehicle_data")
    if not vehicle_data:
        raise ValueError("Faltan los datos obligatorios del vehículo.")
    vehicle, created = vehicles.register_vehicle(
        vehicle_data, released_previous_plate_id=data.get("released_previous_plate_id"),
        use_previous=not data.get("require_previous_plate_choice"),
    )
    if not created and any(
        getattr(vehicle, field) != vehicle_data[field] for field in REQUIRED_VEHICLE_FIELDS if field != "plate"
    ):
        raise vehicles.PlateConflict("La patente ya está registrada con datos diferentes.")
    return vehicle


def _use_current_ai_plate(data, vehicle):
    """An AI draft may have been prepared before the registered vehicle was edited."""
    source = data.get("ai_source_draft") or {}
    plate = source.get("plate")
    if vehicle and plate and normalize_plate(plate) != vehicle.normalized_plate:
        match = vehicles.resolve_plate(plate)
        if match and match.vehicle.pk == vehicle.pk:
            return {**data, "ai_source_draft": {**source, "plate": vehicle.plate}}
    return data


def issue_budget(data):
    """Issue a new budget (version 1). Replaying a confirmation key returns the same budget."""
    try:
        with transaction.atomic():
            vehicles.reserve_plate_write()
            existing = Budget.objects.filter(confirmation_key=data["confirmation_key"]).first()
            if existing:
                return existing
            data = validate_budget_data(_use_current_ai_plate(data, data.get("vehicle")))
            vehicle = _resolve_vehicle(data)
            update_vehicle_data(vehicle, data.get("vehicle_updates") or {})
            optional_updates = data.get("optional_vehicle_updates") or {}
            if data.get("vehicle_data") and normalize_plate(data["vehicle_data"]["plate"]) == vehicle.normalized_plate:
                optional_updates = {
                    **optional_updates,
                    **{field: data["vehicle_data"][field]
                       for field in OPTIONAL_VEHICLE_FIELDS if data["vehicle_data"].get(field)},
                }
            apply_optional_vehicle_updates(
                vehicle, optional_updates,
                replacement_confirmed=data.get("optional_replacement_confirmed", False),
            )
            fields = {key: value for key, value in data.items() if key not in NON_BUDGET_KEYS}
            fields["vehicle"] = vehicle
            budget = Budget.objects.create(number=next_budget_number(lock=True), **fields)
            _save_items_catalog_and_pdf(budget, data["items"])
            return budget
    except IntegrityError:
        existing = Budget.objects.filter(confirmation_key=data["confirmation_key"]).first()
        if existing:
            return existing
        raise


class RevisionConflict(ValueError):
    """The source budget can no longer be corrected."""


def check_revision_available(original):
    if original.status != Budget.Status.PENDING:
        raise RevisionConflict("El presupuesto ya no está pendiente. Solo se pueden corregir presupuestos pendientes.")
    if original.next_versions.exists():
        raise RevisionConflict("El presupuesto ya tiene una versión posterior. Abre la versión vigente para corregirla.")


def issue_revision(original_id, data):
    """Issue a new version of the current version of a pending budget.

    The new version gets its own number and PDF; the original stays as history.
    """
    with transaction.atomic():
        vehicles.reserve_plate_write()
        original = Budget.objects.select_for_update().get(pk=original_id)
        data = validate_budget_data(_use_current_ai_plate({**data, "vehicle": original.vehicle}, original.vehicle))
        check_revision_available(original)
        update_vehicle_data(original.vehicle, data.get("vehicle_updates") or {})
        apply_optional_vehicle_updates(
            original.vehicle, data.get("optional_vehicle_updates") or {},
            replacement_confirmed=data.get("optional_replacement_confirmed", False),
        )
        revision = Budget.objects.create(
            number=next_budget_number(lock=True), vehicle=original.vehicle, previous_version=original,
            version=original.version + 1, confirmation_key=data["confirmation_key"],
            description=data["description"], labor_amount=data["labor_amount"],
            labor_observation=data.get("labor_observation", ""),
            total=data["total"], status=original.status,
        )
        _save_items_catalog_and_pdf(revision, data["items"])
        return revision
