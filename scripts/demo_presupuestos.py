"""Carga explícita de una demo y extracción de un CSV sin datos personales para Looker."""
import argparse
import calendar
import csv
import io
import os
import zipfile
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from random import Random
from unittest.mock import patch

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

# Cada ficha: reparación (F/D/S/E), cliente (M/P), estado (T/A/R/E).
# Frenos suele aprobarse; embrague concentra rechazos y pendientes de flota.
MONTHS = (
    "FPT FMT DPT SPT EPR EPA SPR",
    "FPT FMA DMT SPT EPR EPE SMT DPA",
    "FPT FMT DPA SPT EPR EME SPA DPT",
    "FMT FPA DMT SMA EPR EME SME DPE FPT",
    "FPT FMA DMA SPT EPR EME SME DME FPE",
    "FPT FPE DPA SPE EPR EME SME DME EPE",
)
CATEGORIES = {
    "F": ("Frenos", "cambio de pastillas y discos delanteros", 95000, (
        ("Juego de pastillas delanteras", 1, 73000),
        ("Disco de freno delantero", 2, 55000),
        ("Líquido de frenos DOT 4", 1, 14000),
    ), "Incluye limpieza de cálipers y prueba de frenado."),
    "D": ("Distribución", "cambio preventivo de distribución", 170000, (
        ("Kit de distribución", 1, 158000),
        ("Bomba de agua", 1, 79000),
        ("Refrigerante", 2, 13000),
    ), "Incluye puesta a punto y control de pérdidas."),
    "S": ("Suspensión", "reparación del tren delantero", 136000, (
        ("Amortiguador delantero", 2, 95000),
        ("Cazoleta delantera", 2, 31000),
        ("Alineación de tren delantero", 1, 35000),
    ), "Incluye inspección de bujes con el conjunto desmontado."),
    "E": ("Embrague", "reemplazo de embrague y rectificado", 220000, (
        ("Kit de embrague", 1, 340000),
        ("Rectificado de volante", 1, 67000),
        ("Aceite de caja", 2, 21500),
    ), "Incluye desmontaje de caja y verificación del volante."),
}
MODELS = (("Ford", "Ranger"), ("Toyota", "Hilux"), ("Renault", "Kangoo"),
          ("Volkswagen", "Amarok"), ("Fiat", "Cronos"), ("Peugeot", "208"),
          ("Chevrolet", "Onix"), ("Renault", "Sandero"))
DEMO_NUMBERS = frozenset(f"DEMO-{n:03d}" for n in range(1, 51))
CLIENT_PREFIX = "[DEMO] "
PLATE_PREFIX = "DEMOT"


def local_noon(day):
    return timezone.make_aware(datetime.combine(day, time(12)))


