from datetime import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, ProtectedError
from django.test import Client, SimpleTestCase, TestCase
from django.utils import timezone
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


# ===================== ЛР18: форма, власність, CSRF, критерій > 35 =====================

class MeanExample(SimpleTestCase):
    """Навчальний приклад методички: для діагностики тимчасово змінити 25.00 на 26.00."""
    def test_expected_mean(self):
        values = [Decimal("20.00"), Decimal("30.00")]
        self.assertEqual(sum(values) / len(values), Decimal("25.00"))


def aware(hm):
    return datetime.fromisoformat(f"2026-10-05T{hm}:00+00:00")


class MeasurementFormTests(TestCase):
    """Незалежні тестові дані: користувачі A і B, пристрої варіанта 5 з власниками."""

    def setUp(self):
        users = get_user_model()
        self.user_a = users.objects.create_user("student_a", password="Demo-pass-2026", is_staff=True)
        self.user_b = users.objects.create_user("student_b", password="Demo-pass-2026", is_staff=True)
        self.dev_a = Device.objects.create(name="Мережа стійка", serial="V05-A", owner=self.user_a)
        self.dev_b = Device.objects.create(name="Мережа шафа", serial="V05-B", owner=self.user_a)
        self.orphan = Device.objects.create(name="Офіс", serial="V05-C")          # owner=NULL
        self.url = reverse("monitoring:create")

    def valid(self, device, temperature="31.00"):
        return {"device": device.pk, "temperature": temperature, "measured_at": "2026-10-05T12:00"}

    # --- позитивні сценарії ---
    def test_get_shows_only_own_devices_and_changes_nothing(self):
        self.client.force_login(self.user_a)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "csrfmiddlewaretoken")
        devices = list(response.context["form"].fields["device"].queryset)
        self.assertEqual(devices, [self.dev_a, self.dev_b])
        self.assertEqual(Measurement.objects.count(), 0)

    def test_owner_valid_post_creates_one_and_redirects(self):
        self.client.force_login(self.user_a)
        response = self.client.post(self.url, self.valid(self.dev_a))
        self.assertRedirects(response, reverse("monitoring:detail", args=[self.dev_a.pk]))
        self.assertEqual(Measurement.objects.count(), 1)
        self.assertEqual(Measurement.objects.get().temperature, Decimal("31.00"))

    def test_boundaries_minus80_and_150_accepted(self):
        self.client.force_login(self.user_a)
        for value in ("-80", "150"):
            response = self.client.post(self.url, self.valid(self.dev_a, value))
            self.assertEqual(response.status_code, 302)
        self.assertEqual(sorted(Measurement.objects.values_list("temperature", flat=True)),
                         [Decimal("-80.00"), Decimal("150.00")])

    # --- обов'язковий негативний тест двох користувачів ---
    def test_two_users_foreign_device_rejected_without_insert(self):
        self.client.force_login(self.user_a)
        self.assertEqual(self.client.post(self.url, self.valid(self.dev_a)).status_code, 302)
        self.assertEqual(Measurement.objects.count(), 1)
        self.client.force_login(self.user_b)
        response = self.client.post(self.url, self.valid(self.dev_a))
        self.assertEqual(response.status_code, 200)
        self.assertIn("device", response.context["form"].errors)
        self.assertEqual(Measurement.objects.count(), 1)
        self.assertEqual(self.dev_a.measurements.count(), 1)

    def test_user_b_sees_no_foreign_devices(self):
        self.client.force_login(self.user_b)
        response = self.client.get(self.url)
        self.assertEqual(list(response.context["form"].fields["device"].queryset), [])
        self.assertNotContains(response, "V05-A")

    def test_orphan_device_rejected(self):
        self.client.force_login(self.user_a)
        response = self.client.post(self.url, self.valid(self.orphan))
        self.assertEqual(response.status_code, 200)
        self.assertIn("device", response.context["form"].errors)
        self.assertEqual(Measurement.objects.count(), 0)

    def test_unknown_device_rejected(self):
        self.client.force_login(self.user_a)
        data = self.valid(self.dev_a)
        data["device"] = 9999
        response = self.client.post(self.url, data)
        self.assertEqual(response.status_code, 200)
        self.assertIn("device", response.context["form"].errors)
        self.assertEqual(Measurement.objects.count(), 0)

    def test_empty_post_is_bound_with_required_errors(self):
        self.client.force_login(self.user_a)
        response = self.client.post(self.url, {})
        form = response.context["form"]
        self.assertEqual(response.status_code, 200)
        self.assertTrue(form.is_bound)
        self.assertEqual(set(form.errors), {"device", "temperature", "measured_at"})
        self.assertEqual(Measurement.objects.count(), 0)

    def test_151_rejected_by_form(self):
        self.client.force_login(self.user_a)
        response = self.client.post(self.url, self.valid(self.dev_a, "151"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("temperature", response.context["form"].errors)
        self.assertEqual(Measurement.objects.count(), 0)

    def test_anonymous_redirected_to_login_without_insert(self):
        response = self.client.post(self.url, self.valid(self.dev_a))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])
        self.assertEqual(Measurement.objects.count(), 0)

    def test_put_not_allowed(self):
        self.client.force_login(self.user_a)
        self.assertEqual(self.client.put(self.url).status_code, 405)
        self.assertEqual(Measurement.objects.count(), 0)

    # --- CSRF окремо ---
    def test_csrf_missing_token_rejected(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user_a)
        response = client.post(self.url, self.valid(self.dev_a))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Measurement.objects.count(), 0)

    def test_csrf_valid_token_own_device_ok_foreign_rejected(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user_a)
        client.get(self.url)
        token = client.cookies["csrftoken"].value
        response = client.post(self.url, {**self.valid(self.dev_a), "csrfmiddlewaretoken": token})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Measurement.objects.count(), 1)
        client_b = Client(enforce_csrf_checks=True)
        client_b.force_login(self.user_b)
        client_b.get(self.url)
        token_b = client_b.cookies["csrftoken"].value
        response = client_b.post(self.url, {**self.valid(self.dev_a), "csrfmiddlewaretoken": token_b})
        self.assertEqual(response.status_code, 200)
        self.assertIn("device", response.context["form"].errors)
        self.assertEqual(Measurement.objects.count(), 1)

    # --- сортування за aware datetime ---
    def test_detail_sorted_by_aware_datetime(self):
        for hm, value in (("09:00", "30.00"), ("10:00", "32.00"), ("08:00", "29.00")):
            Measurement.objects.create(device=self.dev_a, temperature=Decimal(value), measured_at=aware(hm))
        response = self.client.get(reverse("monitoring:detail", args=[self.dev_a.pk]))
        times = [m.measured_at for m in response.context["measurements"]]
        self.assertTrue(all(t.tzinfo is not None for t in times))
        self.assertEqual(times, sorted(times, reverse=True))
        self.assertEqual(times[0], aware("10:00"))

    def test_protect_user_with_devices(self):
        with self.assertRaises(ProtectedError):
            self.user_a.delete()


class ThresholdCriterionTests(TestCase):
    """Додатковий критерій варіанта 5: позначати temperature > 35; рівно 35 — не перевищення."""

    def setUp(self):
        self.device = Device.objects.create(name="Мережа шафа", serial="V05-B")
        self.url = reverse("monitoring:detail", args=[self.device.pk])

    def add(self, value, hm):
        return Measurement.objects.create(device=self.device, temperature=Decimal(value), measured_at=aware(hm))

    def test_positive_37_marked(self):
        self.add("37.00", "09:30")
        response = self.client.get(self.url)
        self.assertTrue(response.context["measurements"][0].is_over_threshold)
        self.assertContains(response, "ПЕРЕВИЩЕННЯ ПОРОГА", count=1)

    def test_negative_35_and_34_not_marked(self):
        self.add("35.00", "09:00")
        self.add("34.00", "10:00")
        response = self.client.get(self.url)
        self.assertFalse(any(m.is_over_threshold for m in response.context["measurements"]))
        self.assertNotContains(response, "ПЕРЕВИЩЕННЯ ПОРОГА")
