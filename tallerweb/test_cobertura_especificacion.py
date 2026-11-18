"""Ticket 16: behaviours required by the spec that had no automatic test.

No test here calls the AI, Telegram or the network.
"""

import copy
from decimal import Decimal
from io import BytesIO
from tempfile import TemporaryDirectory
from unittest import expectedFailure
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from tallerweb import part_ops
from tallerweb.budget_ai import merge_correction, validate_candidate
from tallerweb.management.commands import runbot
from tallerweb.models import OBSERVATION_MAX_LENGTH, Budget, BudgetItem, PartCatalog, Vehicle
from tallerweb.pdf import budget_pdf
from tallerweb.test_repuestos_bot import (ALLOWED, RBOT, last_buttons, make_context, make_update, replies,
                                          run)

TOO_LONG = "x" * (OBSERVATION_MAX_LENGTH + 1)
UNIT_PRICE_UNCERTAINTY = "El repuesto requiere un precio unitario explícito; no se calcula desde un precio total."


def make_vehicle(**overrides):
    values = dict(plate="COB-123", make="Ford", model="Ranger", customer_type=Vehicle.CustomerType.PRIVATE,
                  customer_name="Cliente", customer_phone="555")
    values.update(overrides)
    return Vehicle.objects.create(**values)


class BotTestCase(TransactionTestCase):
    def setUp(self):
        patcher = patch(f"{RBOT}.settings.TELEGRAM_ALLOWED_USER_ID", ALLOWED)
        patcher.start()
        self.addCleanup(patcher.stop)


# --- 1. "Se agregará: color Blanca" and discard ------------------------------------------------------------


class OptionalDataSummaryTests(BotTestCase):
    def setUp(self):
        super().setUp()
        self.vehicle = make_vehicle()
        self.media = TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        override = override_settings(MEDIA_ROOT=self.media.name)
        override.enable()
        self.addCleanup(override.disable)

    def guided_context(self):
        draft = {"vehicle": self.vehicle, "description": "Trabajo", "labor_amount": Decimal("100"),
                 "items": [], "labor_only": True, "optional_vehicle_updates": {"color": "Blanca"},
                 "confirmation_key": str(uuid4())}
        return make_context(budget=draft, budget_step=None), draft

    def summary(self, context, draft):
        update = make_update()
        run(runbot.show_budget_summary(update.effective_message, draft))
        return update

    def color(self):
        return Vehicle.objects.get(pk=self.vehicle.pk).color

    def press(self, context, data):
        update = make_update(data=data)
        update.effective_chat.id = 1
        context.bot.send_document = AsyncMock()
        run(runbot.budget_callback(update, context))
        return update

    def test_summary_announces_the_color_that_will_be_added_and_saves_nothing_yet(self):
        context, draft = self.guided_context()
        text = replies(self.summary(context, draft))[0]
        self.assertIn("Se agregará: color Blanca", text)
        self.assertFalse(self.color())

    def test_confirming_saves_the_color(self):
        context, draft = self.guided_context()
        update = self.summary(context, draft)
        confirm = next(b.callback_data for b in last_buttons(update.effective_message.reply_text)
                       if b.callback_data.startswith("budget:confirm:"))
        self.press(context, confirm)
        self.assertEqual(Budget.objects.count(), 1)
        self.assertEqual(self.color(), "Blanca")

    def test_cancel_button_does_not_modify_the_vehicle(self):
        context, draft = self.guided_context()
        self.summary(context, draft)
        self.press(context, "budget:cancel")
        self.assertFalse(self.color())
        self.assertEqual(Budget.objects.count(), 0)

    def test_cancel_command_does_not_modify_the_vehicle(self):
        context, draft = self.guided_context()
        self.summary(context, draft)
        run(runbot.cancel_budget(make_update(), context))
        self.assertEqual(context.user_data, {})
        self.assertFalse(self.color())
        self.assertEqual(Budget.objects.count(), 0)

    def test_discarding_the_ai_draft_does_not_modify_the_vehicle(self):
        context = make_context(ai_budget={"plate": self.vehicle.plate, "color": "Blanca", "items": [],
                                          "uncertainties": []})
        update = make_update(data="draft:discard")
        with patch(f"{RBOT}.delete_active_draft", new=AsyncMock()) as delete:
            run(runbot.draft_callback(update, context))
        delete.assert_awaited_once()
        self.assertNotIn("ai_budget", context.user_data)
        self.assertFalse(self.color())
        self.assertEqual(Budget.objects.count(), 0)


# --- 2. Ambiguous unit/total price -------------------------------------------------------------------------


