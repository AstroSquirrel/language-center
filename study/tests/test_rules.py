"""Проверки правил, заложенных в модели данных."""

from datetime import date, time

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from courses.models import (
    Course,
    Group,
    Language,
    Lesson,
    Level,
    Room,
    Teacher,
)
from users.models import User

from study.models import Application, Attendance, Enrollment, Payment


class StudyRulesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.course = Course.objects.create(
            title="Английский A1",
            slug="english-a1",
            language=Language.objects.create(
                name="Английский", slug="english"
            ),
            level=Level.objects.create(code="A1", name="Начальный"),
            description="Курс для начинающих",
            hours=72,
            price=24000,
        )
        cls.teacher = Teacher.objects.create(full_name="Иванова Анна Петровна")
        cls.room = Room.objects.create(number="101", seats=12)
        cls.group = cls.make_group("EN-A1-1")
        cls.client_user = User.objects.create_user("client", password="x")
        cls.enrollment = Enrollment.objects.create(
            client=cls.client_user,
            group=cls.group,
            contract_number="1",
            price=24000,
        )
        cls.lesson = cls.make_lesson(cls.group, cls.room, 10, 12)
        cls.lesson.save()

    @classmethod
    def make_group(cls, code, teacher=None):
        return Group.objects.create(
            code=code,
            course=cls.course,
            teacher=teacher or cls.teacher,
            capacity=1,
            start_date=date(2027, 1, 11),
        )

    @staticmethod
    def make_lesson(group, room, start, end):
        return Lesson(
            group=group,
            room=room,
            date=date(2027, 1, 11),
            start_time=time(start),
            end_time=time(end),
        )

    def test_room_is_busy(self):
        other = self.make_group(
            "EN-A1-2", Teacher.objects.create(full_name="Петров")
        )
        with self.assertRaises(ValidationError) as error:
            self.make_lesson(other, self.room, 11, 13).full_clean()
        self.assertIn("room", error.exception.message_dict)

    def test_teacher_is_busy(self):
        other = self.make_group("EN-A1-2")
        room = Room.objects.create(number="102", seats=10)
        with self.assertRaises(ValidationError) as error:
            self.make_lesson(other, room, 11, 13).full_clean()
        self.assertIn("group", error.exception.message_dict)

    def test_next_lesson_without_break(self):
        self.make_lesson(self.group, self.room, 12, 14).full_clean()

    def test_end_before_start(self):
        with self.assertRaises(ValidationError):
            self.make_lesson(self.group, self.room, 16, 15).full_clean()

    def test_group_is_full(self):
        second = User.objects.create_user("second", password="x")
        with self.assertRaises(ValidationError):
            Enrollment(
                client=second, group=self.group, contract_number="2", price=1
            ).full_clean()

    def test_debt_and_overpayment(self):
        Payment.objects.create(
            enrollment=self.enrollment, amount=10000, method="card"
        )
        self.assertEqual(self.enrollment.debt, 14000)
        with self.assertRaises(ValidationError):
            Payment(
                enrollment=self.enrollment, amount=14001, method="card"
            ).full_clean()
        Payment(
            enrollment=self.enrollment, amount=14000, method="card"
        ).full_clean()

    def test_double_application(self):
        first = Application.objects.create(
            client=self.client_user, course=self.course
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Application.objects.create(
                client=self.client_user, course=self.course
            )
        first.status = Application.Status.REJECTED
        first.save()
        Application.objects.create(client=self.client_user, course=self.course)

    def test_absent_client_has_no_grade(self):
        with self.assertRaises(ValidationError):
            Attendance(
                lesson=self.lesson,
                enrollment=self.enrollment,
                is_present=False,
                grade=5,
            ).full_clean()

    def enroll(self, **changes):
        """Новый договор первого слушателя с другой группой."""
        data = {
            "client": self.client_user,
            "contract_number": "3",
            "price": 24000,
        }
        return Enrollment(**data | changes).full_clean()

    def test_lessons_at_the_same_time(self):
        other = self.make_group(
            "EN-A1-2", Teacher.objects.create(full_name="Петров")
        )
        room = Room.objects.create(number="102", seats=10)
        self.enroll(group=other)
        self.make_lesson(other, room, 11, 13).save()
        with self.assertRaises(ValidationError) as error:
            self.enroll(group=other)
        self.assertIn("совпадают", str(error.exception))

    def test_only_client_and_running_group(self):
        other = self.make_group("EN-A1-2")
        manager = User.objects.create_user("manager", role=User.Role.MANAGER)
        with self.assertRaises(ValidationError):
            self.enroll(group=other, client=manager)
        other.status = Group.Status.FINISHED
        other.save()
        with self.assertRaises(ValidationError):
            self.enroll(group=other)

    def test_price_below_paid(self):
        Payment.objects.create(
            enrollment=self.enrollment, amount=10000, method="card"
        )
        self.enrollment.price = 9999
        with self.assertRaises(ValidationError) as error:
            self.enrollment.full_clean()
        self.assertIn("price", error.exception.message_dict)

    def test_group_does_not_fit_room(self):
        room = Room.objects.create(number="103", seats=1)
        self.group.capacity = 2
        with self.assertRaises(ValidationError) as error:
            self.make_lesson(self.group, room, 15, 16).full_clean()
        self.assertIn("room", error.exception.message_dict)

    def test_superuser_role_and_unique_email(self):
        admin = User.objects.create_superuser("root", "root@example.com", "x")
        self.assertEqual(admin.role, User.Role.ADMIN)
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user("root2", "ROOT@example.com", "x")
