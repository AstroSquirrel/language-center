"""Данные, которые нужны на каждой странице."""

MENU = [
    ("languages", "Языки"),
    ("levels", "Уровни"),
    ("courses", "Курсы"),
    ("groups", "Группы"),
    ("schedule", "Расписание"),
    ("prices", "Стоимость"),
    ("enroll", "Как записаться"),
    ("teachers", "Преподаватели"),
    ("about", "О курсах"),
    ("news", "Новости"),
    ("faq", "Вопросы"),
    ("contacts", "Контакты"),
]

# Внутренние страницы подсвечивают в меню свой раздел
SECTIONS = {
    "language": "languages",
    "course": "courses",
    "teacher": "teachers",
    "news_item": "news",
}


def menu(request):
    """Пункты меню и раздел, в котором находится посетитель."""
    match = request.resolver_match
    name = match.url_name if match else None
    return {"menu": MENU, "section": SECTIONS.get(name, name)}