class AmbiguousPriceTests(TestCase):
    def candidate(self, **item):
        base = {"description": "Discos", "quantity": None, "unit_price": None, "total_price": None,
                "observation": None}
        base.update(item)
        return {"items": [base], "uncertainties": []}

    def test_quantity_greater_than_one_with_only_a_total_is_not_computed(self):
        # "dos discos por 100 mil"
        checked = validate_candidate(self.candidate(quantity=2, total_price=100000))
        item = checked["items"][0]
        self.assertIsNone(item["unit_price"])
        self.assertEqual(item["total_price"], Decimal("100000"))
        self.assertIn(UNIT_PRICE_UNCERTAINTY, checked["uncertainties"])

    def test_the_question_survives_a_correction_that_does_not_clarify(self):
        previous = validate_candidate(self.candidate(quantity=2, total_price=100000))
        merged = merge_correction(previous, {"items": [], "uncertainties": []})
        self.assertIsNone(merged["items"][0]["unit_price"])
        self.assertIn(UNIT_PRICE_UNCERTAINTY, merged["uncertainties"])

    def test_the_draft_is_not_complete_while_the_price_is_ambiguous(self):
        draft = validate_candidate({
            **self.candidate(quantity=2, total_price=100000),
            "plate": "COB-123", "make": "Ford", "model": "Ranger", "customer_type": "particular",
            "customer_name": "Cliente", "customer_phone": "555", "description": "Frenos",
            "labor_amount": 1000,
        })
        self.assertFalse(run(runbot.ai_budget_is_complete(draft)))

    def test_stating_the_unit_price_resolves_the_question(self):
        previous = validate_candidate(self.candidate(quantity=2, total_price=100000))
        merged = merge_correction(previous, validate_candidate(
            self.candidate(quantity=None, unit_price=50000), default_quantity=False))
        self.assertEqual(merged["items"][0]["quantity"], 2)
        self.assertEqual(merged["items"][0]["unit_price"], Decimal("50000"))
        self.assertNotIn(UNIT_PRICE_UNCERTAINTY, merged["uncertainties"])

    def test_a_missing_quantity_with_a_unit_price_is_one(self):
        checked = validate_candidate(self.candidate(unit_price=50000))
        self.assertEqual(checked["items"][0]["quantity"], 1)
        merged = merge_correction({"items": [], "uncertainties": []},
                                  validate_candidate(self.candidate(unit_price=50000), default_quantity=False))
        self.assertEqual(merged["items"][0]["quantity"], 1)

    def test_a_missing_quantity_without_unit_price_stays_unresolved(self):
        checked = validate_candidate(self.candidate(total_price=100000))
        self.assertIsNone(checked["items"][0]["quantity"])
        self.assertIn(UNIT_PRICE_UNCERTAINTY, checked["uncertainties"])

    def test_confirmation_refuses_an_item_without_unit_price(self):
        vehicle = make_vehicle()
        draft = {"vehicle": vehicle, "description": "Frenos", "labor_amount": Decimal("0"),
                 "items": [{"description": "Discos", "quantity": 2, "unit_price": None}],
                 "ai_source_draft": {"items": [{"description": "Discos", "quantity": 2, "unit_price": None}],
                                     "uncertainties": []}}
        with self.assertRaises(ValueError):
            runbot.validate_budget_data(draft)


# --- 3. Unreadable signature -------------------------------------------------------------------------------


class UnreadableSignatureTests(TestCase):
    def setUp(self):
        vehicle = make_vehicle(plate="FIR-123")
        self.budget = Budget.objects.create(vehicle=vehicle, number="P-FIRMA", description="Revisión",
                                            labor_amount=Decimal("500"), total=Decimal("500"))

    def render(self, content):
        from pypdf import PdfReader
        with TemporaryDirectory() as temp_dir:
            path = f"{temp_dir}/firma.png"
            with open(path, "wb") as handle:
                handle.write(content)
            with patch.dict("os.environ", {"TALLER_SIGNATURE_PATH": path}):
                pdf = budget_pdf(self.budget)
        return PdfReader(BytesIO(pdf))

    def test_corrupt_empty_or_non_image_files_leave_a_line_to_sign(self):
        for label, content in (("vacío", b""), ("corrupto", b"\x89PNG\r\n\x1a\n" + b"\x00" * 20),
                               ("texto", b"esto no es una imagen")):
            with self.subTest(label):
                rendered = self.render(content)
                text = "\n".join(page.extract_text() or "" for page in rendered.pages)
                self.assertIn("Firma", text)
                self.assertIn("P-FIRMA", text)
                self.assertFalse(rendered.pages[0].images)

    def test_a_directory_instead_of_a_file_also_leaves_a_line_to_sign(self):
        from pypdf import PdfReader
        with TemporaryDirectory() as temp_dir, patch.dict("os.environ", {"TALLER_SIGNATURE_PATH": temp_dir}):
            rendered = PdfReader(BytesIO(budget_pdf(self.budget)))
        self.assertIn("Firma", rendered.pages[0].extract_text())
        self.assertFalse(rendered.pages[0].images)


