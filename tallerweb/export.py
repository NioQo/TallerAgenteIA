"""Read-only data export: a ZIP with six Excel-friendly CSV files (see .scratch/exportacion-csv/spec.md)."""
import csv
import io
import zipfile
from decimal import Decimal

from django.db.models import Prefetch
from django.utils import timezone

from tallerweb.models import Budget, BudgetItem, CompletedWork, PartCatalog, Vehicle, WorkItem

FORMULA_PREFIXES = ("=", "+", "-", "@")
TWO_PLACES = Decimal("0.01")

HEADERS = {
    "vehiculos.csv": ["patente", "marca", "modelo", "tipo_cliente", "nombre_cliente", "telefono_cliente",
                      "fecha_registro", "color", "direccion_cliente", "cuit_cliente"],
    "presupuestos.csv": ["numero", "version", "patente", "fecha", "descripcion", "mano_de_obra",
                         "total_repuestos", "total", "estado", "observacion_mano_de_obra"],
    "repuestos_presupuestados.csv": ["numero_presupuesto", "repuesto", "cantidad", "precio_unitario", "subtotal",
                                     "observacion"],
    "trabajos_terminados.csv": ["numero_presupuesto", "patente", "fecha_cierre", "importe_final_cobrado"],
    "repuestos_utilizados.csv": ["numero_presupuesto", "repuesto", "cantidad"],
    "catalogo_precios.csv": ["repuesto", "precio_sugerido", "ultima_actualizacion", "precio_compra",
                             "margen_porcentaje"],
}


def export_filename(today=None):
    return f"ft-motors-datos-{(today or timezone.localdate()).isoformat()}.zip"


def text(value):
    """Text column: neutralize values a spreadsheet would read as a formula."""
    value = "" if value is None else str(value)
    return "'" + value if value.startswith(FORMULA_PREFIXES) else value


def amount(value):
    """ARS amount: decimal comma, two decimals, no thousands separator."""
    return f"{Decimal(value).quantize(TWO_PLACES):f}".replace(".", ",")


def local_date(value):
    return timezone.localtime(value).date().isoformat()


def _rows():
    vehicles = Vehicle.objects.order_by("plate", "pk")
    current = (Budget.objects.filter(next_versions__isnull=True).select_related("vehicle")
               .prefetch_related(Prefetch("items", queryset=BudgetItem.objects.order_by("pk")))
               .order_by("created_at", "pk"))
    works = (CompletedWork.objects.select_related("budget__vehicle")
             .prefetch_related(Prefetch("items", queryset=WorkItem.objects.order_by("pk")))
             .order_by("closed_at", "pk"))
    yield "vehiculos.csv", [
        [text(v.plate), text(v.make), text(v.model), text(v.get_customer_type_display()),
         text(v.customer_name), text(v.customer_phone), local_date(v.created_at), text(v.color),
         text(v.customer_address), text(v.customer_cuit)] for v in vehicles]
    budgets, items = [], []
    for budget in current:
        parts = list(budget.items.all())
        budgets.append([text(budget.number), budget.version, text(budget.vehicle.plate),
                         local_date(budget.created_at), text(budget.description), amount(budget.labor_amount),
                         amount(sum((item.subtotal for item in parts), Decimal("0"))), amount(budget.total),
                         text(budget.get_status_display()), text(budget.labor_observation)])
        items.extend([text(budget.number), text(item.description), item.quantity, amount(item.unit_price),
                      amount(item.subtotal), text(item.observation)] for item in parts)
    yield "presupuestos.csv", budgets
    yield "repuestos_presupuestados.csv", items
    closed, used = [], []
    for work in works:
        closed.append([text(work.budget.number), text(work.budget.vehicle.plate), local_date(work.closed_at),
                       amount(work.final_amount)])
        used.extend([text(work.budget.number), text(item.description), item.quantity] for item in work.items.all())
    yield "trabajos_terminados.csv", closed
    yield "repuestos_utilizados.csv", used
    catalog = []
    for part in PartCatalog.objects.order_by("description", "pk"):
        margin = part.margin
        catalog.append([text(part.description), amount(part.suggested_unit_price), local_date(part.updated_at),
                        "" if part.purchase_unit_price is None else amount(part.purchase_unit_price),
                        "" if margin is None else margin.percent])
    yield "catalogo_precios.csv", catalog


def build_export_zip():
    """Return the ZIP bytes with the six CSV files (headers only for empty tables)."""
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for name, rows in _rows():
            buffer = io.StringIO(newline="")
            writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
            writer.writerow(HEADERS[name])
            writer.writerows(rows)
            bundle.writestr(name, buffer.getvalue().encode("utf-8-sig"))
    return archive.getvalue()
