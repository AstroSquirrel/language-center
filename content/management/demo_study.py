"""Учебные данные для показа: пользователи, договоры, оценки, оплаты и материалы.

Все люди вымышлены. Отметки ставятся только за занятия, которые уже прошли.
"""

import os
from datetime import date, datetime, time
from decimal import Decimal
from io import BytesIO
from random import Random

from django.core.files.base import ContentFile
from django.utils import timezone
from docx import Document

from content.models import Material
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
    ("manager", "Орлова", "Наталья", "Борисовна", "+79120000021", User.Role.MANAGER),
    ("admin", "Куксгаузен", "Виктор", "Викторович", "+79120000022", User.Role.ADMIN),
]

# группа: логины слушателей
ENROLLMENTS = {
    "EN-B2-1": ["client", "belyaev", "vlasova", "grachev", "kotov", "panina", "ryabov"],
    "DE-A2-1": ["dyomina", "zhukov", "ivashova", "lisina", "morozov"],
    "FR-B1-1": ["vlasova", "lisina", "panina", "ivashova"],
    "ZH-A2-1": ["zhukov", "kotov", "morozov"],
    "EN-A1-3": ["dyomina", "lisina"],
    "ES-A1-2": ["belyaev"],
    "EN-C1-1": ["ryabov"],
}

TOPICS = {
    "EN-B2-1": [
        "Входная работа и знакомство", "Времена группы Perfect", "Чтение: статья об учёбе за рубежом",
        "Косвенная речь", "Деловое письмо: запрос", "Условные предложения", "Обсуждение: удалённая работа",
        "Пассивный залог", "Лексика: наука и технологии", "Аудирование: интервью", "Проверочная работа",
        "Модальные глаголы предположения", "Деловое письмо: жалоба", "Чтение: инструкция к прибору",
        "Герундий и инфинитив", "Подготовка выступления", "Выступления слушателей", "Фразовые глаголы",
        "Описание графиков и таблиц", "Телефонный разговор", "Артикли: сложные случаи", "Обсуждение: экология",
        "Повторение грамматики", "Проверочная работа",
    ],
    "DE-A2-1": [
        "Повторение уровня A1", "Прошедшее время Perfekt", "Город и транспорт", "Дательный падеж",
        "Моя квартира", "Предлоги места", "Проверочная работа", "Здоровье и визит к врачу",
        "Модальные глаголы", "Письмо другу", "Степени сравнения", "Праздники и подарки",
    ],
}

# курс, название файла, текст
MATERIALS = [
    ("english-b2", "Фразы для делового письма", [
        "Начало письма: I am writing to enquire about… – Я пишу, чтобы узнать о…",
        "Просьба: I would be grateful if you could… – Буду благодарен, если вы…",
        "Приложение: Please find attached… – Во вложении…",
        "Завершение: I look forward to your reply. – Жду вашего ответа.",
    ]),
    ("english-b2", "Условные предложения: таблица и примеры", [
        "Нулевой тип: If you heat ice, it melts.",
        "Первый тип: If it rains, we will stay at home.",
        "Второй тип: If I had more time, I would learn German.",
        "Третий тип: If she had called, I would have come.",
    ]),
    ("german-a2", "Глаголы в Perfekt", [
        "С haben: ich habe gemacht, ich habe gelesen, ich habe gekauft.",
        "С sein: ich bin gegangen, ich bin gefahren, ich bin geblieben.",
    ]),
    ("french-b1", "Выражения с сослагательным наклонением", [
        "Il faut que… – Нужно, чтобы…",
        "Je veux que… – Я хочу, чтобы…",
        "Bien que… – Хотя…",
    ]),
    ("chinese-a2", "Счётные слова", [
        "个 gè – универсальное счётное слово",
        "本 běn – книги",
        "张 zhāng – плоские предметы: билеты, столы",
    ]),
]


