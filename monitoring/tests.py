from datetime import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, ProtectedError
from django.test import TestCase
from django.urls import reverse
from .models import Device, Measurement, Passport, Tag

# Варіант 5 «Кімната мережевого обладнання» (profiles_15_18.json)
PROFILE_DEVICES = [
    ("Мережа стійка", "V05-A"),
    ("Мережа шафа", "V05-B"),
    ("Офіс", "V05-C"),
]


class DevicePagesTests(TestCase):
    def setUp(self):
        for name, serial in PROFILE_DEVICES:
            Device.objects.create(name=name, serial=serial)
        self.index = reverse("monitoring:index")

    def serials(self, response):
        return [d.serial for d in response.context["devices"]]

    def test_reverse_names(self):
        self.assertEqual(reverse("monitoring:index"), "/")
        self.assertEqual(reverse("monitoring:detail", kwargs={"pk": 7}), "/devices/7/")

    def test_index_lists_all_devices(self):
        response = self.client.get(self.index)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "monitoring/index.html")
        self.assertEqual(self.serials(response), ["V05-A", "V05-B", "V05-C"])

    def test_detail_page(self):
        device = Device.objects.get(serial="V05-A")
        response = self.client.get(reverse("monitoring:detail", args=[device.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Мережа стійка")
        self.assertContains(response, "V05-A")

    def test_unknown_id_is_404(self):
        response = self.client.get(reverse("monitoring:detail", args=[999]))
        self.assertEqual(response.status_code, 404)

    def test_post_is_405(self):
        device = Device.objects.first()
        self.assertEqual(self.client.post(self.index).status_code, 405)
        url = reverse("monitoring:detail", args=[device.pk])
        self.assertEqual(self.client.post(url).status_code, 405)

    def test_search_profile_query(self):
        response = self.client.get(self.index, {"q": "Мережа"})
        self.assertEqual(self.serials(response), ["V05-A", "V05-B"])

    def test_search_empty_q_returns_all(self):
        response = self.client.get(self.index, {"q": ""})
        self.assertEqual(self.serials(response), ["V05-A", "V05-B", "V05-C"])

    def test_search_no_match(self):
        response = self.client.get(self.index, {"q": "неіснуючий-зразок"})
        self.assertEqual(self.serials(response), [])
        self.assertContains(response, "Пристроїв немає")

    def test_search_does_not_change_records(self):
        before = list(Device.objects.order_by("pk").values_list("name", "serial"))
        self.client.get(self.index, {"q": "Мережа"})
        after = list(Device.objects.order_by("pk").values_list("name", "serial"))
        self.assertEqual(before, after)

    def test_search_output_is_escaped(self):
        response = self.client.get(self.index, {"q": "<script>"})
        self.assertNotContains(response, "<script>")
        self.assertContains(response, "&lt;script&gt;")

    def test_duplicate_serial_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Device.objects.create(name="Дубль", serial="V05-A")
        self.assertEqual(Device.objects.filter(serial="V05-A").count(), 1)


class EmptyDatabaseTests(TestCase):
    def test_empty_list(self):
        response = self.client.get(reverse("monitoring:index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Пристроїв немає")


class AdminAccessTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.student = users.objects.create_user(username="student_demo", password="Demo-pass-2026")
        self.staff = users.objects.create_user(username="staff_demo", password="Demo-pass-2026",
                                               is_staff=True)

    def test_regular_user_has_no_admin_access(self):
        self.client.force_login(self.student)
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])

    def test_staff_without_permissions_cannot_manage_devices(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        response = self.client.get("/admin/monitoring/device/")
        self.assertEqual(response.status_code, 403)


# ЛР17: вимірювання профілю варіанта 5 (serial, temperature, час UTC)
PROFILE_MEASUREMENTS = [
    ("V05-A", "29.00", "08:00"), ("V05-A", "31.00", "08:30"), ("V05-A", "30.00", "09:00"),
    ("V05-A", "36.00", "09:30"), ("V05-A", "32.00", "10:00"),
    ("V05-B", "33.00", "08:00"), ("V05-B", "32.00", "08:30"), ("V05-B", "35.00", "09:00"),
    ("V05-B", "37.00", "09:30"), ("V05-B", "34.00", "10:00"),
]


class RelatedModelsTests(TestCase):
    def setUp(self):
        self.devices = {serial: Device.objects.create(name=name, serial=serial)
                        for name, serial in PROFILE_DEVICES}
        Passport.objects.create(device=self.devices["V05-A"], location="Стійка А")
        Passport.objects.create(device=self.devices["V05-B"], location="Шафа Б")
        tags = {n: Tag.objects.create(name=n) for n in ("Мережеве", "Вентиляція", "Резерв")}
        self.devices["V05-A"].tags.set([tags["Мережеве"], tags["Вентиляція"]])
        self.devices["V05-B"].tags.set([tags["Мережеве"]])
        self.devices["V05-C"].tags.set([tags["Резерв"]])
        for serial, value, hm in PROFILE_MEASUREMENTS:
            Measurement.objects.create(device=self.devices[serial], temperature=Decimal(value),
                measured_at=datetime.fromisoformat(f"2026-10-05T{hm}:00+00:00"))

    def test_profile_minimum(self):
        self.assertEqual((Device.objects.count(), Passport.objects.count(), Tag.objects.count(),
                          Measurement.objects.count()), (3, 2, 3, 10))
        self.assertEqual(self.devices["V05-C"].measurements.count(), 0)

    def test_aggregate_and_annotate(self):
        mean = Measurement.objects.aggregate(m=Avg("temperature"))["m"]
        self.assertEqual(round(Decimal(mean), 2), Decimal("32.90"))
        rows = {d.serial: (d.n, d.avg) for d in
                Device.objects.annotate(n=Count("measurements"), avg=Avg("measurements__temperature"))}
        self.assertEqual(rows["V05-A"][0], 5)
        self.assertEqual(round(Decimal(rows["V05-A"][1]), 2), Decimal("31.60"))
        self.assertEqual(round(Decimal(rows["V05-B"][1]), 2), Decimal("34.20"))
        self.assertEqual(rows["V05-C"], (0, None))

    def test_threshold_query(self):
        over = list(Measurement.objects.filter(temperature__gt=Decimal("35"))
                    .order_by("device__serial").values_list("device__serial", flat=True))
        self.assertEqual(over, ["V05-A", "V05-B"])

    def test_tag_filter_and_distinct(self):
        qs = Device.objects.filter(tags__name__in=["Мережеве", "Вентиляція"])
        self.assertEqual(qs.count(), 3)
        self.assertEqual(qs.distinct().count(), 2)

    def test_index_shows_aggregates_and_no_data(self):
        response = self.client.get(reverse("monitoring:index"))
        self.assertContains(response, "5 вимірювань")
        self.assertContains(response, "немає даних")
        self.assertNotContains(response, "0,00 °C")

    def test_detail_newest_first(self):
        response = self.client.get(reverse("monitoring:detail", args=[self.devices["V05-A"].pk]))
        temps = [m.temperature for m in response.context["measurements"]]
        self.assertEqual(temps[0], Decimal("32.00"))
        self.assertEqual(temps[-1], Decimal("29.00"))
        self.assertContains(response, "Стійка А")

    def test_protect_keeps_history(self):
        with self.assertRaises(ProtectedError):
            self.devices["V05-A"].delete()
        self.assertEqual(Measurement.objects.filter(device__serial="V05-A").count(), 5)

    def test_cascade_deletes_passport(self):
        demo = Device.objects.create(name="Демо", serial="DEMO-T")
        Passport.objects.create(device=demo, location="Демо стіл")
        demo.delete()
        self.assertFalse(Passport.objects.filter(location="Демо стіл").exists())

    def test_temperature_validator_and_constraint(self):
        device = self.devices["V05-C"]
        for value in ("-80", "150"):
            Measurement(device=device, temperature=Decimal(value),
                        measured_at=datetime.fromisoformat("2026-10-05T11:00:00+00:00")).full_clean()
        bad = Measurement(device=device, temperature=Decimal("151"),
                          measured_at=datetime.fromisoformat("2026-10-05T11:00:00+00:00"))
        with self.assertRaises(ValidationError):
            bad.full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            bad.save()

    def test_unique_tag_name(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Tag.objects.create(name="Резерв")
