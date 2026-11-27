import re
import uuid
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from django.utils import timezone
from asgiref.sync import sync_to_async
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters
from django.core.files.base import ContentFile

from tallerweb.models import (OBSERVATION_MAX_LENGTH, Budget, BudgetDraft, BudgetItem,
                              PartCatalog, Vehicle, normalize_plate)
from tallerweb.pdf import budget_pdf
from tallerweb import part_ops
from tallerweb.budget_ai import extract_budget, merge_correction, split_intent, validate_candidate


PLATE, MAKE, MODEL, CUSTOMER_TYPE, CUSTOMER_NAME, CUSTOMER_PHONE = range(6)
COLOR, CUSTOMER_ADDRESS, CUSTOMER_CUIT = range(14, 17)
BUDGET_VEHICLE, BUDGET_DESCRIPTION, BUDGET_ITEM_NAME, BUDGET_ITEM_QUANTITY, BUDGET_ITEM_PRICE, BUDGET_LABOR = range(6, 12)
BUDGET_ITEM_OBSERVATION, BUDGET_LABOR_OBSERVATION = range(12, 14)
CENT = Decimal("0.01")
DRAFT_TTL = timedelta(days=30)


def json_safe(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    return value


@sync_to_async
def get_active_draft():
    draft = BudgetDraft.objects.filter(slot="authorized").first()
    if draft and draft.updated_at <= timezone.now() - DRAFT_TTL:
        draft.delete()
        return None
    return draft.data if draft else None


@sync_to_async
def save_active_draft(data):
    BudgetDraft.objects.update_or_create(slot="authorized", defaults={"data": json_safe(data)})


@sync_to_async
def delete_active_draft():
    BudgetDraft.objects.filter(slot="authorized").delete()


async def offer_draft_actions(message):
    draft = await get_active_draft()
    if draft is None:
        return False
    await message.reply_text(
        "Hay un borrador de presupuesto guardado. ¿Quieres continuarlo o descartarlo?",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("Continuar borrador", callback_data="draft:continue"),
            InlineKeyboardButton("Descartar borrador", callback_data="draft:discard"),
        ]]),
    )
    return True


@sync_to_async
def find_vehicle(normalized_plate):
    return Vehicle.objects.filter(normalized_plate=normalized_plate).first()


@sync_to_async
def save_vehicle(data):
    return Vehicle.objects.create(**data)


@sync_to_async
def get_vehicle(normalized_plate):
    return Vehicle.objects.get(normalized_plate=normalized_plate)


@sync_to_async
def find_customer_suggestion(customer_name):
    return Vehicle.objects.filter(customer_name__iexact=customer_name).order_by("pk").first()


@sync_to_async
def find_catalog_part(description):
    exact, _ = part_ops.find_matches(description)
    return exact[0] if exact else None


@sync_to_async
def save_catalog_price(description, price):
    exact, _ = part_ops.find_matches(description)
    part = exact[0] if exact else None
    if part:
        part.suggested_unit_price = price
        part.save(update_fields=["suggested_unit_price", "updated_at"])
    else:
        part, _ = part_ops.create_part(description, price)
    return part


def update_catalog_prices(items):
    """Persist confirmed item prices as the latest historical catalog suggestions."""
    for item in items:
        exact, _ = part_ops.find_matches(item["description"])
        part = exact[0] if exact else None
        if part:
            part.suggested_unit_price = item["unit_price"]
            part.save(update_fields=["suggested_unit_price", "updated_at"])
        else:
            part_ops.create_part(item["description"], item["unit_price"])


def validate_budget_data(data):
    """Validate and deterministically total a budget before any domain write."""
    description = data.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 2000:
        raise ValueError("Falta una descripción válida del trabajo.")
    vehicle_data = data.get("vehicle_data") or {}
    if data.get("vehicle") is None:
        required_vehicle_fields = ("plate", "make", "model", "customer_type", "customer_name", "customer_phone")
        if (not isinstance(vehicle_data, dict)
                or any(not isinstance(vehicle_data.get(field), str) or not vehicle_data[field].strip()
                       for field in required_vehicle_fields)
                or vehicle_data.get("customer_type") not in Vehicle.CustomerType.values):
            raise ValueError("Faltan datos válidos del vehículo o del cliente.")
        limits = {"plate": 20, "make": 100, "model": 100, "customer_name": 200, "customer_phone": 50}
        if (any(len(vehicle_data[field].strip()) > limit for field, limit in limits.items())
                or not normalize_plate(vehicle_data["plate"])):
            raise ValueError("Los datos del vehículo o del cliente exceden los límites permitidos.")
    optional_updates = dict(data.get("optional_vehicle_updates") or {})
    if data.get("vehicle") is None:
        optional_updates.update({
            field: vehicle_data[field] for field in ("color", "customer_address", "customer_cuit")
            if vehicle_data.get(field)
        })
    optional_limits = {"color": 50, "customer_address": 300, "customer_cuit": 13}
    for field, value in optional_updates.items():
        if field not in optional_limits or not isinstance(value, str) or len(value.strip()) > optional_limits[field]:
            raise ValueError("Los datos opcionales del vehículo o cliente no son válidos.")
        if field == "customer_cuit" and value and (
                len("".join(character for character in value if character.isdigit())) != 11
                or any(character not in "0123456789- " for character in value)):
            raise ValueError("El CUIT del cliente debe tener 11 dígitos.")
    source_draft = data.get("ai_source_draft")
    if source_draft:
        if source_draft.get("uncertainties"):
            raise ValueError("Quedan aclaraciones pendientes en el borrador IA.")
        vehicle = data.get("vehicle")
        reference = vehicle if vehicle is not None else data.get("vehicle_data", {})
        for field in ("plate", "make", "model", "customer_type", "customer_name", "customer_phone"):
            proposed = source_draft.get(field)
            registered = getattr(reference, field, None) if vehicle is not None else reference.get(field)
            if proposed and registered and (normalize_plate(proposed) != normalize_plate(registered)
                                            if field == "plate" else proposed != registered):
                raise ValueError("El borrador IA contradice los datos del vehículo o cliente.")
        if any(item.get("unit_price") is None for item in source_draft.get("items", [])):
            raise ValueError("Cada repuesto del borrador IA requiere precio unitario explícito.")
    try:
        labor = Decimal(str(data["labor_amount"]))
        if (not labor.is_finite() or labor < 0 or labor.as_tuple().exponent < -2
                or labor > Decimal("9999999999.99")):
            raise InvalidOperation
    except (KeyError, InvalidOperation, ValueError, TypeError):
        raise ValueError("La mano de obra debe ser válida, no negativa y tener hasta dos decimales.")

    items = data.get("items")
    if not isinstance(items, list):
        raise ValueError("La lista de repuestos no es válida.")
    normalized_items = []
    total = labor
    for item in items:
        try:
            item_description = item["description"]
            quantity = item["quantity"]
            quantity_number = Decimal(str(quantity))
            unit_price = Decimal(str(item["unit_price"]))
            if (not isinstance(item_description, str) or not item_description.strip()
                    or len(item_description) > 200 or not quantity_number.is_finite()
                    or quantity_number <= 0 or quantity_number != quantity_number.to_integral_value()
                    or quantity_number > 2147483647 or not unit_price.is_finite() or unit_price < 0
                    or unit_price.as_tuple().exponent < -2 or unit_price > Decimal("9999999999.99")):
                raise InvalidOperation
        except (KeyError, InvalidOperation, ValueError, TypeError):
            raise ValueError("Cada repuesto requiere descripción, cantidad positiva y precio unitario válido.")
        quantity = int(quantity_number)
        subtotal = money(unit_price * quantity)
        total += subtotal
        observation = str(item.get("observation") or "").strip()
        if len(observation) > OBSERVATION_MAX_LENGTH:
            raise ValueError(f"La observación puede tener como máximo {OBSERVATION_MAX_LENGTH} caracteres.")
        normalized_items.append({"description": item_description.strip(), "quantity": quantity,
                                 "unit_price": unit_price, "subtotal": subtotal,
                                 "observation": observation})
    labor_observation = str(data.get("labor_observation") or "").strip()
    if len(labor_observation) > OBSERVATION_MAX_LENGTH:
        raise ValueError(f"La observación puede tener como máximo {OBSERVATION_MAX_LENGTH} caracteres.")
    if total > Decimal("9999999999.99"):
        raise ValueError("El total está fuera del rango permitido.")
    result = dict(data)
    result.update({"description": description.strip(), "labor_amount": labor,
                   "labor_observation": labor_observation,
                   "items": normalized_items, "total": money(total)})
    return result


def apply_optional_vehicle_updates(vehicle, updates, replacement_confirmed=False):
    """Apply already-validated optional details, refusing unconfirmed replacement."""
    changed = []
    for field, value in updates.items():
        current = getattr(vehicle, field)
        if current and current != value and not replacement_confirmed:
            raise ValueError(f"El dato {field} ya existe y requiere confirmación.")
        setattr(vehicle, field, value.strip())
        changed.append(field)
    if changed:
        vehicle.save(update_fields=changed)


@sync_to_async
def save_budget(data):
    data = validate_budget_data(data)
    try:
        with transaction.atomic():
            existing = Budget.objects.filter(confirmation_key=data["confirmation_key"]).first()
            if existing:
                return existing
            vehicle = data.get("vehicle")
            if vehicle is None:
                vehicle_data = data.get("vehicle_data")
                if not vehicle_data:
                    raise ValueError("Faltan los datos obligatorios del vehículo.")
                normalized = normalize_plate(vehicle_data["plate"])
                vehicle, created = Vehicle.objects.get_or_create(
                    normalized_plate=normalized,
                    defaults={**vehicle_data, "normalized_plate": normalized},
                )
                if not created and any(
                    getattr(vehicle, field) != vehicle_data[field]
                    for field in ("make", "model", "customer_type", "customer_name", "customer_phone")
                ):
                    raise ValueError("La patente ya está registrada con datos diferentes.")
            optional_updates = data.get("optional_vehicle_updates") or {}
            if data.get("vehicle_data"):
                optional_updates = {
                    **optional_updates,
                    **{field: data["vehicle_data"][field]
                       for field in ("color", "customer_address", "customer_cuit")
                       if data["vehicle_data"].get(field)},
                }
            apply_optional_vehicle_updates(
                vehicle, optional_updates,
                replacement_confirmed=data.get("optional_replacement_confirmed", False),
            )
            last = Budget.objects.select_for_update().order_by("-pk").first()
            number = f"P-{(last.pk if last else 0) + 1:06d}"
            fields = {k: v for k, v in data.items() if k not in {
                "items", "vehicle_data", "ai_source_draft", "optional_vehicle_updates",
                "optional_replacement_confirmed", "labor_only",
            }}
            fields["vehicle"] = vehicle
            budget = Budget.objects.create(number=number, **fields)
            BudgetItem.objects.bulk_create([BudgetItem(budget=budget, **item) for item in data["items"]])
            update_catalog_prices(data["items"])
            budget.pdf.save(f"{budget.number}.pdf", ContentFile(budget_pdf(budget)), save=True)
            return budget
    except IntegrityError:
        existing = Budget.objects.filter(confirmation_key=data["confirmation_key"]).first()
        if existing:
            return existing
        raise


@sync_to_async
def find_budget_by_key(key):
    return Budget.objects.filter(confirmation_key=key).first()


