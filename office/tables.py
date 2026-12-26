"""Таблицы Excel: договоры с оплатами, слушатели, журнал и статистика."""

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .documents import AUTHOR

FONT = "Calibri"
MONEY = "#,##0.00"
DAY = "DD.MM.YYYY"


def new_book():
    """Пустая книга без листов."""
    book = Workbook()
    book.properties.creator = AUTHOR
    book.remove(book.active)
    return book


def add_sheet(book, title, header, rows, formats=None, total=None):
    """Лист с шапкой, фильтром и, если нужно, строкой итогов.

    formats – формат чисел по номеру столбца, total – столбцы с суммой.
    """
    sheet = book.create_sheet(title)
    sheet.append(header)
    for row in rows:
        sheet.append(row)
        for cell in sheet[sheet.max_row]:
            # Текст пользователя, который начинается с «=», не должен
            # превратиться в формулу
            if cell.data_type == "f":
                cell.data_type = "s"
    last = sheet.max_row

    fill = PatternFill("solid", fgColor="17494D")
    for cell in sheet[1]:
        cell.font = Font(name=FONT, bold=True, color="FFFFFF")
        cell.fill = fill
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(header))}{last}"

    if total and last > 1:
        sheet.append(["Итого"])
        for column in total:
            letter = get_column_letter(column)
            sheet.cell(last + 1, column, f"=SUM({letter}2:{letter}{last})")
        for cell in sheet[last + 1]:
            cell.font = Font(name=FONT, bold=True)
    for column, number_format in (formats or {}).items():
        for cells in sheet.iter_rows(2, None, column, column):
            cells[0].number_format = number_format
            if number_format == DAY:
                cells[0].alignment = Alignment(horizontal="left")
    set_widths(sheet)
    # При печати таблица помещается на альбомный лист по ширине
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = 1, 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    return sheet


def set_widths(sheet):
    """Подбирает ширину столбцов по самому длинному значению."""
    for cells in sheet.iter_cols():
        longest = max(
            len(str(cell.value)) for cell in cells if cell.data_type != "f"
        )
        letter = get_column_letter(cells[0].column)
        sheet.column_dimensions[letter].width = min(max(longest, 10), 45) + 3


def contracts_book(contracts):
    """Договоры и все оплаты по ним на двух листах."""
    book = new_book()
    contracts = contracts.prefetch_related("payments")
    add_sheet(
        book,
        "Договоры",
        [
            "Договор",
            "Дата",
            "Слушатель",
            "Телефон",
            "Курс",
            "Группа",
            "Стоимость, ₽",
            "Оплачено, ₽",
            "Осталось, ₽",
        ],
        [
            [
                item.contract_number,
                item.contract_date,
                str(item.client),
                item.client.phone,
                str(item.group.course),
                str(item.group),
                item.price,
                item.received,
                item.rest,
            ]
            for item in contracts
        ],
        formats={2: DAY, 7: MONEY, 8: MONEY, 9: MONEY},
        total=(7, 8, 9),
    )
    add_sheet(
        book,
        "Оплаты",
        ["Дата", "Договор", "Слушатель", "Способ", "Сумма, ₽"],
        [
            [
                payment.paid_at,
                item.contract_number,
                str(item.client),
                payment.get_method_display(),
                payment.amount,
            ]
            for item in contracts
            for payment in item.payments.all()
        ],
        formats={1: DAY, 5: MONEY},
        total=(5,),
    )
    return book


def clients_book(clients):
    """Список слушателей с контактами."""
    book = new_book()
    add_sheet(
        book,
        "Слушатели",
        ["ФИО", "Телефон", "Почта", "Дата рождения", "Учится в группах"],
        [
            [
                str(item),
                item.phone,
                item.email,
                item.birth_date,
                item.studying,
            ]
            for item in clients
        ],
        formats={4: DAY},
    )
    return book


def journal_book(group, enrollments):
    """Журнал группы: слушатели в строках, прошедшие занятия в столбцах.

    В ячейке стоит оценка, «+» за присутствие без оценки или «н».
    """
    book = new_book()
    lessons = list(
        group.lessons.filter(attendance__isnull=False)
        .distinct()
        .order_by("date", "start_time")
    )
    rows = []
    for item in enrollments:
        marks = {mark.lesson_id: mark for mark in item.attendance.all()}
        row = [str(item.client)]
        for lesson in lessons:
            mark = marks.get(lesson.pk)
            if mark is None:
                row.append(None)
            elif not mark.is_present:
                row.append("н")
            else:
                row.append(mark.grade or "+")
        average = item.average and round(float(item.average), 1)
        rows.append([*row, item.visited, average])
    header = [f"{lesson.date:%d.%m.%y}" for lesson in lessons]
    sheet = add_sheet(
        book,
        "Журнал",
        ["Слушатель", *header, "Посещено", "Средняя оценка"],
        rows,
        formats={len(lessons) + 3: "0.0"},
    )
    sheet.freeze_panes = "B2"
    for cells in sheet.iter_cols(2):
        for cell in cells:
            cell.alignment = Alignment(horizontal="center", wrap_text=True)
    add_sheet(
        book,
        "Темы занятий",
        ["Дата", "Тема"],
        [[lesson.date, lesson.topic] for lesson in lessons],
        formats={1: DAY},
    )
    return book


def statistics_book(data):
    """Статистика для администратора: те же данные, что на странице."""
    book = new_book()
    attendance = data["attendance"]
    add_sheet(
        book,
        "Показатели",
        ["Показатель", "Значение"],
        [
            ["Договоров", data["contracts"]],
            ["Сумма договоров, ₽", data["contracts_sum"]],
            ["Получено оплат, ₽", data["received"]],
            ["Посещаемость, %", attendance.get("percent")],
            ["Средняя оценка", attendance["grade"]],
        ],
        formats={2: "#,##0.##"},
    )
    add_sheet(
        book,
        "По месяцам",
        ["Месяц", "Платежей", "Сумма, ₽"],
        [
            [item["month"], item["count"], item["sum"]]
            for item in data["months"]
        ],
        formats={1: "MM.YYYY", 3: MONEY},
        total=(2, 3),
    )
    add_sheet(
        book,
        "По языкам",
        ["Язык", "Договоров", "На сумму, ₽", "Получено, ₽"],
        [
            [str(item), item.contracts, item.price, item.received]
            for item in data["languages"]
        ],
        formats={3: MONEY, 4: MONEY},
        total=(2, 3, 4),
    )
    add_sheet(
        book,
        "Группы",
        ["Группа", "Курс", "Статус", "Занято", "Мест", "Заполнение, %"],
        [
            [
                str(item),
                str(item.course),
                item.get_status_display(),
                item.taken,
                item.capacity,
                item.percent,
            ]
            for item in data["groups"]
        ],
    )
    return book
