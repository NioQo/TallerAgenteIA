from datetime import datetime, timezone as dt_timezone
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from tallerweb.models import Budget, BudgetItem, PartCatalog, Vehicle


class PartWebTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="admin", password="Strong-password-92")
        self.client.force_login(self.user)
        self.kit = PartCatalog.objects.create(description="Kit de Embrague", suggested_unit_price=Decimal("1387000"))
        self.filtro = PartCatalog.objects.create(description="Filtro de aceite", suggested_unit_price=Decimal("5000"))

    def test_urls_require_login_and_get_changes_nothing(self):
        anon = Client()
        for name, args in (("part_list", []), ("part_create", []), ("part_edit", [self.kit.pk]),
                           ("part_delete", [self.kit.pk])):
            response = anon.get(reverse(name, args=args))
            self.assertEqual(response.status_code, 302)
            self.assertIn("/accounts/login/", response["Location"])
        self.assertEqual(anon.post(reverse("part_delete", args=[self.kit.pk])).status_code, 302)
        self.assertEqual(anon.post(reverse("part_create"), {"name": "X", "price": "1"}).status_code, 302)
        self.assertEqual(PartCatalog.objects.count(), 2)
        self.client.get(reverse("part_delete", args=[self.kit.pk]))
        self.client.get(reverse("part_edit", args=[self.kit.pk]))
        self.client.get(reverse("part_create"))
        self.assertEqual(PartCatalog.objects.count(), 2)

    def test_list_is_alphabetical_with_price_date_and_current_page(self):
        response = self.client.get(reverse("part_list"))
        self.assertContains(response, 'aria-current="page"')
        self.assertContains(response, "1387000,00")
        content = response.content.decode()
        self.assertLess(content.index("Filtro de aceite"), content.index("Kit de Embrague"))
        self.assertContains(response, self.kit.updated_at.astimezone().strftime("%d/%m/%Y"))

    def _listed_names(self, **params):
        response = self.client.get(reverse("part_list"), params)
        return [part.description for part in response.context["parts"]]

    def test_list_order_ignores_case_and_accents(self):
        PartCatalog.objects.all().delete()
        for name in ("Zapata", "reparación volante", "Árbol", "amortiguador", "Bujía"):
            PartCatalog.objects.create(description=name, suggested_unit_price=Decimal("1"))
        self.assertEqual(self._listed_names(),
                         ["amortiguador", "Árbol", "Bujía", "reparación volante", "Zapata"])

    def test_search_keeps_alphabetical_order(self):
        PartCatalog.objects.all().delete()
        for name in ("zapata trasera", "Árbol de levas", "amortiguador", "Bujía a"):
            PartCatalog.objects.create(description=name, suggested_unit_price=Decimal("1"))
        self.assertEqual(self._listed_names(q="a"),
                         ["amortiguador", "Árbol de levas", "Bujía a", "zapata trasera"])
        self.assertEqual(self._listed_names(q="ARBOL"), ["Árbol de levas"])

    def test_names_differing_only_in_case_or_accent_have_stable_order(self):
        PartCatalog.objects.all().delete()
        for name in ("arbol", "Árbol", "árbol", "Arbol"):
            PartCatalog.objects.create(description=name, suggested_unit_price=Decimal("1"))
        first = self._listed_names()
        self.assertEqual(first, self._listed_names())
        self.assertEqual(sorted(first), sorted(["arbol", "Árbol", "árbol", "Arbol"]))

    def test_search_by_part_of_name_ignores_case(self):
        response = self.client.get(reverse("part_list"), {"q": "EMBRAG"})
        self.assertContains(response, "Kit de Embrague")
        self.assertNotContains(response, "Filtro de aceite")
        self.assertContains(self.client.get(reverse("part_list"), {"q": "zzz"}), "No se encontraron repuestos")

    def test_empty_state(self):
        PartCatalog.objects.all().delete()
        self.assertContains(self.client.get(reverse("part_list")), "Todavía no hay repuestos")

    def test_create(self):
        response = self.client.post(reverse("part_create"), {"name": "  Bomba de agua ", "price": "1250.50"})
        self.assertRedirects(response, reverse("part_list"))
        part = PartCatalog.objects.get(description="Bomba de agua")
        self.assertEqual(part.suggested_unit_price, Decimal("1250.50"))

    def test_create_rejects_case_insensitive_duplicate(self):
        response = self.client.post(reverse("part_create"), {"name": "kit de embrague", "price": "1"})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Ya existe un repuesto con ese nombre", status_code=400)
        self.assertEqual(PartCatalog.objects.count(), 2)

    def test_create_rejects_equivalent_accents_and_repeated_spaces(self):
        PartCatalog.objects.create(description="Bujía", suggested_unit_price=Decimal("10"))
        for name in ("Bujia", "BUJÍA", "  bujia  ", "Kit  de   Embrague"):
            with self.subTest(name=name):
                response = self.client.post(reverse("part_create"), {"name": name, "price": "1"})
                self.assertEqual(response.status_code, 400)
                self.assertContains(response, "Ya existe un repuesto con ese nombre", status_code=400)

    def test_rename_rejects_duplicate_but_allows_same_name_and_case_change(self):
        url = reverse("part_edit", args=[self.filtro.pk])
        self.assertEqual(self.client.post(url, {"name": "KIT DE EMBRAGUE", "price": "1"}).status_code, 400)
        self.assertEqual(self.client.post(url, {"name": "KIT de embrágue", "price": "1"}).status_code, 400)
        self.assertRedirects(self.client.post(url, {"name": "FILTRO DE ACEITE", "price": "6000"}),
                             reverse("part_list"))
        self.filtro.refresh_from_db()
        self.assertEqual(self.filtro.description, "FILTRO DE ACEITE")

    def test_invalid_names_and_prices(self):
        url = reverse("part_create")
        cases = [("", "1"), ("   ", "1"), ("x" * 201, "1"), ("Nuevo", ""), ("Nuevo", "abc"), ("Nuevo", "-1"),
                 ("Nuevo", "1.234"), ("Nuevo", "10000000000"), ("Nuevo", "NaN"), ("Nuevo", "Infinity")]
        for name, price in cases:
            with self.subTest(name=name[:10], price=price):
                self.assertEqual(self.client.post(url, {"name": name, "price": price}).status_code, 400)
        self.assertEqual(PartCatalog.objects.count(), 2)
        self.assertContains(self.client.post(url, {"name": "Nuevo", "price": "-1"}), "field-error", status_code=400)

    def test_price_validation_matches_bot_acceptance_and_error_message(self):
        from tallerweb.part_ops import clean_price

        url = reverse("part_create")
        for price in ("12,50", "12.50", "1e5", "9999999999.99"):
            with self.subTest(price=price):
                response = self.client.post(url, {"name": f"Precio {price}", "price": price})
                self.assertEqual(response.status_code, 302)
                self.assertEqual(PartCatalog.objects.get(description=f"Precio {price}").suggested_unit_price,
                                 clean_price(price))
        for price in ("10.000", "-1", "10000000000"):
            with self.subTest(price=price):
                response = self.client.post(url, {"name": f"Inválido {price}", "price": price})
                self.assertEqual(response.status_code, 400)
                self.assertContains(response, str(self._price_error()), status_code=400)

    @staticmethod
    def _price_error():
        from tallerweb.part_ops import clean_price

        try:
            clean_price("-1")
        except ValueError as error:
            return error

    def test_boundary_prices_are_accepted(self):
        for index, price in enumerate(("0", "0.00", "9999999999.99")):
            self.client.post(reverse("part_create"), {"name": f"Borde {index}", "price": price})
        self.assertEqual(PartCatalog.objects.count(), 5)

    def test_edit_price_updates_timestamp_and_leaves_budgets_untouched(self):
        vehicle = Vehicle.objects.create(plate="AA111AA", make="Ford", model="Ranger",
                                         customer_type=Vehicle.CustomerType.PRIVATE,
                                         customer_name="Ana", customer_phone="1")
        budget = Budget.objects.create(vehicle=vehicle, number="P-000001", description="Embrague",
                                       labor_amount=Decimal("1"), total=Decimal("1387001"))
        BudgetItem.objects.create(budget=budget, description="Kit de Embrague", quantity=1,
                                  unit_price=Decimal("1387000"), subtotal=Decimal("1387000"))
        PartCatalog.objects.filter(pk=self.kit.pk).update(updated_at=datetime(2020, 1, 1, tzinfo=dt_timezone.utc))
        self.client.post(reverse("part_edit", args=[self.kit.pk]), {"name": "Kit de Embrague", "price": "1450000"})
        self.kit.refresh_from_db()
        self.assertEqual(self.kit.suggested_unit_price, Decimal("1450000.00"))
        self.assertGreater(self.kit.updated_at.year, 2020)
        item = BudgetItem.objects.get(budget=budget)
        budget.refresh_from_db()
        self.assertEqual(item.unit_price, Decimal("1387000.00"))
        self.assertEqual(budget.total, Decimal("1387001.00"))

    def test_delete_requires_confirmation_post(self):
        url = reverse("part_delete", args=[self.kit.pk])
        self.assertContains(self.client.get(url), "Sí, eliminar")
        self.assertTrue(PartCatalog.objects.filter(pk=self.kit.pk).exists())
        self.assertRedirects(self.client.post(url), reverse("part_list"))
        self.assertFalse(PartCatalog.objects.filter(pk=self.kit.pk).exists())

    def test_missing_part_is_404(self):
        for name in ("part_edit", "part_delete"):
            self.assertEqual(self.client.get(reverse(name, args=[9999])).status_code, 404)

    def test_post_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(reverse("part_create"), {"name": "X", "price": "1"}).status_code, 403)
        self.assertEqual(client.post(reverse("part_delete", args=[self.kit.pk])).status_code, 403)
        self.assertEqual(PartCatalog.objects.count(), 2)

    def test_nav_link_present_on_other_pages(self):
        self.assertContains(self.client.get(reverse("dashboard")), reverse("part_list"))
