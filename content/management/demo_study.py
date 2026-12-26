"""Учебные данные для показа: пользователи, договоры, оценки, материалы.

Все люди вымышлены. Отметки ставятся только за занятия, которые уже прошли.
"""

import json
import os
from datetime import date, datetime, time
from decimal import Decimal
from io import BytesIO
from random import Random

from django.conf import settings
from django.core.files.base import ContentFile
from django.utils import timezone
from docx import Document

from content.models import Feedback, Material
from courses.models import Course, Group
from study.models import Application, Attendance, Enrollment, Payment
from users.models import User

# логин, фамилия, имя, отчество, телефон
CLIENTS = [
    ("client", "Соколова", "Анна", "Игоревна", "+79120000001"),
    ("belyaev", "Беляев", "Кирилл", "Олегович", "+79120000002"),
    ("vlasova", "Власова", "Мария", "Андреевна", "+79120000003"),
    ("grachev", "Грачёв", "Илья", "Денисович", "+79120000004"),
    ("dyomina", "Дёмина", "Полина", "Сергеевна", "+79120000005"),
    ("zhukov", "Жуков", "Артур", "Маратович", "+79120000006"),
    ("ivashova", "Ивашова", "Ксения", "Павловна", "+79120000007"),
    ("kotov", "Котов", "Никита", "Романович", "+79120000008"),
    ("lisina", "Лисина", "Вера", "Николаевна", "+79120000009"),
    ("morozov", "Морозов", "Глеб", "Алексеевич", "+79120000010"),
    ("panina", "Панина", "Юлия", "Викторовна", "+79120000011"),
    ("ryabov", "Рябов", "Тимур", "Ильич", "+79120000012"),
]
STAFF = [
    (
        "manager",
        "Орлова",
        "Наталья",
        "Борисовна",
        "+79120000021",
        User.Role.MANAGER,
    ),
    (
        "admin",
        "Куксгаузен",
        "Виктор",
        "Викторович",
        "+79120000022",
        User.Role.ADMIN,
    ),
]

# группа: логины слушателей
ENROLLMENTS = {
    "EN-B2-1": [
        "client",
        "belyaev",
        "vlasova",
        "grachev",
        "kotov",
        "panina",
        "ryabov",
    ],
    "DE-A2-1": ["dyomina", "zhukov", "ivashova", "lisina", "morozov"],
    "FR-B1-1": ["vlasova", "lisina", "panina", "ivashova"],
    "ZH-A2-1": ["zhukov", "morozov"],
    "EN-A1-3": ["dyomina", "lisina"],
    "ES-A1-2": ["belyaev"],
    "EN-C1-1": ["ryabov"],
}

TOPICS = {
    "EN-B2-1": [
        "Входная работа и знакомство",
        "Времена группы Perfect",
        "Чтение: статья об учёбе за рубежом",
        "Косвенная речь",
        "Деловое письмо: запрос",
        "Условные предложения",
        "Обсуждение: удалённая работа",
        "Пассивный залог",
        "Лексика: наука и технологии",
        "Аудирование: интервью",
        "Проверочная работа",
        "Модальные глаголы предположения",
        "Деловое письмо: жалоба",
        "Чтение: инструкция к прибору",
        "Герундий и инфинитив",
        "Подготовка выступления",
        "Выступления слушателей",
        "Фразовые глаголы",
        "Описание графиков и таблиц",
        "Телефонный разговор",
        "Артикли: сложные случаи",
        "Обсуждение: экология",
        "Повторение грамматики",
        "Проверочная работа",
    ],
    "DE-A2-1": [
        "Повторение уровня A1",
        "Прошедшее время Perfekt",
        "Город и транспорт",
        "Дательный падеж",
        "Моя квартира",
        "Предлоги места",
        "Проверочная работа",
        "Здоровье и визит к врачу",
        "Модальные глаголы",
        "Письмо другу",
        "Степени сравнения",
        "Праздники и подарки",
    ],
}


def read(name):
    """Список записей из content/demo/<name>.json."""
    path = settings.BASE_DIR / "content" / "demo" / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load(stdout):
    """Создаёт записи. Повторный запуск не добавляет дубли."""
    password = os.getenv("DEMO_PASSWORD")
    if not password:
        stdout.write(
            "DEMO_PASSWORD не задан: учётные записи для показа не созданы"
        )
        return
    clients = {row[0]: make_user(*row, User.Role.CLIENT) for row in CLIENTS}
    staff = {row[0]: make_user(*row) for row in STAFF}
    for user in (clients["client"], *staff.values()):
        if not user.check_password(password):  # иначе всех выкинет с сайта
            user.set_password(password)
            user.save()
    make_enrollments(clients)
    make_applications(clients, staff["manager"])
    make_materials()
    make_questions()


def make_user(username, last_name, first_name, patronymic, phone, role):
    user, created = User.objects.update_or_create(
        username=username,
        defaults={
            "last_name": last_name,
            "first_name": first_name,
            "patronymic": patronymic,
            "phone": phone,
            "email": f"{username}@example.com",
            "role": role,
            "is_staff": role == User.Role.ADMIN,
            "is_superuser": role == User.Role.ADMIN,
        },
    )
    if created:
        user.set_unusable_password()  # войти под этой записью нельзя
        user.save()
    return user


