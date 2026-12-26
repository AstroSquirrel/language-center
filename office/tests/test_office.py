"""Проверки кабинета менеджера."""

from django.urls import reverse

from config.testing import DemoDataTestCase
from users.models import User

PAGES = ["office"]


class OfficeTests(DemoDataTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.manager = User.objects.get(username="manager")

    def setUp(self):
        self.client.force_login(self.manager)

    def test_pages_open_for_manager_only(self):
        for name in PAGES:
            with self.subTest(page=name):
                page = self.client.get(reverse(name))
                self.assertEqual(page.status_code, 200)
        for username in ("client", "admin"):
            self.client.force_login(User.objects.get(username=username))
            for name in PAGES:
                with self.subTest(page=name, user=username):
                    page = self.client.get(reverse(name))
                    self.assertEqual(page.status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("office")).status_code, 302)
