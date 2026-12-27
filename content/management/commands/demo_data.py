"""Заполняет базу данными для показа: python manage.py demo_data

Команду можно запускать повторно: справочники обновляются, а расписание,
заявки и договоры, которые уже есть в базе, не изменяются.
Преподаватели, слушатели и новости вымышлены. Тексты лежат в content/demo.
"""

from datetime import date, datetime, time, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from content.management import demo_study
from content.management.demo_study import read
from content.models import News
from courses.models import (
    Course,
    Group,
    Language,
    Level,
    Room,
    Teacher,
)
from courses.schedule import make_lessons

ROOMS = {
    "201": 12,
    "202": 12,
    "204": 12,
    "205": 14,
    "301": 12,
    "302": 10,
    "304": 16,
    "305": 12,
    "401": 20,
    "402": 12,
}

MORNING, DAY, EVENING, LATE = time(10), time(14), time(17, 30), time(19, 15)
AUTUMN, WINTER = date(2026, 10, 5), date(2027, 1, 18)
MON, TUE, WED, THU, FRI, SAT = range(6)

# шифр, курс, фамилия преподавателя, мест, не раньше, статус, дни, время, ауд.
GROUPS = [
    ("EN-A1-3", "english-a1", "Гордеев", 12, WINTER, "open",
     (MON, WED), EVENING, "201"),
    ("EN-A1-4", "english-a1", "Федотов", 12, WINTER, "open",
     (TUE, THU), LATE, "202"),
    ("EN-A2-2", "english-a2", "Климов", 12, WINTER, "open",
     (MON, WED), LATE, "204"),
    ("EN-B1-2", "english-b1", "Ефимова", 10, WINTER, "open",
     (TUE, THU), EVENING, "205"),
    ("EN-B2-1", "english-b2", "Белова", 10, AUTUMN, "active",
     (MON, WED), EVENING, "301"),
    ("EN-C1-1", "english-c1", "Белова", 8, date(2027, 2, 2), "open",
     (TUE, THU), LATE, "302"),
    ("DE-A1-2", "german-a1", "Лаврова", 12, WINTER, "open",
     (MON, WED), LATE, "305"),
    ("DE-A2-1", "german-a2", "Ефимова", 12, AUTUMN, "active",
     (WED, FRI), LATE, "202"),
    ("FR-A1-2", "french-a1", "Мартынова", 12, WINTER, "open",
     (WED, FRI), EVENING, "204"),
    ("FR-B1-1", "french-b1", "Мартынова", 10, AUTUMN, "active",
     (TUE, THU), EVENING, "304"),
    ("ES-A1-2", "spanish-a1", "Осипова", 12, WINTER, "open",
     (TUE, SAT), MORNING, "401"),
    ("ES-A2-1", "spanish-a2", "Никитин", 10, WINTER, "open",
     (THU, SAT), DAY, "402"),
    ("ZH-A1-2", "chinese-a1", "Савельева", 10, WINTER, "open",
     (TUE, THU), LATE, "304"),
    ("ZH-A2-1", "chinese-a2", "Савельева", 8, AUTUMN, "active",
     (MON, FRI), EVENING, "302"),
]  # fmt: skip


class Command(BaseCommand):
    help = "Заполняет базу данными для показа"

    @transaction.atomic
    def handle(self, *args, **options):
        self.fill_catalog()
        for number, seats in ROOMS.items():
            Room.objects.update_or_create(
                number=number,
                defaults={
                    "seats": seats,
                    "floor": int(number[0]),
                    "equipment": "проектор, колонки, доска",
                },
            )
        for row in GROUPS:
            self.fill_group(*row)
        for item in read("news"):
            day = date.fromisoformat(item["date"])
            moment = timezone.make_aware(datetime.combine(day, time(12)))
            News.objects.update_or_create(
                slug=item["slug"],
                defaults={
                    "title": item["title"],
                    "text": item["text"],
                    "published_at": moment,
                },
            )
        demo_study.load(self.stdout)
        self.stdout.write(self.style.SUCCESS("Данные для показа загружены"))

    @staticmethod
    def fill_catalog():
        """Языки, уровни, курсы и преподаватели."""
        for item in read("languages"):
            Language.objects.update_or_create(
                slug=item.pop("slug"), defaults=item
            )
        for position, item in enumerate(read("levels"), start=1):
            Level.objects.update_or_create(
                code=item.pop("code"), defaults=item | {"position": position}
            )
        for item in read("courses"):
            item["language"] = Language.objects.get(slug=item["language"])
            item["level"] = Level.objects.get(code=item["level"])
            Course.objects.update_or_create(
                slug=item.pop("slug"), defaults=item
            )
        for item in read("teachers"):
            slugs = item.pop("languages")
            teacher, _ = Teacher.objects.update_or_create(
                full_name=item.pop("full_name"), defaults=item
            )
            teacher.languages.set(Language.objects.filter(slug__in=slugs))

    def fill_group(
        self, code, course, teacher, capacity, start, status, days, begin, room
    ):
        """Создаёт группу и её расписание. Готовое расписание не меняет."""
        while start.weekday() not in days:
            start += timedelta(days=1)
        course = Course.objects.select_related("level").get(slug=course)
        group, _ = Group.objects.get_or_create(
            code=code,
            defaults={
                "course": course,
                "teacher": Teacher.objects.get(full_name__startswith=teacher),
                "capacity": capacity,
                "start_date": start,
                "status": status,
                "textbook": f"Учебник и рабочая тетрадь {course.level.code}",
            },
        )
        if not group.lessons.exists():
            room = Room.objects.get(number=room)
            make_lessons(group, days, begin, room)
