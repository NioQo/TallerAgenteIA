from decimal import Decimal
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.db import DatabaseError
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from tallerweb.management.commands import runbot
from tallerweb.models import Budget, BudgetDraft, CompletedWork, PreviousPlate, Vehicle, WorkItem
from tallerweb.test_nuevo_presupuesto_web import review_form
from tallerweb.test_repuestos_bot import ALLOWED, last_buttons, make_context, make_update, run


class UnificarVehiculosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.operator = get_user_model().objects.create_user(username="operador")
        cls.correct = Vehicle.objects.create(
            plate="AB123CD", make="Fiat", model="Uno", customer_type="particular",
            customer_name="Ana", customer_phone="123",
        )
        cls.wrong = Vehicle.objects.create(
            plate="AB123DC", make="Fiat", model="Uno Way", customer_type="particular",
            customer_name="Ana María", customer_phone="456",
        )
        PreviousPlate.objects.create(vehicle=cls.wrong, normalized_plate="AB12DC")

    def setUp(self):
        self.client.force_login(self.operator)
        self.media = TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        storage = override_settings(MEDIA_ROOT=self.media.name)
        storage.enable()
        self.addCleanup(storage.disable)
        self.edit_url = reverse("vehicle_edit", args=[self.wrong.pk])
        self.merge_url = reverse("vehicle_merge", args=[self.wrong.pk, self.correct.pk])
        self.correct_url = reverse("vehicle_detail", args=[self.correct.pk])
        self.data = {
            "plate": "ab-123-cd", "make": "Fiat", "model": "Uno Way", "customer_type": "particular",
            "customer_name": "Ana María", "customer_phone": "456", "color": "", "customer_address": "",
            "customer_cuit": "",
        }
        self.original = self.budget(self.wrong, "P-000001", status=Budget.Status.PENDING)
        self.revision = self.budget(self.wrong, "P-000002", previous=self.original, version=2,
                                    status=Budget.Status.APPROVED)
        self.closed = self.budget(self.wrong, "P-000003", status=Budget.Status.COMPLETED)
        work = CompletedWork.objects.create(budget=self.closed, final_amount=Decimal("1234.50"))
        WorkItem.objects.create(work=work, description="Filtro", quantity=1)
        self.kept = self.budget(self.correct, "P-000004", status=Budget.Status.PENDING)

    def budget(self, vehicle, number, previous=None, version=1, status=Budget.Status.PENDING):
        budget = Budget.objects.create(vehicle=vehicle, number=number, description=f"Trabajo {number}",
                                       labor_amount=100, total=Decimal("150.00"), status=status,
                                       previous_version=previous, version=version)
        budget.pdf.save(f"{number}.pdf", ContentFile(f"%PDF-1.4\n{vehicle.plate} {number}\n".encode()))
        return budget

    def pdf(self, budget):
        return b"".join(self.client.get(reverse("budget_pdf_download", args=[budget.pk])).streaming_content)

    def history(self):
        return sorted(Budget.objects.values_list("number", "version", "previous_version__number", "total",
                                                 "status", "completed_work__final_amount"))

    def test_editar_con_patente_de_otro_vehiculo_ofrece_unificar(self):
        review = self.client.post(self.edit_url, {**self.data, "accion": "revisar"})
        self.assertContains(review, "La patente ya pertenece a otro vehículo")
        self.assertContains(review, f'href="{self.merge_url}"')
        self.assertEqual(Vehicle.objects.count(), 2)

    def test_pantalla_de_unificar_muestra_ambos_y_cancelar_no_cambia_nada(self):
        page = self.client.get(self.merge_url)
        for text in ("AB123DC", "AB123CD", "Uno Way", "Ana María", "AB12DC", "Confirmar y unificar"):
            self.assertContains(page, text)
        self.assertContains(page, "<dt>Presupuestos</dt><dd>3 (con todas sus versiones)</dd>", html=True)
        self.assertContains(page, "<dt>Presupuestos</dt><dd>1 (con todas sus versiones)</dd>", html=True)
        self.assertContains(page, "<dt>Trabajos terminados</dt><dd>1</dd>", html=True)
        self.assertContains(page, "Pasan a AB123CD 3 presupuestos (con todas sus versiones) y 1 trabajo terminado")
        self.assertContains(page, f'href="{reverse("vehicle_detail", args=[self.wrong.pk])}"')
        cancel = self.client.get(reverse("vehicle_detail", args=[self.wrong.pk]))
        self.assertEqual(cancel.status_code, 200)
        self.assertEqual(Vehicle.objects.count(), 2)
        self.assertEqual(self.wrong.budgets.count(), 3)
        self.assertFalse(self.correct.previous_plates.exists())

    def test_confirmar_unifica_historial_patentes_y_conserva_numeros_pdf_e_importes(self):
        before = self.history()
        pdfs = {budget.number: self.pdf(budget) for budget in Budget.objects.all()}
        page = self.client.get(self.merge_url)

        merged = self.client.post(self.merge_url, {**review_form(page), "accion": "unificar"}, follow=True)

        self.assertRedirects(merged, self.correct_url)
        self.assertContains(merged, "Se unificaron los vehículos")
        self.assertFalse(Vehicle.objects.filter(pk=self.wrong.pk).exists())
        self.correct.refresh_from_db()
        self.assertEqual((self.correct.model, self.correct.customer_name, self.correct.customer_phone),
                         ("Uno", "Ana", "123"))
        for number in ("P-000001", "P-000002", "P-000003", "P-000004", "Importe final cobrado: ARS 1234,50", "Filtro"):
            self.assertContains(merged, number)
        self.assertContains(merged, "Patente anterior: AB123DC")
        self.assertContains(merged, "Patente anterior: AB12DC")
        self.assertEqual(self.history(), before)
        self.assertEqual({budget.number: self.pdf(budget) for budget in Budget.objects.all()}, pdfs)
        self.assertEqual(set(Budget.objects.values_list("vehicle_id", flat=True)), {self.correct.pk})
        self.assertContains(self.client.get(reverse("dashboard"), {"plate": "ab-123-dc"}), self.correct_url)
        self.assertContains(self.client.get(reverse("budget_section"), {"q": "AB123DC"}), "P-000002")

    def test_si_falla_a_mitad_no_queda_nada_a_medias(self):
        page = self.client.get(self.merge_url)
        with patch.object(Vehicle, "delete", side_effect=DatabaseError("fallo")):
            failed = self.client.post(self.merge_url, {**review_form(page), "accion": "unificar"})
        self.assertContains(failed, "No se unificaron los vehículos")
        self.assertEqual(self.wrong.budgets.count(), 3)
        self.assertEqual(list(self.wrong.previous_plates.values_list("normalized_plate", flat=True)), ["AB12DC"])
        self.assertFalse(self.correct.previous_plates.exists())

    def test_no_unifica_si_los_datos_cambiaron_desde_la_revision(self):
        page = self.client.get(self.merge_url)
        self.budget(self.wrong, "P-000005")
        stale = self.client.post(self.merge_url, {**review_form(page), "accion": "unificar"})
        self.assertContains(stale, "No se unificaron los vehículos")
        self.assertContains(stale, "<dt>Presupuestos</dt><dd>4 (con todas sus versiones)</dd>", html=True)
        self.assertEqual(Vehicle.objects.count(), 2)
        self.assertEqual(self.wrong.budgets.count(), 4)

    def test_get_no_modifica_y_requiere_sesion(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.merge_url).status_code, 302)
        self.assertEqual(self.client.post(self.merge_url, {"accion": "unificar"}).status_code, 302)
        self.assertEqual(Vehicle.objects.count(), 2)

    def test_no_se_unifica_un_vehiculo_consigo_mismo(self):
        url = reverse("vehicle_merge", args=[self.wrong.pk, self.wrong.pk])
        self.assertEqual(self.client.post(url, {"accion": "unificar"}).status_code, 404)
        self.assertEqual(Vehicle.objects.count(), 2)

    def test_repetir_la_confirmacion_lleva_al_vehiculo_correcto(self):
        page = self.client.get(self.merge_url)
        self.client.post(self.merge_url, {**review_form(page), "accion": "unificar"})
        again = self.client.post(self.merge_url, {**review_form(page), "accion": "unificar"})
        self.assertRedirects(again, self.correct_url)
        self.assertEqual(Budget.objects.filter(vehicle=self.correct).count(), 4)