def scaled(value, percent):
    return (Decimal(value) * percent / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def load_demo():
    from tallerweb.models import Budget, BudgetItem, CompletedWork, Vehicle, WorkItem
    from tallerweb.pdf import SIGNATURE_ENV, budget_pdf
    from tallerweb.vehicles import reserve_plate_write, resolve_plate

    today = timezone.localdate()
    rng = Random(5018)
    vehicles = {}
    segments = {"M": 0, "P": 0}
    statuses = {"T": Budget.Status.COMPLETED, "A": Budget.Status.APPROVED,
                "R": Budget.Status.REJECTED, "E": Budget.Status.PENDING}
    written_pdfs = []
    try:
        with transaction.atomic(), patch.dict(os.environ, {SIGNATURE_ENV: ""}):
            reserve_plate_write()
            existing = Budget.objects.filter(number__in=DEMO_NUMBERS)
            if existing.exists():
                if existing.filter(vehicle__plate__startswith=PLATE_PREFIX,
                                   vehicle__customer_name__startswith=CLIENT_PREFIX).count() == len(DEMO_NUMBERS):
                    return 0
                raise ValueError("Hay numeración DEMO parcial o en uso; no se modificó la base.")

            number = 0
            for month_index, month in enumerate(MONTHS):
                offset = today.year * 12 + today.month - 1 - (len(MONTHS) - 1 - month_index)
                year, zero_month = divmod(offset, 12)
                month_number = zero_month + 1
                month_end = today.day if month_index == len(MONTHS) - 1 else calendar.monthrange(year, month_number)[1]
                tickets = month.split()
                for index, (category, segment, state) in enumerate(tickets):
                    number += 1
                    day = date(year, month_number, 1 + (month_end - 1) * index // len(tickets))
                    when = local_noon(day)
                    vehicle_index = segments[segment] % 15
                    segments[segment] += 1
                    vehicle_key = (segment, vehicle_index)
                    if vehicle_key not in vehicles:
                        make, model = MODELS[(vehicle_index % 4) + (0 if segment == "M" else 4)]
                        plate = f"{PLATE_PREFIX}{segment}{vehicle_index + 1:02d}"
                        if resolve_plate(plate):
                            raise ValueError(f"La patente de demo {plate} ya está en uso; no se modificó la base.")
                        customer = (f"Municipalidad ficticia de {'Villa Horizonte' if vehicle_index % 2 else 'Puerto Claro'}"
                                    if segment == "M" else f"Particular ficticio {vehicle_index + 1:02d}")
                        vehicle = Vehicle.objects.create(
                            plate=plate, make=make, model=model, color=("Blanco", "Gris", "Azul")[vehicle_index % 3],
                            customer_type=Vehicle.CustomerType.MUNICIPALITY if segment == "M" else Vehicle.CustomerType.PRIVATE,
                            customer_name=CLIENT_PREFIX + customer, customer_phone="0000000000",
                        )
                        Vehicle.objects.filter(pk=vehicle.pk).update(created_at=when)
                        vehicles[vehicle_key] = vehicle
                    name, description, labor_base, parts, observation = CATEGORIES[category]
                    price_factor = 100 + 3 * month_index + rng.randint(-10, 10) + (12 if segment == "M" else 0)
                    labor = scaled(labor_base, price_factor)
                    items = []
                    for part_index, (part, quantity, price) in enumerate(parts):
                        unit_price = scaled(price, price_factor + rng.randint(-5, 5))
                        items.append(BudgetItem(description=part, quantity=quantity, unit_price=unit_price,
                                                subtotal=unit_price * quantity,
                                                observation="Verificar compatibilidad antes del montaje."
                                                if part_index == 0 and number % 3 == 0 else ""))
                    total = labor + sum(item.subtotal for item in items)
                    budget = Budget.objects.create(
                        vehicle=vehicles[vehicle_key], number=f"DEMO-{number:03d}",
                        description=f"{name}: {description}. Caso ficticio de demostración.",
                        labor_amount=labor, labor_observation=observation, total=total, status=statuses[state],
                    )
                    Budget.objects.filter(pk=budget.pk).update(created_at=when)
                    budget.created_at = when
                    for item in items:
                        item.budget = budget
                    BudgetItem.objects.bulk_create(items)
                    budget.pdf.save(f"{budget.number}.pdf", ContentFile(budget_pdf(budget)), save=False)
                    written_pdfs.append((budget.pdf.storage, budget.pdf.name))
                    budget.save(update_fields=["pdf"])

                    if state == "T":
                        variance = {"F": (-3, 0, 0, 2), "D": (0, 3, 6, -2), "S": (9, 12, 15, 18)}[category]
                        final_amount = scaled(total, 100 + variance[number % len(variance)])
                        delay = rng.randint(8, 16) if segment == "M" else rng.randint(2, 7)
                        work = CompletedWork.objects.create(budget=budget, final_amount=final_amount)
                        closed = min(today, day + timedelta(days=delay))
                        CompletedWork.objects.filter(pk=work.pk).update(closed_at=local_noon(closed))
                        used = [WorkItem(work=work, description=item.description, quantity=item.quantity)
                                for item in items]
                        if category == "S":
                            used.append(WorkItem(work=work, description="Buje de parrilla", quantity=2))
                        WorkItem.objects.bulk_create(used)
    except Exception:
        for storage, name in written_pdfs:
            storage.delete(name)
        raise
    return number


def looker_csv(export_zip, output, today):
    """Convierte el ZIP de la web a una fila por presupuesto y omite datos de contacto."""
    with zipfile.ZipFile(io.BytesIO(export_zip)) as bundle:
        def rows(name):
            return csv.DictReader(io.StringIO(bundle.read(name).decode("utf-8-sig")), delimiter=";")

        clients = {row["patente"]: row["tipo_cliente"] for row in rows("vehiculos.csv")
                   if row["patente"].startswith(PLATE_PREFIX) and row["nombre_cliente"].startswith(CLIENT_PREFIX)}
        works = {row["numero_presupuesto"]: row for row in rows("trabajos_terminados.csv")
                 if row["numero_presupuesto"] in DEMO_NUMBERS and row["patente"] in clients}
        budgets = [row for row in rows("presupuestos.csv")
                   if row["numero"] in DEMO_NUMBERS and row["patente"] in clients]

    if len(budgets) != len(DEMO_NUMBERS):
        raise ValueError("El ZIP no contiene los 50 presupuestos vigentes de la demo.")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(("numero", "fecha_presupuesto", "tipo_cliente", "tipo_reparacion", "estado",
                     "mano_de_obra_ars", "repuestos_ars", "total_presupuestado_ars", "fecha_cierre",
                     "cobrado_ars", "desvio_ars", "dias_hasta_cierre", "dias_pendiente",
                     "pendiente_30_dias", "aprobado_o_terminado", "decision_tomada"))
    for row in budgets:
        work = works.get(row["numero"])
        issued = date.fromisoformat(row["fecha"])
        total = Decimal(row["total"].replace(",", "."))
        state = row["estado"]
        pending_days = (today - issued).days if state == "Pendiente" else None
        closed = date.fromisoformat(work["fecha_cierre"]) if work else None
        paid = Decimal(work["importe_final_cobrado"].replace(",", ".")) if work else None
        writer.writerow((row["numero"], issued, clients[row["patente"]], row["descripcion"].split(":", 1)[0],
                         state, row["mano_de_obra"].replace(",", "."), row["total_repuestos"].replace(",", "."),
                         total, closed, paid, paid - total if paid is not None else None,
                         (closed - issued).days if closed else None, pending_days,
                         int(pending_days is not None and pending_days >= 30),
                         int(state in {"Aprobado", "Trabajo terminado"}), int(state != "Pendiente")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--apply", action="store_true", help="Inserta los 50 presupuestos en la base activa.")
    mode.add_argument("--looker", type=Path, metavar="CSV", help="Crea un CSV ficticio a partir de la exportación web.")
    args = parser.parse_args()
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "taller.settings")
    import django
    django.setup()
    if args.apply:
        print(f"Presupuestos nuevos: {load_demo()}")
    else:
        from tallerweb.export import build_export_zip

        output = io.StringIO()
        looker_csv(build_export_zip(), output, timezone.localdate())
        with args.looker.open("x", encoding="utf-8", newline="") as destination:
            destination.write(output.getvalue())


if __name__ == "__main__":
    main()
