"""Проверки кабинета менеджера."""

from datetime import date
from io import BytesIO
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from docx import Document
from openpyxl import load_workbook

from config.testing import DemoDataTestCase
from content.models import Feedback, Material
from courses.models import Course, Group, Lesson
from study.models import Application, Attendance, Enrollment
from users.models import User

PAGES = [
    "office",
    "office_applications",
    "office_groups",
    "office_journal",
    "office_materials",
    "office_upload",
    "office_clients",
    "office_contracts",
    "office_questions",
]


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

    def test_journal(self):
        lesson = Lesson.objects.filter(
            group__code="EN-B2-1", date="2026-12-14"
        ).get()
        address = reverse("office_lesson", args=[lesson.pk])
        items = list(lesson.listeners())
        self.assertEqual(len(items), 7)
        data = {"topic": "Фразовые глаголы", "homework": "Упражнение 12"}
        for item in items:
            data[f"present_{item.pk}"] = "on"
            data[f"grade_{item.pk}"] = "4"
        self.assertRedirects(self.client.post(address, data), address)
        marks = lesson.attendance.all()
        self.assertEqual({x.grade for x in marks}, {4})
        self.assertEqual(len(marks), 7)
        self.client.force_login(items[0].client)
        page = self.client.get(reverse("progress"))
        self.assertContains(page, "Задание: Упражнение 12")
        self.client.force_login(self.manager)

        del data[f"present_{items[0].pk}"]  # отсутствует, но с оценкой
        page = self.client.post(address, data)
        self.assertContains(page, "Отсутствующему оценка не ставится")
        self.assertEqual(lesson.attendance.filter(grade=4).count(), 7)

    def test_future_lesson_is_closed(self):
        lesson = Lesson.objects.order_by("-date").first()
        with mock.patch(
            "office.views.timezone.localdate", return_value=date(2026, 12, 25)
        ):
            address = reverse("office_lesson", args=[lesson.pk])
            self.assertEqual(self.client.get(address).status_code, 404)

    def test_lessons_without_marks(self):
        address = reverse("office_journal")
        Attendance.objects.filter(lesson__date="2026-12-14").delete()
        query = {"state": "empty", "day": "2026-12-14"}
        found = self.client.get(address, query).context["lessons"]
        codes = {x.group.code for x in found}
        self.assertEqual(codes, {"EN-B2-1", "ZH-A2-1"})

    def test_group_goes_through_stages(self):
        group = Group.objects.get(code="EN-A1-3")
        address = reverse("office_group", args=[group.pk])
        self.client.post(address, {"status": "open"})
        self.client.post(address, {"status": "open"})  # двойной щелчок
        group.refresh_from_db()
        self.assertEqual(group.status, Group.Status.ACTIVE)
        self.assertTrue(group.enrollments.filter(is_active=True).exists())
        self.client.post(address, {"status": "active"})
        self.client.post(address, {"status": "finished"})
        group.refresh_from_db()
        self.assertEqual(group.status, Group.Status.FINISHED)
        self.assertFalse(group.enrollments.filter(is_active=True).exists())

    def test_client_search(self):
        address = reverse("office_clients")
        found = self.client.get(address, {"q": "соколова"}).context["clients"]
        self.assertEqual([x.username for x in found], ["client"])
        page = self.client.get(address, {"state": "studying"})
        self.assertEqual(page.context["paginator"].count, 12)
        manager = reverse("office_client", args=[self.manager.pk])
        self.assertEqual(self.client.get(manager).status_code, 404)

    def test_contract_totals(self):
        page = self.client.get(reverse("office_contracts"), {"state": "debt"})
        rest = sum(x.debt for x in Enrollment.objects.all() if x.debt > 0)
        self.assertEqual(page.context["totals"]["total_rest"], rest)
        self.assertTrue(all(x.rest > 0 for x in page.context["contracts"]))

    def test_payment(self):
        contract = Enrollment.objects.get(
            client__username="client", group__code="EN-B2-1"
        )
        address = reverse("office_contract", args=[contract.pk])
        data = {"amount": "3000.50", "method": "card", "paid_at": "2026-12-25"}
        self.assertRedirects(self.client.post(address, data), address)
        self.assertEqual(str(contract.debt), "4999.50")
        for changes in (
            {"amount": "5000"},
            {"amount": "0"},
            {"amount": ""},
            {"paid_at": "2099-01-01"},
        ):
            with self.subTest(changes=changes):
                page = self.client.post(address, data | changes)
                self.assertContains(page, "Оплата не принята")
        self.assertEqual(str(contract.debt), "4999.50")

    def test_question(self):
        question = Feedback.objects.create(
            name="Анна", email="anna@example.com", text="Есть ли места?"
        )
        address = reverse("office_questions")
        self.assertContains(self.client.get(address), "Есть ли места?")
        data = {"question": question.pk, "done": "1"}
        self.assertRedirects(self.client.post(address, data), address)
        self.assertNotContains(self.client.get(address), "Есть ли места?")
        done = self.client.get(address, {"state": "done"})
        self.assertContains(done, "Есть ли места?")

    def test_detail_pages(self):
        contract = Enrollment.objects.first()
        pages = [
            reverse("office_contract", args=[contract.pk]),
            reverse("office_client", args=[contract.client_id]),
            reverse("office_group", args=[contract.group_id]),
            reverse(
                "office_application", args=[Application.objects.first().pk]
            ),
        ]
        for page in pages:
            with self.subTest(page=page):
                self.assertEqual(self.client.get(page).status_code, 200)
        self.client.force_login(contract.client)
        for page in pages:
            with self.subTest(page=page):
                self.assertEqual(self.client.get(page).status_code, 403)
                self.assertEqual(self.client.post(page).status_code, 403)

    def word_text(self, address):
        """Весь текст скачанного документа Word, включая таблицы."""
        answer = self.client.get(address)
        self.assertEqual(answer.status_code, 200)
        document = Document(BytesIO(b"".join(answer.streaming_content)))
        lines = [item.text for item in document.paragraphs]
        for table in document.tables:
            lines += [cell.text for row in table.rows for cell in row.cells]
        return "\n".join(lines)

    def test_contract_in_word(self):
        contract = Enrollment.objects.get(contract_number="ИЯ-2026-001")
        address = reverse("contract_word", args=[contract.pk])
        text = self.word_text(address)
        for part in ("Соколова Анна Игоревна", "EN-B2-1", "5 октября 2026 г."):
            self.assertIn(part, text)
        self.assertNotIn("None", text)
        self.client.force_login(contract.client)
        self.assertEqual(self.word_text(address), text)
        # Другой слушатель и администратор договор не получат
        for username, status in (("belyaev", 404), ("admin", 403)):
            self.client.force_login(User.objects.get(username=username))
            self.assertEqual(self.client.get(address).status_code, status)

    def test_group_in_word(self):
        group = Group.objects.get(code="EN-B2-1")
        address = reverse("office_group_word", args=[group.pk])
        text = self.word_text(address)
        for item in group.enrollments.all():
            self.assertIn(item.client.full_name, text)

    def excel(self, name, *args, **query):
        answer = self.client.get(reverse(name, args=args), query)
        self.assertEqual(answer.status_code, 200)
        return load_workbook(BytesIO(b"".join(answer.streaming_content)))

    def test_contracts_in_excel(self):
        book = self.excel("office_contracts_excel", state="debt")
        rows = list(book["Договоры"].values)[1:-1]
        debts = {x.contract_number: x.debt for x in Enrollment.objects.all()}
        self.assertEqual(
            {row[0]: row[8] for row in rows},
            {number: debt for number, debt in debts.items() if debt},
        )
        total = list(book["Договоры"].values)[-1]
        self.assertEqual(total[6], f"=SUM(G2:G{len(rows) + 1})")

    def test_group_in_excel(self):
        group = Group.objects.get(code="EN-B2-1")
        book = self.excel("office_group_excel", group.pk)
        rows = list(book["Журнал"].values)
        item = Enrollment.objects.get(contract_number="ИЯ-2026-001")
        row = next(x for x in rows if x[0] == item.client.full_name)
        missed = item.attendance.filter(is_present=False).count()
        self.assertEqual(row.count("н"), missed)
        self.assertEqual(row[-2], item.attendance.count() - missed)

    def test_text_does_not_become_formula(self):
        User.objects.filter(username="client").update(last_name="=1+1")
        sheet = self.excel("office_clients_excel", q="1+1")["Слушатели"]
        self.assertEqual(sheet.max_row, 2)
        self.assertEqual(sheet["A2"].data_type, "s")

    def test_empty_excel(self):
        book = self.excel("office_contracts_excel", q="нет такого")
        self.assertEqual(book["Договоры"].max_row, 1)

    def test_downloads_are_closed_for_clients(self):
        self.client.force_login(User.objects.get(username="client"))
        group = Group.objects.first()
        for address in (
            reverse("office_contracts_excel"),
            reverse("office_clients_excel"),
            reverse("office_group_excel", args=[group.pk]),
            reverse("office_group_word", args=[group.pk]),
        ):
            with self.subTest(address=address):
                self.assertEqual(self.client.get(address).status_code, 403)

    def upload(self, name, content):
        data = {
            "course": Course.objects.get(slug="english-b2").pk,
            "title": "Новый материал",
            "file": SimpleUploadedFile(name, content),
        }
        return self.client.post(reverse("office_upload"), data)

    def test_upload_and_delete_material(self):
        page = self.upload("Правила чтения.pdf", b"%PDF-1.4 test")
        self.assertRedirects(page, reverse("office_materials"))
        item = Material.objects.get(title="Новый материал")
        address = reverse("material", args=[item.pk])
        for user in (self.manager, User.objects.get(username="client")):
            self.client.force_login(user)
            answer = self.client.get(address)
            self.assertEqual(b"".join(answer.streaming_content)[:4], b"%PDF")
        storage, name = item.file.storage, item.file.name
        self.client.post(reverse("office_materials"), {"material": item.pk})
        self.assertEqual(Material.objects.count(), 11)  # слушателю нельзя
        self.client.force_login(self.manager)
        self.client.post(reverse("office_materials"), {"material": item.pk})
        self.assertFalse(Material.objects.filter(pk=item.pk).exists())
        self.assertFalse(storage.exists(name))

    def test_wrong_files_are_rejected(self):
        count = Material.objects.count()
        for name, content, message in (
            ("virus.exe", b"MZ", "exe"),
            ("virus.pdf", b"MZ program", "не соответствует содержимому"),
            ("text.docx", b"plain text", "не соответствует содержимому"),
            ("empty.pdf", b"", "пуст"),
            ("big.pdf", b"%PDF" + bytes(20 * 1024 * 1024), "слишком большой"),
        ):
            with self.subTest(name=name):
                page = self.upload(name, content)
                self.assertContains(page, "Файл не загружен")
                self.assertContains(page, message)
        self.assertEqual(Material.objects.count(), count)
