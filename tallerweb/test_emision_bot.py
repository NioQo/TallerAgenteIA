"""Presupuestos web, ticket 01: the bot issues and corrects budgets exactly as before.

Issuing moved to a module shared with the web. These tests drive the Telegram
handlers end to end and check what the operator reads and what stays saved.
"""

from decimal import Decimal
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from django.core.files.storage import FileSystemStorage
from django.test import TransactionTestCase, override_settings

from tallerweb.management.commands import runbot
from tallerweb.models import Budget, PartCatalog, Vehicle
from tallerweb.test_repuestos_bot import ALLOWED, RBOT, last_buttons, make_context, make_update, run

NOT_REVISED = "No se creó la versión: revisa los datos y vuelve a corregirlos."


class BotIssuingTests(TransactionTestCase):
    # Budget numbers follow the last primary key, so they must restart per test.
    reset_sequences = True

    def setUp(self):
        patcher = patch(f"{RBOT}.settings.TELEGRAM_ALLOWED_USER_ID", ALLOWED)
        patcher.start()
        self.addCleanup(patcher.stop)
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        override = override_settings(MEDIA_ROOT=media.name)
        override.enable()
        self.addCleanup(override.disable)
        self.vehicle = Vehicle.objects.create(
            plate="AB-123-CD", make="Ford", model="Ranger", customer_type=Vehicle.CustomerType.PRIVATE,
            customer_name="Ana", customer_phone="555",
        )
        self.sent_pdfs = []

    # --- operator actions ---------------------------------------------------------------------------------

    def send(self, context, text):
        update = make_update(text=text)
        run(runbot.collect_budget_field(update, context))
        return update

    def press(self, context, data):
        update = make_update(data=data)
        update.effective_chat.id = 1

        async def deliver(chat_id, document, filename):
            self.sent_pdfs.append((filename, document.read()))

        context.bot.send_document = AsyncMock(side_effect=deliver)
        run(runbot.budget_callback(update, context))
        return update

    def confirm_button(self, reply_text):
        return next(button.callback_data for button in last_buttons(reply_text)
                    if button.callback_data.startswith("budget:confirm:"))

    def answer(self, update):
        return update.callback_query.edit_message_text.await_args.args[0]

    def guided_summary(self, context, plate="AB-123-CD", part="Filtro de aceite", price="15000"):
        """Run /presupuesto up to the summary and return its confirm button."""
        run(runbot.start_budget(make_update(text="/presupuesto"), context))
        self.send(context, plate)
        self.send(context, "Cambio de aceite")
        self.send(context, part)
        self.send(context, "2")
        if context.user_data["budget"].get("suggested_price") is not None:
            self.press(context, "budget:catalog:change")
        self.send(context, price)
        self.press(context, "budget:no-observation")
        run(runbot.budget_done(make_update(text="/listo"), context))
        self.send(context, "40000")
        summary = self.press(context, "budget:no-observation")
        return self.confirm_button(summary.callback_query.message.reply_text)

    def revision_summary(self, context, budget, labor="42000"):
        """Start a correction from the bot and change the labor, returning the confirm button."""
        self.press(context, f"budget:revise:{budget.pk}")
        self.press(context, "budget:labor")
        self.send(context, labor)
        summary = self.press(context, "budget:no-observation")
        return self.confirm_button(summary.callback_query.message.reply_text)

    def issue_original(self):
        context = make_context()
        self.press(context, self.guided_summary(context))
        return Budget.objects.get(number="P-000001")

    # --- new budget ---------------------------------------------------------------------------------------

    def test_guided_budget_is_issued_with_number_items_catalog_and_pdf(self):
        context = make_context()
        done = self.press(context, self.guided_summary(context))

        self.assertEqual(self.answer(done), "Presupuesto P-000001 · versión 1 confirmada como pendiente por "
                                            "ARS 70.000,00. PDF entregado por Telegram.")
        budget = Budget.objects.get()
        self.assertEqual((budget.number, budget.version, budget.status, budget.vehicle_id),
                         ("P-000001", 1, Budget.Status.PENDING, self.vehicle.pk))
        self.assertEqual((budget.description, budget.labor_amount, budget.total),
                         ("Cambio de aceite", Decimal("40000.00"), Decimal("70000.00")))
        self.assertEqual([(i.description, i.quantity, i.unit_price, i.subtotal) for i in budget.items.all()],
                         [("Filtro de aceite", 2, Decimal("15000.00"), Decimal("30000.00"))])
        self.assertEqual(PartCatalog.objects.get().suggested_unit_price, Decimal("15000.00"))
        with budget.pdf.open("rb") as stored:
            self.assertEqual(self.sent_pdfs, [("P-000001.pdf", stored.read())])
        self.assertTrue(self.sent_pdfs[0][1].startswith(b"%PDF-"))
        self.assertEqual(context.user_data, {})

    def test_issuing_updates_the_price_of_a_part_already_in_the_catalog(self):
        PartCatalog.objects.create(description="Filtro de aceite", suggested_unit_price=Decimal("12000.00"))
        context = make_context()
        self.press(context, self.guided_summary(context, part="filtro de ACEITE", price="15000"))

        part = PartCatalog.objects.get()
        self.assertEqual((part.description, part.suggested_unit_price), ("Filtro de aceite", Decimal("15000.00")))
        self.assertEqual(Budget.objects.get().items.get().description, "Filtro de aceite")

    def test_pressing_confirm_twice_issues_a_single_budget(self):
        context = make_context()
        confirm = self.guided_summary(context)
        self.press(context, confirm)
        again = self.press(context, confirm)

        self.assertEqual(self.answer(again), "Presupuesto P-000001 ya confirmado; no se creó otro.")
        self.assertEqual(Budget.objects.count(), 1)
        self.assertEqual(len(self.sent_pdfs), 1)

    def test_failed_pdf_leaves_no_vehicle_budget_or_catalog_change(self):
        PartCatalog.objects.create(description="Filtro", suggested_unit_price=Decimal("1000.00"))
        draft = {
            "confirmation_key": str(uuid4()), "items": [
                {"description": "Filtro", "quantity": 1, "unit_price": Decimal("1500.00"),
                 "subtotal": Decimal("1500.00"), "observation": ""}],
            "vehicle_data": {"plate": "ZZ-999-ZZ", "make": "Toyota", "model": "Hilux",
                             "customer_type": "particular", "customer_name": "Luis", "customer_phone": "777",
                             "color": "Roja"},
            "description": "Cambio de filtro", "labor_amount": Decimal("1000.00"), "labor_observation": "",
        }
        context = make_context(budget=draft, budget_step=None)
        summary = make_update()
        run(runbot.show_budget_summary(summary.effective_message, draft))

        with (patch.object(FileSystemStorage, "save", side_effect=OSError("disco lleno")),
              self.assertRaises(OSError)):
            self.press(context, self.confirm_button(summary.effective_message.reply_text))

        self.assertFalse(Vehicle.objects.filter(normalized_plate="ZZ999ZZ").exists())
        self.assertEqual(Budget.objects.count(), 0)
        self.assertEqual(PartCatalog.objects.get().suggested_unit_price, Decimal("1000.00"))

    # --- correction ---------------------------------------------------------------------------------------

    def test_correction_issues_a_new_version_and_keeps_the_original(self):
        original = self.issue_original()
        with original.pdf.open("rb") as stored:
            original_pdf = stored.read()
        self.sent_pdfs.clear()

        context = make_context()
        done = self.press(context, self.revision_summary(context, original))

        self.assertEqual(self.answer(done), "Presupuesto P-000002 · versión 2 confirmada como pendiente por "
                                            "ARS 72.000,00. PDF entregado por Telegram.")
        revision = Budget.objects.get(number="P-000002")
        self.assertEqual((revision.previous_version_id, revision.version, revision.status, revision.vehicle_id),
                         (original.pk, 2, Budget.Status.PENDING, self.vehicle.pk))
        self.assertEqual((revision.labor_amount, revision.total), (Decimal("42000.00"), Decimal("72000.00")))
        self.assertEqual([(i.description, i.quantity, i.unit_price) for i in revision.items.all()],
                         [("Filtro de aceite", 2, Decimal("15000.00"))])
        with revision.pdf.open("rb") as stored:
            self.assertEqual(self.sent_pdfs, [("P-000002.pdf", stored.read())])
        original.refresh_from_db()
        self.assertEqual((original.status, original.total), (Budget.Status.PENDING, Decimal("70000.00")))
        with original.pdf.open("rb") as stored:
            self.assertEqual(stored.read(), original_pdf)

    def test_correction_is_rejected_if_the_budget_was_decided_meanwhile(self):
        original = self.issue_original()
        context = make_context()
        confirm = self.revision_summary(context, original)
        Budget.objects.filter(pk=original.pk).update(status=Budget.Status.APPROVED)

        done = self.press(context, confirm)

        self.assertEqual(self.answer(done), NOT_REVISED)
        self.assertEqual(Budget.objects.count(), 1)

    def test_correction_is_rejected_if_the_budget_was_already_corrected(self):
        original = self.issue_original()
        first, second = make_context(), make_context()
        first_confirm = self.revision_summary(first, original, labor="41000")
        second_confirm = self.revision_summary(second, original, labor="43000")
        self.press(first, first_confirm)

        done = self.press(second, second_confirm)

        self.assertEqual(self.answer(done), NOT_REVISED)
        self.assertEqual(list(Budget.objects.order_by("number").values_list("number", "total")),
                         [("P-000001", Decimal("70000.00")), ("P-000002", Decimal("71000.00"))])
