"""Ticket 05: consult, create and change catalog part prices from Telegram."""

import asyncio
from decimal import Decimal
from unittest.mock import AsyncMock, Mock, patch

from django.db import IntegrityError
from django.test import TestCase, TransactionTestCase

from tallerweb import part_ops
from tallerweb.management.commands import runbot
from tallerweb.models import Budget, BudgetDraft, PartCatalog, Vehicle

ALLOWED = "123456"
RBOT = "tallerweb.management.commands.runbot"


def make_context(**user_data):
    context = Mock()
    context.user_data = dict(user_data)
    return context


def make_update(text=None, data=None, user_id=int(ALLOWED)):
    update = Mock()
    update.effective_user.id = user_id
    update.effective_message.text = text
    update.effective_message.reply_text = AsyncMock()
    if data is not None:
        update.callback_query.data = data
        update.callback_query.answer = AsyncMock()
        update.callback_query.edit_message_text = AsyncMock()
        update.callback_query.message.reply_text = AsyncMock()
    return update


def replies(update):
    return [call.args[0] for call in update.effective_message.reply_text.await_args_list]


def last_buttons(reply_text):
    markup = reply_text.await_args.kwargs["reply_markup"]
    return [button for row in markup.inline_keyboard for button in row]


def run(coro):
    return asyncio.run(coro)


class PartOpsTests(TestCase):
    def test_names_compare_without_case_accents_or_extra_spaces(self):
        PartCatalog.objects.create(description="Émbolo  Grande", suggested_unit_price=Decimal("10"))
        exact, similar = part_ops.find_matches("embolo grande")
        self.assertEqual([part.description for part in exact], ["Émbolo  Grande"])
        self.assertEqual(similar, [])

    def test_similar_names_are_found_but_unrelated_are_not(self):
        PartCatalog.objects.create(description="Kit de embrague Luk / SKF", suggested_unit_price=Decimal("1"))
        PartCatalog.objects.create(description="Bomba de agua", suggested_unit_price=Decimal("1"))
        exact, similar = part_ops.find_matches("kit de embrague")
        self.assertEqual(exact, [])
        self.assertEqual([part.description for part in similar], ["Kit de embrague Luk / SKF"])

    def test_create_part_never_duplicates_a_name_ignoring_case(self):
        part_ops.create_part("Bomba de agua", "85000")
        part, created = part_ops.create_part("BOMBA DE AGUA", "90000")
        self.assertFalse(created)
        self.assertEqual(PartCatalog.objects.count(), 1)
        self.assertEqual(part.suggested_unit_price, Decimal("85000.00"))

    def test_create_part_handles_a_duplicate_insert_race(self):
        existing = PartCatalog.objects.create(description="Bujía", suggested_unit_price=Decimal("10"))
        with patch.object(PartCatalog.objects, "create", side_effect=IntegrityError):
            part, created = part_ops.create_part("Bujia", "20")
        self.assertFalse(created)
        self.assertEqual(part.pk, existing.pk)
        self.assertEqual(PartCatalog.objects.count(), 1)

    def test_price_validation_rejects_negative_decimals_and_range(self):
        for bad in ("-1", "1.234", "abc", "10000000000", "nan"):
            with self.assertRaises(ValueError):
                part_ops.clean_price(bad)
        self.assertEqual(part_ops.clean_price(1450000.0), Decimal("1450000.00"))

    def test_catalog_and_persisted_draft_updates_roll_back_together(self):
        part = PartCatalog.objects.create(description="Kit", suggested_unit_price=Decimal("10"))
        BudgetDraft.objects.create(slot="authorized", data={"items": []})
        with patch.object(BudgetDraft.objects, "update_or_create", side_effect=RuntimeError("write failed")):
            with self.assertRaises(RuntimeError):
                part_ops.apply_price_change(
                    part.pk, Decimal("10"), Decimal("20"), update_catalog=True,
                    draft_data={"items": [{"unit_price": "20"}]},
                )
        part.refresh_from_db()
        self.assertEqual(part.suggested_unit_price, Decimal("10"))
        self.assertEqual(BudgetDraft.objects.get().data, {"items": []})


