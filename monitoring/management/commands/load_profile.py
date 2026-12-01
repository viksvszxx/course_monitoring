"""Завантаження даних індивідуального профілю з profiles_15_18.json.

Запуск: python manage.py load_profile --variant 5
Команда ідемпотентна: повторний запуск не створює дублікатів, бо записи
шукаються за serial (Device), device (Passport), name (Tag) та
парою device + measured_at (Measurement).
"""
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from monitoring.models import Device, Measurement, Passport, Tag


class Command(BaseCommand):
    help = "Завантажити пристрої, паспорти, мітки й вимірювання свого варіанта"

    def add_arguments(self, parser):
        parser.add_argument("--variant", type=int, default=5)
        parser.add_argument("--file", default="profiles_15_18.json")

    @transaction.atomic
    def handle(self, *args, **options):
        path = Path(options["file"])
        if not path.exists():
            raise CommandError(f"Файл {path} не знайдено")
        profiles = json.loads(path.read_text(encoding="utf-8"))
        profile = next((p for p in profiles if p["variant"] == options["variant"]), None)
        if profile is None:
            raise CommandError("Такого варіанта немає")

        devices = {}
        for item in profile["devices"]:
            device, _ = Device.objects.update_or_create(
                serial=item["serial"], defaults={"name": item["name"]})
            devices[item["serial"]] = device

        for item in profile["passports"]:
            Passport.objects.update_or_create(
                device=devices[item["serial"]], defaults={"location": item["location"]})

        tags = {name: Tag.objects.get_or_create(name=name)[0] for name in profile["tags"]}
        for serial, names in profile["device_tags"].items():
            devices[serial].tags.set([tags[n] for n in names])

        created = 0
        for item in profile["measurements"]:
            m = Measurement(device=devices[item["serial"]],
                            temperature=Decimal(item["temperature"]),
                            measured_at=datetime.fromisoformat(item["measured_at"]))
            m.full_clean()  # явна перевірка валідаторів: save() її не викликає
            _, was_created = Measurement.objects.get_or_create(
                device=m.device, measured_at=m.measured_at,
                defaults={"temperature": m.temperature})
            created += was_created

        self.stdout.write(f"Варіант {profile['variant']}: {profile['scenario']}")
        self.stdout.write(f"Device: {Device.objects.count()}, Passport: {Passport.objects.count()}, "
                          f"Tag: {Tag.objects.count()}, Measurement: {Measurement.objects.count()} "
                          f"(нових вимірювань: {created})")
