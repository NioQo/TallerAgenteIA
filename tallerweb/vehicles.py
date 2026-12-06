"""Vehicle data and plate resolution shared by the web and Telegram."""

from dataclasses import dataclass

from django.db import connection, transaction
from django.db.models import F, Q, Subquery

from tallerweb.models import Budget, PreviousPlate, Vehicle, normalize_plate

VEHICLE_FIELDS = (
    ("plate", "Patente", True),
    ("make", "Marca", True),
    ("model", "Modelo", True),
    ("customer_type", "Tipo de cliente", True),
    ("customer_name", "Nombre del cliente", True),
    ("customer_phone", "Teléfono del cliente", True),
    ("color", "Color", False),
    ("customer_address", "Dirección del cliente", False),
    ("customer_cuit", "CUIT del cliente", False),
)
VEHICLE_LIMITS = {
    field: Vehicle._meta.get_field(field).max_length for field, _, _ in VEHICLE_FIELDS
}
MISSING_VEHICLE_DATA = {
    "plate": "Escribe la patente.",
    "make": "Escribe la marca.",
    "model": "Escribe el modelo.",
    "customer_type": "Elige el tipo de cliente.",
    "customer_name": "Escribe el nombre del cliente.",
    "customer_phone": "Escribe el teléfono del cliente.",
}
STALE_PLATE_CHOICE = "La patente cambió desde que la consultaste. Vuelve a buscarla."


class PlateConflict(ValueError):
    pass


@dataclass(frozen=True)
class PlateMatch:
    vehicle: Vehicle
    previous_id: int | None
    normalized_plate: str

    @property
    def question(self):
        car = self.vehicle
        return (f"{self.normalized_plate} fue una patente mal cargada de {car.plate} "
                f"({car.make}, {car.model}, {car.customer_name}). ¿Es ese vehículo o es otro auto?")


def resolve_plate(value):
    plate = normalize_plate(value)
    if not plate:
        return None
    previous = PreviousPlate.objects.filter(normalized_plate=plate).order_by()
    vehicle = Vehicle.objects.filter(
        Q(normalized_plate=plate) | Q(pk=Subquery(previous.values("vehicle_id")))
    ).annotate(previous_id=Subquery(previous.values("pk"))).first()
    if vehicle is None:
        return None
    previous_id = vehicle.previous_id if vehicle.normalized_plate != plate else None
    return PlateMatch(vehicle, previous_id, plate)


def plate_search(value, *, vehicle_prefix=""):
    """Partial plate search without duplicating results when several previous plates match."""
    plate = normalize_plate(value)
    if not plate:
        return Q()
    previous = PreviousPlate.objects.filter(normalized_plate__contains=plate).order_by()
    return (Q(**{f"{vehicle_prefix}normalized_plate__contains": plate})
            | Q(**{f"{vehicle_prefix}pk__in": previous.values("vehicle_id")}))


def first_registered_plate(candidates):
    plates = list(dict.fromkeys(normalize_plate(candidate) for candidate in candidates))
    current = Vehicle.objects.filter(normalized_plate__in=plates).order_by().values_list("normalized_plate", flat=True)
    previous = PreviousPlate.objects.filter(normalized_plate__in=plates).order_by().values_list("normalized_plate", flat=True)
    registered = set(current.union(previous))
    return next((plate for plate in plates if plate in registered), None)


def validate_cuit(value):
    if value and (len("".join(character for character in value if character.isdigit())) != 11
                  or any(character not in "0123456789- " for character in value)):
        raise ValueError("El CUIT del cliente debe tener 11 dígitos.")


def plate_error(value):
    if not value:
        return MISSING_VEHICLE_DATA["plate"]
    if not normalize_plate(value):
        return "La patente debe incluir al menos una letra o un número."
    if len(value.upper()) > VEHICLE_LIMITS["plate"]:
        return f"La patente admite hasta {VEHICLE_LIMITS['plate']} caracteres."
    return ""


def vehicle_errors(values, *, registered=None):
    """Field errors for the vehicle/customer fields used by both web forms."""
    errors = {}
    for field, label, required in VEHICLE_FIELDS:
        value = values[field]
        if registered and getattr(registered, field) == value:
            # Existing data can predate today's validation rules.
            continue
        if (field == "customer_type" and value not in Vehicle.CustomerType.values) or (required and not value):
            errors[field] = MISSING_VEHICLE_DATA[field]
        elif field == "plate":
            if error := plate_error(value):
                errors[field] = error
        elif len(value) > (limit := VEHICLE_LIMITS[field]):
            errors[field] = f"{label} admite hasta {limit} caracteres."
        elif field == "customer_cuit":
            try:
                validate_cuit(value)
            except ValueError as error:
                errors[field] = str(error)
    return errors


def display_value(field, value):
    if field == "customer_type" and value in Vehicle.CustomerType.values:
        return Vehicle.CustomerType(value).label
    return value


def plate_conflict(vehicle, proposed):
    match = resolve_plate(proposed)
    if match and match.vehicle.pk != vehicle.pk:
        if match.previous_id:
            return f"La patente es una patente anterior de {match.vehicle.plate}."
        return "La patente ya pertenece a otro vehículo."
    return ""


def reserve_plate_write():
    # SQLite ignores SELECT FOR UPDATE. Reserve its write lock before the
    # first read so edits and new registrations see one consistent namespace.
    if connection.vendor == "sqlite":
        Vehicle.objects.filter(pk__isnull=True).update(plate=F("plate"))


def update_vehicle(vehicle, updates):
    """Apply a reviewed vehicle edit inside the same transaction as its history."""
    if "plate" in updates and normalize_plate(updates["plate"]) != vehicle.normalized_plate:
        conflict = plate_conflict(vehicle, updates["plate"])
        if conflict:
            raise PlateConflict(conflict)
        PreviousPlate.objects.filter(vehicle=vehicle, normalized_plate=normalize_plate(updates["plate"])).delete()
        if vehicle.normalized_plate:
            PreviousPlate.objects.create(vehicle=vehicle, normalized_plate=vehicle.normalized_plate)
    for field, value in updates.items():
        setattr(vehicle, field, value)
    if updates:
        vehicle.save(update_fields=updates.keys())


def merge_vehicles(wrong, correct):
    """Unify a vehicle registered twice; call inside the transaction that locked both.

    The correct record keeps its data and receives the wrong one's budgets (every
    version, and with them their completed work) and plates; the wrong one is deleted.
    """
    Budget.objects.filter(vehicle=wrong).update(vehicle=correct)
    PreviousPlate.objects.filter(vehicle=wrong).update(vehicle=correct)
    plate = wrong.normalized_plate
    wrong.delete()
    if plate:
        PreviousPlate.objects.create(vehicle=correct, normalized_plate=plate)


@transaction.atomic
def register_vehicle(data, *, released_previous_plate_id=None, use_previous=False):
    """Return (vehicle, created); release a previous plate only with the matching explicit choice."""
    reserve_plate_write()
    match = resolve_plate(data["plate"])
    if released_previous_plate_id:
        if not match or match.previous_id != released_previous_plate_id:
            raise PlateConflict(STALE_PLATE_CHOICE)
        PreviousPlate.objects.filter(pk=match.previous_id).delete()
    elif match:
        if match.previous_id and not use_previous:
            raise PlateConflict(STALE_PLATE_CHOICE)
        return match.vehicle, False
    return Vehicle.objects.create(**data), True