def make_enrollments(clients):
    number = 0
    for code, usernames in ENROLLMENTS.items():
        group = Group.objects.select_related("course").get(code=code)
        random = Random(code)  # одинаковые оценки при каждом запуске
        lessons = list(group.lessons.order_by("date"))
        for lesson, topic in zip(lessons, TOPICS.get(code, [])):
            lesson.topic = topic
            lesson.save(update_fields=["topic"])
        for username in usernames:
            number += 1
            is_running = group.status == Group.Status.ACTIVE
            signed = (
                date(2026, 9, 21 + number % 9)
                if is_running
                else date(2026, 12, 21)
            )
            enrollment = Enrollment.objects.filter(
                client=clients[username], group=group
            ).first()
            if not enrollment:
                enrollment = Enrollment(
                    client=clients[username],
                    group=group,
                    contract_number=f"ИЯ-2026-{number:03}",
                    contract_date=signed,
                    price=group.course.price,
                )
                enrollment.full_clean()  # места, накладки занятий и цена
                enrollment.save()
            make_payments(enrollment, is_running, number % 3 == 0, random)
            make_attendance(enrollment, lessons, random)


def make_payments(enrollment, is_running, is_paid, random):
    if enrollment.payments.exists():
        return
    # Осенние группы внесли половину и часть остатка (каждый третий – всё),
    # новые группы – только первый взнос
    parts = [Decimal("0.5"), Decimal("0.5") if is_paid else Decimal("0.25")]
    days = [
        enrollment.contract_date,
        date(2026, 11, 10 + random.randrange(15)),
    ]
    for part, day in list(zip(parts, days))[: 2 if is_running else 1]:
        Payment.objects.create(
            enrollment=enrollment,
            amount=enrollment.price * part,
            method=random.choice(Payment.Method.values),
            paid_at=day,
        )


def make_attendance(enrollment, lessons, random):
    today = timezone.localdate()
    for lesson in lessons:
        is_present = random.random() < 0.88
        grade = (
            random.choice([None, None, 3, 4, 4, 5, 5]) if is_present else None
        )
        if lesson.date < today:
            Attendance.objects.get_or_create(
                lesson=lesson,
                enrollment=enrollment,
                defaults={"is_present": is_present, "grade": grade},
            )


def make_applications(clients, manager):
    status = Application.Status
    rows = [
        (
            "client",
            "english-b2",
            date(2026, 9, 18),
            status.APPROVED,
            "Удобно вечером после 17:00.",
            "Зачислили вас в группу EN-B2-1, занятия по пн и ср.",
        ),
        (
            "client",
            "chinese-a1",
            date(2026, 12, 9),
            status.REJECTED,
            "Могу заниматься только утром.",
            "Утренней группы китайского не будет. Есть вечерняя.",
        ),
        (
            "client",
            "spanish-a1",
            date(2026, 12, 23),
            status.NEW,
            "Удобно по субботам.",
            "",
        ),
        ("grachev", "german-a1", date(2026, 12, 24), status.NEW, "", ""),
        (
            "panina",
            "spanish-a2",
            date(2026, 12, 22),
            status.IN_WORK,
            "Учила испанский два года назад.",
            "",
        ),
        (
            "morozov",
            "english-b1",
            date(2026, 12, 24),
            status.NEW,
            "Подойдёт любая вечерняя группа.",
            "",
        ),
        ("ivashova", "french-a2", date(2026, 12, 21), status.IN_WORK, "", ""),
        (
            "belyaev",
            "spanish-a1",
            date(2026, 12, 19),
            status.APPROVED,
            "",
            "Вы зачислены в группу ES-A1-2.",
        ),
    ]
    for username, slug, day, state, comment, answer in rows:
        course = Course.objects.get(slug=slug)
        client = clients[username]
        if client.applications.filter(course=course).exists():
            continue
        application = Application.objects.create(
            client=client,
            course=course,
            status=state,
            comment=comment,
            answer=answer,
            manager=None if state == status.NEW else manager,
            enrollment=client.enrollments.filter(group__course=course).first(),
        )
        # Дату создания Django ставит сам, поэтому меняем её отдельно
        moment = timezone.make_aware(datetime.combine(day, time(11, 20)))
        Application.objects.filter(pk=application.pk).update(created_at=moment)


def make_materials():
    """Создаёт файлы. Если файл пропал с диска, записывает его заново."""
    for number, item in enumerate(read("materials"), start=1):
        course = Course.objects.get(slug=item["course"])
        material = course.materials.filter(title=item["title"]).first()
        if material and material.file.storage.exists(material.file.name):
            continue
        material = material or Material(course=course, title=item["title"])
        document = Document()
        document.core_properties.author = "Курсы иностранных языков"
        document.core_properties.comments = ""
        document.add_heading(item["title"], level=1)
        for line in item["lines"]:
            document.add_paragraph(line, style="List Bullet")
        buffer = BytesIO()
        document.save(buffer)
        material.file.save(
            f"{course.slug}-{number}.docx", ContentFile(buffer.getvalue())
        )


def make_questions():
    """Вопросы посетителей. Добавляются, только если их ещё нет."""
    if Feedback.objects.exists():
        return
    for item in read("questions"):
        day = date.fromisoformat(item.pop("date"))
        question = Feedback.objects.create(**item)
        moment = timezone.make_aware(datetime.combine(day, time(15, 40)))
        Feedback.objects.filter(pk=question.pk).update(created_at=moment)