# --- 4. Deleted part ---------------------------------------------------------------------------------------


class DeletedPartTests(BotTestCase):
    def setUp(self):
        super().setUp()
        self.media = TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        override = override_settings(MEDIA_ROOT=self.media.name)
        override.enable()
        self.addCleanup(override.disable)
        self.admin = get_user_model().objects.create_user(username="admin", password="Strong-password-92")
        self.client.force_login(self.admin)
        self.vehicle = make_vehicle(plate="ELI-123")
        self.part = PartCatalog.objects.create(description="Kit de embrague", suggested_unit_price=Decimal("1387000"))
        self.budget = run(runbot.save_budget({
            "confirmation_key": uuid4(), "vehicle": self.vehicle, "description": "Embrague",
            "labor_amount": Decimal("1000"),
            "items": [{"description": "Kit de embrague", "quantity": 1, "unit_price": Decimal("1387000"),
                       "observation": ""}],
        }))
        self.pdf_before = self.budget.pdf.read()
        self.budget.pdf.close()
        self.client.post(reverse("part_delete", args=[self.part.pk]))

    def test_the_part_is_gone_from_the_catalog(self):
        self.assertFalse(PartCatalog.objects.filter(pk=self.part.pk).exists())

    def test_the_bot_no_longer_answers_or_offers_it(self):
        update = make_update()
        run(runbot.process_part_request(update.effective_message, make_context(), "query", "kit de embrague", None))
        reply = replies(update)[0]
        self.assertIn("No encuentro", reply)
        self.assertNotIn("1.387.000", reply)
        self.assertFalse(update.effective_message.reply_text.await_args.kwargs.get("reply_markup"))

    def test_changing_the_price_does_not_resurrect_it_as_a_match(self):
        update = make_update()
        context = make_context()
        run(runbot.process_part_request(update.effective_message, context, "price", "kit de embrague",
                                        Decimal("1500000")))
        self.assertFalse(PartCatalog.objects.filter(description__icontains="embrague").exists())
        # With no catalog match the bot may only propose creating it, never changing a deleted one.
        self.assertEqual(context.user_data["part_op"]["candidates"], [])

    def test_the_ai_draft_receives_no_historical_suggestion_for_it(self):
        draft = {"items": [{"description": "Kit de embrague", "quantity": 1, "unit_price": Decimal("1")}]}
        self.assertEqual(run(runbot.find_ai_catalog_reviews(draft)), [])
        self.assertIsNone(run(runbot.find_catalog_part("Kit de embrague")))

    def test_existing_budgets_and_pdfs_do_not_change(self):
        self.budget.refresh_from_db()
        item = BudgetItem.objects.get(budget=self.budget)
        self.assertEqual((item.description, item.unit_price), ("Kit de embrague", Decimal("1387000.00")))
        self.assertEqual(self.budget.total, Decimal("1388000.00"))
        with self.budget.pdf.open("rb") as handle:
            self.assertEqual(handle.read(), self.pdf_before)


# --- 5. Observation too long in the guided flow ------------------------------------------------------------


