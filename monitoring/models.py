from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

# Поріг варіанта 5 (profiles_15_18.json, "threshold": "35").
# Додатковий критерій: перевищенням вважається лише temperature > 35; рівність не є перевищенням.
TEMPERATURE_THRESHOLD = Decimal("35")


class Tag(models.Model):
    name = models.CharField(max_length=40, unique=True)

    def __str__(self):
        return self.name


class Device(models.Model):
    name = models.CharField(max_length=80)
    serial = models.CharField(max_length=40, unique=True)
    tags = models.ManyToManyField(Tag, blank=True, related_name="devices")      # M:N
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,  # ЛР18
                              related_name="devices", null=True, blank=True)

    def __str__(self):
        return f"{self.name} ({self.serial})"


class Passport(models.Model):
    device = models.OneToOneField(Device, on_delete=models.CASCADE,             # 1:1
                                  related_name="passport")
    location = models.CharField(max_length=100)

    def __str__(self):
        return f"Паспорт {self.device.serial}: {self.location}"


class Measurement(models.Model):
    device = models.ForeignKey(Device, on_delete=models.PROTECT,                # 1:N
                               related_name="measurements")
    temperature = models.DecimalField(max_digits=5, decimal_places=2,
        validators=[MinValueValidator(-80), MaxValueValidator(150)])
    measured_at = models.DateTimeField()

    class Meta:
        ordering = ["-measured_at", "-pk"]
        constraints = [models.CheckConstraint(
            condition=models.Q(temperature__gte=-80, temperature__lte=150),
            name="temperature_in_range")]

    @property
    def is_over_threshold(self):
        """Додатковий критерій варіанта 5: temperature > 35 (рівність — не перевищення)."""
        return self.temperature > TEMPERATURE_THRESHOLD

    def __str__(self):
        return f"{self.device.serial}: {self.temperature} °C"
