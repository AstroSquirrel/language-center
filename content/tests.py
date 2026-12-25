"""Проверки открытых страниц сайта."""

from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from config.context import MENU
from courses.models import Course, Language, Teacher

from .models import Feedback, News


class OpenPagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("demo_data", stdout=StringIO())

    def test_every_page_opens_and_has_breadcrumbs(self):
        pages = [reverse(name) for name, _ in MENU] + [reverse("home"), reverse("privacy")]
        for model in (Course, Language, Teacher, News):
            pages.append(model.objects.first().get_absolute_url())
        for page in pages:
            with self.subTest(page=page):
                response = self.client.get(page)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'class="wrap crumbs"')
                self.assertContains(response, "Куксгаузен Виктор Викторович")

    def test_levels_go_from_easy_to_hard(self):
        levels = self.client.get(reverse("levels")).context["levels"]
        self.assertEqual([x.code for x in levels], ["A1", "A2", "B1", "B2", "C1"])

    def test_course_filter(self):
        response = self.client.get(reverse("courses"), {"language": "german", "level": "B1"})
        self.assertEqual([x.slug for x in response.context["courses"]], ["german-b1"])

    def test_wrong_filter_does_not_break_page(self):
        for page, query in (
            ("courses", {"language": "нет-такого", "level": "Z9"}),
            ("schedule", {"teacher": "abc", "week": "вчера"}),
            ("schedule", {"week": "0001-01-01"}),
        ):
            with self.subTest(query=query):
                self.assertEqual(self.client.get(reverse(page), query).status_code, 200)

    def test_hidden_course_is_not_available(self):
        Course.objects.filter(slug="english-a1").update(is_active=False)
        self.assertEqual(self.client.get("/courses/english-a1/").status_code, 404)

    def test_unknown_address(self):
        response = self.client.get("/no-such-page/")
        self.assertContains(response, "Страница не найдена", status_code=404)


class FeedbackTests(TestCase):
    data = {
        "name": "Анна",
        "email": "anna@example.com",
        "text": "Когда начнётся курс испанского?",
        "consent": "on",
    }

    def send(self, **changes):
        return self.client.post(reverse("contacts"), self.data | changes, follow=True)

    def test_question_is_saved(self):
        self.assertContains(self.send(), "Вопрос отправлен")
        self.assertEqual(Feedback.objects.count(), 1)

    def test_mistakes_are_rejected(self):
        for changes in (
            {"email": "не почта"},
            {"text": "Когда?"},
            {"consent": ""},
            {"website": "http://spam.example"},
        ):
            with self.subTest(changes=changes):
                self.assertContains(self.send(**changes), "Вопрос не отправлен")
        self.assertEqual(Feedback.objects.count(), 0)
