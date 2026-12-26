"""Проверки кабинета менеджера."""

from django.urls import reverse

from config.testing import DemoDataTestCase
from courses.models import Group
from study.models import Application
from users.models import User

PAGES = ["office", "office_applications"]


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

    def find(self, username, slug):
        return Application.objects.get(
            client__username=username, course__slug=slug
        )

    def decide(self, application, action, **data):
        address = reverse("office_application", args=[application.pk])
        page = self.client.post(address, {"action": action, **data})
        application.refresh_from_db()
        return page

    def enroll_data(self, code, **changes):
        group = Group.objects.get(code=code)
        data = {
            "group": group.pk,
            "contract_date": "2026-12-25",
            "price": "24000",
        }
        return data | changes

    def test_application_filter(self):
        address = reverse("office_applications")
        for query, count in (
            ({}, 5),
            ({"status": "all"}, 8),
            ({"status": "rejected"}, 1),
            ({"status": "all", "q": "соколова анна"}, 3),
            ({"language": "german"}, 1),
            ({"status": "нет", "language": "нет"}, 5),
        ):
            with self.subTest(query=query):
                page = self.client.get(address, query)
                self.assertEqual(page.context["paginator"].count, count)

    def test_enroll(self):
        item = self.find("client", "spanish-a1")
        self.decide(item, "take")
        self.assertEqual(item.status, Application.Status.IN_WORK)
        self.decide(item, "enroll", **self.enroll_data("ES-A1-2"))
        self.assertEqual(item.status, Application.Status.APPROVED)
        self.assertEqual(item.manager, self.manager)
        self.assertEqual(item.enrollment.group.code, "ES-A1-2")
        self.assertEqual(item.enrollment.contract_number, "ИЯ-2026-023")
        # Второе решение по той же заявке не принимается
        self.decide(item, "reject", reason="Ошибка")
        self.assertEqual(item.status, Application.Status.APPROVED)

    def test_enroll_mistakes(self):
        item = self.find("grachev", "german-a1")
        full = Group.objects.get(code="DE-A1-2")
        for changes in (
            {"group": ""},
            {"group": Group.objects.get(code="ES-A1-2").pk},
            {"price": "-1"},
            {"contract_date": "2099-01-01"},
        ):
            with self.subTest(changes=changes):
                data = self.enroll_data("DE-A1-2", **changes)
                page = self.decide(item, "enroll", **data)
                self.assertContains(page, "Решение не сохранено")
        Group.objects.filter(pk=full.pk).update(capacity=0)
        page = self.decide(item, "enroll", **self.enroll_data("DE-A1-2"))
        self.assertContains(page, "В группе нет свободных мест")
        self.assertEqual(item.status, Application.Status.NEW)
        self.assertIsNone(item.enrollment)

    def test_reject(self):
        item = self.find("grachev", "german-a1")
        page = self.decide(item, "reject", reason=" ")
        self.assertContains(page, "Решение не сохранено")
        self.decide(item, "reject", reason="Группа не набралась")
        self.assertEqual(item.status, Application.Status.REJECTED)
        self.client.force_login(item.client)
        page = self.client.get(reverse("applications"))
        self.assertContains(page, "Группа не набралась")