@override_settings(TELEGRAM_ALLOWED_USER_ID=ALLOWED)
class UnificarVehiculosBotTests(TransactionTestCase):
    def setUp(self):
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        storage = override_settings(MEDIA_ROOT=media.name)
        storage.enable()
        self.addCleanup(storage.disable)
        self.correct = Vehicle.objects.create(
            plate="AB123CD", make="Fiat", model="Uno", customer_type="particular",
            customer_name="Ana", customer_phone="123",
        )
        self.wrong = Vehicle.objects.create(
            plate="AB123DC", make="Fiat", model="Uno", customer_type="particular",
            customer_name="Ana", customer_phone="123",
        )
        self.context = make_context()
        self.context.bot.send_document = AsyncMock()

    def unify(self):
        client = Client()
        client.force_login(get_user_model().objects.create_user(username="operador"))
        url = reverse("vehicle_merge", args=[self.wrong.pk, self.correct.pk])
        merged = client.post(url, {**review_form(client.get(url)), "accion": "unificar"})
        self.assertEqual(merged.status_code, 302)

    def confirm(self, message):
        update = make_update(data=next(button.callback_data for button in last_buttons(message.reply_text)
                                       if button.callback_data.startswith("budget:confirm:")))
        run(runbot.budget_callback(update, self.context))
        self.assertIn("confirmada como pendiente", update.callback_query.edit_message_text.await_args.args[0])

    def test_borrador_guardado_con_la_patente_unificada_se_asigna_al_correcto(self):
        BudgetDraft.objects.create(data={
            "plate": "AB123DC", "description": "Cambio de aceite", "items": [],
            "labor_only": True, "labor_amount": "100", "uncertainties": [],
        })
        self.unify()
        update = make_update(data="draft:continue")
        run(runbot.draft_callback(update, self.context))
        message = update.callback_query.message
        self.assertIn("AB123DC fue una patente mal cargada de AB123CD", message.reply_text.await_args.args[0])
        choice = make_update(data=next(button.callback_data for button in last_buttons(message.reply_text)
                                       if button.text == "Es ese vehículo"))
        choice.effective_message = choice.callback_query.message
        run(runbot.previous_plate_callback(choice, self.context))
        self.confirm(choice.callback_query.message)
        self.assertEqual(Budget.objects.get().vehicle_id, self.correct.pk)
        self.assertEqual(Vehicle.objects.count(), 1)

    def test_borrador_ia_con_el_vehiculo_unificado_ya_elegido_pregunta_por_la_patente(self):
        BudgetDraft.objects.create(data={
            "plate": "AB123DC", "confirmed_vehicle_id": self.wrong.pk, "description": "Cambio de aceite",
            "items": [], "labor_only": True, "labor_amount": "100", "uncertainties": [],
        })
        self.unify()
        update = make_update(data="draft:continue")
        run(runbot.draft_callback(update, self.context))
        self.assertIn("AB123DC fue una patente mal cargada de AB123CD",
                      update.callback_query.message.reply_text.await_args.args[0])

    def test_presupuesto_en_curso_con_el_vehiculo_unificado_no_se_emite_sin_volver_a_elegir(self):
        key = str(uuid4())
        self.context.user_data["budget"] = {
            "confirmation_key": key, "vehicle": self.wrong, "description": "Cambio de aceite",
            "items": [], "labor_amount": "100", "labor_only": True,
        }
        self.unify()
        update = make_update(data=f"budget:confirm:{key}")
        run(runbot.budget_callback(update, self.context))
        reply = update.callback_query.edit_message_text.await_args.args[0]
        self.assertIn("No se confirmó: El vehículo AB123DC se unificó con otro", reply)
        self.assertIn("/presupuesto", reply)
        self.assertFalse(Budget.objects.exists())
