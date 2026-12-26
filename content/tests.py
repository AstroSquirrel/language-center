"""Проверки открытых страниц сайта."""

from django.test import TestCase
from django.urls import reverse

from config.context import MENU
from config.testing import DemoDataTestCase
from courses.models import Course, Language, Teacher

from .models import Feedback, News


class OpenPagesTests(DemoDataTestCase):
    def test_every_page_opens_and_has_breadcrumbs(self):
        pages = [reverse(name) for name, _ in MENU] + [
            reverse("home"),
            reverse("privacy"),
        ]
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
        self.assertEqual(
            [x.code for x in levels], ["A1", "A2", "B1", "B2", "C1"]
        )

    def test_course_filter(self):
        response = self.client.get(
            reverse("courses"), {"language": "german", "level": "B1"}
        )
        self.assertEqual(
            [x.slug for x in response.context["courses"]], ["german-b1"]
        )

    def test_course_search(self):
        for query, slug in (
            ("для учебы", "english-b2"),
            ("немецкий B1", "german-b1"),
        ):
            with self.subTest(query=query):
                found = self.client.get(reverse("courses"), {"q": query})
                self.assertIn(slug, [x.slug for x in found.context["courses"]])

    def test_schedule_filter_opens_week_with_lessons(self):
        page = self.client.get(reverse("schedule"), {"language": "spanish"})
        days = page.context["days"]
        codes = {x.group.code[:2] for _, lessons in days for x in lessons}
        self.assertEqual(codes, {"ES"})

    def test_wrong_filter_does_not_break_page(self):
        for page, query in (
            ("courses", {"language": "нет-такого", "level": "Z9"}),
            ("schedule", {"teacher": "abc", "week": "вчера"}),
            ("schedule", {"week": "0001-01-01"}),
        ):
            with self.subTest(query=query):
                self.assertEqual(
                    self.client.get(reverse(page), query).status_code, 200
                )

    def test_hidden_course_is_closed_for_applications(self):
        Course.objects.filter(slug="english-a1").update(is_active=False)
        page = self.client.get("/courses/english-a1/")
        self.assertContains(page, "Набор на этот курс закрыт")
        self.assertNotContains(page, "Отправить заявку")
        courses = self.client.get(reverse("courses")).context["courses"]
        self.assertNotIn("english-a1", [x.slug for x in courses])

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
        return self.client.post(
            reverse("contacts"), self.data | changes, follow=True
        )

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
                self.assertContains(
                    self.send(**changes), "Вопрос не отправлен"
                )
        self.assertEqual(Feedback.objects.count(), 0)
