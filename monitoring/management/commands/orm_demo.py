"""Демонстрація ORM-запитів ЛР17 з порівнянням «очікувано / факт».

Запуск: python manage.py orm_demo
Спершу потрібно виконати load_profile. Демонстраційні записи CRUD/PROTECT/
CASCADE створюються з окремим serial DEMO-17 і видаляються наприкінці,
тому підсумки профілю не змінюються.
"""
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.db import IntegrityError, connection, transaction
from django.test.utils import CaptureQueriesContext
from django.db.models import Avg, Count, ProtectedError
from django.utils import timezone

from monitoring.models import Device, Measurement, Passport, Tag

THRESHOLD = Decimal("35")


class Command(BaseCommand):
    help = "Показати CRUD, фільтри, агрегування та перевірки цілісності"

    def verify(self, title, expected, actual):
        mark = "OK" if expected == actual else "НЕ ЗБІГАЄТЬСЯ"
        self.stdout.write(f"[{mark}] {title}\n    очікувано: {expected}\n    факт:      {actual}")

    def section(self, title):
        self.stdout.write(f"\n=== {title} ===")

    def handle(self, *args, **options):
        self.section("1. Агрегування (профіль варіанта 5)")
        mean = Measurement.objects.aggregate(mean=Avg("temperature"))["mean"]
        self.verify("Загальне середнє, aggregate", Decimal("32.90"), round(Decimal(mean), 2))
        rows = list(Device.objects.annotate(n=Count("measurements"), avg=Avg("measurements__temperature"))
                    .order_by("serial").values_list("serial", "n", "avg"))
        rows = [(s, n, None if a is None else round(Decimal(a), 2)) for s, n, a in rows]
        self.verify("Кількість і середнє за пристроєм, annotate",
                   [("V05-A", 5, Decimal("31.60")), ("V05-B", 5, Decimal("34.20")), ("V05-C", 0, None)], rows)
        empty = Measurement.objects.filter(device__serial="V05-C").aggregate(mean=Avg("temperature"))["mean"]
        self.verify("Середнє порожньої множини (V05-C)", None, empty)

        self.section("2. Порогові перевищення temperature > 35")
        over = list(Measurement.objects.filter(temperature__gt=THRESHOLD)
                    .order_by("device__serial").values_list("device__serial", "temperature"))
        self.verify("Вимірювання > 35", [("V05-A", Decimal("36.00")), ("V05-B", Decimal("37.00"))], over)
        self.verify("Рівно 35.00 не є перевищенням",
                   0, Measurement.objects.filter(temperature__gt=THRESHOLD, temperature=Decimal("35")).count())

        self.section("3. Фільтри")
        self.verify("За пристроєм V05-B", 5, Measurement.objects.filter(device__serial="V05-B").count())
        self.verify("Діапазон 30..33 °C", 5,
                   Measurement.objects.filter(temperature__range=(Decimal("30"), Decimal("33"))).count())
        self.verify("За датою 2026-10-05", 10,
                   Measurement.objects.filter(measured_at__date=date(2026, 10, 5)).count())
        self.verify("Пристрої з міткою «Мережеве»", ["V05-A", "V05-B"],
                   list(Device.objects.filter(tags__name="Мережеве").order_by("serial")
                        .values_list("serial", flat=True)))
        many = Device.objects.filter(tags__name__in=["Мережеве", "Вентиляція"])
        self.verify("Мітки «Мережеве» або «Вентиляція» без distinct (дублікат V05-A)", 3, many.count())
        self.verify("Те саме з distinct()", 2, many.distinct().count())

        self.section("4. get і filter")
        self.verify("get повертає один об'єкт", "Офіс", Device.objects.get(serial="V05-C").name)
        try:
            Device.objects.get(serial="НЕМАЄ")
            result = "знайдено"
        except Device.DoesNotExist:
            result = "Device.DoesNotExist"
        self.verify("get без збігу", "Device.DoesNotExist", result)
        qs = Device.objects.filter(serial="НЕМАЄ")
        self.verify("filter без збігу повертає порожній QuerySet", 0, qs.count())

        self.section("5. Ліниве виконання QuerySet")
        with CaptureQueriesContext(connection) as ctx:
            lazy = Measurement.objects.filter(temperature__gt=THRESHOLD)
            before = len(ctx.captured_queries)
            list(lazy)
            after = len(ctx.captured_queries)
        self.verify("Запитів до бази після створення QuerySet / після list()", (0, 1), (before, after))

        self.section("6. CRUD на окремих демонстраційних записах DEMO-17")
        demo = Device.objects.create(name="Демо пристрій", serial="DEMO-17")
        Passport.objects.create(device=demo, location="Демо стіл")
        demo.tags.add(Tag.objects.get(name="Резерв"))
        for value in ("20.00", "30.00"):
            Measurement.objects.create(device=demo, temperature=Decimal(value), measured_at=timezone.now())
        demo_qs = Measurement.objects.filter(device=demo)
        self.verify("Create: вимірювань DEMO-17", 2, demo_qs.count())
        self.verify("Read: >= 25 °C", 1, demo_qs.filter(temperature__gte=25).count())
        self.verify("Read: середнє", Decimal("25"), Decimal(demo_qs.aggregate(m=Avg("temperature"))["m"]))

        first = demo_qs.get(temperature=Decimal("20.00"))
        Measurement.objects.filter(pk=first.pk).update(temperature=Decimal("22.00"))
        self.verify("Update: об'єкт у пам'яті до refresh_from_db", Decimal("20.00"), first.temperature)
        first.refresh_from_db()
        self.verify("Update: після refresh_from_db", Decimal("22.00"), first.temperature)

        first.delete()
        self.verify("Delete: вимірювань DEMO-17 після видалення одного", 1, demo_qs.count())

        self.section("7. PROTECT і CASCADE")
        try:
            demo.delete()
            result = "видалено"
        except ProtectedError:
            result = "ProtectedError"
        self.verify("Видалення пристрою з вимірюваннями (PROTECT)", "ProtectedError", result)
        self.verify("Дані збереглися після ProtectedError", (True, 1),
                   (Device.objects.filter(serial="DEMO-17").exists(), demo_qs.count()))
        demo_qs.delete()
        passport_id = demo.passport.pk
        demo.delete()
        self.verify("CASCADE: паспорт DEMO-17 видалено разом з пристроєм", False,
                   Passport.objects.filter(pk=passport_id).exists())

        self.section("8. Некоректне значення 151 °C")
        device = Device.objects.get(serial="V05-C")
        bad = Measurement(device=device, temperature=Decimal("151"), measured_at=timezone.now())
        try:
            bad.full_clean()
            result = "пропущено"
        except ValidationError as error:
            result = "ValidationError (рівень моделі, валідатор)"
            self.stdout.write(f"    {error.message_dict}")
        self.verify("full_clean()", "ValidationError (рівень моделі, валідатор)", result)
        try:
            with transaction.atomic():
                bad.save()  # save() не викликає full_clean()
            result = "збережено"
        except IntegrityError as error:
            result = "IntegrityError (рівень бази, CheckConstraint)"
            self.stdout.write(f"    {error}")
        self.verify("save() без full_clean()", "IntegrityError (рівень бази, CheckConstraint)", result)
        try:
            for value in ("-80", "150"):
                Measurement(device=device, temperature=Decimal(value), measured_at=timezone.now()).full_clean()
            result = "проходять"
        except ValidationError:
            result = "відхилено"
        self.verify("Межі -80 і 150 (не зберігаються, лише full_clean)", "проходять", result)

        self.section("Підсумок профілю після демонстрації")
        self.verify("Device / Passport / Tag / Measurement", (3, 2, 3, 10),
                   (Device.objects.count(), Passport.objects.count(), Tag.objects.count(),
                    Measurement.objects.count()))
