"""Проверки панели администратора."""

from datetime import date
from io import BytesIO

from django.contrib import admin
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from openpyxl import load_workbook
from PIL import Image

from config.testing import DEMO_PASSWORD, DemoDataTestCase
from content.models import News
from courses.models import Course, Group, Lesson, Room, Teacher
from study.models import Enrollment, Payment
from study.statistics import report

from .models import User


class PanelTests(DemoDataTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.admin = User.objects.get(username="admin")

    def setUp(self):
        self.client.force_login(self.admin)

    def run_action(self, model, action, items):
        name = f"admin:{model._meta.app_label}_{model._meta.model_name}"
        data = {"action": action, "_selected_action": [x.pk for x in items]}
        address = reverse(f"{name}_changelist")
        return self.client.post(address, data, follow=True)

    def test_login_opens_panel(self):
        self.client.logout()
        data = {"username": "admin", "password": DEMO_PASSWORD}
        page = self.client.post(reverse("login"), data)
        self.assertRedirects(page, reverse("admin:index"))
        self.client.post(reverse("admin:logout"))
        page = self.client.get(reverse("admin:index"))
        self.assertIn(reverse("login"), page.headers["Location"])

    def test_panel_is_closed_for_other_roles(self):
        pages = [reverse("admin:index"), reverse("admin:statistics")]
        for username in ("client", "manager"):
            self.client.force_login(User.objects.get(username=username))
            for page in pages:
                with self.subTest(page=page, user=username):
                    answer = self.client.get(page, follow=True)
                    self.assertEqual(answer.status_code, 403)

    def test_lists_search_and_forms_open(self):
        for model, options in admin.site._registry.items():
            name = f"admin:{model._meta.app_label}_{model._meta.model_name}"
            pages = [
                reverse(f"{name}_changelist"),
                reverse(f"{name}_add"),
                reverse(f"{name}_change", args=[model.objects.first().pk]),
            ]
            if options.search_fields:
                pages.append(f"{pages[0]}?q=а")
            for page in pages:
                with self.subTest(page=page):
                    self.assertEqual(self.client.get(page).status_code, 200)

    def test_mass_actions(self):
        news = News.objects.all()[:2]
        self.run_action(News, "hide", news)
        self.assertEqual(News.objects.filter(is_published=False).count(), 2)
        self.run_action(Course, "hide", Course.objects.all()[:3])
        self.assertEqual(Course.objects.filter(is_active=False).count(), 3)

    def test_admin_cannot_block_himself(self):
        self.run_action(User, "block", User.objects.all())
        active = User.objects.filter(is_active=True)
        self.assertEqual(list(active), [self.admin])

    def test_role_gives_access_to_panel(self):
        manager = User.objects.get(username="manager")
        self.assertFalse(manager.is_staff)
        manager.role = User.Role.ADMIN
        manager.save()
        self.client.force_login(manager)
        page = self.client.get(reverse("admin:index"))
        self.assertEqual(page.status_code, 200)

    def test_move_lessons(self):
        lessons = Lesson.objects.filter(group__code="EN-A1-3")
        first = lessons.first()
        self.run_action(Lesson, "move_to_next_week", [first])
        first.refresh_from_db()  # через неделю у группы своё занятие
        self.assertEqual(first.date, date(2027, 1, 18))
        last = lessons.last()
        old = last.date
        self.run_action(Lesson, "move_to_next_week", [last])
        last.refresh_from_db()
        self.assertEqual((last.date - old).days, 7)

    def test_make_schedule(self):
        group = Group.objects.create(
            code="DE-B1-1",
            course=Course.objects.get(slug="german-b1"),
            teacher=Group.objects.get(code="DE-A1-2").teacher,
            capacity=10,
            start_date=date(2027, 1, 18),
        )
        address = reverse("admin:courses_group_schedule", args=[group.pk])
        busy = Room.objects.get(number="305")
        data = {"days": ["0", "2"], "begin": "19:15", "room": busy.pk}
        page = self.client.post(address, data)
        self.assertContains(page, "Аудитория в это время занята")
        self.assertFalse(group.lessons.exists())
        self.client.post(address, data | {"begin": "15:00"})
        self.assertEqual(group.lessons.count(), 45)
        page = self.client.get(address, follow=True)
        self.assertContains(page, "Расписание группы уже составлено")

    def test_statistics(self):
        data = report()
        prices = sum(x.price for x in Enrollment.objects.all())
        amounts = sum(x.amount for x in Payment.objects.all())
        self.assertEqual(data["contracts_sum"], prices)
        self.assertEqual(sum(x.price for x in data["languages"]), prices)
        self.assertEqual(sum(x.received for x in data["languages"]), amounts)
        self.assertEqual(sum(x["sum"] for x in data["months"]), amounts)
        empty = report(date(2020, 1, 1), date(2020, 1, 2))
        self.assertEqual((empty["contracts"], empty["received"]), (0, 0))

        address = reverse("admin:statistics")
        query = {"start": "2026-12-31", "end": "2026-01-01"}
        page = self.client.get(address, query)
        self.assertContains(page, "Начало периода позже окончания")

    def test_statistics_in_excel(self):
        address = reverse("admin:statistics")
        answer = self.client.get(address, {"excel": "1"})
        content = BytesIO(b"".join(answer.streaming_content))
        rows = dict(load_workbook(content)["Показатели"].values)
        self.assertEqual(rows["Договоров"], Enrollment.objects.count())
        self.client.force_login(User.objects.get(username="manager"))
        answer = self.client.get(address, {"excel": "1"}, follow=True)
        self.assertEqual(answer.status_code, 403)

    def test_teacher_photo(self):
        teacher = Teacher.objects.first()
        address = reverse("admin:courses_teacher_change", args=[teacher.pk])
        data = {
            "full_name": teacher.full_name,
            "languages": [x.pk for x in teacher.languages.all()],
            "experience": teacher.experience,
        }
        wrong = SimpleUploadedFile("photo.jpg", b"not a picture")
        page = self.client.post(address, data | {"photo": wrong})
        self.assertEqual(page.status_code, 200)
        picture = BytesIO()
        Image.new("RGB", (30, 40)).save(picture, "PNG")
        photo = SimpleUploadedFile("photo.png", picture.getvalue())
        self.client.post(address, data | {"photo": photo})
        page = self.client.get(teacher.get_absolute_url())
        self.assertContains(page, 'class="portrait"')