class NaturalLanguageGapsTests(TransactionTestCase):
    """Gaps found when stress-testing the bot in the notebook with real messages."""

    def setUp(self):
        patcher = patch(f"{RBOT}.settings.TELEGRAM_ALLOWED_USER_ID", ALLOWED)
        patcher.start()
        self.addCleanup(patcher.stop)

    def send(self, text, candidate, context):
        update = make_update(text=text)
        with (patch(f"{RBOT}.extract_budget", new=AsyncMock(return_value=candidate)),
              patch(f"{RBOT}.save_active_draft", new=AsyncMock()),
              patch(f"{RBOT}.start_budget", new=AsyncMock())):
            run(runbot.collect_ai_budget(update, context))
        return update

    def test_registered_plate_in_the_text_is_used_when_the_ai_misses_it(self):
        Vehicle.objects.create(plate="TEST123", make="Ford", model="Ranger",
                               customer_type=Vehicle.CustomerType.PRIVATE,
                               customer_name="Prueba", customer_phone="555")
        candidate = {"plate": None, "description": "TEST123", "uncertainties": [], "intent": "presupuesto",
                     "part_name": None, "part_price": None,
                     "items": [{"description": "cambio de filtro", "quantity": None,
                                "unit_price": Decimal("12000"), "total_price": None}],
                     "labor_amount": Decimal("50000")}
        context = make_context(ai_budget={})
        self.send("presupuesto TEST123 cambio de filtro 12000, mano de obra 50000", candidate, context)
        draft = context.user_data["ai_budget"]
        self.assertEqual(draft["plate"], "TEST123")
        self.assertNotEqual(draft.get("description"), "TEST123")

    def test_a_word_that_is_not_a_registered_plate_is_not_taken_as_one(self):
        Vehicle.objects.create(plate="TEST123", make="Ford", model="Ranger",
                               customer_type=Vehicle.CustomerType.PRIVATE,
                               customer_name="Prueba", customer_phone="555")
        candidate = {"plate": None, "description": "cambio de filtro", "uncertainties": [],
                     "intent": "presupuesto", "part_name": None, "part_price": None,
                     "items": [], "labor_amount": Decimal("50000")}
        context = make_context(ai_budget={})
        self.send("presupuesto cambio de filtro, mano de obra 50000", candidate, context)
        self.assertIsNone(context.user_data["ai_budget"].get("plate"))

    def test_price_the_ai_could_not_read_is_explained_instead_of_asked_again_blindly(self):
        candidate = {"items": [], "uncertainties": [], "intent": "cambiar_precio",
                     "part_name": "filtro de aceite de prueba", "part_price": None}
        for text in ("poné el filtro de aceite de prueba en -500", "filtro de aceite de prueba 0"):
            update = self.send(text, dict(candidate), make_context(ai_budget={}))
            reply = replies(update)[0]
            self.assertIn("mayor que cero", reply)
            self.assertIn("precio unitario", reply)

    def test_missing_price_without_any_number_keeps_the_plain_question(self):
        candidate = {"items": [], "uncertainties": [], "intent": "cambiar_precio",
                     "part_name": "filtro de aceite de prueba", "part_price": None}
        update = self.send("cambiá el precio del filtro de aceite de prueba", candidate, make_context(ai_budget={}))
        self.assertNotIn("mayor que cero", replies(update)[0])