@sync_to_async
def pending_budgets():
    return list(Budget.objects.select_related("vehicle").filter(
        status=Budget.Status.PENDING, next_versions__isnull=True))


@sync_to_async
def get_budget_with_items(budget_id):
    return Budget.objects.select_related("vehicle").prefetch_related("items").filter(pk=budget_id).first()


@sync_to_async
def has_next_version(budget_id):
    return Budget.objects.filter(previous_version_id=budget_id).exists()


@sync_to_async
def save_budget_revision(original_id, data):
    with transaction.atomic():
        original = Budget.objects.select_for_update().get(pk=original_id)
        data = validate_budget_data({**data, "vehicle": original.vehicle})
        if original.status != Budget.Status.PENDING:
            raise ValueError("Solo se pueden crear versiones de presupuestos pendientes.")
        if Budget.objects.filter(previous_version=original).exists():
            raise ValueError("El presupuesto ya tiene una versión posterior.")
        apply_optional_vehicle_updates(
            original.vehicle, data.get("optional_vehicle_updates") or {},
            replacement_confirmed=data.get("optional_replacement_confirmed", False),
        )
        last = Budget.objects.select_for_update().order_by("-pk").first()
        number = f"P-{(last.pk if last else 0) + 1:06d}"
        revision = Budget.objects.create(
            number=number, vehicle=original.vehicle, previous_version=original,
            version=original.version + 1, confirmation_key=data["confirmation_key"],
            description=data["description"], labor_amount=data["labor_amount"],
            labor_observation=data.get("labor_observation", ""),
            total=data["total"], status=original.status,
        )
        BudgetItem.objects.bulk_create([BudgetItem(budget=revision, **item) for item in data["items"]])
        update_catalog_prices(data["items"])
        revision.pdf.save(f"{revision.number}.pdf", ContentFile(budget_pdf(revision)), save=True)
        return revision


def money(value):
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def format_money(value):
    return f"ARS {money(value):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


