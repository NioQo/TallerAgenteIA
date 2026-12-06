"""Precio de compra y margen de beneficio en el catálogo de precios (web, orden y demo)."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from scripts.demo_repuestos import DEMO_PARTS, load_demo_parts
from tallerweb.models import PartCatalog
from tallerweb.part_ops import clean_purchase_price, profit_margin


class ProfitMarginTests(SimpleTestCase):
    def test_margin_is_markup_over_purchase_price(self):
        margin = profit_margin(Decimal("15000"), Decimal("10000"))
        self.assertEqual(margin.amount, Decimal("5000.00"))
        self.assertEqual(margin.percent, 50)
        self.assertFalse(margin.is_loss)

    def test_percent_is_rounded_to_whole_number(self):
        self.assertEqual(profit_margin(Decimal("13333"), Decimal("10000")).percent, 33)
        self.assertEqual(profit_margin(Decimal("10050"), Decimal("10000")).percent, 1)
        self.assertEqual(profit_margin(Decimal("10049"), Decimal("10000")).percent, 0)

    def test_loss_is_negative(self):
        margin = profit_margin(Decimal("8000"), Decimal("10000"))
        self.assertEqual((margin.amount, margin.percent), (Decimal("-2000.00"), -20))
        self.assertTrue(margin.is_loss)

    def test_zero_margin_is_not_a_loss(self):
        self.assertFalse(profit_margin(Decimal("100"), Decimal("100")).is_loss)

    def test_no_margin_without_purchase_price(self):
        self.assertIsNone(profit_margin(Decimal("100"), None))
        self.assertIsNone(profit_margin(Decimal("100"), Decimal("0")))

    def test_purchase_price_validation(self):
        for empty in (None, "", "   "):
            self.assertIsNone(clean_purchase_price(empty))
        self.assertEqual(clean_purchase_price("12,50"), Decimal("12.50"))
        for invalid in ("0", "0.00", "-1", "abc", "1.234", "10000000000"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                clean_purchase_price(invalid)


class PartMarginWebTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username="admin", password="Strong-password-92")
        self.client.force_login(user)

    def make(self, name, sale, purchase=None):
        return PartCatalog.objects.create(description=name, suggested_unit_price=Decimal(sale),
                                          purchase_unit_price=None if purchase is None else Decimal(purchase))

    def names(self, **params):
        return [part.description for part in self.client.get(reverse("part_list"), params).context["parts"]]

    def test_list_shows_sale_purchase_and_margin_columns(self):
        self.make("Filtro de aceite", "15000", "10000")
        response = self.client.get(reverse("part_list"))
        for text in ("Último precio de venta (ARS)", "Último precio de compra (ARS)", "Margen de beneficio",
                     "15000,00", "10000,00", "5000,00 (50 %)"):
            self.assertContains(response, text)

    def test_missing_purchase_price_shows_dash(self):
        self.make("Lámpara H4", "7500")
        response = self.client.get(reverse("part_list"))
        self.assertContains(response, "Sin precio de compra")
        self.assertContains(response, "Sin margen: falta el precio de compra")

    def test_loss_is_highlighted(self):
        self.make("Líquido de frenos", "8000", "10000")
        response = self.client.get(reverse("part_list"))
        self.assertContains(response, "margin-loss")
        self.assertContains(response, "-2000,00 (-20 %) <strong>pérdida</strong>", html=False)

    def test_no_loss_marker_on_positive_margin(self):
        self.make("Filtro", "15000", "10000")
        self.assertNotContains(self.client.get(reverse("part_list")), "pérdida</strong>")

    def test_sort_by_margin_ascending_then_descending_with_unknown_last(self):
        self.make("Bomba", "130", "100")     # 30 %
        self.make("Aceite", "150", "100")    # 50 %
        self.make("Cable", "90", "100")      # -10 %
        self.make("Diodo", "130", "100")     # 30 %, empata con Bomba
        self.make("Alambre", "100")          # sin compra
        self.make("Zócalo", "100")           # sin compra
        self.assertEqual(self.names(), ["Aceite", "Alambre", "Bomba", "Cable", "Diodo", "Zócalo"])
        self.assertEqual(self.names(orden="margen_asc"), ["Cable", "Bomba", "Diodo", "Aceite", "Alambre", "Zócalo"])
        self.assertEqual(self.names(orden="margen_desc"), ["Aceite", "Bomba", "Diodo", "Cable", "Alambre", "Zócalo"])

    def test_margin_header_toggles_direction(self):
        self.make("Filtro", "15000", "10000")
        url = reverse("part_list")
        self.assertContains(self.client.get(url), f'href="{url}?orden=margen_asc"')
        ascending = self.client.get(url, {"orden": "margen_asc"})
        self.assertContains(ascending, f'href="{url}?orden=margen_desc"')
        self.assertContains(ascending, 'aria-sort="ascending"')
        descending = self.client.get(url, {"orden": "margen_desc"})
        self.assertContains(descending, f'href="{url}?orden=margen_asc"')
        self.assertContains(descending, 'aria-sort="descending"')

    def test_sort_keeps_search(self):
        self.make("Filtro de aire", "120", "100")
        self.make("Filtro de aceite", "200", "100")
        self.make("Bujía", "500", "100")
        url = reverse("part_list")
        response = self.client.get(url, {"q": "filtro", "orden": "margen_desc"})
        self.assertEqual([part.description for part in response.context["parts"]],
                         ["Filtro de aceite", "Filtro de aire"])
        self.assertContains(response, f'href="{url}?q=filtro&amp;orden=margen_asc"')
        self.assertContains(response, f'href="{url}?q=filtro"')

    def test_unknown_order_falls_back_to_alphabetical(self):
        self.make("Bomba", "500", "100")
        self.make("Aceite", "150", "100")
        self.assertEqual(self.names(orden="precio"), ["Aceite", "Bomba"])

    def test_create_and_edit_with_purchase_price(self):
        response = self.client.post(reverse("part_create"),
                                    {"name": "Bomba de agua", "price": "79000", "purchase_price": "52000,50"})
        self.assertRedirects(response, reverse("part_list"))
        part = PartCatalog.objects.get(description="Bomba de agua")
        self.assertEqual(part.purchase_unit_price, Decimal("52000.50"))
        edit = reverse("part_edit", args=[part.pk])
        self.assertContains(self.client.get(edit), 'value="52000.50"')
        self.client.post(edit, {"name": "Bomba de agua", "price": "79000", "purchase_price": ""})
        part.refresh_from_db()
        self.assertIsNone(part.purchase_unit_price)

    def test_create_without_purchase_price(self):
        self.client.post(reverse("part_create"), {"name": "Lámpara", "price": "7500", "purchase_price": ""})
        self.assertIsNone(PartCatalog.objects.get(description="Lámpara").purchase_unit_price)

    def test_invalid_purchase_price_is_rejected(self):
        for value in ("0", "-5", "abc"):
            with self.subTest(value=value):
                response = self.client.post(reverse("part_create"),
                                            {"name": f"Repuesto {value}", "price": "100", "purchase_price": value})
                self.assertEqual(response.status_code, 400)
                self.assertContains(response, "part-purchase-price-error", status_code=400)
        self.assertFalse(PartCatalog.objects.exists())


class DemoPartsTests(TestCase):
    def test_load_is_repeatable_and_keeps_existing_parts(self):
        existing = PartCatalog.objects.create(description="FILTRO DE ACEITE", suggested_unit_price=Decimal("1"))
        self.assertEqual(load_demo_parts(), len(DEMO_PARTS) - 1)
        self.assertEqual(load_demo_parts(), 0)
        existing.refresh_from_db()
        self.assertEqual((existing.suggested_unit_price, existing.purchase_unit_price), (Decimal("1.00"), None))
        margins = [part.margin for part in PartCatalog.objects.exclude(pk=existing.pk)]
        self.assertTrue(any(margin and margin.is_loss for margin in margins))
        self.assertTrue(any(margin is None for margin in margins))
