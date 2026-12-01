from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from .models import Device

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
