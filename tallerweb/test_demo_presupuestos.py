import csv
import io
from collections import Counter
from decimal import Decimal
from tempfile import TemporaryDirectory

from django.test import TestCase
from django.utils import timezone

from scripts.demo_presupuestos import load_demo, looker_csv
from tallerweb.export import build_export_zip
from tallerweb.models import Budget, CompletedWork, PartCatalog, Vehicle


class DemoPresupuestosTests(TestCase):
    def test_load_is_repeatable_and_export_keeps_only_demo_budgets(self):
        vehicle = Vehicle.objects.create(plate="AB123CD", make="Fiat", model="Uno",
                                         customer_type=Vehicle.CustomerType.PRIVATE,
                                         customer_name="Cliente ajeno a la demo", customer_phone="1234567890")
        Budget.objects.create(number="P-000001", vehicle=vehicle, description="Trabajo existente",
                              labor_amount=10, total=10)
        PartCatalog.objects.create(description="Kit de embrague", suggested_unit_price=99)

        with TemporaryDirectory() as media_root, self.settings(MEDIA_ROOT=media_root):
            self.assertEqual(load_demo(), 50)
            self.assertEqual(load_demo(), 0)
            with Budget.objects.get(number="DEMO-001").pdf.open("rb") as pdf:
                self.assertEqual(pdf.read(4), b"%PDF")

        self.assertEqual(Budget.objects.count(), 51)
        self.assertEqual(Vehicle.objects.count(), 31)
        self.assertEqual(PartCatalog.objects.get().suggested_unit_price, 99)
        self.assertEqual(CompletedWork.objects.count(), 18)
        self.assertEqual(Budget.objects.get(number="P-000001").total, 10)

        csv_output = io.StringIO()
        looker_csv(build_export_zip(), csv_output, timezone.localdate())
        rows = list(csv.DictReader(io.StringIO(csv_output.getvalue())))
        self.assertNotIn("Cliente ajeno", csv_output.getvalue())
        self.assertNotIn("patente", rows[0])
        self.assertNotIn("P-000001", csv_output.getvalue())
        self.assertEqual(Counter(row["estado"] for row in rows),
                         {"Pendiente": 15, "Aprobado": 10, "Rechazado": 7, "Trabajo terminado": 18})
        self.assertEqual(len({row["fecha_presupuesto"][:7] for row in rows}), 6)
        self.assertTrue(any(row["pendiente_30_dias"] == "1" for row in rows))

        for row in rows:
            total = Decimal(row["total_presupuestado_ars"])
            self.assertEqual(total, Decimal(row["mano_de_obra_ars"]) + Decimal(row["repuestos_ars"]))
            if row["estado"] == "Trabajo terminado":
                self.assertGreaterEqual(row["fecha_cierre"], row["fecha_presupuesto"])
                self.assertEqual(Decimal(row["desvio_ars"]), Decimal(row["cobrado_ars"]) - total)
                if row["tipo_reparacion"] == "Suspensión":
                    self.assertGreater(Decimal(row["desvio_ars"]), 0)
            else:
                self.assertEqual(row["cobrado_ars"], "")
