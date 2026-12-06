from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Count, Sum
from django.http import Http404, HttpResponse, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_safe
from decimal import Decimal, InvalidOperation

from tallerweb.export import build_export_zip, export_filename
from tallerweb import indicators, part_ops
from tallerweb.budget_section import RETURNABLE_STATUSES, budget_action_redirect, render_budget_section
from tallerweb.models import Budget, CompletedWork, PartCatalog, Vehicle, WorkItem
from tallerweb.vehicles import plate_search
from datetime import date


# Django/SQLite builds the end of a year lookup as January 1 of the next year.
# Therefore 9998 is the largest year whose lookup bounds are representable.
MIN_SUMMARY_YEAR = 1
MAX_SUMMARY_YEAR = 9998


@login_required
def dashboard(request):
    vehicles = Vehicle.objects.all()
    budgets = Budget.objects.select_related("vehicle").all()
    filters = {"plate": request.GET.get("plate", "").strip(),
               "customer_type": request.GET.get("customer_type", ""),
               "date_from": request.GET.get("date_from", "").strip(),
               "date_to": request.GET.get("date_to", "").strip()}
    valid_types = {choice[0] for choice in Vehicle.CustomerType.choices}
    errors = []
    start = end = None
    for field, label in (("date_from", "inicio"), ("date_to", "fin")):
        value = filters[field]
        if value:
            try:
                parsed = date.fromisoformat(value)
                if parsed.isoformat() != value:
                    raise ValueError
                if field == "date_from":
                    start = parsed
                else:
                    end = parsed
            except ValueError:
                errors.append(f"La fecha de {label} no es válida.")
    if start and end and start > end:
        errors.append("La fecha de inicio debe ser anterior o igual a la fecha de fin.")
    if filters["customer_type"] and filters["customer_type"] not in valid_types:
        errors.append("El tipo de cliente seleccionado no es válido.")
    if not errors:
        if filters["plate"]:
            vehicles = vehicles.filter(plate_search(filters["plate"]))
            budgets = budgets.filter(plate_search(filters["plate"], vehicle_prefix="vehicle__"))
        if filters["customer_type"]:
            vehicles = vehicles.filter(customer_type=filters["customer_type"])
            budgets = budgets.filter(vehicle__customer_type=filters["customer_type"])
        if start:
            budgets = budgets.filter(created_at__date__gte=start)
        if end:
            budgets = budgets.filter(created_at__date__lte=end)
        if start or end:
            vehicles = vehicles.filter(pk__in=budgets.values("vehicle_id"))
    return render(request, "dashboard.html", {"vehicles": vehicles, "budgets": budgets,
                                                "filters": filters, "filter_errors": errors,
                                                "filters_active": any(filters.values())})


