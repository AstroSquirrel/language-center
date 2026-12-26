"""Проверки входа, регистрации и личного кабинета."""

from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from config.testing import DEMO_PASSWORD, DemoDataTestCase, load_demo_data
from content.models import Material
from courses.models import Course
from study.models import Application
from users.models import User

PASSWORD = DEMO_PASSWORD
ACCOUNT_PAGES = [
    "account",
    "applications",
    "apply",
    "my_schedule",
    "progress",
    "contracts",
    "materials",
]


class RegisterTests(TestCase):
    data = {
        "last_name": "Титова",
        "first_name": "Алина",
        "patronymic": "",
        "email": "Titova@example.com",
        "phone": "8 (912) 345-67-89",
        "username": "titova",
        "password1": PASSWORD,
        "password2": PASSWORD,
        "consent": "on",
    }

    def send(self, **changes):
        return self.client.post(reverse("register"), self.data | changes)

    def test_new_user_is_client_and_logged_in(self):
        # Роль подставить нельзя: лишнее поле запроса не учитывается
        self.assertRedirects(
            self.send(role="admin", is_staff="on"), reverse("account")
        )
        user = User.objects.get(username="titova")
        self.assertEqual(user.role, User.Role.CLIENT)
        self.assertFalse(user.is_staff)
        self.assertEqual(
            (user.phone, user.email), ("+79123456789", "titova@example.com")
        )

    def test_mistakes_are_rejected(self):
        User.objects.create_user("other", "titova@example.com", PASSWORD)
        for changes in (
            {"email": "TITOVA@example.com"},
            {"email": "new@example.com", "phone": "12345"},
            {"email": "new@example.com", "password2": "other"},
            {
                "email": "new@example.com",
                "password1": "12345678",
                "password2": "12345678",
            },
            {"email": "new@example.com", "username": "OTHER"},
            {"email": "new@example.com", "consent": ""},
        ):
            with self.subTest(changes=changes):
                self.assertContains(
                    self.send(**changes), "Проверьте отмеченные поля"
                )
        self.assertEqual(User.objects.count(), 1)

    def test_return_address(self):
        target = reverse("apply") + "?course=english-a1"
        self.assertRedirects(self.send(next=target), target)
        self.client.logout()
        data = {
            "username": "x2",
            "email": "x2@example.com",
            "next": "https://evil.example/",
        }
        self.assertRedirects(self.send(**data), reverse("account"))


