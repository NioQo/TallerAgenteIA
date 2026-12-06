from tempfile import TemporaryDirectory
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from django.urls import reverse

from tallerweb.models import Budget, Vehicle
from tallerweb.test_nuevo_presupuesto_web import review_form


class EditarVehiculoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.operator = get_user_model().objects.create_user(username="operador")
        cls.vehicle = Vehicle.objects.create(
            plate="AB123DC", make="Fiat", model="Uno", customer_type="particular",
            customer_name="Ana", customer_phone="123",
        )

    def setUp(self):
        self.client.force_login(self.operator)
        self.edit_url = reverse("vehicle_edit", args=[self.vehicle.pk])
        self.detail_url = reverse("vehicle_detail", args=[self.vehicle.pk])
        self.data = {
            "plate": "AB123CD", "make": "Fiat", "model": "Uno", "customer_type": "particular",
            "customer_name": "Ana", "customer_phone": "456", "color": "", "customer_address": "",
            "customer_cuit": "",
        }

    def test_confirmar_edicion_conserva_historial_y_pdf_y_permite_buscar_patente_anterior(self):
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            budget = Budget.objects.create(
                vehicle=self.vehicle, number="P-000001", description="Embrague", labor_amount=100, total=100,
            )
            budget.pdf.save("P-000001.pdf", ContentFile(b"%PDF-1.4\nAB123DC\n"))
            pdf_url = reverse("budget_pdf_download", args=[budget.pk])
            original_pdf = b"".join(self.client.get(pdf_url).streaming_content)

            self.assertContains(self.client.get(self.detail_url), "Editar vehículo")
            review = self.client.post(self.edit_url, {**self.data, "accion": "revisar"})
            self.assertContains(review, "AB123DC")
            self.assertContains(review, "AB123CD")
            self.assertContains(review, "123")
            self.assertContains(review, "456")
            self.vehicle.refresh_from_db()
            self.assertEqual(self.vehicle.plate, "AB123DC")
            saved = self.client.post(self.edit_url, {
                **self.data, "accion": "guardar", "revision": review.context["revision"],
            })
            self.assertRedirects(saved, self.detail_url)
            self.assertContains(self.client.get(self.detail_url), "Patente anterior: AB123DC")
            self.assertContains(self.client.get(self.detail_url), "P-000001")
            self.assertEqual(b"".join(self.client.get(pdf_url).streaming_content), original_pdf)
            self.assertContains(self.client.get(reverse("dashboard"), {"plate": "ab-123-dc"}), "AB123CD")
            self.assertContains(self.client.get(reverse("budget_section"), {"q": "ab-123-dc"}), "P-000001")

    def test_edicion_rechaza_patente_ajena_y_exige_revision_actual(self):
        Vehicle.objects.create(plate="XY987ZW", make="Ford", model="Ka", customer_type="particular",
                               customer_name="Luis", customer_phone="789")
        rejected = self.client.post(self.edit_url, {**self.data, "plate": "xy-987-zw", "accion": "revisar"})
        self.assertContains(rejected, "La patente ya pertenece a otro vehículo.")

        review = self.client.post(self.edit_url, {**self.data, "accion": "revisar"})
        self.assertContains(review, "Confirmar cambios")
        Vehicle.objects.filter(pk=self.vehicle.pk).update(customer_phone="999")
        stale = self.client.post(self.edit_url, {**review_form(review), "accion": "guardar"})
        self.assertContains(stale, "No se guardaron los cambios")
        self.assertContains(stale, "999")
        self.vehicle.refresh_from_db()
        self.assertEqual((self.vehicle.plate, self.vehicle.customer_phone), ("AB123DC", "999"))

    def test_formulario_pregunta_y_usa_el_vehiculo_actual_si_se_elige(self):
        self.change_plate()
        url = reverse("budget_new")
        page = self.client.get(url, {"patente": "ab-123-dc"})
        self.assertContains(page, "AB123DC fue una patente mal cargada de AB123CD")
        chosen = self.client.post(url, {**review_form(page), "plate": "ab-123-dc",
                                       "accion": "patente_actual", "description": "Cambio de aceite"})
        self.assertContains(chosen, 'name="plate" value="AB123CD"')
        self.assertContains(chosen, 'name="customer_name" value="Ana"')
        self.assertContains(chosen, "Cambio de aceite")

    def test_elegir_otro_auto_libera_la_patente_solo_al_emitir(self):
        self.change_plate()
        url = reverse("budget_new")
        data = {**self.data, "plate": "ab-123-dc", "make": "Ford", "model": "Ka", "customer_name": "Luis",
                "description": "Cambio de aceite", "labor_amount": "100", "confirmation_key": str(uuid4())}
        question = self.client.post(url, {**data, "accion": "revisar"})
        self.assertContains(question, "¿Es ese vehículo o es otro auto?")
        self.assertNotContains(question, "Revisar antes de emitir")
        chosen = self.client.post(url, {**data, **review_form(question), "accion": "otro_auto"})
        reviewed = self.client.post(url, {**data, **review_form(chosen), "accion": "revisar"})
        self.assertContains(reviewed, "Revisar antes de emitir")
        self.assertContains(self.client.get(self.detail_url), "Patente anterior: AB123DC")
        self.assertEqual(Vehicle.objects.count(), 1)

        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            issued = self.client.post(url, {**review_form(reviewed), "accion": "emitir"})
            self.assertEqual(issued.status_code, 302)
        self.assertNotContains(self.client.get(self.detail_url), "Patente anterior: AB123DC")
        new = Budget.objects.get().vehicle
        self.assertEqual((new.plate, new.customer_name), ("AB-123-DC", "Luis"))
        self.assertNotEqual(new.pk, self.vehicle.pk)

    def test_se_pueden_editar_otros_datos_de_una_patente_historica_larga(self):
        self.vehicle.plate = "PATENTEREGISTRADAANTES123"
        self.vehicle.save(update_fields=["plate"])
        review = self.client.post(self.edit_url, {**self.data, "plate": self.vehicle.plate, "accion": "revisar"})
        self.assertContains(review, "Confirmar cambios")
        saved = self.client.post(self.edit_url, {**review_form(review), "accion": "guardar"})
        self.assertRedirects(saved, self.detail_url)
        self.vehicle.refresh_from_db()
        self.assertEqual(self.vehicle.customer_phone, "456")

    def test_duplicar_para_otro_auto_no_precarga_datos_del_original_sin_javascript(self):
        self.change_plate()
        original = Budget.objects.create(
            vehicle=self.vehicle, number="P-000001", description="Embrague", labor_amount=100, total=100,
        )
        url = reverse("budget_duplicate", args=[original.pk])
        editor = self.client.get(url)
        data = {**self.data, **review_form(editor), "plate": "AB123DC"}
        question = self.client.post(url, {**data, "accion": "revisar"})
        chosen = self.client.post(url, {**data, **review_form(question), "accion": "otro_auto"})
        self.assertContains(chosen, 'name="customer_name" value=""')
        self.assertContains(chosen, 'name="make" value=""')

    def change_plate(self):
        review = self.client.post(self.edit_url, {**self.data, "accion": "revisar"})
        saved = self.client.post(self.edit_url, {**review_form(review), "accion": "guardar"})
        self.assertRedirects(saved, self.detail_url)