class PartBotTests(TransactionTestCase):
    def setUp(self):
        patcher = patch(f"{RBOT}.settings.TELEGRAM_ALLOWED_USER_ID", ALLOWED)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.kit = PartCatalog.objects.create(description="Kit de embrague", suggested_unit_price=Decimal("1387000"))

    def request(self, context, kind, name, price=None):
        update = make_update()
        run(runbot.process_part_request(update.effective_message, context, kind, name, price))
        return update

    def press(self, context, data):
        update = make_update(data=data)
        run(runbot.part_callback(update, context))
        return update

    def confirm_key(self, update):
        return next(b.callback_data for b in last_buttons(update.effective_message.reply_text)
                    if b.callback_data.startswith("part:confirm:"))

    def test_query_answers_price_and_date_without_changing_anything(self):
        update = self.request(make_context(), "query", "kit de EMBRAGUE")
        text = replies(update)[0]
        self.assertIn("ARS 1.387.000,00", text)
        self.assertIn("referencia histórica", text)
        self.assertIn(self.kit.updated_at.astimezone().strftime("%d/%m/%Y"), text)
        self.kit.refresh_from_db()
        self.assertEqual(self.kit.suggested_unit_price, Decimal("1387000.00"))

    def test_equivalent_duplicate_catalog_entries_are_offered_as_a_choice(self):
        second = PartCatalog.objects.create(description="KÍT  de embrague", suggested_unit_price=Decimal("20"))
        for kind, price in (("query", None), ("price", Decimal("30")), ("create", Decimal("30"))):
            with self.subTest(kind=kind):
                update = self.request(make_context(), kind, "kit de embrague", price)
                buttons = last_buttons(update.effective_message.reply_text)
                self.assertEqual([button.text for button in buttons], ["Kit de embrague", second.description, "Cancelar"])

    def test_budget_confirmation_updates_catalog_equivalent_without_creating_duplicate(self):
        PartCatalog.objects.create(description="Bujía", suggested_unit_price=Decimal("10"))
        runbot.update_catalog_prices([{"description": "Bujia", "unit_price": Decimal("25")}])
        self.assertEqual(PartCatalog.objects.count(), 2)
        self.assertEqual(PartCatalog.objects.get(description="Bujía").suggested_unit_price, Decimal("25"))

    def test_query_for_unknown_part_says_so(self):
        update = self.request(make_context(), "query", "bomba de agua")
        self.assertIn("No encuentro", replies(update)[0])

    def test_change_price_needs_confirmation_and_is_idempotent(self):
        context = make_context()
        update = self.request(context, "price", "Kit de embrague", Decimal("1450000"))
        summary = replies(update)[0]
        self.assertIn("Kit de embrague: ARS 1.387.000,00 → ARS 1.450.000,00", summary)
        self.kit.refresh_from_db()
        self.assertEqual(self.kit.suggested_unit_price, Decimal("1387000.00"))
        data = self.confirm_key(update)

        self.press(context, data)
        self.kit.refresh_from_db()
        self.assertEqual(self.kit.suggested_unit_price, Decimal("1450000.00"))

        PartCatalog.objects.filter(pk=self.kit.pk).update(suggested_unit_price=Decimal("5"))
        stale = self.press(context, data)  # repeated tap must not apply again
        self.kit.refresh_from_db()
        self.assertEqual(self.kit.suggested_unit_price, Decimal("5.00"))
        self.assertIn("ya no está disponible", stale.callback_query.edit_message_text.await_args.args[0])

    def test_stale_confirmation_cannot_overwrite_a_newer_catalog_price(self):
        context = make_context()
        update = self.request(context, "price", "Kit de embrague", Decimal("1450000"))
        confirm = self.confirm_key(update)
        PartCatalog.objects.filter(pk=self.kit.pk).update(suggested_unit_price=Decimal("1490000"))
        stale = self.press(context, confirm)
        self.kit.refresh_from_db()
        self.assertEqual(self.kit.suggested_unit_price, Decimal("1490000.00"))
        self.assertIn("cambió desde el resumen", stale.callback_query.edit_message_text.await_args.args[0])

    def test_cancel_changes_nothing(self):
        context = make_context()
        update = self.request(context, "price", "Kit de embrague", Decimal("1450000"))
        cancel = next(b.callback_data for b in last_buttons(update.effective_message.reply_text)
                      if b.callback_data.startswith("part:cancel:"))
        self.press(context, cancel)
        self.kit.refresh_from_db()
        self.assertEqual(self.kit.suggested_unit_price, Decimal("1387000.00"))
        self.assertNotIn("part_op", context.user_data)

    def test_concurrent_confirmation_callbacks_claim_operation_once(self):
        context = make_context()
        update = self.request(context, "price", "Kit de embrague", Decimal("1450000"))
        confirm = self.confirm_key(update)
        original = runbot.apply_part_price_change

        async def tap():
            return await self.press_async(context, confirm)

        async def taps():
            return await asyncio.gather(tap(), tap())

        with patch(f"{RBOT}.apply_part_price_change", new=AsyncMock(wraps=original)) as apply:
            run(taps())
        apply.assert_awaited_once()
        self.kit.refresh_from_db()
        self.assertEqual(self.kit.suggested_unit_price, Decimal("1450000.00"))

    async def press_async(self, context, data):
        update = make_update(data=data)
        await runbot.part_callback(update, context)
        return update

    def test_create_part_after_confirmation_without_duplicates(self):
        context = make_context()
        update = self.request(context, "create", "Bomba de agua", Decimal("85000"))
        self.assertIn("Nuevo repuesto: Bomba de agua: ARS 85.000,00", replies(update)[0])
        self.assertFalse(PartCatalog.objects.filter(description="Bomba de agua").exists())
        data = self.confirm_key(update)
        self.press(context, data)
        self.press(context, data)
        self.assertEqual(PartCatalog.objects.filter(description="Bomba de agua").count(), 1)

    def test_concurrent_duplicate_create_returns_clear_message_to_operator(self):
        context = make_context()
        update = self.request(context, "create", "Bomba de agua", Decimal("85000"))
        confirm = self.confirm_key(update)
        concurrent = PartCatalog.objects.create(description="Bomba de agua", suggested_unit_price=Decimal("85000"))
        with (patch.object(part_ops, "find_matches", side_effect=[([], []), ([concurrent], [])]),
              patch.object(PartCatalog.objects, "create", side_effect=IntegrityError("duplicate"))):
            result = self.press(context, confirm)

        self.assertIn("ya existe en el catálogo", result.callback_query.edit_message_text.await_args.args[0])
        self.assertEqual(PartCatalog.objects.filter(description="Bomba de agua").count(), 1)

    def test_create_with_existing_name_asks_instead_of_duplicating(self):
        context = make_context()
        update = self.request(context, "create", "KIT DE EMBRAGUE", Decimal("1"))
        buttons = last_buttons(update.effective_message.reply_text)
        self.assertEqual([b.text for b in buttons], ["Kit de embrague", "Cancelar"])
        self.press(context, buttons[0].callback_data)
        self.assertEqual(PartCatalog.objects.count(), 1)

    def test_similar_name_offers_choice_or_new_and_never_picks_silently(self):
        PartCatalog.objects.create(description="Kit de embrague Luk / SKF", suggested_unit_price=Decimal("2"))
        context = make_context()
        update = self.request(context, "create", "kit embrague", Decimal("3"))
        buttons = last_buttons(update.effective_message.reply_text)
        self.assertIn("Es uno nuevo", [b.text for b in buttons])
        self.assertEqual(PartCatalog.objects.count(), 2)
        new = next(b for b in buttons if b.text == "Es uno nuevo")
        picked = self.press(context, new.callback_data)
        confirm = next(b.callback_data for b in last_buttons(picked.callback_query.message.reply_text)
                       if b.callback_data.startswith("part:confirm:"))
        self.press(context, confirm)
        self.assertTrue(PartCatalog.objects.filter(description="kit embrague").exists())

    def test_selection_button_is_stale_after_selection_advances_to_confirmation(self):
        PartCatalog.objects.create(description="Kit de embrague Luk / SKF", suggested_unit_price=Decimal("2"))
        context = make_context()
        update = self.request(context, "create", "kit embrague", Decimal("3"))
        old_pick = last_buttons(update.effective_message.reply_text)[0].callback_data
        picked = self.press(context, old_pick)
        confirmation = next(b.callback_data for b in last_buttons(picked.callback_query.message.reply_text)
                            if b.callback_data.startswith("part:confirm:"))
        stale = self.press(context, old_pick)
        self.assertIn("no está disponible", stale.callback_query.edit_message_text.await_args.args[0])
        self.press(context, confirmation)
        self.assertEqual(PartCatalog.objects.filter(description="Kit de embrague Luk / SKF").count(), 1)

    def test_similar_price_change_can_pick_an_existing_part(self):
        context = make_context()
        update = self.request(context, "price", "embrague kit", Decimal("9"))
        pick = last_buttons(update.effective_message.reply_text)[0]
        picked = self.press(context, pick.callback_data)
        self.assertIn("ARS 1.387.000,00 → ARS 9,00", picked.callback_query.message.reply_text.await_args.args[0])

    def test_unknown_part_price_change_offers_to_create_it(self):
        update = self.request(make_context(), "price", "Disco de freno", Decimal("100"))
        self.assertIn("Nuevo repuesto: Disco de freno", replies(update)[0])

    def test_missing_or_invalid_price_is_asked_not_guessed(self):
        self.assertIn("precio", replies(self.request(make_context(), "price", "Kit de embrague"))[0])
        self.assertIn("no negativo", replies(self.request(make_context(), "price", "Kit de embrague", "-5"))[0])

    def test_unclear_intent_asks_the_operator(self):
        update = make_update()
        run(runbot.handle_part_intent(update.effective_message, make_context(),
                                      {"intent": "poco_claro", "part_name": None, "part_price": None}))
        self.assertIn("No me quedó claro", replies(update)[0])

    # --- open budget draft -------------------------------------------------

    def open_draft(self):
        return {"plate": "AA123BB", "description": "Embrague", "labor_only": False, "uncertainties": [],
                "items": [{"description": "Kit de embrague", "quantity": 2,
                           "unit_price": Decimal("1387000"), "total_price": None}]}

    def scope_request(self):
        context = make_context(ai_budget=self.open_draft())
        update = self.request(context, "price", "Kit de embrague", Decimal("1450000"))
        scopes = [b.callback_data for b in last_buttons(update.effective_message.reply_text)]
        self.assertEqual([c.rsplit(":", 1)[1] for c in scopes], ["catalog", "budget", "both", ] + [scopes[-1].rsplit(":", 1)[1]])
        return context, scopes

    def apply_scope(self, index):
        context, scopes = self.scope_request()
        picked = self.press(context, scopes[index])
        confirm = next(b.callback_data for b in last_buttons(picked.callback_query.message.reply_text)
                       if b.callback_data.startswith("part:confirm:"))
        with patch(f"{RBOT}.show_ai_budget_draft", new=AsyncMock()) as shown:
            self.press(context, confirm)
        return context, shown

    def draft_price(self, context):
        return context.user_data["ai_budget"]["items"][0]["unit_price"]

    def test_open_draft_catalog_only_leaves_draft_untouched(self):
        context, shown = self.apply_scope(0)
        self.kit.refresh_from_db()
        self.assertEqual(self.kit.suggested_unit_price, Decimal("1450000.00"))
        self.assertEqual(self.draft_price(context), Decimal("1387000"))
        shown.assert_not_awaited()
        self.assertFalse(BudgetDraft.objects.exists())

    def test_open_draft_budget_only_fixes_row_and_refreshes_summary(self):
        context, shown = self.apply_scope(1)
        self.kit.refresh_from_db()
        self.assertEqual(self.kit.suggested_unit_price, Decimal("1387000.00"))
        self.assertEqual(self.draft_price(context), Decimal("1450000.00"))
        shown.assert_awaited_once()
        self.assertEqual(BudgetDraft.objects.get().data["items"][0]["unit_price"], "1450000.00")

    def test_open_draft_both_applies_both_and_draft_stays_recoverable(self):
        context, shown = self.apply_scope(2)
        self.kit.refresh_from_db()
        self.assertEqual(self.kit.suggested_unit_price, Decimal("1450000.00"))
        self.assertEqual(self.draft_price(context), Decimal("1450000.00"))
        shown.assert_awaited_once()
        recovered = run(runbot.get_active_draft())
        self.assertEqual(recovered["items"][0]["quantity"], 2)
        self.assertEqual(Budget.objects.count(), 0)

    def test_old_scope_button_is_stale_after_scope_summary(self):
        context, scopes = self.scope_request()
        picked = self.press(context, scopes[0])
        confirmation = next(b.callback_data for b in last_buttons(picked.callback_query.message.reply_text)
                            if b.callback_data.startswith("part:confirm:"))
        stale = self.press(context, scopes[1])
        self.assertIn("no está disponible", stale.callback_query.edit_message_text.await_args.args[0])
        self.press(context, confirmation)
        self.kit.refresh_from_db()
        self.assertEqual(self.kit.suggested_unit_price, Decimal("1450000.00"))
        self.assertEqual(self.draft_price(context), Decimal("1387000"))

    def test_guided_budget_draft_is_preserved_and_refreshed(self):
        guided = {
            "vehicle": Mock(plate="AA123BB"), "description": "Embrague",
            "labor_amount": Decimal("500"), "items": [
                {"description": "Kit de embrague", "quantity": 2,
                 "unit_price": Decimal("1387000"), "subtotal": Decimal("2774000")}
            ], "confirmation_key": "old-key",
        }
        context = make_context(budget=guided, budget_step=runbot.BUDGET_ITEM_NAME)
        run(runbot.start_part(make_update(), context))
        self.assertIs(context.user_data["budget"], guided)
        update = self.request(context, "price", "Kit de embrague", Decimal("1450000"))
        scope = next(b.callback_data for b in last_buttons(update.effective_message.reply_text)
                     if b.callback_data.endswith(":budget"))
        selected = self.press(context, scope)
        confirm = next(b.callback_data for b in last_buttons(selected.callback_query.message.reply_text)
                       if b.callback_data.startswith("part:confirm:"))
        with patch(f"{RBOT}.show_budget_summary", new=AsyncMock()) as shown:
            self.press(context, confirm)
        updated = context.user_data["budget"]
        self.assertEqual(updated["items"][0]["subtotal"], Decimal("2900000.00"))
        self.assertNotEqual(updated["confirmation_key"], "old-key")
        self.assertEqual(context.user_data["budget_step"], runbot.BUDGET_ITEM_NAME)
        shown.assert_awaited_once()

    def test_open_draft_without_that_part_goes_straight_to_the_catalog_summary(self):
        context = make_context(ai_budget=self.open_draft())
        update = self.request(context, "price", "Kit de embrague", Decimal("5"))
        # The draft has the part, so a different part must not trigger the question.
        PartCatalog.objects.create(description="Bomba de agua", suggested_unit_price=Decimal("1"))
        other = self.request(context, "price", "Bomba de agua", Decimal("5"))
        self.assertEqual([b.text for b in last_buttons(other.effective_message.reply_text)], ["Confirmar", "Cancelar"])
        self.assertEqual(len(last_buttons(update.effective_message.reply_text)), 4)

    # --- ticket 15: part in the draft but not in the catalog ----------------

    def uncataloged_request(self, **user_data):
        draft = {"plate": "AA123BB", "description": "Bomba", "labor_only": False, "uncertainties": [],
                 "items": [{"description": "Bomba de agua", "quantity": 1,
                            "unit_price": Decimal("70000"), "total_price": None}]}
        context = make_context(ai_budget=draft, **user_data)
        update = self.request(context, "price", "bomba de agua", Decimal("85000"))
        buttons = last_buttons(update.effective_message.reply_text)
        self.assertEqual([b.callback_data.rsplit(":", 1)[1] for b in buttons[:3]], ["catalog", "budget", "both"])
        return context, [b.callback_data for b in buttons]

    def uncataloged_apply(self, index):
        context, scopes = self.uncataloged_request()
        picked = self.press(context, scopes[index])
        summary = picked.callback_query.message.reply_text.await_args.args[0]
        confirm = next(b.callback_data for b in last_buttons(picked.callback_query.message.reply_text)
                       if b.callback_data.startswith("part:confirm:"))
        self.assertFalse(PartCatalog.objects.filter(description="Bomba de agua").exists())
        with patch(f"{RBOT}.show_ai_budget_draft", new=AsyncMock()) as shown:
            self.press(context, confirm)
            repeated = self.press(context, confirm)
        self.assertIn("no está disponible", repeated.callback_query.edit_message_text.await_args.args[0])
        return context, shown, summary

    def test_uncataloged_budget_only_fixes_row_and_creates_nothing(self):
        context, shown, _ = self.uncataloged_apply(1)
        self.assertEqual(self.draft_price(context), Decimal("85000.00"))
        self.assertFalse(PartCatalog.objects.filter(description="Bomba de agua").exists())
        self.assertEqual(BudgetDraft.objects.get().data["items"][0]["unit_price"], "85000.00")
        shown.assert_awaited_once()

    def test_uncataloged_catalog_only_creates_part_and_keeps_draft(self):
        context, shown, summary = self.uncataloged_apply(0)
        self.assertIn("Nuevo repuesto", summary)
        self.assertEqual(PartCatalog.objects.get(description="Bomba de agua").suggested_unit_price,
                         Decimal("85000.00"))
        self.assertEqual(self.draft_price(context), Decimal("70000"))
        shown.assert_not_awaited()
        self.assertFalse(BudgetDraft.objects.exists())

    def test_uncataloged_both_creates_part_and_fixes_row_once(self):
        context, shown, _ = self.uncataloged_apply(2)
        self.assertEqual(PartCatalog.objects.filter(description__iexact="bomba de agua").count(), 1)
        self.assertEqual(self.draft_price(context), Decimal("85000.00"))
        self.assertEqual(BudgetDraft.objects.get().data["items"][0]["unit_price"], "85000.00")
        shown.assert_awaited_once()

    def test_uncataloged_both_is_atomic_when_the_part_was_created_meanwhile(self):
        context, scopes = self.uncataloged_request()
        picked = self.press(context, scopes[2])
        confirm = next(b.callback_data for b in last_buttons(picked.callback_query.message.reply_text)
                       if b.callback_data.startswith("part:confirm:"))
        PartCatalog.objects.create(description="Bomba de agua", suggested_unit_price=Decimal("1"))
        result = self.press(context, confirm)
        self.assertIn("ya existe", result.callback_query.edit_message_text.await_args.args[0])
        self.assertEqual(self.draft_price(context), Decimal("70000"))
        self.assertFalse(BudgetDraft.objects.exists())
        self.assertEqual(PartCatalog.objects.get(description="Bomba de agua").suggested_unit_price, Decimal("1.00"))
        self.assertEqual(PartCatalog.objects.filter(description__iexact="bomba de agua").count(), 1)

    def test_uncataloged_confirmation_is_stale_if_the_row_price_changed(self):
        context, scopes = self.uncataloged_request()
        picked = self.press(context, scopes[2])
        confirm = next(b.callback_data for b in last_buttons(picked.callback_query.message.reply_text)
                       if b.callback_data.startswith("part:confirm:"))
        context.user_data["ai_budget"]["items"][0]["unit_price"] = Decimal("99000")
        result = self.press(context, confirm)
        self.assertIn("cambió desde el resumen", result.callback_query.edit_message_text.await_args.args[0])
        self.assertEqual(self.draft_price(context), Decimal("99000"))
        self.assertFalse(PartCatalog.objects.filter(description="Bomba de agua").exists())

    def test_uncataloged_guided_draft_recalculates_subtotal(self):
        guided = {"vehicle": Mock(plate="AA123BB"), "description": "Bomba", "labor_amount": Decimal("0"),
                  "items": [{"description": "Bomba de agua", "quantity": 2, "unit_price": Decimal("70000"),
                             "subtotal": Decimal("140000")}], "confirmation_key": "old"}
        context = make_context(budget=guided)
        update = self.request(context, "price", "bomba de agua", Decimal("85000"))
        budget_scope = next(b.callback_data for b in last_buttons(update.effective_message.reply_text)
                            if b.callback_data.endswith(":budget"))
        picked = self.press(context, budget_scope)
        confirm = next(b.callback_data for b in last_buttons(picked.callback_query.message.reply_text)
                       if b.callback_data.startswith("part:confirm:"))
        with patch(f"{RBOT}.show_budget_summary", new=AsyncMock()) as shown:
            self.press(context, confirm)
        item = context.user_data["budget"]["items"][0]
        self.assertEqual(item["subtotal"], Decimal("170000.00"))
        self.assertNotEqual(context.user_data["budget"]["confirmation_key"], "old")
        self.assertFalse(PartCatalog.objects.filter(description="Bomba de agua").exists())
        shown.assert_awaited_once()

    def test_uncataloged_pick_new_among_similar_asks_scope(self):
        PartCatalog.objects.create(description="Bomba de agua Luk", suggested_unit_price=Decimal("2"))
        draft = {"items": [{"description": "Bomba de agua", "quantity": 1, "unit_price": Decimal("70000"),
                            "total_price": None}]}
        context = make_context(ai_budget=draft)
        update = self.request(context, "price", "Bomba de agua", Decimal("85000"))
        new = next(b.callback_data for b in last_buttons(update.effective_message.reply_text)
                   if b.text == "Es uno nuevo")
        picked = self.press(context, new)
        self.assertEqual([b.callback_data.rsplit(":", 1)[1] for b in last_buttons(picked.callback_query.message.reply_text)[:3]],
                         ["catalog", "budget", "both"])

    def test_uncataloged_cancel_changes_nothing(self):
        context, scopes = self.uncataloged_request()
        self.press(context, scopes[-1])
        self.assertNotIn("part_op", context.user_data)
        self.assertEqual(self.draft_price(context), Decimal("70000"))
        self.assertFalse(PartCatalog.objects.filter(description="Bomba de agua").exists())

    def test_uncataloged_name_without_that_row_in_the_draft_still_offers_creation(self):
        context = make_context(ai_budget=self.open_draft())
        update = self.request(context, "price", "Disco de freno", Decimal("100"))
        self.assertIn("Nuevo repuesto: Disco de freno", replies(update)[0])

    # --- AI routing --------------------------------------------------------

    def ai_message(self, candidate, context):
        update = make_update(text="mensaje")
        with (patch(f"{RBOT}.extract_budget", new=AsyncMock(return_value=candidate)),
              patch(f"{RBOT}.save_active_draft", new=AsyncMock()) as saved,
              patch(f"{RBOT}.start_budget", new=AsyncMock()) as start):
            run(runbot.collect_ai_budget(update, context))
        return update, saved, start

    def test_ai_price_change_intent_asks_confirmation_and_saves_no_draft(self):
        context = make_context(ai_budget={})
        candidate = {"items": [], "uncertainties": [], "intent": "cambiar_precio",
                     "part_name": "kit de embrague", "part_price": 1450000}
        update, saved, start = self.ai_message(candidate, context)
        self.assertIn("→ ARS 1.450.000,00", replies(update)[0])
        saved.assert_not_awaited()
        start.assert_not_awaited()
        self.assertNotIn("ai_budget", context.user_data)

    def test_ai_budget_message_is_not_asked_about_intent(self):
        context = make_context(ai_budget={})
        candidate = {
            "plate": "AA123BB", "make": "Toyota", "model": "Hilux", "customer_type": "particular",
            "customer_name": "Ana", "customer_phone": "555", "description": "Filtro",
            "items": [{"description": "Filtro", "quantity": 1, "unit_price": Decimal("1500"), "total_price": None}],
            "labor_amount": Decimal("500"), "labor_only": False, "uncertainties": [],
            "intent": "presupuesto", "part_name": None, "part_price": None,
        }
        update, saved, start = self.ai_message(candidate, context)
        start.assert_awaited_once()
        self.assertNotIn("part_op", context.user_data)
        self.assertNotIn("intent", context.user_data["ai_budget"])

    def test_extraction_returns_the_intent_and_defaults_to_budget(self):
        from tallerweb.budget_ai import extract_budget

        base = ('"plate":null,"make":null,"model":null,"customer_type":null,"customer_name":null,'
                '"customer_phone":null,"description":null,"items":[],"labor_amount":null,"labor_only":false,'
                '"uncertainties":[]')
        for extra, expected in (('"intent":"consultar_precio","part_name":"kit","part_price":null,', "consultar_precio"),
                                ("", "presupuesto"), ('"intent":"otra cosa",', "poco_claro")):
            content = "{" + extra + base + "}"
            response = Mock(choices=[Mock(message=Mock(content=content))])
            with (patch("tallerweb.budget_ai.settings.OPENAI_ENABLED", True),
                  patch("tallerweb.budget_ai.settings.OPENAI_API_KEY", "k"),
                  patch("tallerweb.budget_ai.AsyncOpenAI") as client):
                client.return_value.chat.completions.create = AsyncMock(return_value=response)
                self.assertEqual(run(extract_budget("hola"))["intent"], expected)

    # --- /repuesto without AI ----------------------------------------------

    def test_repuesto_command_covers_the_three_operations_without_ai(self):
        with patch(f"{RBOT}.settings.OPENAI_ENABLED", False), patch(f"{RBOT}.extract_budget", new=AsyncMock()) as ai:
            context = make_context()
            start = make_update()
            run(runbot.start_part(start, context))
            menu = [b.callback_data for b in last_buttons(start.effective_message.reply_text)]
            self.assertEqual(menu, ["part:menu:query", "part:menu:create", "part:menu:price"])

            # consult
            self.press(context, "part:menu:query")
            name = make_update(text="kit de embrague")
            run(runbot.collect_vehicle_field(name, context))
            self.assertIn("ARS 1.387.000,00", replies(name)[0])

            # change price
            self.press(context, "part:menu:price")
            run(runbot.collect_vehicle_field(make_update(text="Kit de embrague"), context))
            price = make_update(text="1450000")
            run(runbot.collect_vehicle_field(price, context))
            confirm = self.confirm_key(price)
            self.press(context, confirm)
            self.kit.refresh_from_db()
            self.assertEqual(self.kit.suggested_unit_price, Decimal("1450000.00"))

            # create
            self.press(context, "part:menu:create")
            run(runbot.collect_vehicle_field(make_update(text="Bomba de agua"), context))
            bad = make_update(text="mucho")
            run(runbot.collect_vehicle_field(bad, context))
            self.assertIn("no negativo", replies(bad)[0])
            ok = make_update(text="85000,50")
            run(runbot.collect_vehicle_field(ok, context))
            self.press(context, self.confirm_key(ok))
            self.assertEqual(PartCatalog.objects.get(description="Bomba de agua").suggested_unit_price,
                             Decimal("85000.50"))
        ai.assert_not_awaited()

    def test_repuesto_command_keeps_an_open_ai_draft(self):
        context = make_context(ai_budget=self.open_draft(), budget_step=3)
        run(runbot.start_part(make_update(), context))
        self.assertIn("ai_budget", context.user_data)
        self.assertNotIn("budget_step", context.user_data)

    # --- authorization -----------------------------------------------------

    def test_unauthorized_account_cannot_query_or_modify(self):
        context = make_context()
        start = make_update(user_id=999)
        run(runbot.start_part(start, context))
        self.assertIn("no está autorizada", replies(start)[0])

        authorized = make_context()
        update = self.request(authorized, "price", "Kit de embrague", Decimal("1"))
        data = self.confirm_key(update)
        intruder = make_update(data=data, user_id=999)
        run(runbot.part_callback(intruder, authorized))
        self.assertIn("no está autorizada", intruder.callback_query.edit_message_text.await_args.args[0])
        self.kit.refresh_from_db()
        self.assertEqual(self.kit.suggested_unit_price, Decimal("1387000.00"))
