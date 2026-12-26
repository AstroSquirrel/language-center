"""Документы Word: договор слушателя и ведомость группы."""

from io import BytesIO

from django.contrib.humanize.templatetags.humanize import intcomma
from django.http import FileResponse
from django.template.defaultfilters import date as format_date
from django.template.defaultfilters import floatformat
from django.utils import timezone
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

AUTHOR = "Курсы иностранных языков"
NOTE = "Учебный проект. Документ сформирован для показа работы системы."


def rubles(amount):
    """Сумма в виде 1 500 ₽ или 1 500,50 ₽."""
    return f"{intcomma(floatformat(amount, -2))} ₽"


def long_date(day):
    """Дата в виде 25 декабря 2026 г."""
    return f"{format_date(day, 'j E Y')} г."


def download(file, name):
    """Ответ сервера, по которому браузер сохраняет файл на компьютер."""
    buffer = BytesIO()
    file.save(buffer)
    buffer.seek(0)
    return FileResponse(buffer, as_attachment=True, filename=name)


def new_document(title):
    """Пустой документ с полями, шрифтом и заголовком."""
    document = Document()
    document.core_properties.author = AUTHOR
    document.core_properties.title = title
    document.core_properties.comments = ""
    section = document.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin, section.right_margin = Cm(3), Cm(1.5)
    section.top_margin = section.bottom_margin = Cm(2)
    section.footer.paragraphs[0].text = NOTE

    for name, size in (("Normal", 12), ("Title", 14), ("Heading 1", 12)):
        style = document.styles[name]
        style.font.name = "Times New Roman"
        style.font.size = Pt(size)
        fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
        for script in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme"):
            fonts.attrib.pop(qn(f"w:{script}"), None)
        fonts.set(qn("w:cs"), "Times New Roman")
        if name != "Normal":
            style.font.bold = True
            style.font.color.rgb = None
            style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    document.styles["Normal"].paragraph_format.space_after = Pt(4)
    document.add_paragraph(title, style="Title")
    return document


def add_text(document, text):
    """Абзац основного текста с красной строкой."""
    paragraph = document.add_paragraph(text)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph.paragraph_format.first_line_indent = Cm(1.25)


def add_table(document, header, rows, widths):
    """Таблица с жирной шапкой, которая повторяется на каждой странице."""
    table = document.add_table(rows=1, cols=len(header), style="Table Grid")
    table.autofit = False
    for row in rows:
        cells = table.add_row().cells
        for cell, value in zip(cells, row):
            cell.text = str(value)
    for cell, value in zip(table.rows[0].cells, header):
        cell.paragraphs[0].add_run(value).bold = True
    properties = table.rows[0]._tr.get_or_add_trPr()
    properties.append(properties.makeelement(qn("w:tblHeader"), {}))
    for column, width in zip(table.columns, widths):
        column.width = Cm(width)
    for row in table.rows:
        for cell, width in zip(row.cells, widths):
            cell.width = Cm(width)
    document.add_paragraph()


def contract_document(contract):
    """Договор на обучение слушателя."""
    client, group = contract.client, contract.group
    course = group.course
    last = group.lessons.order_by("date").last()
    end = long_date(last.date) if last else "по расписанию группы."

    document = new_document(f"{contract} на обучение иностранному языку")
    line = document.add_paragraph(long_date(contract.contract_date))
    line.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_text(
        document,
        f"Курсы иностранных языков (далее – Исполнитель) и "
        f"{client.full_name} (далее – Слушатель) заключили договор "
        f"о следующем.",
    )
    sections = [
        (
            "1. Предмет договора",
            [
                f"1.1. Исполнитель обучает Слушателя по программе "
                f"«{course.title}», язык – {course.language.name.lower()}, "
                f"уровень {course.level.code}.",
                f"1.2. Объём программы – {course.hours} академических часов. "
                f"Занятия проходят в группе {group.code}, преподаватель – "
                f"{group.teacher}.",
                f"1.3. Начало обучения – {long_date(group.start_date)}, "
                f"окончание – {end}",
            ],
        ),
        (
            "2. Стоимость и порядок оплаты",
            [
                f"2.1. Стоимость обучения – {rubles(contract.price)}. "
                f"Она не меняется до конца курса.",
                "2.2. Слушатель может внести оплату сразу или частями: "
                "наличными, картой или банковским переводом.",
            ],
        ),
        (
            "3. Обязанности сторон",
            [
                "3.1. Исполнитель проводит занятия по расписанию, "
                "предоставляет учебные материалы и сообщает об изменениях "
                "расписания.",
                "3.2. Слушатель посещает занятия, выполняет задания "
                "и вносит оплату.",
            ],
        ),
        (
            "4. Срок действия",
            [
                "4.1. Договор действует со дня подписания до окончания "
                "обучения и полной оплаты.",
            ],
        ),
    ]
    for heading, lines in sections:
        document.add_paragraph(heading, style="Heading 1")
        for text in lines:
            add_text(document, text)

    document.add_paragraph("5. Подписи сторон", style="Heading 1")
    phone = client.phone or "не указан"
    email = client.email or "не указана"
    add_table(
        document,
        ["Исполнитель", "Слушатель"],
        [
            (
                "Курсы иностранных языков\n\n\n______________ / "
                "______________",
                f"{client.full_name}\nТелефон: {phone}\nПочта: {email}\n"
                f"______________ / ______________",
            )
        ],
        [8.2, 8.2],
    )
    return document


def group_document(group, enrollments):
    """Ведомость группы: посещаемость и средняя оценка слушателей."""
    document = new_document(f"Ведомость группы {group}")
    for text in (
        f"Курс: {group.course}, {group.course.hours} академических часов",
        f"Преподаватель: {group.teacher}",
        f"Начало занятий: {long_date(group.start_date)}",
        f"Дата составления: {long_date(timezone.localdate())}",
    ):
        document.add_paragraph(text)
    rows = [
        (
            number,
            item.client,
            item.contract_number,
            f"{item.visited} из {item.total}" if item.total else "–",
            floatformat(item.average, 1) or "–",
        )
        for number, item in enumerate(enrollments, start=1)
    ]
    add_table(
        document,
        ["№", "Слушатель", "Договор", "Посещено", "Средняя оценка"],
        rows,
        [1, 6.4, 3.2, 2.8, 3],
    )
    document.add_paragraph("Преподаватель ______________ / ______________")
    return document
