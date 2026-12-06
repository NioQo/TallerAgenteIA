"""Carga explícita de repuestos ficticios con precio de venta y de compra para mostrar el margen en la web.

Uso, desde la raíz del repo: python -m scripts.demo_repuestos --apply
Se puede repetir: solo agrega los repuestos cuyo nombre todavía no está en el catálogo y nunca modifica los
que ya existen.
"""
import argparse
import os
from decimal import Decimal

from django.db import transaction

# (repuesto, precio de venta, precio de compra o None si no se conoce)
DEMO_PARTS = (
    ("Filtro de aceite", "18500", "11200"),
    ("Filtro de aire", "21000", "13500"),
    ("Bujía de encendido", "9800", "6100"),
    ("Juego de pastillas delanteras", "73000", "48000"),
    ("Disco de freno delantero", "55000", "39000"),
    ("Correa de distribución", "64000", "41000"),
    ("Bomba de agua", "79000", "52000"),
    ("Amortiguador delantero", "95000", "71000"),
    ("Batería 12V 65Ah", "189000", "152000"),
    ("Aceite de motor 5W30 (litro)", "15500", "9900"),
    # El proveedor subió el precio y el catálogo quedó atrasado: se vende con pérdida.
    ("Líquido de frenos DOT 4", "14000", "15200"),
    # Sin precio de compra conocido: la web muestra "—" en compra y margen.
    ("Lámpara H4", "7500", None),
)


def load_demo_parts():
    """Crea los repuestos de la demo que falten. Devuelve cuántos se crearon."""
    from tallerweb.models import PartCatalog
    from tallerweb.part_ops import normalize_name

    created = 0
    with transaction.atomic():
        existing = {normalize_name(name) for name in PartCatalog.objects.values_list("description", flat=True)}
        for name, sale, purchase in DEMO_PARTS:
            if normalize_name(name) in existing:
                continue
            PartCatalog.objects.create(description=name, suggested_unit_price=Decimal(sale),
                                       purchase_unit_price=None if purchase is None else Decimal(purchase))
            existing.add(normalize_name(name))
            created += 1
    return created


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", required=True,
                        help="Agrega los repuestos ficticios que falten en la base activa.")
    parser.parse_args()
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "taller.settings")
    import django
    django.setup()
    print(f"Repuestos nuevos: {load_demo_parts()}")


if __name__ == "__main__":
    main()