async def start_budget(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        await update.effective_message.reply_text("Esta cuenta no está autorizada para operar el taller.")
        return
    # An explicitly resumed AI draft may now enter the guided confirmation flow.
    ai_draft = context.user_data.get("ai_budget")
    resumed_ai_draft = bool(ai_draft)
    if not resumed_ai_draft and await offer_draft_actions(update.effective_message):
        return
    if ai_draft:
        checked = validate_candidate(ai_draft)
        if checked.get("plate"):
            optional_vehicle = await find_vehicle(normalize_plate(checked["plate"]))
            if optional_vehicle:
                conflicts = {
                    field: checked[field] for field in ("color", "customer_address", "customer_cuit")
                    if checked.get(field) and getattr(optional_vehicle, field)
                    and checked[field] != getattr(optional_vehicle, field)
                }
                if conflicts and not checked.get("optional_replacement_confirmed"):
                    context.user_data["ai_budget"] = checked
                    context.user_data["optional_replacement_vehicle"] = optional_vehicle.pk
                    labels = {"color": "color", "customer_address": "dirección", "customer_cuit": "CUIT"}
                    lines = ["Ya hay datos opcionales distintos registrados:"]
                    lines.extend(
                        f"{labels[field]}: {getattr(optional_vehicle, field)} → {value}"
                        for field, value in conflicts.items()
                    )
                    await update.effective_message.reply_text(
                        "\n".join(lines) + "\n¿Deseas reemplazarlos?",
                        reply_markup=InlineKeyboardMarkup([[
                            InlineKeyboardButton("Reemplazar", callback_data="optional:replace"),
                            InlineKeyboardButton("Conservar registrados", callback_data="optional:keep"),
                        ]]),
                    )
                    return
        if checked.get("plate"):
            existing_vehicle = await find_vehicle(normalize_plate(checked["plate"]))
            if existing_vehicle:
                fields = ("make", "model", "customer_type", "customer_name", "customer_phone")
                if any(checked.get(field) and checked[field] != getattr(existing_vehicle, field) for field in fields):
                    checked.setdefault("uncertainties", []).append(
                        "Los datos del cliente o vehículo contradicen el registro; confirma o corrige explícitamente."
                    )
        required = ("plate", "make", "model", "customer_type", "customer_name", "customer_phone",
                    "description", "labor_amount")
        invalid_items = any(not item.get("description", "").strip() or not item.get("quantity")
                            or item.get("unit_price") is None for item in checked.get("items", []))
        if invalid_items or (not checked.get("items") and not checked.get("labor_only")
                            or checked.get("uncertainties")):
            context.user_data["ai_budget"] = checked
            await show_ai_budget_draft(update.effective_message, checked)
            return
        ai_draft = checked
    context.user_data.clear()
    guided_draft = {"items": [], "confirmation_key": str(uuid.uuid4())}
    if ai_draft:
        vehicle = await find_vehicle(normalize_plate(ai_draft.get("plate", ""))) if ai_draft.get("plate") else None
        candidate_vehicle = None
        if not vehicle:
            candidate_vehicle = {key: ai_draft[key] for key in (
                "plate", "make", "model", "customer_type", "customer_name", "customer_phone",
                "color", "customer_address", "customer_cuit",
            ) if ai_draft.get(key)}
        if vehicle:
            guided_draft.update({
                "vehicle": vehicle,
                "description": ai_draft.get("description", ""),
                "labor_amount": Decimal(str(ai_draft["labor_amount"])) if ai_draft.get("labor_amount") is not None else None,
                "labor_observation": ai_draft.get("labor_observation") or "",
                "items": [
                    {"description": item["description"], "quantity": item["quantity"],
                      "unit_price": Decimal(str(item["unit_price"])),
                      "observation": item.get("observation") or "",
                      "subtotal": money(Decimal(str(item["unit_price"])) * item["quantity"])}
                    for item in ai_draft.get("items", [])
                ],
                "optional_vehicle_updates": {
                    field: ai_draft[field] for field in ("color", "customer_address", "customer_cuit")
                    if ai_draft.get(field) and (
                        not getattr(vehicle, field) or ai_draft.get("optional_replacement_confirmed")
                    )
                },
                "optional_replacement_confirmed": ai_draft.get("optional_replacement_confirmed", False),
            })
        elif candidate_vehicle:
            guided_draft.update({
                "vehicle_data": candidate_vehicle,
                "description": ai_draft.get("description", ""),
                "labor_amount": Decimal(str(ai_draft["labor_amount"])) if ai_draft.get("labor_amount") is not None else None,
                "labor_observation": ai_draft.get("labor_observation") or "",
                "items": [
                    {"description": item["description"], "quantity": item["quantity"],
                      "unit_price": Decimal(str(item["unit_price"])),
                      "observation": item.get("observation") or "",
                     "subtotal": money(Decimal(str(item["unit_price"])) * item["quantity"])}
                    for item in ai_draft.get("items", [])
                ],
            })
        guided_draft["ai_source_draft"] = ai_draft
        if ai_draft.get("revision_of"):
            guided_draft["revision_of"] = ai_draft["revision_of"]
        guided_draft["labor_only"] = bool(ai_draft.get("labor_only"))
        guided_draft["ai_catalog_reviews"] = ai_draft.get("ai_catalog_reviews", [])
    context.user_data["budget"] = guided_draft
    context.user_data["budget"]["from_ai_draft"] = resumed_ai_draft
    if guided_draft.get("vehicle") or guided_draft.get("vehicle_data"):
        context.user_data["budget_step"] = None
        vehicle_data = guided_draft.get("vehicle_data") or {}
        missing_vehicle = next((field for field in ("plate", "make", "model", "customer_type", "customer_name", "customer_phone")
                                if not vehicle_data.get(field)), None) if not guided_draft.get("vehicle") else None
        if missing_vehicle:
            guided_draft["vehicle_field"] = missing_vehicle
            context.user_data["budget_step"] = BUDGET_VEHICLE
            prompts = {"plate": "Escribe la patente del vehículo.", "make": "Escribe la marca del vehículo.",
                       "model": "Escribe el modelo del vehículo.", "customer_type": "Indica tipo de cliente: Municipalidad o particular.",
                       "customer_name": "Escribe el nombre del cliente.", "customer_phone": "Escribe el teléfono del cliente."}
            await update.effective_message.reply_text(prompts[missing_vehicle])
            return
        if not guided_draft.get("description"):
            context.user_data["budget_step"] = BUDGET_DESCRIPTION
            await update.effective_message.reply_text("Escribe la descripción del trabajo.")
        elif not guided_draft.get("items") and not ai_draft.get("labor_only"):
            context.user_data["budget_step"] = BUDGET_ITEM_NAME
            await update.effective_message.reply_text("Escribe el nombre del primer repuesto, o usa /listo si es solo mano de obra.")
        elif guided_draft.get("labor_amount") is None:
            context.user_data["budget_step"] = BUDGET_LABOR
            await update.effective_message.reply_text("Escribe el importe total de mano de obra en ARS.")
        else:
            await show_budget_summary(update.effective_message, guided_draft)
    else:
        context.user_data["budget_step"] = BUDGET_VEHICLE
        await update.effective_message.reply_text("Escribe la patente del vehículo para el presupuesto. Usa /cancelar para salir.")


async def start_revision(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        await update.effective_message.reply_text("Esta cuenta no está autorizada para operar el taller.")
        return
    budgets = await pending_budgets()
    if not budgets:
        await update.effective_message.reply_text("No hay presupuestos pendientes para corregir.")
        return
    keyboard = [[InlineKeyboardButton(
        f"{b.number} · v{b.version} · {b.vehicle.plate} · {format_money(b.total)}",
        callback_data=f"budget:revise:{b.pk}") ] for b in budgets]
    await update.effective_message.reply_text("Selecciona el presupuesto pendiente que deseas corregir:",
                                              reply_markup=InlineKeyboardMarkup(keyboard))


async def budget_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not is_authorized(update):
        await query.answer()
        await query.edit_message_text("Esta cuenta no está autorizada para operar el taller.")
        return
    await query.answer()
    action = query.data.removeprefix("budget:")
    draft = context.user_data.get("budget")
    if action == "no-observation":
        step = context.user_data.get("budget_step")
        if step == BUDGET_ITEM_OBSERVATION:
            draft["pending_observation"] = ""
            await add_budget_item(draft, draft.pop("pending_price"))
            context.user_data["budget_step"] = BUDGET_ITEM_NAME
            await query.edit_message_text("Repuesto agregado. Escribe otro nombre o /listo para continuar.")
        elif step == BUDGET_LABOR_OBSERVATION:
            draft["labor_observation"] = ""
            context.user_data["budget_step"] = None
            await show_budget_summary(query.message, draft)
        else:
            await query.edit_message_text("Esta opción ya no está disponible.")
        return
    if action.startswith("revise:"):
        try:
            budget = await get_budget_with_items(int(action.split(":", 1)[1]))
        except (TypeError, ValueError):
            budget = None
        if not budget or budget.status != Budget.Status.PENDING or await has_next_version(budget.pk):
            await query.edit_message_text("Ese presupuesto ya no está pendiente o ya tiene una versión posterior.")
            return
        context.user_data.clear()
        draft = {"items": [{"description": i.description, "quantity": i.quantity,
                            "unit_price": i.unit_price, "subtotal": i.subtotal,
                            "observation": i.observation} for i in budget.items.all()],
                 "confirmation_key": str(uuid.uuid4()), "vehicle": budget.vehicle,
                 "description": budget.description, "labor_amount": budget.labor_amount,
                 "labor_observation": budget.labor_observation,
                 "revision_of": budget.pk}
        context.user_data["budget"] = draft
        context.user_data["budget_step"] = None
        await show_budget_summary(query.message, draft)
        return
    if action in {"catalog:accept", "catalog:change"}:
        if not draft or context.user_data.get("budget_step") != BUDGET_ITEM_PRICE:
            await query.edit_message_text("Esta sugerencia ya no está disponible. Continúa con /presupuesto.")
            return
        if action == "catalog:accept":
            price = draft.pop("suggested_price")
            draft["pending_price"] = price
            context.user_data["budget_step"] = BUDGET_ITEM_OBSERVATION
            await query.edit_message_text(
                f"Sugerencia aceptada: {format_money(price)}. Observación (opcional): escribe el texto o pulsa «Sin observación».",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Sin observación", callback_data="budget:no-observation")]]))
        else:
            draft.pop("suggested_price", None)
            await query.edit_message_text("Escribe el precio unitario elegido en ARS; la sugerencia no es una cotización actual.")
        return
    if action.startswith("ai-catalog:"):
        try:
            _, decision, raw_index = action.split(":", 2)
            index = int(raw_index)
            reviews = draft["ai_catalog_reviews"]
            review = reviews[index]
            item = draft["items"][review["item_index"]]
        except (KeyError, IndexError, TypeError, ValueError):
            await query.edit_message_text("Esta sugerencia ya no está disponible. Inicia un nuevo presupuesto.")
            return
        if decision == "accept":
            item["unit_price"] = review["suggested_price"]
            item["subtotal"] = money(item["unit_price"] * item["quantity"])
        elif decision == "keep":
            if review["extracted_price"] is None:
                await query.edit_message_text("No hay un precio informado para mantener. Elige la sugerencia o reemplázala.")
                return
            item["unit_price"] = review["extracted_price"]
            item["subtotal"] = money(item["unit_price"] * item["quantity"])
        elif decision == "replace":
            draft["ai_catalog_replace_index"] = review["item_index"]
            context.user_data["budget_step"] = BUDGET_ITEM_PRICE
            await query.edit_message_text("Escribe el precio unitario que deseas usar. La referencia histórica no es una cotización actual.")
            return
        else:
            await query.edit_message_text("Esta opción no es válida.")
            return
        reviews.pop(index)
        if reviews:
            await show_ai_catalog_review(query.message, draft, index=0)
        else:
            await show_budget_summary(query.message, draft)
        return
    if action.startswith("confirm:"):
        key = action.split(":", 1)[1]
        existing = await find_budget_by_key(key)
        if existing:
            await query.edit_message_text(f"Presupuesto {existing.number} ya confirmado; no se creó otro.")
            context.user_data.clear()
            return
        if not draft or draft.get("confirmation_key") != key:
            await query.edit_message_text("Este resumen ya no está disponible. Inicia con /presupuesto.")
            return
        if draft.get("ai_source_draft", {}).get("uncertainties"):
            await query.edit_message_text("No se confirmó: primero resuelve las aclaraciones del borrador IA.")
            return
        try:
            data = {
                "confirmation_key": key, "vehicle": draft.get("vehicle"),
                "vehicle_data": draft.get("vehicle_data"), "description": draft.get("description"),
                "labor_amount": draft.get("labor_amount"),
                "labor_observation": draft.get("labor_observation"),
                "items": draft.get("items"),
                "ai_source_draft": draft.get("ai_source_draft"),
                "optional_vehicle_updates": draft.get("optional_vehicle_updates", {}),
                "optional_replacement_confirmed": draft.get("optional_replacement_confirmed", False),
            }
            data = validate_budget_data(data)
            if draft.get("revision_of"):
                budget = await save_budget_revision(draft["revision_of"], data)
            else:
                budget = await save_budget(data)
        except ValueError:
            if draft.get("revision_of"):
                await query.edit_message_text("No se creó la versión: revisa los datos y vuelve a corregirlos.")
            else:
                await query.edit_message_text("No se confirmó: revisa los datos del borrador y vuelve a corregirlos.")
            context.user_data.clear()
            return
        except (InvalidOperation, KeyError, TypeError):
            await query.edit_message_text("No se confirmó: revisa los datos del borrador y vuelve a corregirlos.")
            context.user_data.clear()
            return
        try:
            with budget.pdf.open("rb") as pdf_file:
                await context.bot.send_document(chat_id=update.effective_chat.id, document=pdf_file,
                                                filename=f"{budget.number}.pdf")
            delivery = "PDF entregado por Telegram."
        except Exception:
            delivery = f"No se pudo entregar el PDF. Reintenta con /reenviar {budget.number}."
        await query.edit_message_text(f"Presupuesto {budget.number} · versión {budget.version} confirmada como pendiente por {format_money(budget.total)}. {delivery}")
        if draft.get("from_ai_draft"):
            await delete_active_draft()
        context.user_data.clear()
        return
    if not draft:
        await query.edit_message_text("No hay un presupuesto en preparación. Usa /presupuesto.")
        return
    if action == "description":
        draft["confirmation_key"] = str(uuid.uuid4())
        context.user_data["budget_step"] = BUDGET_DESCRIPTION
        await query.edit_message_text("Escribe la descripción del trabajo.")
    elif action == "items":
        draft["confirmation_key"] = str(uuid.uuid4())
        draft["items"] = []
        context.user_data["budget_step"] = BUDGET_ITEM_NAME
        await query.edit_message_text("Escribe el nombre del repuesto. Envía /listo cuando termines de agregarlos.")
    elif action == "labor":
        draft["confirmation_key"] = str(uuid.uuid4())
        context.user_data["budget_step"] = BUDGET_LABOR
        await query.edit_message_text("Escribe el importe total de mano de obra en ARS.")
    elif action == "cancel":
        context.user_data.clear()
        await query.edit_message_text("Presupuesto cancelado.")


def budget_total(draft):
    return money(sum((money(Decimal(item["quantity"]) * Decimal(item["unit_price"]))
                      for item in draft["items"]), Decimal("0")) + Decimal(draft["labor_amount"]))


async def show_budget_summary(message, draft):
    if draft.get("ai_catalog_reviews"):
        await show_ai_catalog_review(message, draft)
        return
    try:
        validated = validate_budget_data({
            "vehicle": draft.get("vehicle"), "vehicle_data": draft.get("vehicle_data"),
            "description": draft.get("description"), "labor_amount": draft.get("labor_amount"),
            "labor_observation": draft.get("labor_observation"),
            "items": draft.get("items"),
            "optional_vehicle_updates": draft.get("optional_vehicle_updates", {}),
        })
        if draft.get("ai_source_draft", {}).get("uncertainties"):
            raise ValueError("Quedan aclaraciones pendientes.")
        draft.update(validated)
    except (ValueError, InvalidOperation, TypeError):
        await message.reply_text("No se puede confirmar todavía: revisa los datos obligatorios, importes y repuestos del borrador.")
        return
    lines = ["Resumen del presupuesto:"]
    if draft.get("vehicle"):
        vehicle = draft["vehicle"]
        lines.append(f"Vehículo: {vehicle.plate} · {vehicle.make} {vehicle.model}")
        lines.append(f"Cliente: {vehicle.customer_name}")
    elif draft.get("vehicle_data"):
        vehicle = draft["vehicle_data"]
        lines.append(f"Vehículo: {vehicle['plate']} · {vehicle['make']} {vehicle['model']}")
        lines.append(f"Cliente: {vehicle['customer_name']}")
    optional_updates = draft.get("optional_vehicle_updates", {})
    new_vehicle_data = draft.get("vehicle_data") or {}
    optional_to_register = {
        field: new_vehicle_data[field] for field in ("color", "customer_address", "customer_cuit")
        if new_vehicle_data.get(field)
    }
    if optional_to_register:
        labels = {"color": "color", "customer_address": "dirección del cliente", "customer_cuit": "CUIT del cliente"}
        lines.append("Se registrará: " + "; ".join(
            f"{labels[field]} {value}" for field, value in optional_to_register.items()
        ))
    if optional_updates:
        labels = {"color": "color", "customer_address": "dirección del cliente", "customer_cuit": "CUIT del cliente"}
        additions = {
            field: value for field, value in optional_updates.items()
            if not draft.get("vehicle") or not getattr(draft["vehicle"], field)
        }
        replacements = {
            field: value for field, value in optional_updates.items()
            if draft.get("vehicle") and getattr(draft["vehicle"], field)
        }
        if additions:
            lines.append("Se agregará: " + "; ".join(
                f"{labels[field]} {value}" for field, value in additions.items()
            ))
        if replacements:
            lines.append("Se reemplazará: " + "; ".join(
                f"{labels[field]} {value}" for field, value in replacements.items()
            ))
    lines.append(draft["description"])
    lines.extend(
        f"{item['description']}: {item['quantity']} × {format_money(item['unit_price'])} = "
        f"{format_money(item['subtotal'])}"
        + (f" · Observación: {item['observation']}" if item.get("observation") else "")
        for item in draft["items"]
    )
    labor_line = f"Mano de obra: {format_money(draft['labor_amount'])}"
    if draft.get("labor_observation"):
        labor_line += f" · Observación: {draft['labor_observation']}"
    lines.extend([labor_line, f"TOTAL: {format_money(budget_total(draft))}"])
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Editar descripción", callback_data="budget:description")],
        [InlineKeyboardButton("Editar repuestos", callback_data="budget:items")],
        [InlineKeyboardButton("Editar mano de obra", callback_data="budget:labor")],
        [InlineKeyboardButton("Confirmar", callback_data=f"budget:confirm:{draft['confirmation_key']}")],
        [InlineKeyboardButton("Cancelar", callback_data="budget:cancel")],
    ])
    await message.reply_text("\n".join(lines), reply_markup=keyboard)


async def budget_done(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        await update.effective_message.reply_text("Esta cuenta no está autorizada para operar el taller.")
        return
    draft = context.user_data.get("budget")
    if not draft or context.user_data.get("budget_step") != BUDGET_ITEM_NAME:
        await update.effective_message.reply_text("Agrega al menos un repuesto antes de terminar. Usa /presupuesto para empezar.")
        return
    if not draft.get("items"):
        # With no part rows, /listo is the operator's explicit confirmation
        # that this budget covers labor only.
        draft["labor_only"] = True
    context.user_data["budget_step"] = BUDGET_LABOR
    await update.effective_message.reply_text("Escribe el importe total de mano de obra en ARS.")


async def cancel_budget(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        await update.effective_message.reply_text("Esta cuenta no está autorizada para operar el taller.")
        return
    context.user_data.clear()
    await update.effective_message.reply_text("Operación cancelada.")


@sync_to_async
def find_budget(number):
    return Budget.objects.filter(number=number).first()


@sync_to_async
def get_revisable_budget(number):
    budget = Budget.objects.select_related("vehicle").prefetch_related("items").filter(number=number).first()
    if (not budget or budget.status != Budget.Status.PENDING
            or Budget.objects.filter(previous_version=budget).exists()):
        return None
    return budget


async def resend_budget(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        await update.effective_message.reply_text("Esta cuenta no está autorizada para operar el taller.")
        return
    if len(context.args) != 1:
        await update.effective_message.reply_text("Uso: /reenviar P-000001")
        return
    budget = await find_budget(context.args[0])
    if not budget or not budget.pdf:
        await update.effective_message.reply_text("No encuentro ese presupuesto o todavía no tiene PDF.")
        return
    try:
        with budget.pdf.open("rb") as pdf_file:
            await context.bot.send_document(chat_id=update.effective_chat.id, document=pdf_file,
                                            filename=f"{budget.number}.pdf")
        await update.effective_message.reply_text(f"PDF de {budget.number} entregado.")
    except Exception:
        await update.effective_message.reply_text(f"No se pudo entregar. Puedes volver a intentar /reenviar {budget.number}.")


async def collect_budget_field(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not is_authorized(update):
        await message.reply_text("Esta cuenta no está autorizada para operar el taller.")
        context.user_data.clear()
        return
    step = context.user_data.get("budget_step")
    if step is None:
        return
    value = (message.text or "").strip()
    draft = context.user_data["budget"]
    if step in {BUDGET_DESCRIPTION, BUDGET_ITEM_NAME}:
        if not value or len(value) > 2000:
            await message.reply_text("El dato es obligatorio y debe tener como máximo 2000 caracteres. Inténtalo de nuevo.")
            return
        if step == BUDGET_DESCRIPTION:
            draft["description"] = value
            context.user_data["budget_step"] = BUDGET_ITEM_NAME
            await message.reply_text("Escribe el nombre del primer repuesto.")
        else:
            draft["pending_item"] = value
            context.user_data["budget_step"] = BUDGET_ITEM_QUANTITY
        await message.reply_text("Escribe la cantidad (número entero mayor que cero).")
        return
    if step in {BUDGET_ITEM_OBSERVATION, BUDGET_LABOR_OBSERVATION}:
        if len(value) > OBSERVATION_MAX_LENGTH:
            await message.reply_text(f"La observación puede tener como máximo {OBSERVATION_MAX_LENGTH} caracteres. No se guardó; inténtalo de nuevo o pulsa «Sin observación».")
            return
        if step == BUDGET_ITEM_OBSERVATION:
            draft["pending_observation"] = value
            await add_budget_item(draft, draft.pop("pending_price"))
            context.user_data["budget_step"] = BUDGET_ITEM_NAME
            await message.reply_text("Repuesto agregado. Escribe otro nombre o /listo para continuar.")
        else:
            draft["labor_observation"] = value
            context.user_data["budget_step"] = None
            await show_budget_summary(message, draft)
        return
    if step == BUDGET_VEHICLE:
        if draft.get("vehicle_data") is not None:
            field = draft.get("vehicle_field")
            if field == "customer_type":
                choices = {"municipalidad": Vehicle.CustomerType.MUNICIPALITY,
                           "particular": Vehicle.CustomerType.PRIVATE}
                answer = value.casefold()
                if answer not in choices:
                    await message.reply_text("Indica Municipalidad o Particular para continuar.")
                    return
                draft["vehicle_data"][field] = choices[answer]
            else:
                if not value:
                    await message.reply_text("El dato es obligatorio. Inténtalo de nuevo.")
                    return
                draft["vehicle_data"][field] = normalize_plate(value) if field == "plate" else value
            next_field = next((name for name in ("plate", "make", "model", "customer_type", "customer_name", "customer_phone")
                               if not draft["vehicle_data"].get(name)), None)
            if next_field:
                draft["vehicle_field"] = next_field
                prompts = {"plate": "Escribe la patente del vehículo.", "make": "Escribe la marca del vehículo.",
                           "model": "Escribe el modelo del vehículo.", "customer_type": "Indica tipo de cliente: Municipalidad o particular.",
                           "customer_name": "Escribe el nombre del cliente.", "customer_phone": "Escribe el teléfono del cliente."}
                await message.reply_text(prompts[next_field])
                return
            draft.pop("vehicle_field", None)
            if not draft.get("description"):
                context.user_data["budget_step"] = BUDGET_DESCRIPTION
                await message.reply_text("Escribe la descripción del trabajo.")
            elif not draft.get("items") and not draft.get("labor_only"):
                context.user_data["budget_step"] = BUDGET_ITEM_NAME
                await message.reply_text("Escribe el nombre del primer repuesto o usa /listo si es solo mano de obra.")
            elif draft.get("labor_amount") is None:
                context.user_data["budget_step"] = BUDGET_LABOR
                await message.reply_text("Escribe el importe total de mano de obra en ARS.")
            else:
                context.user_data["budget_step"] = None
                await show_budget_summary(message, draft)
            return
        vehicle = await find_vehicle(normalize_plate(value))
        if not vehicle:
            await message.reply_text("No encuentro esa patente. Registra primero el vehículo con /vehiculo.")
            return
        draft["vehicle"] = vehicle
        context.user_data["budget_step"] = BUDGET_DESCRIPTION
        await message.reply_text("Escribe la descripción del trabajo.")
        return
    if step == BUDGET_ITEM_QUANTITY:
        if not value.isdigit() or int(value) <= 0:
            await message.reply_text("La cantidad debe ser un entero mayor que cero. Inténtalo de nuevo.")
            return
        draft["pending_quantity"] = int(value)
        context.user_data["budget_step"] = BUDGET_ITEM_PRICE
        part = await find_catalog_part(draft["pending_item"]) if draft.get("pending_item") else None
        if part:
            draft["pending_item"] = part.description
            draft["suggested_price"] = part.suggested_unit_price
            await message.reply_text(
                f"Precio guardado para {part.description}: {format_money(part.suggested_unit_price)}. "
                "Es una sugerencia, no una cotización actual garantizada por el proveedor. ¿Qué deseas hacer?",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("Usar sugerencia", callback_data="budget:catalog:accept"),
                    InlineKeyboardButton("Cambiar precio", callback_data="budget:catalog:change"),
                ]]),
            )
        else:
            await message.reply_text("Escribe el precio unitario en ARS (se aceptan centavos; no uses separador de miles).")
        return
    if step in {BUDGET_ITEM_PRICE, BUDGET_LABOR}:
        try:
            amount = Decimal(value.replace(",", "."))
            if not amount.is_finite() or amount < 0 or amount.as_tuple().exponent < -2:
                raise InvalidOperation
            amount = money(amount)
        except (InvalidOperation, ValueError):
            await message.reply_text("Escribe un importe numérico válido y no negativo, con hasta dos decimales. Inténtalo de nuevo.")
            return
        if step == BUDGET_ITEM_PRICE:
            if "ai_catalog_replace_index" in draft:
                index = draft.pop("ai_catalog_replace_index")
                item = draft["items"][index]
                item["unit_price"] = amount
                item["subtotal"] = money(amount * item["quantity"])
                draft["ai_catalog_reviews"].pop(0)
                context.user_data["budget_step"] = None
                if draft["ai_catalog_reviews"]:
                    await show_ai_catalog_review(message, draft)
                else:
                    await show_budget_summary(message, draft)
                return
            draft["pending_price"] = amount
            context.user_data["budget_step"] = BUDGET_ITEM_OBSERVATION
            await message.reply_text("Observación (opcional): escribe el texto o pulsa «Sin observación».",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Sin observación", callback_data="budget:no-observation")]]))
        else:
            if not draft.get("description") or (not draft["items"] and not draft.get("labor_only")):
                await message.reply_text("Falta la descripción o confirmar que es solo mano de obra.")
                return
            draft["labor_amount"] = amount
            context.user_data["budget_step"] = BUDGET_LABOR_OBSERVATION
            await message.reply_text("Observación (opcional) de mano de obra: escribe el texto o pulsa «Sin observación».",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Sin observación", callback_data="budget:no-observation")]]))


async def add_budget_item(draft, amount):
    quantity = draft.pop("pending_quantity")
    description = draft.pop("pending_item")
    observation = draft.pop("pending_observation", "")
    draft.pop("suggested_price", None)
    draft["items"].append({"description": description, "quantity": quantity,
                           "unit_price": amount, "subtotal": money(amount * quantity),
                           "observation": observation})


def is_authorized(update: Update) -> bool:
    user = update.effective_user
    return bool(user and settings.TELEGRAM_ALLOWED_USER_ID and str(user.id) == str(settings.TELEGRAM_ALLOWED_USER_ID))


async def reply_to_authorized(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message:
        return
    if not is_authorized(update):
        await message.reply_text("Esta cuenta no está autorizada para operar el taller.")
        return
    await message.reply_text(
        "Acceso autorizado. El bot del taller está conectado.\n"
        "Usa /vehiculo para registrar o consultar un vehículo."
    )
    await offer_draft_actions(message)


async def start_vehicle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        await update.effective_message.reply_text("Esta cuenta no está autorizada para operar el taller.")
        return
    context.user_data.clear()
    context.user_data["vehicle_step"] = PLATE
    await update.effective_message.reply_text("Escribe la patente del vehículo. Puedes usar espacios o guiones.")


async def choose_customer_type(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not is_authorized(update):
        await query.answer()
        await query.edit_message_text("Esta cuenta no está autorizada para operar el taller.")
        return
    await query.answer()
    choice = query.data.removeprefix("customer:")
    if choice not in {Vehicle.CustomerType.MUNICIPALITY, Vehicle.CustomerType.PRIVATE}:
        return
    context.user_data["customer_type"] = choice
    context.user_data["vehicle_step"] = CUSTOMER_NAME
    await query.edit_message_text("Escribe el nombre del cliente.")


async def persist_guided_vehicle(context):
    keys = ("plate", "make", "model", "color", "customer_type", "customer_name",
            "customer_phone", "customer_address", "customer_cuit")
    try:
        vehicle = await save_vehicle({key: context.user_data[key] for key in keys if key in context.user_data})
        recovered = False
    except IntegrityError:
        vehicle = await get_vehicle(normalize_plate(context.user_data["plate"]))
        recovered = True
    context.user_data.clear()
    return vehicle, recovered


async def skip_optional_vehicle_field(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not is_authorized(update):
        await query.answer()
        await query.edit_message_text("Esta cuenta no está autorizada para operar el taller.")
        return
    await query.answer()
    step = context.user_data.get("vehicle_step")
    if step == COLOR and context.user_data.get("customer_suggestion_accepted"):
        vehicle, recovered = await persist_guided_vehicle(context)
        message = "La patente ya estaba registrada; recuperé el vehículo existente." if recovered else \
            "Vehículo registrado con los datos aceptados del cliente."
        await query.edit_message_text(format_vehicle(vehicle, message))
        return
    next_step = {COLOR: CUSTOMER_ADDRESS, CUSTOMER_ADDRESS: CUSTOMER_CUIT}.get(step)
    if next_step:
        context.user_data["vehicle_step"] = next_step
        label = "dirección del cliente" if next_step == CUSTOMER_ADDRESS else "CUIT del cliente"
        await query.edit_message_text(
            f"Escribe la {label} o pulsa Omitir.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Omitir", callback_data="vehicle:skip")]]),
        )
        return
    if step != CUSTOMER_CUIT:
        await query.edit_message_text("Esta opción ya no está disponible.")
        return
    vehicle, recovered = await persist_guided_vehicle(context)
    message = "La patente ya estaba registrada; recuperé el vehículo existente." if recovered else \
        "Vehículo registrado correctamente."
    await query.edit_message_text(format_vehicle(vehicle, message))


async def customer_suggestion_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not is_authorized(update):
        await query.answer()
        await query.edit_message_text("Esta cuenta no está autorizada para operar el taller.")
        return
    await query.answer()
    suggestion = context.user_data.pop("customer_suggestion", None)
    if not suggestion or query.data not in {"customer-suggestion:accept", "customer-suggestion:correct"}:
        await query.edit_message_text("Esta sugerencia ya no está disponible.")
        return
    if query.data.endswith(":correct"):
        context.user_data["vehicle_step"] = CUSTOMER_TYPE
        context.user_data["skip_customer_suggestion"] = True
        await query.edit_message_text(
            "Selecciona el tipo de cliente que deseas usar:",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("Municipalidad", callback_data="customer:municipalidad"),
                InlineKeyboardButton("Particular", callback_data="customer:particular"),
            ]]),
        )
        return
    context.user_data.update({
        "customer_type": suggestion.customer_type,
        "customer_phone": suggestion.customer_phone,
        "customer_address": suggestion.customer_address,
        "customer_cuit": suggestion.customer_cuit,
        "customer_suggestion_accepted": True,
        "vehicle_step": COLOR,
    })
    await query.edit_message_text(
        "Escribe el color del vehículo o pulsa Omitir.",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Omitir", callback_data="vehicle:skip")]]),
    )


