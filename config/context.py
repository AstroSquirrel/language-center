"""Данные, которые нужны на каждой странице."""

from users.models import User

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

# Меню личного кабинета для каждой роли
ACCOUNT_MENUS = {
    User.Role.CLIENT: [
        ("account", "Обзор"),
        ("applications", "Заявки"),
        ("my_schedule", "Расписание"),
        ("progress", "Оценки"),
        ("contracts", "Договоры и оплаты"),
        ("materials", "Материалы"),
        ("profile", "Личные данные"),
    ],
    User.Role.MANAGER: [
        ("office", "Обзор"),
        ("office_applications", "Заявки"),
        ("office_groups", "Группы"),
        ("office_journal", "Журнал"),
        ("office_materials", "Материалы"),
        ("office_clients", "Слушатели"),
        ("office_contracts", "Договоры и оплаты"),
        ("office_questions", "Вопросы с сайта"),
        ("profile", "Личные данные"),
    ],
}

# Внутренние страницы подсвечивают в меню свой раздел
SECTIONS = {
    "apply": "applications",
    "password": "profile",
    "office_application": "office_applications",
    "office_group": "office_groups",
    "office_lesson": "office_journal",
    "office_upload": "office_materials",
    "office_client": "office_clients",
    "office_contract": "office_contracts",
    "language": "languages",
    "course": "courses",
    "teacher": "teachers",
    "news_item": "news",
}


def menu(request):
    """Пункты меню, меню кабинета и раздел, где находится посетитель."""
    match = request.resolver_match
    name = match.url_name if match else None
    role = getattr(request.user, "role", None)  # у гостя роли нет
    return {
        "menu": MENU,
        "account_menu": ACCOUNT_MENUS.get(role),
        "section": SECTIONS.get(name, name),
    }
