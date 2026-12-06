import re
import uuid

from django.db import models

# Longest observation accepted per budget line. Longer text is rejected, never truncated.
OBSERVATION_MAX_LENGTH = 300


def normalize_plate(value: str) -> str:
    """Return the canonical form used to identify a vehicle by its plate."""
    return re.sub(r"[^A-Z0-9]", "", value.upper())


class Vehicle(models.Model):
    class CustomerType(models.TextChoices):
        MUNICIPALITY = "municipalidad", "Municipalidad"
        PRIVATE = "particular", "Particular"

    plate = models.CharField("patente", max_length=20)
    normalized_plate = models.CharField("patente normalizada", max_length=20, unique=True, editable=False)
    make = models.CharField("marca", max_length=100)
    model = models.CharField("modelo", max_length=100)
    color = models.CharField("color", max_length=50, blank=True, default="")
    customer_type = models.CharField("tipo de cliente", max_length=20, choices=CustomerType.choices)
    customer_name = models.CharField("nombre del cliente", max_length=200)
    customer_phone = models.CharField("teléfono del cliente", max_length=50)
    customer_address = models.CharField("dirección del cliente", max_length=300, blank=True, default="")
    customer_cuit = models.CharField("CUIT del cliente", max_length=13, blank=True, default="")
    created_at = models.DateTimeField("fecha de registro", auto_now_add=True)

    class Meta:
        ordering = ["plate"]
        verbose_name = "vehículo"
        verbose_name_plural = "vehículos"

    def save(self, *args, **kwargs):
        self.plate = self.plate.strip().upper()
        self.normalized_plate = normalize_plate(self.plate)
        if kwargs.get("update_fields") and "plate" in kwargs["update_fields"]:
            kwargs["update_fields"] = {*kwargs["update_fields"], "normalized_plate"}
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.plate} — {self.make} {self.model}"


class PreviousPlate(models.Model):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="previous_plates")
    normalized_plate = models.CharField("patente normalizada", max_length=20, unique=True)
    changed_at = models.DateTimeField("fecha del cambio", auto_now_add=True)

    class Meta:
        ordering = ["-changed_at", "-pk"]
        verbose_name = "patente anterior"
        verbose_name_plural = "patentes anteriores"


class Budget(models.Model):
    class Status(models.TextChoices):
        PENDING = "pendiente", "Pendiente"
        APPROVED = "aprobado", "Aprobado"
        REJECTED = "rechazado", "Rechazado"
        COMPLETED = "trabajo terminado", "Trabajo terminado"

    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="budgets")
    previous_version = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT,
                                         related_name="next_versions")
    version = models.PositiveIntegerField("versión", default=1)
    number = models.CharField("número", max_length=32, unique=True)
    confirmation_key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField("fecha", auto_now_add=True)
    description = models.TextField("descripción del trabajo")
    labor_amount = models.DecimalField("mano de obra", max_digits=12, decimal_places=2)
    labor_observation = models.CharField("observación de la mano de obra", max_length=OBSERVATION_MAX_LENGTH,
                                         blank=True, default="")
    total = models.DecimalField("total", max_digits=12, decimal_places=2)
    status = models.CharField("estado", max_length=20, choices=Status.choices, default=Status.PENDING)
    pdf = models.FileField("PDF del presupuesto", upload_to="presupuestos/", blank=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        verbose_name = "presupuesto"
        verbose_name_plural = "presupuestos"

    def __str__(self):
        return self.number


class BudgetItem(models.Model):
    budget = models.ForeignKey(Budget, on_delete=models.CASCADE, related_name="items")
    description = models.CharField("repuesto", max_length=200)
    quantity = models.PositiveIntegerField("cantidad")
    unit_price = models.DecimalField("precio unitario", max_digits=12, decimal_places=2)
    subtotal = models.DecimalField("subtotal", max_digits=12, decimal_places=2)
    observation = models.CharField("observación", max_length=OBSERVATION_MAX_LENGTH, blank=True, default="")

    class Meta:
        ordering = ["pk"]
        verbose_name = "repuesto presupuestado"
        verbose_name_plural = "repuestos presupuestados"


class PartCatalog(models.Model):
    description = models.CharField("repuesto", max_length=200, unique=True)
    suggested_unit_price = models.DecimalField("precio de venta", max_digits=12, decimal_places=2)
    # Internal only: never shown on a budget or anything the customer receives.
    purchase_unit_price = models.DecimalField("precio de compra", max_digits=12, decimal_places=2,
                                              null=True, blank=True)
    updated_at = models.DateTimeField("última actualización", auto_now=True)

    class Meta:
        ordering = ["description"]
        verbose_name = "repuesto del catálogo de precios"
        verbose_name_plural = "repuestos del catálogo de precios"

    def __str__(self):
        return self.description

    @property
    def margin(self):
        """Profit margin as markup over the purchase price, or None when the purchase price is unknown."""
        from tallerweb.part_ops import profit_margin

        return profit_margin(self.suggested_unit_price, self.purchase_unit_price)


class BudgetDraft(models.Model):
    """The single recoverable, unconfirmed AI budget draft for the authorized operator."""
    slot = models.CharField(max_length=32, unique=True, default="authorized")
    data = models.JSONField(default=dict)
    updated_at = models.DateTimeField("última modificación", auto_now=True)

    class Meta:
        verbose_name = "borrador de presupuesto"
        verbose_name_plural = "borradores de presupuesto"


class WorkItem(models.Model):
    work = models.ForeignKey("CompletedWork", on_delete=models.CASCADE, related_name="items")
    description = models.CharField("repuesto", max_length=200)
    quantity = models.PositiveIntegerField("cantidad")

    class Meta:
        ordering = ["pk"]
        verbose_name = "repuesto utilizado"
        verbose_name_plural = "repuestos utilizados"


class CompletedWork(models.Model):
    budget = models.OneToOneField(Budget, on_delete=models.PROTECT, related_name="completed_work")
    final_amount = models.DecimalField("importe final cobrado", max_digits=12, decimal_places=2)
    closed_at = models.DateTimeField("fecha de cierre", auto_now_add=True)

    class Meta:
        ordering = ["-closed_at", "-pk"]
        verbose_name = "trabajo terminado"
        verbose_name_plural = "trabajos terminados"