@login_required
@require_safe
def export_data(request):
    response = HttpResponse(build_export_zip(), content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="{export_filename()}"'
    return response


@login_required
def monthly_summary(request):
    today = timezone.localdate()
    raw_month = request.GET.get("month", str(today.month))
    raw_year = request.GET.get("year", str(today.year))
    error = ""
    month, year = today.month, today.year
    try:
        month, year = int(raw_month), int(raw_year)
        if not 1 <= month <= 12 or not MIN_SUMMARY_YEAR <= year <= MAX_SUMMARY_YEAR:
            raise ValueError
    except (TypeError, ValueError):
        error = "Selecciona un mes y año válidos."
    summary = {"count": 0, "total": Decimal("0.00")}
    if not error:
        summary = CompletedWork.objects.filter(closed_at__year=year, closed_at__month=month).aggregate(
            count=Count("pk"), total=Sum("final_amount")
        )
        summary["total"] = summary["total"] or Decimal("0.00")
    return render(request, "monthly_summary.html", {
        "month": f"{month:02d}", "year": year, "summary": summary, "summary_error": error,
        "months": [(f"{number:02d}", name) for number, name in enumerate(
            ("Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
             "Septiembre", "Octubre", "Noviembre", "Diciembre"), 1)],
    })


@login_required
@require_safe
def business_indicators(request):
    today = timezone.localdate()
    period, errors = indicators.parse_period(request.GET, today)
    return render(request, "indicators.html", {
        "period": period, "period_errors": errors, "presets": indicators.PRESETS,
        "custom_from": request.GET.get("desde", "").strip(), "custom_to": request.GET.get("hasta", "").strip(),
        "data": indicators.build_indicators(period, today),
        "table_headers": (("Emitidos", "Emit."), ("Aprobados", "Aprob."), ("Sin respuesta", "Sin resp."),
                          ("Rechazados", "Rech.")),
    })


@login_required
def vehicle_detail(request, pk, closure_errors=None, closure_values=None):
    vehicle = get_object_or_404(Vehicle.objects.prefetch_related("budgets__items"), pk=pk)
    for budget in vehicle.budgets.all():
        budget.closure_form_errors = (closure_errors or {}).get(budget.pk, {})
        budget.closure_form_values = (closure_values or {}).get(budget.pk, {})
        # Same rules as the section: only the current version can be decided, corrected or returned.
        budget.is_current = not budget.next_versions.exists()
        budget.can_correct = budget.is_current and budget.status == Budget.Status.PENDING
        budget.can_return_to_pending = budget.is_current and budget.status in RETURNABLE_STATUSES
    return render(request, "vehicle_detail.html", {
        "vehicle": vehicle,
    })


@login_required
def decide_budget(request, pk, from_section=False):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    decision = request.POST.get("decision")
    if decision not in {Budget.Status.APPROVED, Budget.Status.REJECTED}:
        raise Http404("Decisión no válida.")
    with transaction.atomic():
        budget = get_object_or_404(Budget.objects.select_for_update(), pk=pk)
        if budget.next_versions.exists():
            raise Http404("Solo se puede decidir sobre la versión vigente.")
        if budget.status == Budget.Status.PENDING:
            budget.status = decision
            budget.save(update_fields=["status"])
    if from_section:
        return budget_action_redirect(request, budget)
    return redirect("vehicle_detail", pk=budget.vehicle_id)


@login_required
def complete_work(request, pk, from_section=False):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    with transaction.atomic():
        budget = get_object_or_404(Budget.objects.select_for_update().prefetch_related("items"), pk=pk)
        if budget.next_versions.exists():
            raise Http404("Solo se puede cerrar la versión vigente.")
        if budget.status == Budget.Status.COMPLETED and hasattr(budget, "completed_work"):
            if from_section:
                return budget_action_redirect(request, budget, document=True)
            return redirect("vehicle_detail", pk=budget.vehicle_id)
        if budget.status != Budget.Status.APPROVED:
            raise Http404("Solo se pueden cerrar presupuestos aprobados.")

        amount_value = request.POST.get("final_amount", "")
        errors = {}
        try:
            amount = Decimal(amount_value)
            if not amount.is_finite() or amount < 0 or amount > Decimal("9999999999.99"):
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            amount = None
            errors["final_amount"] = "El importe final cobrado debe ser un número válido y no negativo."

        descriptions = request.POST.getlist("item_description")
        quantities = request.POST.getlist("item_quantity")
        if len(descriptions) != len(quantities):
            errors["items"] = "Los datos de los repuestos están incompletos."
        items = []
        form_items = []
        row_count = max(len(descriptions), len(quantities))
        for index in range(row_count):
            description = descriptions[index] if index < len(descriptions) else ""
            quantity = quantities[index] if index < len(quantities) else ""
            description = description.strip()
            description_error = ""
            quantity_error = ""
            if not description and not quantity.strip():
                continue
            if not description:
                description_error = "Escribe el nombre del repuesto."
            if len(description) > 200:
                description_error = "El nombre admite hasta 200 caracteres."
            try:
                parsed_quantity = int(quantity)
                if parsed_quantity <= 0 or parsed_quantity > 2147483647:
                    raise ValueError
            except (ValueError, TypeError):
                parsed_quantity = None
                quantity_error = "La cantidad debe ser un entero positivo."
            if description_error or quantity_error:
                errors[f"item_{index}"] = True
            else:
                items.append((description, parsed_quantity))
            form_items.append({"description": description, "quantity": quantity,
                               "description_error": description_error,
                               "quantity_error": quantity_error})

        if errors:
            values = {"final_amount": amount_value, "rows": form_items}
            if from_section:
                return render_budget_section(
                    request, closure_budget=budget, closure_errors=errors,
                    closure_values=values,
                )
            return vehicle_detail(request, budget.vehicle_id, {budget.pk: errors}, {budget.pk: values})

        work = CompletedWork.objects.create(budget=budget, final_amount=amount)
        WorkItem.objects.bulk_create([WorkItem(work=work, description=name, quantity=quantity)
                                      for name, quantity in items])
        budget.status = Budget.Status.COMPLETED
        budget.save(update_fields=["status"])
    if from_section:
        return budget_action_redirect(request, budget, document=True)
    return redirect("vehicle_detail", pk=budget.vehicle_id)


PART_ORDER_MARGIN_ASC = "margen_asc"
PART_ORDER_MARGIN_DESC = "margen_desc"


def _part_name_key(part):
    return part_ops.normalize_name(part.description), part.description, part.pk


def _sort_parts(parts, order):
    """Alphabetical by default; by markup when asked, with unknown purchase prices always last."""
    parts = sorted(parts, key=_part_name_key)
    if order not in (PART_ORDER_MARGIN_ASC, PART_ORDER_MARGIN_DESC):
        return parts, ""
    known = [part for part in parts if part.margin is not None]
    unknown = [part for part in parts if part.margin is None]

    def markup(part):
        return (part.suggested_unit_price - part.purchase_unit_price) / part.purchase_unit_price

    # sorted() is stable, so equal margins keep the alphabetical order in both directions.
    known.sort(key=markup, reverse=order == PART_ORDER_MARGIN_DESC)
    return known + unknown, order


def _part_form_values(request):
    return {key: request.POST.get(key, "") for key in ("name", "price", "purchase_price")}


def _part_form_errors(name, raw_price, exclude_pk=None, raw_purchase_price=None):
    """Validate a catalog part submission. Returns (name, price, purchase_price, errors)."""
    errors = {}
    try:
        name = part_ops.clean_name(name)
    except ValueError as error:
        errors["name"] = "Escribe el nombre del repuesto." if name is None or not str(name).strip() else str(error)
    if "name" not in errors:
        equivalent = any(
            part_ops.normalize_name(existing) == part_ops.normalize_name(name)
            for existing in PartCatalog.objects.exclude(pk=exclude_pk).values_list("description", flat=True)
        )
        if equivalent:
            errors["name"] = "Ya existe un repuesto con ese nombre."
    price = None
    try:
        price = part_ops.clean_price(raw_price)
    except ValueError as error:
        price = None
        errors["price"] = str(error)
    purchase_price = None
    try:
        purchase_price = part_ops.clean_purchase_price(raw_purchase_price)
    except ValueError as error:
        errors["purchase_price"] = str(error)
    return name, price, purchase_price, errors


@login_required
def part_list(request):
    query = request.GET.get("q", "").strip()
    parts = list(PartCatalog.objects.all())
    if query:
        needle = part_ops.normalize_name(query)
        parts = [part for part in parts if needle in part_ops.normalize_name(part.description)]
    parts, order = _sort_parts(parts, request.GET.get("orden", ""))
    next_margin_order = PART_ORDER_MARGIN_DESC if order == PART_ORDER_MARGIN_ASC else PART_ORDER_MARGIN_ASC
    return render(request, "part_list.html", {
        "parts": parts, "query": query, "order": order,
        "next_margin_order": next_margin_order,
        "catalog_empty": not PartCatalog.objects.exists(),
    })


@login_required
def part_create(request):
    values = {"name": "", "price": "", "purchase_price": ""}
    errors = {}
    if request.method == "POST":
        values = _part_form_values(request)
        name, price, purchase_price, errors = _part_form_errors(values["name"], values["price"],
                                                                raw_purchase_price=values["purchase_price"])
        if not errors:
            try:
                with transaction.atomic():
                    PartCatalog.objects.create(description=name, suggested_unit_price=price,
                                               purchase_unit_price=purchase_price)
            except IntegrityError:
                errors["name"] = "Ya existe un repuesto con ese nombre."
            else:
                return redirect("part_list")
    return render(request, "part_form.html", {"values": values, "errors": errors, "part": None},
                  status=400 if errors else 200)


@login_required
def part_edit(request, pk):
    part = get_object_or_404(PartCatalog, pk=pk)
    values = {"name": part.description, "price": f"{part.suggested_unit_price:.2f}",
              "purchase_price": "" if part.purchase_unit_price is None else f"{part.purchase_unit_price:.2f}"}
    errors = {}
    if request.method == "POST":
        values = _part_form_values(request)
        name, price, purchase_price, errors = _part_form_errors(values["name"], values["price"], exclude_pk=part.pk,
                                                                raw_purchase_price=values["purchase_price"])
        if not errors:
            try:
                with transaction.atomic():
                    part.description = name
                    part.suggested_unit_price = price
                    part.purchase_unit_price = purchase_price
                    part.save()
            except IntegrityError:
                errors["name"] = "Ya existe un repuesto con ese nombre."
            else:
                return redirect("part_list")
    return render(request, "part_form.html", {"values": values, "errors": errors, "part": part},
                  status=400 if errors else 200)


@login_required
def part_delete(request, pk):
    part = get_object_or_404(PartCatalog, pk=pk)
    if request.method == "POST":
        part.delete()
        return redirect("part_list")
    return render(request, "part_confirm_delete.html", {"part": part})
