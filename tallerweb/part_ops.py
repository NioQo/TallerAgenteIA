"""Catalog part operations used by the Telegram bot: matching, validation and writes.

The AI only proposes a name and a price. Everything here is deterministic and
runs before any catalog write.
"""

import difflib
import unicodedata
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import NamedTuple

from django.db import IntegrityError, transaction

from tallerweb.models import BudgetDraft, PartCatalog

MAX_PRICE = Decimal("9999999999.99")
MAX_NAME_LENGTH = 200
SIMILARITY_THRESHOLD = 0.75
MAX_SIMILAR = 5


def normalize_name(value: str) -> str:
    """Case, accent and spacing insensitive form used to compare part names."""
    decomposed = unicodedata.normalize("NFKD", value or "")
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(stripped.casefold().split())


def clean_name(value) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Falta el nombre del repuesto.")
    name = " ".join(value.split())
    if len(name) > MAX_NAME_LENGTH:
        raise ValueError(f"El nombre admite hasta {MAX_NAME_LENGTH} caracteres.")
    return name


def clean_price(value) -> Decimal:
    """Return a valid price or raise ValueError: non-negative, two decimals, in range."""
    try:
        if isinstance(value, str):
            value = value.strip().replace(",", ".")
        amount = Decimal(str(value))
        if (not amount.is_finite() or amount < 0 or amount.as_tuple().exponent < -2
                or amount > MAX_PRICE):
            raise InvalidOperation
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("El precio debe ser un número no negativo, con hasta dos decimales y dentro del rango permitido.")
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def clean_purchase_price(value):
    """Return None when left empty (unknown), otherwise a valid price above zero, or raise ValueError."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    amount = clean_price(value)
    if amount <= 0:
        raise ValueError("El precio de compra debe ser mayor que 0. Déjalo vacío si no lo conoces.")
    return amount


class Margin(NamedTuple):
    amount: Decimal   # sale price minus purchase price, in ARS
    percent: int      # markup over the purchase price, rounded to a whole number

    @property
    def is_loss(self):
        return self.amount < 0


def profit_margin(sale_price, purchase_price):
    """Profit margin as markup over the purchase price; None when the purchase price is unknown or zero."""
    if purchase_price is None or purchase_price <= 0:
        return None
    amount = Decimal(sale_price) - Decimal(purchase_price)
    percent = (amount * 100 / Decimal(purchase_price)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return Margin(amount.quantize(Decimal("0.01")), int(percent))


def _is_similar(query: str, candidate: str) -> float:
    """Return a similarity score above the threshold, or 0.0 if the names are unrelated."""
    if not query or not candidate:
        return 0.0
    if query in candidate or candidate in query:
        return 1.0
    query_tokens, candidate_tokens = set(query.split()), set(candidate.split())
    if query_tokens <= candidate_tokens or candidate_tokens <= query_tokens:
        return 0.95
    ratio = difflib.SequenceMatcher(None, query, candidate).ratio()
    return ratio if ratio >= SIMILARITY_THRESHOLD else 0.0


def _match_order(part):
    return part.description.casefold(), part.pk


def exact_catalog():
    """Index the catalog by normalized name, preferring the same match as the bot."""
    catalog = {}
    for part in sorted(PartCatalog.objects.all(), key=_match_order):
        catalog.setdefault(normalize_name(part.description), part)
    return catalog


def find_matches(name: str):
    """Return (exact, similar) lists; each list is ordered deterministically."""
    query = normalize_name(name)
    exact = []
    scored = []
    for part in PartCatalog.objects.all():
        candidate = normalize_name(part.description)
        if candidate == query:
            exact.append(part)
            continue
        score = _is_similar(query, candidate)
        if score:
            scored.append((score, part))
    exact.sort(key=_match_order)
    scored.sort(key=lambda pair: (-pair[0], pair[1].description.casefold(), pair[1].pk))
    return exact, [part for _, part in scored[:MAX_SIMILAR]]


def create_part(name: str, price) -> tuple:
    """Create a part unless one with the same name already exists. Returns (part, created)."""
    name, price = clean_name(name), clean_price(price)
    with transaction.atomic():
        existing, _ = find_matches(name)
        if existing:
            return existing[0], False
        try:
            with transaction.atomic():
                return PartCatalog.objects.create(description=name, suggested_unit_price=price), True
        except IntegrityError:
            existing, _ = find_matches(name)
            if existing:
                return existing[0], False
            raise


def set_part_price(part_id: int, price):
    """Set the latest price of an existing part. Returns the part, or None if it was deleted."""
    price = clean_price(price)
    with transaction.atomic():
        part = PartCatalog.objects.select_for_update().filter(pk=part_id).first()
        if part is None:
            return None
        part.suggested_unit_price = price
        part.save(update_fields=["suggested_unit_price", "updated_at"])
        return part


def apply_price_change(part_id: int, expected_price, price, *, update_catalog, draft_data=None):
    """Apply a confirmed price operation, rejecting stale summaries.

    When an AI draft is persisted, its JSON write and a catalog update share one
    transaction so a requested "both" operation cannot partially commit.
    Returns (part, applied); a missing part returns (None, False), while a
    changed price returns (part, False).
    """
    price = clean_price(price)
    expected_price = clean_price(expected_price)
    with transaction.atomic():
        part = PartCatalog.objects.select_for_update().filter(pk=part_id).first()
        if part is None or part.suggested_unit_price != expected_price:
            return part, False
        if update_catalog:
            part.suggested_unit_price = price
            part.save(update_fields=["suggested_unit_price", "updated_at"])
        if draft_data is not None:
            BudgetDraft.objects.update_or_create(slot="authorized", defaults={"data": draft_data})
        return part, True


def apply_new_part_price(name, price, *, create_catalog, draft_data=None):
    """Apply a confirmed price operation for a part that is not in the catalog yet.

    Creating the part and persisting the draft share one transaction. If the part
    appeared in the meantime nothing is written. Returns (part, applied); `part`
    is the created or conflicting catalog part, or None when only the draft changed.
    """
    with transaction.atomic():
        part = None
        if create_catalog:
            part, created = create_part(name, price)
            if not created:
                return part, False
        if draft_data is not None:
            BudgetDraft.objects.update_or_create(slot="authorized", defaults={"data": draft_data})
        return part, True


def get_part(part_id: int):
    return PartCatalog.objects.filter(pk=part_id).first()
