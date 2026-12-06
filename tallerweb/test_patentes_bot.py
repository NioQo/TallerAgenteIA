from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from django.test import TransactionTestCase, override_settings
from pypdf import PdfReader

from tallerweb.management.commands import runbot
from tallerweb.models import Budget, BudgetDraft, PreviousPlate, Vehicle
from tallerweb.test_repuestos_bot import ALLOWED, last_buttons, make_context, make_update, replies, run


@override_settings(TELEGRAM_ALLOWED_USER_ID=ALLOWED)
class PatentesAnterioresBotTests(TransactionTestCase):
    def setUp(self):
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        storage = override_settings(MEDIA_ROOT=media.name)
        storage.enable()
        self.addCleanup(storage.disable)
        self.vehicle = Vehicle.objects.create(
            plate="AB123CD", make="Fiat", model="Uno", customer_type="particular",
            customer_name="Ana", customer_phone="123",
        )
        PreviousPlate.objects.create(vehicle=self.vehicle, normalized_plate="AB123DC")
        self.context = make_context()
        self.context.bot.send_document = AsyncMock()

    def send(self, text):
        update = make_update(text=text)
        run(runbot.collect_vehicle_field(update, self.context))
        return update

    def button(self, message, label):
        return next(button.callback_data for button in last_buttons(message.reply_text) if button.text == label)

    def choose(self, update, label):
        choice = make_update(data=self.button(update.effective_message, label))
        choice.effective_message = choice.callback_query.message
        run(runbot.previous_plate_callback(choice, self.context))
        return choice

    def confirm(self, message):
        update = make_update(data=next(button.callback_data for button in last_buttons(message.reply_text)
                                       if button.callback_data.startswith("budget:confirm:")))
        run(runbot.budget_callback(update, self.context))
        self.assertIn("confirmada como pendiente", update.callback_query.edit_message_text.await_args.args[0])

    def test_vehiculo_pregunta_por_patente_anterior_y_recupera_el_auto_actual(self):
        run(runbot.start_vehicle(make_update(text="/vehiculo"), self.context))
        question = self.send("ab-123-dc")
        self.assertIn("AB123DC fue una patente mal cargada de AB123CD (Fiat, Uno, Ana)", replies(question)[0])
        choice = self.choose(question, "Es ese vehículo")
        self.assertIn("AB123CD", choice.callback_query.edit_message_text.await_args.args[0])
        self.assertEqual(Vehicle.objects.count(), 1)

    def test_vehiculo_al_registrar_otro_auto_libera_la_patente(self):
        run(runbot.start_vehicle(make_update(text="/vehiculo"), self.context))
        self.choose(self.send("AB123DC"), "Es otro auto")
        self.assertTrue(self.vehicle.previous_plates.exists())
        self.send("Ford")
        self.send("Ka")
        run(runbot.choose_customer_type(make_update(data="customer:particular"), self.context))
        self.send("Luis")
        self.send("456")
        for _ in range(3):
            run(runbot.skip_optional_vehicle_field(make_update(data="vehicle:skip"), self.context))
        self.assertFalse(self.vehicle.previous_plates.exists())
        self.assertEqual(Vehicle.objects.get(normalized_plate="AB123DC").customer_name, "Luis")

    def test_presupuesto_guiado_pregunta_y_permite_registrar_otro_auto(self):
        run(runbot.start_budget(make_update(text="/presupuesto"), self.context))
        self.choose(self.send("AB123DC"), "Es otro auto")
        for value in ("Ford", "Ka", "particular", "Luis", "456", "Cambio de aceite"):
            self.send(value)
        run(runbot.budget_done(make_update(text="/listo"), self.context))
        self.send("100")
        summary = make_update(data="budget:no-observation")
        run(runbot.budget_callback(summary, self.context))
        self.assertTrue(self.vehicle.previous_plates.exists())
        self.confirm(summary.callback_query.message)
        self.assertFalse(self.vehicle.previous_plates.exists())
        self.assertEqual(Budget.objects.get().vehicle.customer_name, "Luis")

    def test_borrador_guardado_con_patente_anterior_se_emite_para_el_auto_actual(self):
        BudgetDraft.objects.create(data={
            "plate": "AB123DC", "description": "Cambio de aceite", "items": [],
            "labor_only": True, "labor_amount": "100", "uncertainties": [],
        })
        update = make_update(data="draft:continue")
        run(runbot.draft_callback(update, self.context))
        question = make_update()
        question.effective_message = update.callback_query.message
        self.assertIn("¿Es ese vehículo o es otro auto?", question.effective_message.reply_text.await_args.args[0])
        choice = self.choose(question, "Es ese vehículo")
        self.confirm(choice.callback_query.message)
        self.assertEqual(Budget.objects.get().vehicle_id, self.vehicle.pk)
        self.assertEqual(Vehicle.objects.count(), 1)

    def test_ia_pregunta_antes_de_precargar_datos_y_permite_emitir_para_otro_auto(self):
        self.context.user_data["ai_budget"] = {}
        candidate = {"description": "Cambio de aceite", "items": [], "labor_only": True, "labor_amount": "100",
                     "make": "Ford", "model": "Ka", "customer_type": "particular", "customer_name": "Luis",
                     "customer_phone": "456"}
        with patch.object(runbot, "extract_budget", new=AsyncMock(return_value=candidate)):
            question = self.send("Cambio de aceite para AB 123 DC")
        self.assertIn("AB123DC fue una patente mal cargada de AB123CD", replies(question)[0])
        choice = self.choose(question, "Es otro auto")
        self.assertTrue(self.vehicle.previous_plates.exists())
        self.confirm(choice.callback_query.message)
        self.assertEqual(Budget.objects.get().vehicle.normalized_plate, "AB123DC")
        self.assertFalse(self.vehicle.previous_plates.exists())

    def test_confirmar_un_resumen_preparado_con_la_patente_anterior_usa_la_vigente(self):
        key = str(uuid4())
        self.context.user_data["budget"] = {
            "confirmation_key": key,
            "vehicle_data": {"plate": "AB123DC", "make": "Fiat", "model": "Uno", "customer_type": "particular",
                             "customer_name": "Ana", "customer_phone": "123"},
            "description": "Cambio de aceite", "items": [], "labor_amount": "100", "labor_only": True,
        }
        update = make_update(data=f"budget:confirm:{key}")
        run(runbot.budget_callback(update, self.context))
        self.assertIn("confirmada como pendiente", update.callback_query.edit_message_text.await_args.args[0])
        budget = Budget.objects.get()
        self.assertEqual(budget.vehicle_id, self.vehicle.pk)
        self.assertEqual(Vehicle.objects.count(), 1)
        with budget.pdf.open("rb") as pdf:
            text = PdfReader(pdf).pages[0].extract_text()
        self.assertIn("AB123CD", text)
        self.assertNotIn("AB123DC", text)

    def test_ia_conserva_el_vehiculo_elegido_aunque_se_reasigne_su_patente(self):
        self.context.user_data["ai_budget"] = {
            "plate": "AB123DC", "description": "Cambio de aceite", "items": [],
            "labor_only": True, "uncertainties": [],
        }
        question = make_update(text="/presupuesto")
        run(runbot.start_budget(question, self.context))
        self.choose(question, "Es ese vehículo")
        self.vehicle.plate = "AB123EF"
        self.vehicle.save(update_fields=["plate"])
        other = Vehicle.objects.create(plate="AB123CD", make="Fiat", model="Uno", customer_type="particular",
                                       customer_name="Ana", customer_phone="123")

        self.context = make_context()
        self.context.bot.send_document = AsyncMock()
        run(runbot.draft_callback(make_update(data="draft:continue"), self.context))
        run(runbot.start_budget(make_update(text="/presupuesto"), self.context))
        self.send("100")
        summary = make_update(data="budget:no-observation")
        run(runbot.budget_callback(summary, self.context))
        self.assertIn("AB123EF", summary.callback_query.message.reply_text.await_args.args[0])
        self.confirm(summary.callback_query.message)
        self.assertEqual(Budget.objects.get().vehicle_id, self.vehicle.pk)
        self.assertFalse(other.budgets.exists())

    def test_confirmacion_rechaza_una_patente_que_paso_a_ser_anterior_durante_la_carga(self):
        key = str(uuid4())
        self.context.user_data["budget"] = {
            "confirmation_key": key, "require_previous_plate_choice": True,
            "vehicle_data": {"plate": "AB123DC", "make": "Fiat", "model": "Uno", "customer_type": "particular",
                             "customer_name": "Ana", "customer_phone": "123"},
            "description": "Cambio de aceite", "items": [], "labor_amount": "100", "labor_only": True,
        }
        update = make_update(data=f"budget:confirm:{key}")
        run(runbot.budget_callback(update, self.context))
        self.assertIn("Vuelve a buscarla", update.callback_query.edit_message_text.await_args.args[0])
        self.assertFalse(Budget.objects.exists())
        self.assertTrue(self.vehicle.previous_plates.exists())

    def test_ia_reconoce_la_patente_completa_antes_que_su_prefijo(self):
        Vehicle.objects.create(plate="AB123CD-1", make="Toyota", model="Hilux", customer_type="particular",
                               customer_name="Luis", customer_phone="456")
        self.context.user_data["ai_budget"] = {}
        with patch.object(runbot, "extract_budget", new=AsyncMock(return_value={"description": "Cambiar filtro"})):
            response = self.send("Cambiar filtro a AB123CD-1")
        self.assertIn("AB123CD-1 · Toyota Hilux", replies(response)[0])