async def collect_vehicle_field(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not is_authorized(update):
        await message.reply_text("Esta cuenta no está autorizada para operar el taller.")
        context.user_data.clear()
        return
    if context.user_data.get("part_flow"):
        await collect_part_flow(update, context)
        return
    if context.user_data.get("budget_step") is not None:
        await collect_budget_field(update, context)
        return
    if context.user_data.get("ai_budget") is not None:
        await collect_ai_budget(update, context)
        return
    step = context.user_data.get("vehicle_step")
    if step is None:
        if settings.OPENAI_ENABLED and settings.OPENAI_API_KEY:
            if await offer_draft_actions(message):
                return
            revision_number = re.search(r"\bP-\d{6}\b", message.text or "", re.IGNORECASE)
            if revision_number:
                budget = await get_revisable_budget(revision_number.group().upper())
                if not budget:
                    await message.reply_text(
                        "No encuentro un presupuesto vigente pendiente con ese número. "
                        "Solo se pueden corregir versiones pendientes actuales."
                    )
                    return
                context.user_data.clear()
                context.user_data["ai_budget"] = {
                    "plate": budget.vehicle.plate, "make": budget.vehicle.make,
                    "model": budget.vehicle.model, "customer_type": budget.vehicle.customer_type,
                    "customer_name": budget.vehicle.customer_name, "customer_phone": budget.vehicle.customer_phone,
                    "description": budget.description,
                    "items": [{"description": item.description, "quantity": item.quantity,
                               "unit_price": item.unit_price, "total_price": None,
                               "observation": item.observation}
                              for item in budget.items.all()],
                    "labor_amount": budget.labor_amount, "labor_observation": budget.labor_observation,
                    "labor_only": not budget.items.exists(),
                    "uncertainties": [], "revision_of": budget.pk,
                }
                await collect_ai_budget(update, context)
                return
            context.user_data["ai_budget"] = {}
            await collect_ai_budget(update, context)
        return
    value = (message.text or "").strip()
    if not value:
        prompts = {
            PLATE: "La patente es obligatoria. Escríbela para continuar.",
            MAKE: "La marca es obligatoria. Escríbela para continuar.",
            MODEL: "El modelo es obligatorio. Escríbelo para continuar.",
            CUSTOMER_NAME: "El nombre del cliente es obligatorio. Escríbelo para continuar.",
            CUSTOMER_PHONE: "El teléfono es obligatorio. Escríbelo para continuar.",
        }
        await message.reply_text(prompts.get(step, "Selecciona un tipo de cliente con los botones."))
        return

    if step == PLATE:
        canonical = normalize_plate(value)
        if not canonical:
            await message.reply_text("La patente debe incluir al menos una letra o un número. Inténtalo de nuevo.")
            return
        existing = await find_vehicle(canonical)
        if existing:
            context.user_data.clear()
            await message.reply_text(format_vehicle(existing, "Vehículo existente recuperado; no se creó otro registro."))
            return
        context.user_data["plate"] = value
        context.user_data["vehicle_step"] = MAKE
        await message.reply_text("No existe todavía. Escribe la marca.")
    elif step == MAKE:
        context.user_data["make"] = value
        context.user_data["vehicle_step"] = MODEL
        await message.reply_text("Escribe el modelo.")
    elif step == MODEL:
        context.user_data["model"] = value
        context.user_data["vehicle_step"] = CUSTOMER_TYPE
        await message.reply_text(
            "Selecciona el tipo de cliente:",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("Municipalidad", callback_data="customer:municipalidad"),
                InlineKeyboardButton("Particular", callback_data="customer:particular"),
            ]]),
        )
    elif step == CUSTOMER_TYPE:
        await message.reply_text("Selecciona Municipalidad o Particular usando los botones.")
    elif step == CUSTOMER_NAME:
        context.user_data["customer_name"] = value
        if context.user_data.pop("skip_customer_suggestion", False):
            context.user_data["vehicle_step"] = CUSTOMER_PHONE
            await message.reply_text("Escribe o corrige el teléfono del cliente.")
            return
        suggestion = await find_customer_suggestion(value)
        if suggestion:
            context.user_data["customer_suggestion"] = suggestion
            await message.reply_text(
                f"Hay otro vehículo de {suggestion.customer_name}. "
                f"Tipo: {suggestion.get_customer_type_display()}; teléfono: {suggestion.customer_phone}; "
                f"dirección: {suggestion.customer_address or 'sin registrar'}; "
                f"CUIT: {suggestion.customer_cuit or 'sin registrar'}. ¿Usar estos datos o corregirlos?",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("Usar datos sugeridos", callback_data="customer-suggestion:accept"),
                    InlineKeyboardButton("Corregir", callback_data="customer-suggestion:correct"),
                ]]),
            )
            return
        context.user_data["vehicle_step"] = CUSTOMER_PHONE
        await message.reply_text("Escribe el teléfono del cliente.")
    elif step == CUSTOMER_PHONE:
        context.user_data["customer_phone"] = value
        context.user_data["vehicle_step"] = COLOR
        await message.reply_text(
            "Escribe el color del vehículo o pulsa Omitir.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Omitir", callback_data="vehicle:skip")]]),
        )
    elif step in {COLOR, CUSTOMER_ADDRESS, CUSTOMER_CUIT}:
        field = {COLOR: "color", CUSTOMER_ADDRESS: "customer_address", CUSTOMER_CUIT: "customer_cuit"}[step]
        if value != "/omitir":
            limit = {COLOR: 50, CUSTOMER_ADDRESS: 300, CUSTOMER_CUIT: 13}[step]
            if len(value) > limit or (step == CUSTOMER_CUIT and (
                    len("".join(character for character in value if character.isdigit())) != 11
                    or any(character not in "0123456789- " for character in value))):
                await message.reply_text(
                    "El CUIT debe tener 11 dígitos." if step == CUSTOMER_CUIT
                    else f"El dato debe tener como máximo {limit} caracteres."
                )
                return
            context.user_data[field] = value
        if step == COLOR and context.user_data.get("customer_suggestion_accepted"):
            vehicle, recovered = await persist_guided_vehicle(context)
            result = "La patente ya estaba registrada; recuperé el vehículo existente." if recovered else \
                "Vehículo registrado con los datos aceptados del cliente."
            await message.reply_text(format_vehicle(vehicle, result))
            return
        next_step = {COLOR: CUSTOMER_ADDRESS, CUSTOMER_ADDRESS: CUSTOMER_CUIT}.get(step)
        if next_step is not None:
            context.user_data["vehicle_step"] = next_step
            label = "dirección del cliente" if next_step == CUSTOMER_ADDRESS else "CUIT del cliente"
            await message.reply_text(
                f"Escribe la {label} o pulsa Omitir.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Omitir", callback_data="vehicle:skip")]]),
            )
            return
        vehicle, recovered = await persist_guided_vehicle(context)
        result = "La patente ya estaba registrada; recuperé el vehículo existente." if recovered else \
            "Vehículo registrado correctamente."
        await message.reply_text(format_vehicle(vehicle, result))


