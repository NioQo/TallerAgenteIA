"""Review and confirm updates from a vehicle's web record."""

import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import DatabaseError, IntegrityError, OperationalError, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.http import require_http_methods

from tallerweb import vehicles
from tallerweb.models import CompletedWork, Vehicle


class VehicleEdit:
    def __init__(self, vehicle, post=None):
        self.vehicle = vehicle
        self.before = {field: getattr(vehicle, field) for field, _, _ in vehicles.VEHICLE_FIELDS}
        self.values = ({field: post.get(field, "").strip() for field in self.before}
                       if post is not None else self.before.copy())
        self.values["plate"] = self.values["plate"].upper()
        self.errors = {}
        self.merge_target = None
        self.updates = {field: value for field, value in self.values.items() if self.before[field] != value}

    def validate(self):
        self.errors = vehicles.vehicle_errors(self.values, registered=self.vehicle)
        if "plate" in self.updates and "plate" not in self.errors:
            conflict = vehicles.plate_conflict(self.vehicle, self.values["plate"])
            if conflict:
                self.errors["plate"] = conflict
                match = vehicles.resolve_plate(self.values["plate"])
                if not match.previous_id:
                    # The same car registered twice: offer to unify instead of only rejecting.
                    self.merge_target = match.vehicle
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


def _vehicle_summary(vehicle):
    return {
        "vehicle": vehicle,
        "facts": [{"label": label, "value": vehicles.display_value(field, getattr(vehicle, field))}
                  for field, label, _ in vehicles.VEHICLE_FIELDS],
        "previous_plates": list(vehicle.previous_plates.values_list("normalized_plate", flat=True)),
        "budget_ids": sorted(vehicle.budgets.values_list("pk", flat=True)),
        "budgets": vehicle.budgets.count(),
        "works": CompletedWork.objects.filter(budget__vehicle=vehicle).count(),
    }


class VehicleMerge:
    """What unifying the wrong record into the correct one keeps and moves."""

    def __init__(self, wrong, correct):
        self.wrong_summary = _vehicle_summary(wrong)
        self.correct_summary = _vehicle_summary(correct)

    def fingerprint(self):
        snapshot = json.dumps([
            [summary["vehicle"].pk, summary["facts"], summary["previous_plates"], summary["budget_ids"],
             summary["works"]]
            for summary in (self.wrong_summary, self.correct_summary)
        ], sort_keys=True)
        return salted_hmac("vehicle-merge-review", snapshot, algorithm="sha256").hexdigest()


def _merge_vehicles(pk, target, post):
    with transaction.atomic():
        vehicles.reserve_plate_write()
        locked = {vehicle.pk: vehicle for vehicle in Vehicle.objects.select_for_update().filter(pk__in=[pk, target])}
        if target not in locked:
            raise Http404
        if pk not in locked:
            return None, True  # Already unified by an earlier confirmation.
        merge = VehicleMerge(locked[pk], locked[target])
        if not constant_time_compare(post.get("revision", ""), merge.fingerprint()):
            return merge, False
        vehicles.merge_vehicles(locked[pk], locked[target])
        return merge, True


@login_required
@require_http_methods(["GET", "POST"])
def vehicle_merge(request, pk, target):
    if pk == target:
        raise Http404
    notice = ""
    if request.POST.get("accion") == "unificar":
        try:
            merge, merged = _merge_vehicles(pk, target, request.POST)
        except DatabaseError:
            merged = False
        if merged:
            if merge:
                wrong, correct = merge.wrong_summary["vehicle"], merge.correct_summary["vehicle"]
                messages.success(request, f"Se unificaron los vehículos. {correct.plate} tiene ahora el historial "
                                          f"de los dos y {wrong.plate} quedó como patente anterior.")
            return redirect("vehicle_detail", pk=target)
        notice = ("No se unificaron los vehículos: los datos cambiaron o hubo un error. "
                  "Revisa de nuevo antes de confirmar.")
    merge = VehicleMerge(get_object_or_404(Vehicle, pk=pk), get_object_or_404(Vehicle, pk=target))
    return render(request, "vehicle_merge.html", {
        "merge": merge, "wrong": merge.wrong_summary, "correct": merge.correct_summary,
        "revision": merge.fingerprint(), "notice": notice,
    })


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
