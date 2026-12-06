"""Review and confirm updates from a vehicle's web record."""

import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, OperationalError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.http import require_http_methods

from tallerweb import vehicles
from tallerweb.models import Vehicle


class VehicleEdit:
    def __init__(self, vehicle, post=None):
        self.vehicle = vehicle
        self.before = {field: getattr(vehicle, field) for field, _, _ in vehicles.VEHICLE_FIELDS}
        self.values = ({field: post.get(field, "").strip() for field in self.before}
                       if post is not None else self.before.copy())
        self.values["plate"] = self.values["plate"].upper()
        self.errors = {}
        self.updates = {field: value for field, value in self.values.items() if self.before[field] != value}

    def validate(self):
        self.errors = vehicles.vehicle_errors(self.values, registered=self.vehicle)
        if "plate" in self.updates and "plate" not in self.errors:
            conflict = vehicles.plate_conflict(self.vehicle, self.values["plate"])
            if conflict:
                self.errors["plate"] = conflict
        return not self.errors

    def inputs(self):
        return [{
            "field": field, "label": label, "required": required, "value": self.values[field],
            "limit": vehicles.VEHICLE_LIMITS[field], "error": self.errors.get(field),
            "changed": field in self.updates,
            "before": vehicles.display_value(field, self.before[field]),
            "after": vehicles.display_value(field, self.values[field]),
        } for field, label, required in vehicles.VEHICLE_FIELDS]

    def fingerprint(self):
        snapshot = json.dumps([self.vehicle.pk, self.before, self.values], sort_keys=True)
        return salted_hmac("vehicle-edit-review", snapshot, algorithm="sha256").hexdigest()


def _save_vehicle_edit(pk, post):
    with transaction.atomic():
        vehicles.reserve_plate_write()
        form = VehicleEdit(get_object_or_404(Vehicle.objects.select_for_update(), pk=pk), post)
        if not form.validate():
            return form, False
        if form.updates and not constant_time_compare(post.get("revision", ""), form.fingerprint()):
            return form, False
        vehicles.update_vehicle(form.vehicle, form.updates)
        return form, True


@login_required
@require_http_methods(["GET", "POST"])
def vehicle_edit(request, pk):
    action = request.POST.get("accion")
    notice = ""
    review = False
    if action == "guardar":
        try:
            form, saved = _save_vehicle_edit(pk, request.POST)
        except (vehicles.PlateConflict, IntegrityError, OperationalError):
            form = VehicleEdit(get_object_or_404(Vehicle, pk=pk), request.POST)
            form.validate()
            saved = False
        if saved:
            if form.updates:
                messages.success(request, "Se actualizaron los datos del vehículo.")
            return redirect("vehicle_detail", pk=pk)
        notice = "No se guardaron los cambios. Revisa los datos antes de confirmar de nuevo."
        review = not form.errors
    else:
        form = VehicleEdit(get_object_or_404(Vehicle, pk=pk), request.POST if request.method == "POST" else None)
        if action == "revisar" and form.validate():
            review = bool(form.updates)
            if not review:
                notice = "No cambiaste ningún dato."
    return render(request, "vehicle_edit.html", {
        "vehicle": form.vehicle, "form": form, "review": review, "notice": notice,
        "revision": form.fingerprint() if review else "", "customer_types": Vehicle.CustomerType.choices,
    })