@sync_to_async
def registered_plate_in(text):
    """Return the first word of the text that is the plate of a registered vehicle, else None."""
    words = re.findall(r"[A-Za-z0-9-]{4,12}", text)
    by_normalized = {}
    for word in words:
        by_normalized.setdefault(normalize_plate(word), word)
    matches = set(Vehicle.objects.filter(normalized_plate__in=list(by_normalized))
                  .values_list("normalized_plate", flat=True))
    return next((normalized for normalized in by_normalized if normalized in matches), None)


async def fill_registered_plate(candidate, text):
    """When the AI returns no plate but the text names a registered one, use it (never guess unknown ones)."""
    if candidate.get("plate"):
        return candidate
    normalized = await registered_plate_in(text)
    if normalized is None:
        return candidate
    vehicle = await find_vehicle(normalized)
    candidate = {**candidate, "plate": vehicle.plate}
    if normalize_plate(str(candidate.get("description") or "")) == normalized:
        candidate["description"] = None
    return candidate


async def collect_ai_budget(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not is_authorized(update):
        await message.reply_text("Esta cuenta no está autorizada para operar el taller.")
        return
    draft = context.user_data["ai_budget"]
    try:
        # Only the current message is transmitted; prior draft data remains local.
        candidate = await extract_budget(message.text or "")
    except Exception:
        await message.reply_text(
            "No pude interpretar el mensaje con IA. El borrador sigue intacto; puedes responder de nuevo "
            "o enviar /presupuesto para continuar manualmente con este borrador. "
            "Para consultar, crear o cambiar el precio de un repuesto sin IA, usa /repuesto."
        )
        return
    candidate, intent = split_intent(candidate)
    if intent["intent"] != "presupuesto":
        if not draft:
            # No budget in preparation: a catalog request must not open an empty draft.
            context.user_data.pop("ai_budget", None)
        await handle_part_intent(message, context, intent)
        return
    candidate = await fill_registered_plate(candidate, message.text or "")
    draft = merge_correction(draft, candidate)
    context.user_data["ai_budget"] = draft
    await save_active_draft(draft)
    if await offer_ai_customer_suggestion(message, context, draft):
        return
    await continue_ai_budget(update, context, message, draft)


SUGGESTED_CUSTOMER_FIELDS = ("customer_type", "customer_phone", "customer_address", "customer_cuit")


@sync_to_async
def find_customer_suggestions(plate, customer_name):
    """Distinct data sets of registered customers with this name; empty when the plate is already registered."""
    if Vehicle.objects.filter(normalized_plate=normalize_plate(plate)).exists():
        return []
    options = []
    for vehicle in Vehicle.objects.filter(customer_name__iexact=customer_name).order_by("pk"):
        option = {"customer_name": vehicle.customer_name,
                  **{field: getattr(vehicle, field) or None for field in SUGGESTED_CUSTOMER_FIELDS}}
        if option not in options:
            options.append(option)
    return options


async def offer_ai_customer_suggestion(message, context, draft):
    """Suggest registered customer data for a new plate; returns True when the operator must answer first."""
    name = (draft.get("customer_name") or "").strip()
    if not draft.get("plate") or not name or draft.get("customer_suggestion_for") == name.casefold():
        return False
    options = [option for option in await find_customer_suggestions(draft["plate"], name)
               if any(option[field] and not draft.get(field) for field in SUGGESTED_CUSTOMER_FIELDS)]
    if not options:
        return False
    context.user_data["ai_customer_suggestion"] = options
    labels = {"municipalidad": "Municipalidad", "particular": "Particular"}
    lines = [f"Ya hay vehículos registrados de {options[0]['customer_name']}. Sugiero estos datos:"]
    for number, option in enumerate(options, start=1):
        prefix = f"{number}) " if len(options) > 1 else ""
        lines.append(
            f"{prefix}Tipo: {labels.get(option['customer_type'], option['customer_type'])}; "
            f"teléfono: {option['customer_phone'] or 'sin registrar'}; "
            f"dirección: {option['customer_address'] or 'sin registrar'}; "
            f"CUIT: {option['customer_cuit'] or 'sin registrar'}."
        )
    lines.append("Los datos que ya indicaste en el mensaje no se reemplazan. Nada se guarda hasta confirmar el presupuesto. "
                 + ("¿Cuál usar, o prefieres corregirlos?" if len(options) > 1 else "¿Usar estos datos o corregirlos?"))
    buttons = [InlineKeyboardButton("Usar datos sugeridos" if len(options) == 1 else f"Usar datos {number}",
                                    callback_data=f"ai-customer:accept:{number - 1}")
               for number in range(1, len(options) + 1)]
    buttons.append(InlineKeyboardButton("Corregir", callback_data="ai-customer:correct"))
    await message.reply_text("\n".join(lines), reply_markup=InlineKeyboardMarkup([[button] for button in buttons]))
    return True


async def ai_customer_suggestion_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not is_authorized(update):
        await query.answer()
        await query.edit_message_text("Esta cuenta no está autorizada para operar el taller.")
        return
    await query.answer()
    options = context.user_data.pop("ai_customer_suggestion", None)
    draft = context.user_data.get("ai_budget")
    parts = query.data.split(":")
    action = parts[1] if len(parts) > 1 else ""
    if not options or draft is None or action not in {"accept", "correct"}:
        await query.edit_message_text("Esta sugerencia ya no está disponible.")
        return
    if action == "accept":
        try:
            option = options[int(parts[2])]
        except (IndexError, ValueError):
            context.user_data["ai_customer_suggestion"] = options
            await query.edit_message_text("Esta opción no es válida.")
            return
        for field in SUGGESTED_CUSTOMER_FIELDS:
            if option[field] and not draft.get(field):
                draft[field] = option[field]
        await query.edit_message_text("Datos del cliente sugeridos aplicados al borrador; el mensaje tiene prioridad.")
    else:
        await query.edit_message_text("Entendido: no uso los datos sugeridos.")
    draft["customer_suggestion_for"] = (draft.get("customer_name") or "").strip().casefold()
    context.user_data["ai_budget"] = draft
    await save_active_draft(draft)
    await continue_ai_budget(update, context, query.message, draft)


async def continue_ai_budget(update, context, message, draft):
    reviews = await find_ai_catalog_reviews(draft)
    for review in reviews:
        item = draft["items"][review["item_index"]]
        if item.get("unit_price") is None:
            item["unit_price"] = review["suggested_price"]
            item["total_price"] = None
    if reviews:
        draft["uncertainties"] = [value for value in draft.get("uncertainties", [])
                                  if value != "El repuesto requiere un precio unitario explícito; no se calcula desde un precio total."]
        draft["uncertainties"] = validate_candidate(draft)["uncertainties"]
    if await ai_budget_is_complete(draft):
        # A complete natural-language request enters the existing confirmation
        # flow directly; no second /presupuesto command is needed.
        draft["ai_catalog_reviews"] = reviews
        context.user_data["ai_budget"] = draft
        await start_budget(update, context)
    else:
        await show_ai_budget_draft(message, draft)


async def ai_budget_is_complete(draft):
    """Return whether an AI draft can be presented as a budget for confirmation."""
    checked = validate_candidate(draft)
    required = ("plate", "make", "model", "customer_type", "customer_name",
                "customer_phone", "description", "labor_amount")
    if any(checked.get(field) is None or checked.get(field) == "" for field in required) or checked.get("uncertainties"):
        return False
    items = checked.get("items", [])
    if not items and not checked.get("labor_only"):
        return False
    return all(item.get("description", "").strip() and item.get("quantity")
               and item.get("unit_price") is not None for item in items)


async def find_ai_catalog_reviews(draft):
    """Collect historical references for matching parts; never persist suggestions."""
    reviews = []
    for index, item in enumerate(draft.get("items", [])):
        part = await find_catalog_part(item["description"])
        if part:
            reviews.append({"item_index": index, "suggested_price": part.suggested_unit_price,
                            "extracted_price": item.get("unit_price")})
    return reviews


async def show_ai_catalog_review(message, draft, index=0):
    review = draft["ai_catalog_reviews"][index]
    item = draft["items"][review["item_index"]]
    historical = format_money(review["suggested_price"])
    informed = (f"Precio expresado en el mensaje: {format_money(review['extracted_price'])}. "
                if review["extracted_price"] is not None else "")
    await message.reply_text(
        f"Referencia histórica para {item['description']}: {historical}. "
        f"Es un dato anterior, no una cotización actual. {informed}Elige el precio a usar:",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("Usar histórico", callback_data=f"budget:ai-catalog:accept:{index}"),
            *([InlineKeyboardButton("Mantener informado", callback_data=f"budget:ai-catalog:keep:{index}")]
              if review["extracted_price"] is not None else []),
            InlineKeyboardButton("Reemplazar", callback_data=f"budget:ai-catalog:replace:{index}"),
        ]]),
    )


