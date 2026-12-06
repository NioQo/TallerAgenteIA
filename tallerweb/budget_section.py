import re
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Exists, OuterRef, Q
from django.http import FileResponse, Http404, HttpResponseBadRequest, QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_safe

from tallerweb.models import Budget
from tallerweb.vehicles import plate_search


VIEWS = {"documento": "Documento", "tablero": "Tablero", "lista": "Lista"}
VIEW_COOKIE = "ftm-presupuestos-vista"
BOARD_DAYS = 30
BOARD_COLUMNS = (
    (Budget.Status.PENDING, "Pendientes", None, ""),
    (Budget.Status.APPROVED, "Aprobados para cerrar", None, ""),
    # Rejections have no date of their own; use the issue date for those records.
    (Budget.Status.REJECTED, "Rechazados", "created_at", "la emisión"),
    (Budget.Status.COMPLETED, "Terminados", "completed_work__closed_at", "el cierre"),
)
RETURNABLE_STATUSES = {Budget.Status.APPROVED, Budget.Status.REJECTED}


def budget_versions():
    return Budget.objects.annotate(
        is_historical=Exists(Budget.objects.filter(previous_version_id=OuterRef("pk")))
    )


def section_filters(params):
    filters = QueryDict(mutable=True)
    query = params.get("q", "").strip()
    if query:
        filters["q"] = query
    status = params.get("estado")
    if status in Budget.Status.values:
        filters["estado"] = status
    if params.get("historicas") == "1":
        filters["historicas"] = "1"
    return filters


def section_url(filters, view, pk=None):
    params = filters.copy()
    params["vista"] = view
    if pk is not None:
        params["presupuesto"] = pk
    return f'{reverse("budget_section")}?{params.urlencode()}'


def budget_action_redirect(request, budget, *, document=False):
    filters = section_filters(request.GET)
    view = request.GET.get("vista")
    if document or view not in VIEWS:
        view = "documento"
    # Keep the affected document visible when its state has changed.
    if view == "documento" and filters.get("estado") != budget.status:
        filters.pop("estado", None)
    return redirect(section_url(filters, view, budget.pk if view == "documento" else None))


@login_required
@require_safe
def budget_section(request):
    requested_view = request.GET.get("vista")
    if requested_view in VIEWS and request.GET.get("recordar") == "1":
        response = redirect(section_url(section_filters(request.GET), requested_view))
        response.set_cookie(VIEW_COOKIE, requested_view, max_age=365 * 24 * 60 * 60,
                            secure=request.is_secure(), httponly=True, samesite="Lax")
        return response
    return render_budget_section(request)