class LongObservationGuidedFlowTests(BotTestCase):
    def send(self, context, text):
        update = make_update(text=text)
        run(runbot.collect_budget_field(update, context))
        return update

    def test_part_observation_is_rejected_without_truncating(self):
        draft = {"items": [], "pending_item": "Filtro", "pending_quantity": 1, "pending_price": Decimal("10")}
        context = make_context(budget=draft, budget_step=runbot.BUDGET_ITEM_OBSERVATION)
        update = self.send(context, TOO_LONG)
        reply = replies(update)[0]
        self.assertIn(str(OBSERVATION_MAX_LENGTH), reply)
        self.assertIn("No se guardó", reply)
        self.assertEqual(draft["items"], [])
        self.assertEqual(context.user_data["budget_step"], runbot.BUDGET_ITEM_OBSERVATION)
        self.assertNotIn("pending_observation", draft)

    def test_part_observation_at_the_limit_is_accepted_whole(self):
        draft = {"items": [], "pending_item": "Filtro", "pending_quantity": 1, "pending_price": Decimal("10")}
        context = make_context(budget=draft, budget_step=runbot.BUDGET_ITEM_OBSERVATION)
        self.send(context, "x" * OBSERVATION_MAX_LENGTH)
        self.assertEqual(draft["items"][0]["observation"], "x" * OBSERVATION_MAX_LENGTH)

    def test_labor_observation_is_rejected_without_truncating(self):
        draft = {"items": [], "labor_only": True, "description": "Trabajo", "labor_amount": Decimal("100")}
        context = make_context(budget=draft, budget_step=runbot.BUDGET_LABOR_OBSERVATION)
        update = self.send(context, TOO_LONG)
        reply = replies(update)[0]
        self.assertIn(str(OBSERVATION_MAX_LENGTH), reply)
        self.assertIn("No se guardó", reply)
        self.assertNotIn("labor_observation", draft)
        self.assertEqual(context.user_data["budget_step"], runbot.BUDGET_LABOR_OBSERVATION)

    def test_confirmation_also_refuses_an_observation_that_is_too_long(self):
        vehicle = make_vehicle(plate="LAR-123")
        base = {"vehicle": vehicle, "description": "Trabajo", "labor_amount": Decimal("1"), "items": [
            {"description": "Filtro", "quantity": 1, "unit_price": Decimal("10"), "observation": "ok"}]}
        for label, data in (("repuesto", {**copy.deepcopy(base), "items": [
                {"description": "Filtro", "quantity": 1, "unit_price": Decimal("10"), "observation": TOO_LONG}]}),
                            ("mano de obra", {**base, "labor_observation": TOO_LONG})):
            with self.subTest(label), self.assertRaises(ValueError):
                runbot.validate_budget_data(data)


# --- 6. AI down on a parts message -------------------------------------------------------------------------


class AIDownOnPartsMessageTests(BotTestCase):
    def fail_with(self, text, context):
        update = make_update(text=text)
        with (patch(f"{RBOT}.extract_budget", new=AsyncMock(side_effect=RuntimeError("sin IA"))),
              patch(f"{RBOT}.save_active_draft", new=AsyncMock()) as save):
            run(runbot.collect_ai_budget(update, context))
        return update, save

    def test_the_draft_and_the_catalog_are_untouched(self):
        part = PartCatalog.objects.create(description="Kit de embrague", suggested_unit_price=Decimal("1387000"))
        draft = {"items": [{"description": "Filtro", "quantity": 1, "unit_price": Decimal("10"),
                            "total_price": None, "observation": None}], "uncertainties": []}
        context = make_context(ai_budget=copy.deepcopy(draft))
        update, save = self.fail_with("poné el kit de embrague en 1450000", context)
        self.assertEqual(len(replies(update)), 1)
        self.assertEqual(context.user_data["ai_budget"], draft)
        save.assert_not_awaited()
        part.refresh_from_db()
        self.assertEqual(part.suggested_unit_price, Decimal("1387000.00"))
        self.assertNotIn("part_op", context.user_data)
        self.assertEqual(PartCatalog.objects.count(), 1)

    @expectedFailure  # Ticket 18: the reply does not mention /repuesto.
    def test_the_reply_points_to_repuesto_to_continue_without_ai(self):
        context = make_context(ai_budget={"items": [], "uncertainties": []})
        update, _ = self.fail_with("poné el kit de embrague en 1450000", context)
        self.assertIn("/repuesto", replies(update)[0])

    def test_repuesto_works_without_ai_and_keeps_the_open_draft(self):
        draft = {"items": [], "uncertainties": [], "plate": "COB-123"}
        context = make_context(ai_budget=draft)
        update = make_update()
        run(runbot.start_part(update, context))
        self.assertEqual(context.user_data["ai_budget"], draft)
        self.assertTrue(last_buttons(update.effective_message.reply_text))


# --- 7. Repeated part creation -----------------------------------------------------------------------------


class RepeatedPartCreationTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user(username="admin", password="Strong-password-92"))

    def test_posting_the_same_part_repeatedly_creates_one(self):
        for name in ("Bomba de agua", "bomba de agua", "BÓMBA  DE AGUA"):
            self.client.post(reverse("part_create"), {"name": name, "price": "85000"})
        self.assertEqual(PartCatalog.objects.count(), 1)
        self.assertEqual(PartCatalog.objects.get().description, "Bomba de agua")

    def test_repeated_creation_from_the_service_layer_creates_one(self):
        results = [part_ops.create_part("Bujía", "10") for _ in range(3)]
        self.assertEqual([created for _, created in results], [True, False, False])
        self.assertEqual(PartCatalog.objects.count(), 1)