async def draft_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not is_authorized(update):
        await query.answer()
        await query.edit_message_text("Esta cuenta no está autorizada para operar el taller.")
        return
    await query.answer()
    action = query.data.removeprefix("draft:")
    if action == "discard":
        await delete_active_draft()
        context.user_data.pop("ai_budget", None)
        await query.edit_message_text("Borrador descartado y eliminado.")
    elif action == "continue":
        draft = await get_active_draft()
        if draft is None:
            await query.edit_message_text("El borrador ya no existe o expiró. Puedes iniciar uno nuevo.")
            return
        context.user_data.clear()
        context.user_data["ai_budget"] = draft
        await query.edit_message_text("Borrador recuperado. Responde las preguntas pendientes o envía una corrección.")
        await show_ai_budget_draft(query.message, draft)


@sync_to_async
def get_budget_vehicle(vehicle_id):
    return Vehicle.objects.get(pk=vehicle_id)


async def optional_data_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not is_authorized(update):
        await query.answer()
        await query.edit_message_text("Esta cuenta no está autorizada para operar el taller.")
        return
    await query.answer()
    draft = context.user_data.get("ai_budget")
    vehicle_id = context.user_data.pop("optional_replacement_vehicle", None)
    if not draft or not vehicle_id:
        await query.edit_message_text("Esta confirmación ya no está disponible.")
        return
    if query.data == "optional:keep":
        vehicle = await get_budget_vehicle(vehicle_id)
        for field in ("color", "customer_address", "customer_cuit"):
            if draft.get(field) and getattr(vehicle, field) and draft[field] != getattr(vehicle, field):
                draft[field] = None
    elif query.data == "optional:replace":
        draft["optional_replacement_confirmed"] = True
    else:
        context.user_data["optional_replacement_vehicle"] = vehicle_id
        await query.edit_message_text("Esta opción no es válida.")
        return
    context.user_data["ai_budget"] = draft
    await query.edit_message_text("Datos opcionales revisados; continúo con el presupuesto.")
    await start_budget(update, context)


async def show_ai_budget_draft(message, draft):
    """Show draft/missing fields only; never create a vehicle, catalog row, or budget here."""
    from tallerweb.models import normalize_plate

    draft.update(validate_candidate(draft))

    if draft.get("plate"):
        vehicle = await find_vehicle(normalize_plate(draft["plate"]))
        if vehicle:
            known = {"make": vehicle.make, "model": vehicle.model, "customer_type": vehicle.customer_type,
                     "customer_name": vehicle.customer_name, "customer_phone": vehicle.customer_phone,
                     "color": vehicle.color, "customer_address": vehicle.customer_address,
                     "customer_cuit": vehicle.customer_cuit}
            for key, value in known.items():
                if draft.get(key) and draft[key] != value:
                    draft.setdefault("uncertainties", []).append(f"{key}: el vehículo registrado tiene otro dato; confirma o corrige.")
                elif not draft.get(key):
                    draft[key] = value

    missing = []
    for key, label in (("plate", "patente"), ("make", "marca"), ("model", "modelo"),
                       ("customer_type", "tipo de cliente (Municipalidad o particular)"),
                       ("customer_name", "nombre del cliente"), ("customer_phone", "teléfono del cliente"),
                       ("description", "descripción del trabajo"), ("labor_amount", "importe total de mano de obra")):
        if draft.get(key) is None or draft.get(key) == "":
            missing.append(label)
    if not draft.get("items") and not draft.get("labor_only"):
        missing.append("repuestos o confirmar que es solo mano de obra")
    ambiguous = any(not item.get("description", "").strip() or item.get("quantity") is None
                    or item.get("unit_price") is None
                    for item in draft.get("items", []))
    if ambiguous:
        missing.append("aclarar descripción, cantidad y precio unitario de cada repuesto")
    if draft.get("items") and draft.get("labor_only"):
        missing.append("aclarar si se incluyen repuestos o el trabajo es solo mano de obra")
    missing.extend(draft.get("uncertainties", []))
    item_lines = []
    parts_subtotal = Decimal("0")
    for item in draft.get("items", []):
        if item.get("unit_price") is not None and item.get("quantity"):
            subtotal = money(Decimal(str(item["unit_price"])) * int(item["quantity"]))
            parts_subtotal += subtotal
            item_lines.append(
                f"{item['description']}: {item['quantity']} × {format_money(item['unit_price'])} "
                f"= {format_money(subtotal)}"
                + (f" · Observación: {item['observation']}" if item.get("observation") else "")
            )
        else:
            quantity = item.get("quantity") if item.get("quantity") is not None else "pendiente"
            price = format_money(item["unit_price"]) if item.get("unit_price") is not None else "pendiente"
            item_lines.append(f"{item.get('description') or 'Repuesto pendiente'}: {quantity} × {price} = pendiente"
                              + (f" · Observación: {item['observation']}" if item.get("observation") else ""))

    lines = [
        "Borrador (sin guardar):",
        f"Vehículo: {draft.get('plate') or 'pendiente'} · {draft.get('make') or 'pendiente'} {draft.get('model') or 'pendiente'}",
        f"Cliente: {draft.get('customer_name') or 'pendiente'}",
        draft.get("description") or "Trabajo pendiente",
        *item_lines,
        (f"Mano de obra: {format_money(draft['labor_amount'])}"
         + (f" · Observación: {draft['labor_observation']}" if draft.get("labor_observation") else ""))
        if draft.get("labor_amount") is not None
        else "Mano de obra: pendiente",
    ]
    for field, label in (("color", "Color"), ("customer_address", "Dirección del cliente"),
                         ("customer_cuit", "CUIT del cliente")):
        if draft.get(field):
            lines.append(f"{label}: {draft[field]}")
    if missing:
        lines.append("TOTAL ESTIMADO: pendiente (faltan datos o aclaraciones).")
        lines.append("Para completar el borrador necesito: " + "; ".join(dict.fromkeys(missing)) + ".")
    else:
        total = money(parts_subtotal + Decimal(str(draft["labor_amount"])))
        lines.append(f"TOTAL ESTIMADO: {format_money(total)}")
        lines.append("Puedes responder con correcciones en lenguaje natural o usar /presupuesto para revisar y confirmar.")
    await message.reply_text("\n".join(lines))