class AccountTests(DemoDataTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user = User.objects.get(username="client")

    def setUp(self):
        self.client.force_login(self.user)

    def test_login_and_logout(self):
        self.client.logout()
        page = reverse("progress")
        self.assertRedirects(
            self.client.get(page), f"{reverse('login')}?next={page}"
        )
        data = {"username": "client", "password": PASSWORD, "next": page}
        self.assertRedirects(self.client.post(reverse("login"), data), page)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertRedirects(
            self.client.post(reverse("logout")), reverse("home")
        )
        self.assertEqual(self.client.get(page).status_code, 302)

    def test_pages_open_for_client_only(self):
        for name in ACCOUNT_PAGES:
            with self.subTest(page=name):
                self.assertEqual(
                    self.client.get(reverse(name)).status_code, 200
                )
        for username in ("manager", "admin"):
            self.client.force_login(User.objects.get(username=username))
            for name in ACCOUNT_PAGES:
                with self.subTest(page=name, user=username):
                    response = self.client.get(reverse(name))
                    self.assertContains(
                        response, "Нет доступа", status_code=403
                    )

    def test_new_client_sees_empty_pages(self):
        self.client.force_login(
            User.objects.create_user("newbie", password=PASSWORD)
        )
        for name in ACCOUNT_PAGES:
            with self.subTest(page=name):
                self.assertEqual(
                    self.client.get(reverse(name)).status_code, 200
                )

    def test_only_own_data(self):
        contracts = self.client.get(reverse("contracts")).context[
            "enrollments"
        ]
        self.assertEqual({x.client_id for x in contracts}, {self.user.pk})
        days = self.client.get(reverse("my_schedule")).context["days"]
        groups = {
            lesson.group.code for _, lessons in days for lesson in lessons
        }
        self.assertEqual(groups, {"EN-B2-1"})

    def test_progress_counts_only_own_marks(self):
        item = self.client.get(reverse("progress")).context["enrollments"][0]
        self.assertEqual(item.total, len(item.marks))
        self.assertEqual(
            item.visited, sum(mark.is_present for mark in item.marks)
        )

    def test_material_access(self):
        own = Material.objects.filter(course__slug="english-b2").first()
        other = Material.objects.filter(course__slug="german-a2").first()
        response = self.client.get(reverse("material", args=[own.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        b"".join(response.streaming_content)  # чтение до конца закрывает файл
        self.assertEqual(
            self.client.get(reverse("material", args=[other.pk])).status_code,
            404,
        )
        self.assertEqual(self.client.get(own.file.url).status_code, 404)

    def apply(self, slug):
        course = Course.objects.get(slug=slug)
        return self.client.post(
            reverse("apply"), {"course": course.pk, "comment": ""}
        )

    def test_application(self):
        self.assertRedirects(self.apply("french-a1"), reverse("applications"))
        self.assertContains(self.apply("french-a1"), "уже рассматривается")
        self.assertContains(
            self.apply("english-b2"), "Вы уже учитесь на этом курсе"
        )

    def test_course_is_selected_from_link(self):
        response = self.client.get(reverse("apply"), {"course": "german-b1"})
        self.assertEqual(
            response.context["form"].initial["course"].slug, "german-b1"
        )

    def test_cancel_application(self):
        def cancel(application):
            return self.client.post(
                reverse("application_cancel", args=[application.pk])
            )

        own = self.user.applications.get(status="new")
        self.assertRedirects(cancel(own), reverse("applications"))
        own.refresh_from_db()
        self.assertEqual(own.status, Application.Status.CANCELLED)

        approved = self.user.applications.get(status="approved")
        message = str(list(get_messages(cancel(approved).wsgi_request))[-1])
        self.assertIn("отменить её нельзя", message)
        approved.refresh_from_db()
        self.assertEqual(approved.status, Application.Status.APPROVED)

        foreign = (
            Application.objects.exclude(client=self.user)
            .filter(status="new")
            .first()
        )
        self.assertEqual(cancel(foreign).status_code, 404)

    def test_profile(self):
        data = {
            "last_name": "Соколова",
            "first_name": "Анна",
            "patronymic": "",
            "email": "anna@example.com",
            "phone": "+7 912 000-00-99",
            "birth_date": "2001-05-14",
            "role": "admin",
        }
        self.assertRedirects(
            self.client.post(reverse("profile"), data), reverse("profile")
        )
        self.user.refresh_from_db()
        self.assertEqual(
            (self.user.phone, self.user.role), ("+79120000099", "client")
        )
        response = self.client.post(
            reverse("profile"), data | {"email": "manager@example.com"}
        )
        self.assertContains(response, "уже указана в другой учётной записи")

    def test_debt_of_finished_contract_is_visible(self):
        self.user.enrollments.update(is_active=False)
        page = self.client.get(reverse("account"))
        self.assertContains(page, "Осталось оплатить")

    def test_lost_file_does_not_break_page(self):
        material = Material.objects.filter(course__slug="english-b2").first()
        Material.objects.filter(pk=material.pk).update(file="lost.docx")
        page = self.client.get(reverse("materials"))
        self.assertContains(page, "файл временно недоступен")
        address = reverse("material", args=[material.pk])
        self.assertEqual(self.client.get(address).status_code, 404)
        load_demo_data()  # повторная загрузка возвращает файл
        self.assertEqual(self.client.get(address).status_code, 200)

    def test_demo_data_after_repeated_application(self):
        old = self.user.applications.get(status="new")
        self.client.post(reverse("application_cancel", args=[old.pk]))
        self.apply(old.course.slug)
        load_demo_data()
        same = self.user.applications.filter(course=old.course)
        self.assertEqual(same.count(), 2)
