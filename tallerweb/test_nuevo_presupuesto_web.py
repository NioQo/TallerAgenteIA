"""Presupuestos web, ticket 03: new budget on the editable document.

Driven through HTTP like the operator: edit, review (writes nothing) and issue.
"""

from decimal import Decimal
from html.parser import HTMLParser
from io import BytesIO
from tempfile import TemporaryDirectory
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from tallerweb.models import Budget, PartCatalog, Vehicle


class _HiddenInputs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "input" and attrs.get("type") == "hidden" and attrs.get("name") != "csrfmiddlewaretoken":
            self.fields.setdefault(attrs["name"], []).append(attrs.get("value") or "")


def review_form(response):
    """The hidden fields the review page sends back when the operator presses a button."""
    parser = _HiddenInputs()
    parser.feed(response.content.decode())
    return parser.fields


class NewBudgetWebTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user("operador")
        cls.vehicle = Vehicle.objects.create(
            plate="AB 123 CD", make="Ford", model="Ka", customer_type=Vehicle.CustomerType.PRIVATE,
            customer_name="Lucía Méndez", customer_phone="123",
        )

    def setUp(self):
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        override = override_settings(MEDIA_ROOT=media.name)
        override.enable()
        self.addCleanup(override.disable)
        self.client.force_login(self.user)
        self.url = reverse("budget_new")

    def form(self, **overrides):
        data = {
            "confirmation_key": str(uuid4()), "plate": "ab-123-cd", "make": "Ford", "model": "Ka",
            "customer_type": "particular", "customer_name": "Lucía Méndez", "customer_phone": "123",
            "color": "", "customer_address": "", "customer_cuit": "",
            "description": "Cambio de embrague",
            "item_description": ["Kit de embrague"], "item_quantity": ["1"],
            "item_unit_price": ["15000"], "item_observation": ["Original"],
            "labor_amount": "20000", "labor_observation": "",
        }
        data.update(overrides)
        return data

    def review(self, data):
        return self.client.post(self.url, {**data, "accion": "revisar"})

    def issue(self, review):
        """Press «Emitir presupuesto» on a review page: resend its form as the browser would."""
        return self.client.post(self.url, {**review_form(review), "accion": "emitir"})

    def test_operator_reviews_then_issues_a_budget_for_a_registered_vehicle(self):
        form_page = self.client.get(self.url)
        self.assertContains(form_page, "Nuevo presupuesto")
        self.assertContains(form_page, 'name="confirmation_key"')

        data = self.form()
        review = self.review(data)
        self.assertContains(review, "Revisar antes de emitir")
        self.assertContains(review, "Al emitir")
        self.assertContains(review, "Kit de embrague")
        self.assertContains(review, "35.000,00")
        self.assertFalse(Budget.objects.exists())

        response = self.issue(review)
        budget = Budget.objects.get()
        self.assertRedirects(response, f'{reverse("budget_section")}?vista=documento&presupuesto={budget.pk}',
                             fetch_redirect_response=False)
        self.assertEqual(budget.vehicle, self.vehicle)
        self.assertEqual(budget.total, Decimal("35000.00"))
        self.assertEqual(budget.items.get().observation, "Original")
        self.assertTrue(budget.pdf)
        self.assertIn(budget.number, review.content.decode())
        document = self.client.get(response["Location"])
        self.assertContains(document, f"Presupuesto {budget.number}")
        self.assertContains(document, f"Se emitió el presupuesto {budget.number}")
        self.assertContains(document, reverse("budget_pdf_download", args=[budget.pk]))

    def test_a_new_vehicle_is_registered_only_when_the_budget_is_issued(self):
        data = self.form(plate="xy 987 zw", make="Fiat", model="Uno", customer_type="municipalidad",
                         customer_name="Municipalidad de Pilar", customer_phone="0230-555",
                         color="Blanco", customer_cuit="30-12345678-9")
        review = self.review(data)
        self.assertContains(review, "Se registra el vehículo nuevo")
        self.assertContains(review, "XY 987 ZW")
        self.assertFalse(Vehicle.objects.filter(normalized_plate="XY987ZW").exists())

        self.issue(review)
        vehicle = Vehicle.objects.get(normalized_plate="XY987ZW")
        self.assertEqual((vehicle.make, vehicle.model, vehicle.customer_type, vehicle.customer_name),
                         ("Fiat", "Uno", "municipalidad", "Municipalidad de Pilar"))
        self.assertEqual((vehicle.color, vehicle.customer_address, vehicle.customer_cuit),
                         ("Blanco", "", "30-12345678-9"))
        self.assertEqual(Budget.objects.get().vehicle, vehicle)

    def test_changing_a_registered_phone_warns_is_reviewed_and_saved_without_touching_old_pdfs(self):
        self.issue(self.review(self.form()))
        earlier = Budget.objects.get()
        with earlier.pdf.open("rb") as file:
            earlier_pdf = file.read()

        data = self.form(customer_phone="11-4444-5555", color="Rojo")
        editing = self.client.post(self.url, {**data, "accion": "editar"})
        self.assertContains(editing, "⚠ Cambiaste un dato registrado (antes: 123)")
        self.assertContains(editing, "Se agregará al vehículo")
        self.assertContains(editing, "Cambiaste un dato registrado del vehículo AB 123 CD (teléfono del cliente)")

        review = self.review(data)
        self.assertContains(review, "teléfono del cliente cambia de «123» a «11-4444-5555»")
        self.assertContains(review, "se agrega color «Rojo»")
        self.vehicle.refresh_from_db()
        self.assertEqual(self.vehicle.customer_phone, "123")

        self.issue(review)
        self.vehicle.refresh_from_db()
        self.assertEqual((self.vehicle.customer_phone, self.vehicle.color), ("11-4444-5555", "Rojo"))
        self.assertEqual(Budget.objects.count(), 2)
        earlier.refresh_from_db()
        with earlier.pdf.open("rb") as file:
            self.assertEqual(file.read(), earlier_pdf)

    def test_parts_show_internal_margin_and_update_the_catalog_like_the_bot_without_reaching_the_pdf(self):
        from pypdf import PdfReader

        PartCatalog.objects.create(description="Kit de embrague", suggested_unit_price="15000",
                                   purchase_unit_price="10000")
        PartCatalog.objects.create(description="Disco de freno", suggested_unit_price="8000",
                                   purchase_unit_price="9000")
        PartCatalog.objects.create(description="Bujía", suggested_unit_price="2000")
        data = self.form(item_description=["kit de embrague", "Disco de freno", "Bujia", "Junta tapa"],
                         item_quantity=["1", "2", "4", "1"], item_unit_price=["18000", "8000", "2000", "3000"],
                         item_observation=["", "", "", ""])

        editing = self.client.post(self.url, {**data, "accion": "editar"})
        self.assertContains(editing, "Margen ARS 8.000,00 (80 %) · compra ARS 10.000,00")
        self.assertContains(editing, "Catálogo ARS 15.000,00 → se actualizará a ARS 18.000,00")
        self.assertContains(editing, '<span class="editor-loss">Pérdida ARS -1.000,00 (-11 %) · compra ARS 9.000,00</span>')
        self.assertContains(editing, "Sin precio de compra")
        self.assertContains(editing, "No está en el catálogo: se agregará al emitir")
        self.assertContains(editing, "ARS 65.000,00")  # 18.000 + 2 × 8.000 + 4 × 2.000 + 3.000 + 20.000 de mano de obra

        review = self.review(data)
        self.assertContains(review, "<strong>Kit de embrague</strong> pasa de ARS 15.000,00 a ARS 18.000,00")
        self.assertContains(review, "se agrega <strong>Junta tapa</strong> a ARS 3.000,00")
        self.assertNotContains(review, "Disco de freno</strong>")
        self.assertNotContains(review, "10.000,00")
        self.assertEqual(PartCatalog.objects.count(), 3)

        self.issue(review)
        catalog = {part.description: (part.suggested_unit_price, part.purchase_unit_price)
                   for part in PartCatalog.objects.all()}
        self.assertEqual(catalog, {
            "Kit de embrague": (Decimal("18000.00"), Decimal("10000.00")),
            "Disco de freno": (Decimal("8000.00"), Decimal("9000.00")),
            "Bujía": (Decimal("2000.00"), None),
            "Junta tapa": (Decimal("3000.00"), None),
        })
        budget = Budget.objects.get()
        self.assertEqual(budget.total, Decimal("65000.00"))
        with budget.pdf.open("rb") as file:
            text = " ".join(page.extract_text() for page in PdfReader(BytesIO(file.read())).pages)
        self.assertIn("Junta tapa", text)
        for internal in ("10.000,00", "9.000,00", "Margen", "Pérdida", "compra"):
            self.assertNotIn(internal, text)

    def test_validation_errors_are_in_spanish_and_keep_everything_loaded(self):
        data = self.form(plate="NU 001 EV", make="", model="Corsa", customer_name="Juan Pérez", customer_phone="44",
                         customer_cuit="20-123", description="  ",
                         item_description=["Filtro de aceite", ""], item_quantity=["0", "1"],
                         item_unit_price=["abc", ""], item_observation=["Cambiar junta", ""],
                         labor_amount="-5", labor_observation="Incluye diagnóstico")
        response = self.review(data)
        self.assertContains(response, 'role="alert"')
        for message in ("Marca: Escribe la marca.", "CUIT del cliente: El CUIT del cliente debe tener 11 dígitos.",
                        "Trabajo: Escribe la descripción del trabajo.",
                        "Repuesto 1: La cantidad debe ser un número entero mayor que 0.",
                        "Repuesto 1: El precio debe ser un número no negativo",
                        "Mano de obra: La mano de obra debe ser un número no negativo"):
            self.assertContains(response, message)
        for kept in ('value="NU 001 EV"', 'value="Corsa"', 'value="Juan Pérez"', 'value="20-123"',
                     'value="Filtro de aceite"', 'value="abc"', 'value="Cambiar junta"', 'value="-5"',
                     'value="Incluye diagnóstico"'):
            self.assertContains(response, kept)
        self.assertNotContains(response, "Revisar antes de emitir")
        self.assertFalse(Vehicle.objects.filter(normalized_plate="NU001EV").exists())
        self.assertFalse(Budget.objects.exists())

        response = self.issue(self.review(self.form()))
        self.assertEqual(response.status_code, 302)  # a valid form after fixing it is issued

    def test_a_budget_can_be_labor_only(self):
        data = self.form(item_description=[""], item_quantity=["1"], item_unit_price=[""], item_observation=[""],
                         labor_amount="5000,50")
        review = self.review(data)
        self.assertContains(review, "ARS 5.000,50")
        self.issue(review)
        budget = Budget.objects.get()
        self.assertEqual((budget.items.count(), budget.total), (0, Decimal("5000.50")))

    def test_editing_a_review_submission_requires_review_of_the_new_amounts(self):
        review = self.review(self.form(description="Cambiar pastillas\r\nY revisar discos"))
        self.assertContains(review, "Revisar antes de emitir")
        payload = review_form(review)
        payload["labor_amount"] = "21000"
        payload["accion"] = "emitir"
        updated_review = self.client.post(self.url, payload)
        self.assertContains(updated_review, "Algo cambió desde que revisaste")
        self.assertContains(updated_review, "ARS 36.000,00")
        self.assertFalse(Budget.objects.exists())

        self.assertEqual(self.issue(updated_review).status_code, 302)
        budget = Budget.objects.get()
        self.assertEqual(budget.description, "Cambiar pastillas\nY revisar discos")
        self.assertEqual(budget.total, Decimal("36000.00"))

    def test_issuing_twice_or_reloading_creates_a_single_budget(self):
        review = self.review(self.form(plate="DO 222 BL", customer_name="Ana"))
        first = self.issue(review)
        second = self.issue(review)
        self.assertEqual(Budget.objects.count(), 1)
        self.assertEqual(Vehicle.objects.filter(normalized_plate="DO222BL").count(), 1)
        self.assertEqual(first["Location"], second["Location"])
        self.client.get(first["Location"])
        self.assertEqual(Budget.objects.count(), 1)

    def test_issuing_asks_to_review_again_when_the_vehicle_or_catalog_changed_since(self):
        review = self.review(self.form(plate="RA 333 CE", customer_name="Ana"))
        Vehicle.objects.create(plate="RA 333 CE", make="Peugeot", model="208", customer_name="Otra persona",
                               customer_type=Vehicle.CustomerType.PRIVATE, customer_phone="9")
        again = self.issue(review)
        self.assertContains(again, "Algo cambió desde que revisaste")
        self.assertContains(again, "nombre del cliente cambia de «Otra persona» a «Ana»")
        self.assertFalse(Budget.objects.exists())
        self.issue(again)
        self.assertEqual(Budget.objects.get().vehicle.customer_name, "Ana")

        review = self.review(self.form())
        PartCatalog.objects.filter(description="Kit de embrague").update(suggested_unit_price="99")
        self.assertContains(self.issue(review), "Algo cambió desde que revisaste")
        self.assertEqual(Budget.objects.count(), 1)

    def test_routes_require_session_and_csrf_and_get_writes_nothing(self):
        self.client.logout()
        for response in (self.client.get(self.url), self.client.post(self.url, self.form())):
            self.assertRedirects(response, f'{reverse("login")}?next={self.url}')
        client = self.client_class(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(self.url, {**self.form(), "accion": "emitir"}).status_code, 403)
        self.client.force_login(self.user)
        self.client.get(self.url, {"patente": "ZZ 999 ZZ"})
        self.assertEqual(self.client.post(self.url, {**self.form(confirmation_key="x"), "accion": "emitir"}).status_code,
                         400)
        self.assertFalse(Budget.objects.exists())
        self.assertEqual(Vehicle.objects.count(), 1)

    def test_new_budget_is_reachable_from_every_view_and_loads_a_registered_plate(self):
        section = reverse("budget_section")
        for view in ("documento", "tablero", "lista"):
            self.assertContains(self.client.get(section, {"vista": view}), f'href="{self.url}"')
        prefilled = self.client.get(self.url, {"patente": "ab123cd"})
        self.assertContains(prefilled, "Vehículo registrado.")
        self.assertContains(prefilled, 'value="Lucía Méndez"')
        self.assertContains(prefilled, "¿Patente mal cargada? Editar vehículo")
        loaded = self.client.post(self.url, {**self.form(make="", customer_name=""), "accion": "cargar"})
        self.assertContains(loaded, 'value="Lucía Méndez"')
        self.assertContains(loaded, 'value="Ford"')
        unknown = self.client.get(self.url, {"patente": "QQ 111 QQ"})
        self.assertContains(unknown, "Vehículo nuevo:")
        self.assertNotContains(unknown, "Cambiaste un dato registrado")