def load(stdout):
    """Создаёт записи. Повторный запуск не добавляет дубли."""
    password = os.getenv("DEMO_PASSWORD")
    if not password:
        stdout.write("DEMO_PASSWORD не задан: учётные записи для показа не созданы")
        return
    clients = {row[0]: make_user(*row, User.Role.CLIENT) for row in CLIENTS}
    staff = {row[0]: make_user(*row) for row in STAFF}
    for user in (clients["client"], *staff.values()):
        user.set_password(password)
        user.save()
    make_enrollments(clients)
    make_applications(clients, staff["manager"])
    make_materials()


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
        user.set_unusable_password()  # войти можно только под записями для показа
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
            signed = date(2026, 9, 21 + number % 9) if is_running else date(2026, 12, 21)
            enrollment, _ = Enrollment.objects.get_or_create(
                client=clients[username],
                group=group,
                defaults={
                    "contract_number": f"ИЯ-2026-{number:03}",
                    "contract_date": signed,
                    "price": group.course.price,
                },
            )
            make_payments(enrollment, is_running, number % 3 == 0, random)
            make_attendance(enrollment, lessons, random)


def make_payments(enrollment, is_running, is_paid, random):
    if enrollment.payments.exists():
        return
    # Осенние группы внесли половину и часть остатка (каждый третий – всё),
    # новые группы – только первый взнос
    parts = [Decimal("0.5"), Decimal("0.5") if is_paid else Decimal("0.25")]
    days = [enrollment.contract_date, date(2026, 11, 10 + random.randrange(15))]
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
        grade = random.choice([None, None, 3, 4, 4, 5, 5]) if is_present else None
        if lesson.date < today:
            Attendance.objects.get_or_create(
                lesson=lesson,
                enrollment=enrollment,
                defaults={"is_present": is_present, "grade": grade},
            )


def make_applications(clients, manager):
    status = Application.Status
    rows = [
        ("client", "english-b2", date(2026, 9, 18), status.APPROVED, "Удобно вечером после 17:00.", "Зачислили вас в группу EN-B2-1, занятия по понедельникам и средам."),
        ("client", "chinese-a1", date(2026, 12, 9), status.REJECTED, "Могу заниматься только утром.", "Утренней группы китайского в этом году не будет. Можем предложить вечернюю."),
        ("client", "spanish-a1", date(2026, 12, 23), status.NEW, "Хочу в субботнюю группу.", ""),
        ("grachev", "german-a1", date(2026, 12, 24), status.NEW, "", ""),
        ("panina", "spanish-a2", date(2026, 12, 22), status.IN_WORK, "Учила испанский два года назад.", ""),
        ("morozov", "english-b1", date(2026, 12, 24), status.NEW, "Подойдёт любая вечерняя группа.", ""),
        ("ivashova", "french-a2", date(2026, 12, 21), status.IN_WORK, "", ""),
        ("belyaev", "spanish-a1", date(2026, 12, 19), status.APPROVED, "", "Вы зачислены в группу ES-A1-2."),
    ]
    for username, slug, day, state, comment, answer in rows:
        application, created = Application.objects.get_or_create(
            client=clients[username],
            course=Course.objects.get(slug=slug),
            defaults={
                "status": state,
                "comment": comment,
                "answer": answer,
                "manager": None if state == status.NEW else manager,
            },
        )
        if created:  # дату создания Django ставит сам, поэтому меняем её отдельно
            moment = timezone.make_aware(datetime.combine(day, time(11, 20)))
            Application.objects.filter(pk=application.pk).update(created_at=moment)


def make_materials():
    for slug, title, lines in MATERIALS:
        course = Course.objects.get(slug=slug)
        if course.materials.filter(title=title).exists():
            continue
        document = Document()
        document.core_properties.author = "Курсы иностранных языков"
        document.core_properties.comments = ""
        document.add_heading(title, level=1)
        for line in lines:
            document.add_paragraph(line, style="List Bullet")
        buffer = BytesIO()
        document.save(buffer)
        material = Material(course=course, title=title)
        material.file.save(f"{slug}-{course.materials.count() + 1}.docx", ContentFile(buffer.getvalue()))
