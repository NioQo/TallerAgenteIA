"""Business indicators for the owner: collections, budgets, vehicles and parts used in a period.

Budgets count only their current version, as in the data export. Budgets are placed in the period
by their date; completed works and the amounts collected, by their closing date.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.utils import timezone

from tallerweb import part_ops
from tallerweb.models import Budget, CompletedWork, Vehicle, WorkItem

MONTH_NAMES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
MONTH_FULL_NAMES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                    "octubre", "noviembre", "diciembre")
PRESETS = (
    ("semana", "Esta semana"),
    ("mes", "Este mes"),
    ("3-meses", "Últimos 3 meses"),
    ("6-meses", "Últimos 6 meses"),
    ("12-meses", "Últimos 12 meses"),
    ("anio", "Este año"),
    ("todo", "Todo el historial"),
)
DEFAULT_PRESET = "6-meses"
MAX_MONTH_BARS = 12
WEEK_BARS = 8
TOP_MODELS = 5
TOP_PARTS = 10
APPROVED = {Budget.Status.APPROVED, Budget.Status.COMPLETED}


@dataclass
class Period:
    start: date
    end: date
    preset: str

    @property
    def label(self):
        return f"{long_date(self.start)} al {long_date(self.end)}"


def long_date(value):
    return f"{value.day} de {MONTH_FULL_NAMES[value.month - 1]} de {value.year}"


def ars(value):
    """ARS amount with thousands dots and decimal comma, e.g. ARS 1.234.567,90."""
    text = f"{Decimal(value or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"ARS {text}"


def short_ars(value):
    """Compact amount for chart labels: $ 1,2 M, $ 850 mil, $ 900."""
    value = Decimal(value or 0)
    if value >= 1_000_000:
        return f"$ {value / 1_000_000:.1f} M".replace(".", ",")
    if value >= 1_000:
        return f"$ {value / 1_000:.0f} mil"
    return f"$ {value:.0f}"


def month_start(value, months_back=0):
    index = value.year * 12 + value.month - 1 - months_back
    return date(index // 12, index % 12 + 1, 1)


def next_month(value):
    return month_start(value, -1)


def parse_period(params, today):
    """Return (Period, errors). Custom dates take priority over the preset."""
    raw_from, raw_to = params.get("desde", "").strip(), params.get("hasta", "").strip()
    preset = params.get("periodo", DEFAULT_PRESET)
    if preset not in dict(PRESETS):
        preset = DEFAULT_PRESET
    if raw_from or raw_to:
        errors, parsed = [], {}
        for key, raw, label in (("start", raw_from, "inicio"), ("end", raw_to, "fin")):
            if not raw:
                continue
            try:
                parsed[key] = date.fromisoformat(raw)
                if parsed[key].isoformat() != raw:
                    raise ValueError
            except ValueError:
                errors.append(f"La fecha de {label} no es válida.")
        if not errors:
            start = parsed.get("start") or _first_activity(today)
            end = parsed.get("end") or today
            if start > end:
                errors.append("La fecha de inicio debe ser anterior o igual a la fecha de fin.")
            else:
                return Period(start, end, "personalizado"), []
        return _preset_period(DEFAULT_PRESET, today), errors
    return _preset_period(preset, today), []


def _preset_period(preset, today):
    starts = {
        "semana": lambda: today - timedelta(days=today.weekday()),
        "mes": lambda: month_start(today),
        "3-meses": lambda: month_start(today, 2),
        "6-meses": lambda: month_start(today, 5),
        "12-meses": lambda: month_start(today, 11),
        "anio": lambda: date(today.year, 1, 1),
        "todo": lambda: _first_activity(today),
    }
    return Period(starts[preset](), today, preset)


def _first_activity(today):
    first = Budget.objects.order_by("created_at").values_list("created_at", flat=True).first()
    return min(timezone.localtime(first).date(), today) if first else today


def _bounds(period):
    tz = timezone.get_current_timezone()
    return (timezone.make_aware(datetime.combine(period.start, time.min), tz),
            timezone.make_aware(datetime.combine(period.end + timedelta(days=1), time.min), tz))


def _bars(rows, value_key, formatter):
    """Add a 0-100 height to each row relative to the largest value."""
    peak = max((row[value_key] for row in rows), default=0) or 1
    for row in rows:
        row["percent"] = round(100 * row[value_key] / peak, 1) if row[value_key] else 0
        row["display"] = formatter(row[value_key])
    return rows


def build_indicators(period, today):
    start, end = _bounds(period)
    budgets = list(Budget.objects.filter(next_versions__isnull=True, created_at__gte=start, created_at__lt=end)
                   .select_related("vehicle").only("number", "status", "created_at", "vehicle__make",
                                                   "vehicle__model", "vehicle__customer_type"))
    works = list(CompletedWork.objects.filter(closed_at__gte=start, closed_at__lt=end)
                 .only("final_amount", "closed_at"))
    for budget in budgets:
        budget.local_date = timezone.localtime(budget.created_at).date()
    for work in works:
        work.local_date = timezone.localtime(work.closed_at).date()

    approved = sum(budget.status in APPROVED for budget in budgets)
    rejected = sum(budget.status == Budget.Status.REJECTED for budget in budgets)
    pending = sum(budget.status == Budget.Status.PENDING for budget in budgets)
    decided = approved + rejected
    collected = sum((work.final_amount for work in works), Decimal("0"))

    # Months shown: the period, at most the last MAX_MONTH_BARS months.
    first_month = max(month_start(period.start), month_start(period.end, MAX_MONTH_BARS - 1))
    months = []
    cursor = first_month
    while cursor <= period.end:
        months.append(cursor)
        cursor = next_month(cursor)
    month_index = {month: index for index, month in enumerate(months)}
    current_month = month_start(today)
    month_rows = [{"label": f"{MONTH_NAMES[m.month - 1]} {m.year % 100:02d}",
                   "title": f"{MONTH_FULL_NAMES[m.month - 1]} de {m.year}",
                   "partial": m == current_month, "collected": Decimal("0"), "issued": 0, "approved": 0}
                  for m in months]
    for work in works:
        index = month_index.get(month_start(work.local_date))
        if index is not None:
            month_rows[index]["collected"] += work.final_amount
    for budget in budgets:
        index = month_index.get(month_start(budget.local_date))
        if index is not None:
            month_rows[index]["issued"] += 1
            month_rows[index]["approved"] += budget.status in APPROVED
    collected_by_month = _bars([dict(row) for row in month_rows], "collected", short_ars)
    peak_issued = max((row["issued"] for row in month_rows), default=0) or 1
    for row in month_rows:
        row["issued_percent"] = round(100 * row["issued"] / peak_issued, 1)
        row["approved_percent"] = round(100 * row["approved"] / peak_issued, 1)

    # Weeks (Monday to Sunday): the last WEEK_BARS weeks that overlap the period.
    last_monday = period.end - timedelta(days=period.end.weekday())
    first_monday = period.start - timedelta(days=period.start.weekday())
    mondays = [last_monday - timedelta(weeks=n) for n in range(WEEK_BARS - 1, -1, -1)]
    mondays = [monday for monday in mondays if monday >= first_monday]
    current_monday = today - timedelta(days=today.weekday())
    week_totals = defaultdict(Decimal)
    for work in works:
        week_totals[work.local_date - timedelta(days=work.local_date.weekday())] += work.final_amount
    week_rows = _bars([{"label": monday.strftime("%d/%m"),
                        "title": f"Semana del {long_date(monday)}",
                        "partial": monday == current_monday, "collected": week_totals[monday]}
                       for monday in mondays], "collected", short_ars)

    customers = []
    for value, label in Vehicle.CustomerType.choices:
        selected = [budget for budget in budgets if budget.vehicle.customer_type == value]
        customers.append({
            "label": label, "issued": len(selected),
            "approved": sum(budget.status in APPROVED for budget in selected),
            "pending": sum(budget.status == Budget.Status.PENDING for budget in selected),
            "rejected": sum(budget.status == Budget.Status.REJECTED for budget in selected),
        })

    models = Counter(f"{budget.vehicle.make} {budget.vehicle.model}" for budget in budgets)
    top_models = _bars([{"label": name, "count": count}
                        for name, count in sorted(models.items(), key=lambda item: (-item[1], item[0]))[:TOP_MODELS]],
                       "count", lambda count: f"{count} presupuesto{'s' if count != 1 else ''}")

    parts, names = Counter(), defaultdict(Counter)
    for description, quantity in WorkItem.objects.filter(work__closed_at__gte=start, work__closed_at__lt=end) \
            .values_list("description", "quantity"):
        key = part_ops.normalize_name(description)
        parts[key] += quantity
        names[key][description.strip()] += quantity
    top_parts = _bars([{"label": names[key].most_common(1)[0][0], "count": quantity}
                       for key, quantity in sorted(parts.items(), key=lambda item: (-item[1], item[0]))[:TOP_PARTS]],
                      "count", lambda count: f"{count} u.")

    return {
        "collected": ars(collected),
        "collected_number": ars(collected).removeprefix("ARS "),
        "works_count": len(works),
        "issued": len(budgets),
        "approved": approved,
        "pending": pending,
        "rejected": rejected,
        "decided": decided,
        "approval_rate": round(100 * approved / decided) if decided else None,
        "collected_by_month": collected_by_month,
        "has_collections": bool(works),
        "budgets_by_month": month_rows,
        "months_trimmed": month_start(period.start) < first_month,
        "collected_by_week": week_rows,
        "customers": customers,
        "top_models": top_models,
        "top_parts": top_parts,
    }
