import csv
import io
import zipfile
from datetime import datetime, timezone as dt_timezone
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from tallerweb.models import (Budget, BudgetDraft, BudgetItem, CompletedWork, PartCatalog, Vehicle, WorkItem)

FILES = ["vehiculos.csv", "presupuestos.csv", "repuestos_presupuestados.csv", "trabajos_terminados.csv",
         "repuestos_utilizados.csv", "catalogo_precios.csv"]
HEADERS = {
    "vehiculos.csv": "patente;marca;modelo;tipo_cliente;nombre_cliente;telefono_cliente;fecha_registro;color;"
                     "direccion_cliente;cuit_cliente",
    "presupuestos.csv": "numero;version;patente;fecha;descripcion;mano_de_obra;total_repuestos;total;estado;"
                        "observacion_mano_de_obra",
    "repuestos_presupuestados.csv": "numero_presupuesto;repuesto;cantidad;precio_unitario;subtotal;observacion",
    "trabajos_terminados.csv": "numero_presupuesto;patente;fecha_cierre;importe_final_cobrado",
    "repuestos_utilizados.csv": "numero_presupuesto;repuesto;cantidad",
    "catalogo_precios.csv": "repuesto;precio_sugerido;ultima_actualizacion;precio_compra;margen_porcentaje",
}


def read_zip(response):
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    raw = {name: archive.read(name) for name in archive.namelist()}
    rows = {name: list(csv.reader(io.StringIO(data.decode("utf-8-sig")), delimiter=";"))
            for name, data in raw.items()}
    return raw, rows


class ExportDataTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="admin", password="Strong-password-92")
        self.url = reverse("export_data")

    def make_vehicle(self, plate="AA-123-AA", **extra):
        values = dict(make="Toyota", model="Hilux", customer_type=Vehicle.CustomerType.MUNICIPALITY,
                      customer_name="Municipalidad de Añelo", customer_phone="123")
        values.update(extra)
        return Vehicle.objects.create(plate=plate, **values)

    def make_budget(self, vehicle, number, **extra):
        values = dict(description="Cambio de aceite", labor_amount=Decimal("1000.50"), total=Decimal("125000.50"))
        values.update(extra)
        return Budget.objects.create(vehicle=vehicle, number=number, **values)

    def download(self):
        self.client.force_login(self.user)
        return self.client.get(self.url)

    def test_requires_session_and_redirects_to_login(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f"{reverse('login')}?next={self.url}")

    def test_delivers_zip_with_expected_name(self):
        with mock.patch("django.utils.timezone.now",
                        return_value=datetime(2026, 11, 16, 1, 30, tzinfo=dt_timezone.utc)):
            response = self.download()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/zip")
        # 01:30 UTC is still 15 Nov in Buenos Aires.
        self.assertEqual(response["Content-Disposition"], 'attachment; filename="ft-motors-datos-2026-11-15.zip"')

    def test_only_reads_are_allowed(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.url).status_code, 405)

    def test_empty_database_has_six_files_with_headers_only(self):
        raw, rows = read_zip(self.download())
        self.assertEqual(sorted(raw), sorted(FILES))
        for name in FILES:
            self.assertTrue(raw[name].startswith(b"\xef\xbb\xbf"), name)
            self.assertEqual(rows[name], [HEADERS[name].split(";")], name)

    def test_excludes_historical_versions_and_drafts_and_reflects_current_version(self):
        vehicle = self.make_vehicle()
        first = self.make_budget(vehicle, "P-000001")
        BudgetItem.objects.create(budget=first, description="Filtro viejo", quantity=1,
                                  unit_price=Decimal("10"), subtotal=Decimal("10"))
        second = self.make_budget(vehicle, "P-000001-V2", previous_version=first, version=2)
        BudgetItem.objects.create(budget=second, description="Filtro nuevo", quantity=2,
                                  unit_price=Decimal("1500.25"), subtotal=Decimal("3000.50"))
        BudgetItem.objects.create(budget=second, description="Aceite", quantity=1,
                                  unit_price=Decimal("20000"), subtotal=Decimal("20000"))
        BudgetDraft.objects.create(slot="authorized", data={"description": "Borrador secreto"})
        _, rows = read_zip(self.download())
        self.assertEqual([row[0] for row in rows["presupuestos.csv"][1:]], ["P-000001-V2"])
        self.assertEqual(rows["presupuestos.csv"][1][1], "2")
        self.assertEqual(rows["presupuestos.csv"][1][6], "23000,50")
        self.assertEqual([row[1] for row in rows["repuestos_presupuestados.csv"][1:]], ["Filtro nuevo", "Aceite"])
        self.assertNotIn("Borrador secreto", str(rows))

    def test_amounts_use_decimal_comma_without_thousands_and_dates_use_buenos_aires(self):
        vehicle = self.make_vehicle()
        budget = self.make_budget(vehicle, "P-000002", labor_amount=Decimal("1234567.5"), total=Decimal("125000.50"))
        # 01:00 UTC on 2025-03-02 is still 2025-03-01 in Buenos Aires (UTC-3).
        stamp = datetime(2025, 3, 2, 1, 0, tzinfo=dt_timezone.utc)
        Budget.objects.filter(pk=budget.pk).update(created_at=stamp)
        Vehicle.objects.filter(pk=vehicle.pk).update(created_at=stamp)
        _, rows = read_zip(self.download())
        self.assertEqual(rows["presupuestos.csv"][1],
                         ["P-000002", "1", "AA-123-AA", "2025-03-01", "Cambio de aceite", "1234567,50", "0,00",
                          "125000,50", "Pendiente", ""])
        self.assertEqual(rows["vehiculos.csv"][1],
                         ["AA-123-AA", "Toyota", "Hilux", "Municipalidad", "Municipalidad de Añelo", "123",
                          "2025-03-01", "", "", ""])

    def test_optional_vehicle_details_and_observations_are_appended_and_formula_safe(self):
        vehicle = self.make_vehicle(color="=blanco", customer_address="+Rivadavia 660",
                                    customer_cuit="@30-99900582-5")
        budget = self.make_budget(vehicle, "P-000007", labor_observation="-revisar")
        BudgetItem.objects.create(budget=budget, description="Reparación", quantity=1,
                                  unit_price=Decimal("25"), subtotal=Decimal("25"),
                                  observation="=rectificado")
        _, rows = read_zip(self.download())
        self.assertEqual(rows["vehiculos.csv"][0], HEADERS["vehiculos.csv"].split(";"))
        self.assertEqual(rows["vehiculos.csv"][1][-3:], ["'=blanco", "'+Rivadavia 660", "'@30-99900582-5"])
        self.assertEqual(rows["presupuestos.csv"][0], HEADERS["presupuestos.csv"].split(";"))
        self.assertEqual(rows["presupuestos.csv"][1][-1], "'-revisar")
        self.assertEqual(rows["repuestos_presupuestados.csv"][0],
                         HEADERS["repuestos_presupuestados.csv"].split(";"))
        self.assertEqual(rows["repuestos_presupuestados.csv"][1][-1], "'=rectificado")

    def test_vehicle_detail_displays_optional_fields_and_budget_observations_but_omits_empty_values(self):
        vehicle = self.make_vehicle(color="Blanco", customer_address="Rivadavia 660",
                                    customer_cuit="30-99900582-5")
        budget = self.make_budget(vehicle, "P-000008", labor_observation="Rectificado de volante")
        BudgetItem.objects.create(budget=budget, description="Reparación volante", quantity=1,
                                  unit_price=Decimal("25"), subtotal=Decimal("25"),
                                  observation="Apoyo del disco y de placa")
        self.client.force_login(self.user)
        response = self.client.get(reverse("vehicle_detail", args=[vehicle.pk]))
        for value in ("Blanco", "Rivadavia 660", "30-99900582-5", "Rectificado de volante",
                      "Apoyo del disco y de placa"):
            self.assertContains(response, value)
        self.assertContains(response, "Color")
        self.assertContains(response, "Dirección")
        self.assertContains(response, "CUIT")

        empty_vehicle = self.make_vehicle(plate="CC-789-CC")
        empty_budget = self.make_budget(empty_vehicle, "P-000009")
        response = self.client.get(reverse("vehicle_detail", args=[empty_vehicle.pk]))
        self.assertNotContains(response, "Color")
        self.assertNotContains(response, "Dirección")
        self.assertNotContains(response, "CUIT")
        self.assertNotContains(response, "Observación")

    def test_completed_work_parts_and_catalog(self):
        vehicle = self.make_vehicle()
        budget = self.make_budget(vehicle, "P-000003", status=Budget.Status.COMPLETED)
        work = CompletedWork.objects.create(budget=budget, final_amount=Decimal("99000"))
        WorkItem.objects.create(work=work, description="Bujía", quantity=4)
        PartCatalog.objects.create(description="Bujía", suggested_unit_price=Decimal("2500"))
        _, rows = read_zip(self.download())
        self.assertEqual(rows["trabajos_terminados.csv"][1][:2], ["P-000003", "AA-123-AA"])
        self.assertEqual(rows["trabajos_terminados.csv"][1][3], "99000,00")
        self.assertEqual(rows["repuestos_utilizados.csv"][1], ["P-000003", "Bujía", "4"])
        self.assertEqual(rows["catalogo_precios.csv"][1][:2], ["Bujía", "2500,00"])
        self.assertEqual(rows["catalogo_precios.csv"][1][3:], ["", ""])
        self.assertEqual(rows["presupuestos.csv"][1][8], "Trabajo terminado")

    def test_catalog_includes_purchase_price_and_margin(self):
        PartCatalog.objects.create(description="Filtro", suggested_unit_price=Decimal("15000"),
                                   purchase_unit_price=Decimal("10000"))
        PartCatalog.objects.create(description="Pastillas", suggested_unit_price=Decimal("8000"),
                                   purchase_unit_price=Decimal("10000"))
        _, rows = read_zip(self.download())
        self.assertEqual([row[3:] for row in rows["catalogo_precios.csv"][1:]],
                         [["10000,00", "50"], ["10000,00", "-20"]])

    def test_formula_like_text_is_neutralized_but_numbers_and_dates_are_not(self):
        vehicle = self.make_vehicle(customer_name="=HYPERLINK(1)", customer_phone="+54 11 5555",
                                    make="-cmd", model="@SUM(A1)")
        budget = self.make_budget(vehicle, "P-000004", description="=1+1")
        BudgetItem.objects.create(budget=budget, description="+repuesto", quantity=1,
                                  unit_price=Decimal("5"), subtotal=Decimal("5"))
        PartCatalog.objects.create(description="@catalogo", suggested_unit_price=Decimal("7"))
        _, rows = read_zip(self.download())
        self.assertEqual(rows["vehiculos.csv"][1][1:6], ["'-cmd", "'@SUM(A1)", "Municipalidad",
                                                         "'=HYPERLINK(1)", "'+54 11 5555"])
        self.assertEqual(rows["presupuestos.csv"][1][4], "'=1+1")
        self.assertEqual(rows["repuestos_presupuestados.csv"][1],
                         ["P-000004", "'+repuesto", "1", "5,00", "5,00", ""])
        self.assertEqual(rows["catalogo_precios.csv"][1][0], "'@catalogo")
        self.assertRegex(rows["catalogo_precios.csv"][1][1], r"^7,00$")
        self.assertRegex(rows["vehiculos.csv"][1][6], r"^\d{4}-\d{2}-\d{2}$")

    def test_excludes_private_data(self):
        vehicle = self.make_vehicle()
        budget = self.make_budget(vehicle, "P-000005")
        Budget.objects.filter(pk=budget.pk).update(pdf="presupuestos/secreto.pdf")
        raw, _ = read_zip(self.download())
        blob = b"".join(raw.values()).decode("utf-8-sig", errors="ignore")
        for forbidden in (str(Budget.objects.get(pk=budget.pk).confirmation_key), "secreto.pdf", "admin",
                          "Strong-password"):
            self.assertNotIn(forbidden, blob)

    def test_dashboard_filters_do_not_change_export(self):
        self.make_vehicle("AA-123-AA")
        self.make_vehicle("BB-456-BB", customer_type=Vehicle.CustomerType.PRIVATE)
        self.client.force_login(self.user)
        page = self.client.get(reverse("dashboard"), {"plate": "BB", "customer_type": "particular"})
        self.assertContains(page, f'href="{self.url}"')
        _, rows = read_zip(self.client.get(self.url, {"plate": "BB", "customer_type": "particular"}))
        self.assertEqual(len(rows["vehiculos.csv"]), 3)

    def test_export_does_not_modify_data(self):
        vehicle = self.make_vehicle()
        self.make_budget(vehicle, "P-000006")
        before = (Vehicle.objects.count(), Budget.objects.count(), BudgetDraft.objects.count())
        self.download()
        self.assertEqual(before, (Vehicle.objects.count(), Budget.objects.count(), BudgetDraft.objects.count()))

    def test_button_only_on_dashboard(self):
        self.assertNotContains(self.client.get(reverse("login")), "Exportar datos")
        self.client.force_login(self.user)
        dashboard = self.client.get(reverse("dashboard"))
        self.assertContains(dashboard, "Exportar datos (CSV)")
        # role="button" is what makes theme.js activate the link with the Space key as well.
        self.assertContains(dashboard, f'role="button" href="{reverse("export_data")}"')
        self.assertContains(self.client.get(reverse("login")), "tallerweb/theme.js")
        self.assertNotContains(self.client.get(reverse("monthly_summary")), "Exportar datos")
        vehicle = self.make_vehicle()
        self.assertNotContains(self.client.get(reverse("vehicle_detail", args=[vehicle.pk])), "Exportar datos")