def render_budget_section(request, *, closure_budget=None, closure_errors=None, closure_values=None,
                          editor=None):
    """Render the section. `editor` replaces the selected document with the new budget form."""
    filters = section_filters(request.GET)
    if closure_budget is not None or editor is not None:
        # The submitted form must remain visible even if its original search no longer matches.
        filters = QueryDict()
    view = request.GET.get("vista") or request.COOKIES.get(VIEW_COOKIE)
    if closure_budget is not None or editor is not None or view not in VIEWS:
        view = "documento"
    status = filters.get("estado")
    historical = filters.get("historicas") == "1"
    query = filters.get("q", "")
    budgets = budget_versions()
    if not historical:
        budgets = budgets.filter(is_historical=False)
    if query:
        # SQLite's LIKE is only case-insensitive for ASCII (e.g. it misses «álvarez»/«Álvarez»).
        text = re.escape(query)
        matches = Q(number__icontains=query) | Q(vehicle__customer_name__iregex=text) | Q(description__iregex=text)
        matches |= plate_search(query, vehicle_prefix="vehicle__")
        budgets = budgets.filter(matches)
    if view == "tablero":
        recent = timezone.now() - timedelta(days=BOARD_DAYS)
        on_board = Q()
        for value, _, date_field, _ in BOARD_COLUMNS:
            column = Q(status=value)
            if date_field:
                column &= Q(**{f"{date_field}__gte": recent})
            on_board |= column
        budgets = budgets.filter(on_board)
    counts = dict(budgets.order_by().values("status").annotate(count=Count("pk")).values_list("status", "count"))
    displayed = budgets.select_related("vehicle")
    if status:
        displayed = displayed.filter(status=status)

    context = {
        "budget_section_active": True, "view": view, "views": VIEWS, "filters": filters,
        "status": status, "historical": historical, "query": query,
        "status_filters": [("", "Todos", sum(counts.values()))] + [
            (value, label, counts.get(value, 0)) for value, label in Budget.Status.choices
        ],
    }
    if view == "tablero":
        columns = {value: [] for value, *_ in BOARD_COLUMNS}
        for budget in displayed:
            columns[budget.status].append(budget)
        context["board_days"] = BOARD_DAYS
        context["columns"] = [
            (value, label, columns[value], date_label) for value, label, _, date_label in BOARD_COLUMNS
        ]
    elif editor is not None:
        context.update(records=list(displayed), editor=editor)
    elif view == "documento":
        records = list(displayed)
        selected_pk = str(closure_budget.pk) if closure_budget is not None else request.GET.get("presupuesto")
        selected = next((budget for budget in records if str(budget.pk) == selected_pk), None)
        if selected is None and records:
            selected = records[0]
        context.update(records=records, selected=selected)
        if selected:
            show_closure = (
                not selected.is_historical and selected.status == Budget.Status.APPROVED
                and (closure_budget is not None or request.GET.get("cerrar") == "1")
            )
            selected.closure_form_errors = closure_errors or {}
            selected.closure_form_values = closure_values or {}
            context.update(
                show_closure=show_closure,
                next_version=selected.next_versions.order_by("version", "pk").first() if selected.is_historical else None,
                preview_available=bool(selected.pdf and selected.pdf.storage.exists(selected.pdf.name)),
            )
    else:
        context["records"] = displayed
    return render(request, "budgets/section.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def return_to_pending(request, pk, *, from_vehicle=False):
    """Same rules from the section and from the vehicle record; each one returns to where it was used."""
    returnable = budget_versions().filter(is_historical=False, status__in=RETURNABLE_STATUSES)
    budget = get_object_or_404(returnable, pk=pk)
    if request.method == "POST":
        if request.POST.get("confirmar") != budget.status:
            return HttpResponseBadRequest("El estado cambió o falta confirmar la acción.")
        changed = returnable.filter(pk=pk, status=budget.status).update(status=Budget.Status.PENDING)
        if not changed:
            return HttpResponseBadRequest("El estado del presupuesto cambió.")
        budget.status = Budget.Status.PENDING
        if from_vehicle:
            return redirect("vehicle_detail", pk=budget.vehicle_id)
        return budget_action_redirect(request, budget)

    if from_vehicle:
        back_url = reverse("vehicle_detail", args=[budget.vehicle_id])
    else:
        filters = section_filters(request.GET)
        view = request.GET.get("vista")
        if view not in VIEWS:
            view = "documento"
        back_url = section_url(filters, view, budget.pk if view == "documento" else None)
    return render(request, "budgets/return_to_pending.html", {
        "budget_section_active": not from_vehicle, "budget": budget, "back_url": back_url,
    })


@login_required
@require_safe
def budget_pdf_download(request, pk, *, inline=False):
    budget = get_object_or_404(Budget, pk=pk)
    if not budget.pdf:
        raise Http404("El PDF todavía no está disponible.")
    try:
        file = budget.pdf.open("rb")
    except FileNotFoundError as error:
        raise Http404("El PDF todavía no está disponible.") from error
    return FileResponse(file, as_attachment=not inline, filename=f"{budget.number}.pdf",
                        content_type="application/pdf")