async def start_ai_budget(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        await update.effective_message.reply_text("Esta cuenta no está autorizada para operar el taller.")
        return
    if not settings.OPENAI_ENABLED or not settings.OPENAI_API_KEY:
        await update.effective_message.reply_text("La interpretación con IA está deshabilitada; usa /presupuesto.")
        return
    if await offer_draft_actions(update.effective_message):
        return
    context.user_data.clear()
    context.user_data["ai_budget"] = {}
    await collect_ai_budget(update, context)


find_part_matches = sync_to_async(part_ops.find_matches)
create_catalog_part = sync_to_async(part_ops.create_part)
get_catalog_part_by_id = sync_to_async(part_ops.get_part)
apply_part_price_change = sync_to_async(part_ops.apply_price_change)
apply_new_part_price = sync_to_async(part_ops.apply_new_part_price)

UNAUTHORIZED = "Esta cuenta no está autorizada para operar el taller."
PART_KINDS = {"consultar_precio": "query", "crear_repuesto": "create", "cambiar_precio": "price"}
PART_MENU = (("query", "Consultar precio"), ("create", "Crear repuesto"), ("price", "Cambiar precio"))
STALE_PART_BUTTON = "Este botón ya no está disponible. No se aplicó ningún cambio."


def format_date(moment):
    return timezone.localtime(moment).strftime("%d/%m/%Y")


def part_reference(part):
    return (f"Último precio guardado de {part.description}: {format_money(part.suggested_unit_price)} "
            f"(actualizado el {format_date(part.updated_at)}). "
            "Es una referencia histórica, no una cotización actual.")


def draft_item_indexes(draft, names):
    """Indexes of draft rows whose description equals one of `names`."""
    wanted = {part_ops.normalize_name(name) for name in names}
    return [index for index, item in enumerate((draft or {}).get("items", []))
            if part_ops.normalize_name(item.get("description", "")) in wanted]


def open_budget_draft(context):
    """Return the active draft and its storage kind, preferring the guided flow."""
    if context.user_data.get("budget") is not None:
        return "guided", context.user_data["budget"]
    if context.user_data.get("ai_budget") is not None:
        return "ai", context.user_data["ai_budget"]
    return None, None


async def start_part(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Guided /repuesto: works without AI and preserves any open budget draft."""
    if not is_authorized(update):
        await update.effective_message.reply_text(UNAUTHORIZED)
        return
    ai_draft = context.user_data.get("ai_budget")
    guided_draft = context.user_data.get("budget")
    guided_step = context.user_data.get("budget_step")
    context.user_data.clear()
    if ai_draft:
        context.user_data["ai_budget"] = ai_draft
    if guided_draft:
        context.user_data["budget"] = guided_draft
        context.user_data["budget_step"] = guided_step
    await update.effective_message.reply_text(
        "¿Qué quieres hacer con el catálogo de precios?",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(label, callback_data=f"part:menu:{mode}")]
                                           for mode, label in PART_MENU]),
    )


async def collect_part_flow(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    flow = context.user_data["part_flow"]
    value = (message.text or "").strip()
    if flow["step"] == "name":
        try:
            flow["name"] = part_ops.clean_name(value)
        except ValueError as error:
            await message.reply_text(f"{error} Inténtalo de nuevo o usa /cancelar.")
            return
        if flow["mode"] == "query":
            context.user_data.pop("part_flow")
            await process_part_request(message, context, "query", flow["name"], None)
            return
        flow["step"] = "price"
        await message.reply_text("Escribe el precio unitario en ARS (se aceptan centavos; no uses separador de miles).")
        return
    try:
        price = part_ops.clean_price(value)
    except ValueError as error:
        await message.reply_text(f"{error} Inténtalo de nuevo o usa /cancelar.")
        return
    context.user_data.pop("part_flow")
    await process_part_request(message, context, flow["mode"], flow["name"], price)


async def handle_part_intent(message, context, intent):
    """Route a natural-language catalog request already classified by the AI."""
    kind = PART_KINDS.get(intent["intent"])
    if kind is None:
        await message.reply_text(
            "No me quedó claro qué necesitas. ¿Quieres preparar un presupuesto, o consultar, crear o cambiar "
            "el precio de un repuesto? Escríbelo de nuevo, o usa /repuesto para el asistente guiado."
        )
        return
    # A number in the text that the AI did not turn into a price (negative, zero, absurd) deserves an
    # explanation, not the generic question.
    unreadable_price = (kind != "query" and intent.get("part_price") is None
                        and any(character.isdigit() for character in (message.text or "")))
    await process_part_request(message, context, kind, intent.get("part_name"), intent.get("part_price"),
                               unreadable_price=unreadable_price)


async def process_part_request(message, context, kind, name, price, unreadable_price=False):
    """Resolve a part by name and answer, ask which part is meant, or show a summary to confirm."""
    try:
        name = part_ops.clean_name(name)
    except ValueError:
        await message.reply_text("No identifiqué el nombre del repuesto. Escríbelo de nuevo, por ejemplo: "
                                 "\"¿cuánto tengo el kit de embrague?\".")
        return
    if kind != "query":
        if price is None and unreadable_price:
            await message.reply_text(f"No pude tomar un precio válido para {name}: debe ser un importe mayor que "
                                     "cero y razonable. ¿Cuál es el precio unitario? Envíalo junto con el nombre, "
                                     "por ejemplo: \"el kit de embrague sale 1450000\".")
            return
        if price is None:
            await message.reply_text(f"¿Cuál es el precio unitario de {name}? Envíalo junto con el nombre, "
                                     "por ejemplo: \"el kit de embrague sale 1450000\".")
            return
        try:
            price = part_ops.clean_price(price)
        except ValueError as error:
            await message.reply_text(str(error))
            return
    exact, similar = await find_part_matches(name)
    op = {"key": uuid.uuid4().hex[:16], "kind": kind, "name": name, "price": price, "target": None,
          "candidates": [{"id": part.pk, "name": part.description} for part in exact + similar]}
    context.user_data["part_op"] = op
    if kind == "query":
        if exact:
            if len(exact) > 1:
                await ask_which_part(message, op, f"Hay varias coincidencias exactas para \"{name}\". ¿Cuál quieres consultar?",
                                     allow_new=False)
            else:
                context.user_data.pop("part_op")
                await message.reply_text(part_reference(exact[0]))
        elif similar:
            await ask_which_part(message, op, f"No tengo \"{name}\" con ese nombre exacto. ¿Cuál de estos quieres consultar?",
                                 allow_new=False)
        else:
            context.user_data.pop("part_op")
            await message.reply_text(f"No encuentro \"{name}\" en el catálogo de precios.")
        return
    if len(exact) > 1:
        await ask_which_part(message, op, f"Hay varias coincidencias exactas para \"{name}\". ¿Cuál es el repuesto?",
                             allow_new=False)
    elif exact and kind == "price":
        op["target"] = op["candidates"][0]
        await continue_part_op(message, context, op, exact[0])
    elif exact:
        await ask_which_part(message, op, f"Ya existe \"{exact[0].description}\" en el catálogo "
                             f"({format_money(exact[0].suggested_unit_price)}). ¿Quieres cambiar su precio?", allow_new=False)
    elif similar:
        await ask_which_part(message, op, f"Hay repuestos parecidos a \"{name}\". ¿Cuál es, o es uno nuevo?",
                             allow_new=True)
    else:
        await offer_new_part(message, context, op)


async def offer_new_part(message, context, op):
    """A part that is not in the catalog: if the open draft has its row, ask the scope too."""
    _, draft = open_budget_draft(context)
    rows = draft_item_indexes(draft, [op["name"]]) if op["kind"] == "price" else []
    if not rows:
        op["kind"] = "create"
        await show_part_summary(message, op)
        return
    row = draft["items"][rows[0]]
    op["target"] = None
    op["new_part"] = True
    op["name"] = " ".join(row["description"].split())  # the row's own spelling is what the catalog gets
    op["row_price"] = clean_row_price(row.get("unit_price"), None)
    op["old_price"] = op["row_price"] if op["row_price"] is not None else op["price"]
    op["stage"] = "scope"
    await message.reply_text(
        f"Cambiar {op['name']} a {format_money(op['price'])}. Ese repuesto está en el borrador de presupuesto "
        "abierto pero no en el catálogo. ¿Dónde aplico el cambio?",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Crear en catálogo", callback_data=f"part:scope:{op['key']}:catalog")],
            [InlineKeyboardButton("Solo este presupuesto", callback_data=f"part:scope:{op['key']}:budget")],
            [InlineKeyboardButton("Catálogo y este presupuesto", callback_data=f"part:scope:{op['key']}:both")],
            [InlineKeyboardButton("Cancelar", callback_data=f"part:cancel:{op['key']}")],
        ]),
    )


def clean_row_price(value, fallback):
    try:
        return part_ops.clean_price(value)
    except ValueError:
        return fallback


async def ask_which_part(message, op, text, allow_new):
    op["stage"] = "pick"
    buttons = [[InlineKeyboardButton(candidate["name"][:60], callback_data=f"part:pick:{op['key']}:{index}")]
               for index, candidate in enumerate(op["candidates"])]
    if allow_new:
        buttons.append([InlineKeyboardButton("Es uno nuevo", callback_data=f"part:pick:{op['key']}:new")])
    buttons.append([InlineKeyboardButton("Cancelar", callback_data=f"part:cancel:{op['key']}")])
    await message.reply_text(text, reply_markup=InlineKeyboardMarkup(buttons))


async def continue_part_op(message, context, op, part):
    """A price change on a known part: ask the scope if an open draft has that row."""
    op["old_price"] = part.suggested_unit_price
    _, draft = open_budget_draft(context)
    if draft_item_indexes(draft, [part.description, op["name"]]):
        op["stage"] = "scope"
        await message.reply_text(
            f"Cambiar {part.description} a {format_money(op['price'])}. Hay un borrador de presupuesto abierto "
            "con ese repuesto. ¿Dónde aplico el cambio?",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Solo catálogo", callback_data=f"part:scope:{op['key']}:catalog")],
                [InlineKeyboardButton("Solo este presupuesto", callback_data=f"part:scope:{op['key']}:budget")],
                [InlineKeyboardButton("Catálogo y este presupuesto", callback_data=f"part:scope:{op['key']}:both")],
                [InlineKeyboardButton("Cancelar", callback_data=f"part:cancel:{op['key']}")],
            ]),
        )
        return
    await show_part_summary(message, op)


SCOPE_TEXT = {"catalog": "Se aplicará solo al catálogo; el borrador no cambia.",
              "budget": "Se aplicará solo al borrador de presupuesto; el catálogo no cambia.",
              "both": "Se aplicará al catálogo y al borrador de presupuesto."}


NEW_PART_SCOPE_TEXT = {"catalog": "Se creará en el catálogo; el borrador no cambia.",
                       "budget": "Se corregirá solo el borrador de presupuesto; el catálogo no cambia.",
                       "both": "Se creará en el catálogo y se corregirá el borrador de presupuesto."}


async def show_part_summary(message, op):
    op["stage"] = "confirm"
    if op.get("new_part"):
        if op["scope"] == "budget":
            lines = [f"{op['name']}: {format_money(op['old_price'])} → {format_money(op['price'])}"]
        else:
            lines = [f"Nuevo repuesto: {op['name']}: {format_money(op['price'])}"]
        lines.append(NEW_PART_SCOPE_TEXT[op["scope"]])
    elif op["kind"] == "create":
        lines = [f"Nuevo repuesto: {op['name']}: {format_money(op['price'])}"]
    else:
        name = op["target"]["name"] if op.get("target") else op["name"]
        lines = [f"{name}: {format_money(op['old_price'])} → {format_money(op['price'])}"]
        if op.get("scope"):
            lines.append(SCOPE_TEXT[op["scope"]])
    lines.append("Nada se guarda hasta que confirmes.")
    await message.reply_text("\n".join(lines), reply_markup=InlineKeyboardMarkup([[
        InlineKeyboardButton("Confirmar", callback_data=f"part:confirm:{op['key']}"),
        InlineKeyboardButton("Cancelar", callback_data=f"part:cancel:{op['key']}"),
    ]]))


async def part_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    if not is_authorized(update):
        await query.edit_message_text(UNAUTHORIZED)
        return
    parts = query.data.split(":")
    action = parts[1] if len(parts) > 1 else ""
    if action == "menu":
        mode = parts[2] if len(parts) > 2 else ""
        if mode not in dict(PART_MENU):
            await query.edit_message_text(STALE_PART_BUTTON)
            return
        context.user_data["part_flow"] = {"mode": mode, "step": "name"}
        await query.edit_message_text("Escribe el nombre del repuesto. Usa /cancelar para salir.")
        return
    op = context.user_data.get("part_op")
    if len(parts) < 3 or not op or op["key"] != parts[2]:
        await query.edit_message_text(STALE_PART_BUTTON)
        return
    required_stage = {"pick": "pick", "scope": "scope", "confirm": "confirm"}.get(action)
    if required_stage and op.get("stage") != required_stage:
        await query.edit_message_text(STALE_PART_BUTTON)
        return
    if action == "cancel":
        context.user_data.pop("part_op", None)
        await query.edit_message_text("Cancelado. No se cambió nada.")
    elif action == "pick":
        op["stage"] = "processing"
        await part_pick(query, context, op, parts[3] if len(parts) > 3 else "")
    elif action == "scope":
        op["stage"] = "processing"
        scope = parts[3] if len(parts) > 3 else ""
        if (scope not in SCOPE_TEXT or op["kind"] != "price"
                or not (op.get("target") or op.get("new_part"))):
            await query.edit_message_text(STALE_PART_BUTTON)
            return
        op["scope"] = scope
        await query.edit_message_text("Elegiste: " + SCOPE_TEXT[scope])
        await show_part_summary(query.message, op)
    elif action == "confirm":
        # Pop first: a repeated or concurrent tap finds nothing to apply.
        context.user_data.pop("part_op", None)
        await apply_part_op(query, context, op)
    else:
        await query.edit_message_text(STALE_PART_BUTTON)


async def part_pick(query, context, op, choice):
    if choice == "new" and op["kind"] != "query":
        op["target"] = None
        await query.edit_message_text("Se tratará como repuesto nuevo.")
        await offer_new_part(query.message, context, op)
        return
    try:
        candidate = op["candidates"][int(choice)]
    except (ValueError, IndexError):
        await query.edit_message_text(STALE_PART_BUTTON)
        return
    part = await get_catalog_part_by_id(candidate["id"])
    if part is None:
        context.user_data.pop("part_op", None)
        await query.edit_message_text("Ese repuesto ya no existe en el catálogo. No se cambió nada.")
        return
    if op["kind"] == "query":
        context.user_data.pop("part_op", None)
        await query.edit_message_text(part_reference(part))
        return
    op["kind"], op["target"] = "price", candidate
    await query.edit_message_text(f"Elegiste {part.description}.")
    await continue_part_op(query.message, context, op, part)


def reprice_draft(draft_kind, draft, indexes, price):
    updated = deepcopy(draft)
    for index in indexes:
        updated["items"][index]["unit_price"] = price
        if draft_kind == "guided":
            updated["items"][index]["subtotal"] = money(Decimal(str(updated["items"][index]["quantity"])) * price)
        else:
            updated["items"][index]["total_price"] = None
    if draft_kind == "guided":
        updated["confirmation_key"] = str(uuid.uuid4())
    return updated


async def apply_new_part_op(query, context, op):
    scope = op["scope"]
    draft_kind, draft = open_budget_draft(context)
    indexes = draft_item_indexes(draft, [op["name"]]) if scope in {"budget", "both"} else []
    if scope in {"budget", "both"} and not indexes:
        await query.edit_message_text("El borrador ya no tiene ese repuesto. No se cambió nada.")
        return
    if indexes and op.get("row_price") is not None and any(
            clean_row_price(draft["items"][index].get("unit_price"), None) != op["row_price"] for index in indexes):
        await query.edit_message_text("El precio en el borrador cambió desde el resumen. No se cambió nada; "
                                      "vuelve a iniciar la operación.")
        return
    updated_draft = reprice_draft(draft_kind, draft, indexes, op["price"]) if indexes else None
    persisted = json_safe(updated_draft) if draft_kind == "ai" and indexes else None
    part, applied = await apply_new_part_price(op["name"], op["price"], create_catalog=scope in {"catalog", "both"},
                                               draft_data=persisted)
    if not applied:
        await query.edit_message_text(f"\"{part.description}\" ya existe en el catálogo; no se creó otro ni se "
                                      "cambió nada. Vuelve a iniciar la operación.")
        return
    lines = []
    if part is not None:
        lines.append(f"Repuesto creado: {part.description} a {format_money(part.suggested_unit_price)}.")
    if indexes:
        context.user_data["budget" if draft_kind == "guided" else "ai_budget"] = updated_draft
        lines.append(f"Borrador actualizado: {op['name']} a {format_money(op['price'])}.")
    await query.edit_message_text("\n".join(lines))
    if indexes:
        if draft_kind == "guided":
            await show_budget_summary(query.message, updated_draft)
        else:
            await show_ai_budget_draft(query.message, updated_draft)


async def apply_part_op(query, context, op):
    scope = op.get("scope", "catalog")
    if op.get("new_part"):
        await apply_new_part_op(query, context, op)
        return
    if op["kind"] == "create":
        part, created = await create_catalog_part(op["name"], op["price"])
        if created:
            await query.edit_message_text(f"Repuesto creado: {part.description} a {format_money(part.suggested_unit_price)}.")
        else:
            await query.edit_message_text(f"\"{part.description}\" ya existe en el catálogo; no se creó otro ni se cambió su precio.")
        return
    draft_kind, draft = open_budget_draft(context)
    names = [op["target"]["name"], op["name"]]
    indexes = draft_item_indexes(draft, names) if scope in {"budget", "both"} else []
    if scope in {"budget", "both"} and not indexes:
        await query.edit_message_text("El borrador ya no tiene ese repuesto. No se cambió nada.")
        return
    updated_draft = reprice_draft(draft_kind, draft, indexes, op["price"]) if indexes else None
    if draft_kind == "ai" and indexes:
        persisted_draft = json_safe(updated_draft)
    else:
        persisted_draft = None
    part, applied = await apply_part_price_change(
        op["target"]["id"], op["old_price"], op["price"],
        update_catalog=scope in {"catalog", "both"},
        draft_data=persisted_draft,
    )
    if part is None:
        await query.edit_message_text("Ese repuesto ya no existe en el catálogo. No se cambió nada.")
        return
    if not applied:
        await query.edit_message_text(
            "El precio del catálogo cambió desde el resumen. No se aplicó el cambio; vuelve a iniciar la operación."
        )
        return
    lines = []
    if scope in {"catalog", "both"}:
        lines.append(f"Catálogo actualizado: {part.description} a {format_money(part.suggested_unit_price)}.")
    if indexes:
        if draft_kind == "guided":
            context.user_data["budget"] = updated_draft
        else:
            context.user_data["ai_budget"] = updated_draft
        lines.append(f"Borrador actualizado: {op['target']['name']} a {format_money(op['price'])}.")
    await query.edit_message_text("\n".join(lines))
    if indexes:
        if draft_kind == "guided":
            await show_budget_summary(query.message, updated_draft)
        else:
            await show_ai_budget_draft(query.message, updated_draft)


def format_vehicle(vehicle: Vehicle, heading: str) -> str:
    lines = [
        f"{heading}\nPatente: {vehicle.plate}\nMarca: {vehicle.make}\nModelo: {vehicle.model}\n"
        f"Cliente: {vehicle.get_customer_type_display()} — {vehicle.customer_name}\n"
        f"Teléfono: {vehicle.customer_phone}"
    ]
    if vehicle.color:
        lines.append(f"Color: {vehicle.color}")
    if vehicle.customer_address:
        lines.append(f"Dirección del cliente: {vehicle.customer_address}")
    if vehicle.customer_cuit:
        lines.append(f"CUIT del cliente: {vehicle.customer_cuit}")
    return "\n".join(lines)


class Command(BaseCommand):
    help = "Inicia el bot local de Telegram (requiere conexión a Internet)."

    def handle(self, *args, **options):
        if not settings.TELEGRAM_BOT_TOKEN:
            raise CommandError("Configura TELEGRAM_BOT_TOKEN en .env.")
        if not settings.TELEGRAM_ALLOWED_USER_ID:
            raise CommandError("Configura TELEGRAM_ALLOWED_USER_ID en .env.")
        application = Application.builder().token(settings.TELEGRAM_BOT_TOKEN).build()
        application.add_handler(CommandHandler("start", reply_to_authorized))
        application.add_handler(CommandHandler("vehiculo", start_vehicle))
        application.add_handler(CommandHandler("presupuesto", start_budget))
        application.add_handler(CommandHandler("borrador", start_ai_budget))
        application.add_handler(CommandHandler("corregir", start_revision))
        application.add_handler(CommandHandler("listo", budget_done))
        application.add_handler(CommandHandler("cancelar", cancel_budget))
        application.add_handler(CommandHandler("reenviar", resend_budget))
        application.add_handler(CommandHandler("repuesto", start_part))
        application.add_handler(CallbackQueryHandler(part_callback, pattern=r"^part:"))
        application.add_handler(CallbackQueryHandler(choose_customer_type, pattern=r"^customer:"))
        application.add_handler(CallbackQueryHandler(customer_suggestion_callback, pattern=r"^customer-suggestion:"))
        application.add_handler(CallbackQueryHandler(ai_customer_suggestion_callback, pattern=r"^ai-customer:"))
        application.add_handler(CallbackQueryHandler(skip_optional_vehicle_field, pattern=r"^vehicle:skip$"))
        application.add_handler(CallbackQueryHandler(optional_data_callback, pattern=r"^optional:"))
        application.add_handler(CallbackQueryHandler(draft_callback, pattern=r"^draft:"))
        application.add_handler(CallbackQueryHandler(budget_callback, pattern=r"^budget:"))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, collect_vehicle_field))
        self.stdout.write("Bot iniciado. Presiona Ctrl+C para detenerlo.")
        application.run_polling(allowed_updates=Update.ALL_TYPES)
