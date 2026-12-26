"""Составление расписания группы на весь курс."""

from datetime import date, datetime, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Lesson

LESSON_LENGTH = timedelta(minutes=90)  # два академических часа
HOURS_IN_LESSON = 2

# Нерабочие праздничные дни: месяц и день
HOLIDAYS = {
    (2, 23),
    (3, 8),
    (5, 1),
    (5, 9),
    (6, 12),
    (11, 4),
    (12, 31),
    *((1, day) for day in range(1, 11)),
}


@transaction.atomic
def make_lessons(group, days, begin, room):
    """Создаёт занятия с даты начала группы, пока не закончатся часы курса.

    days – номера дней недели, понедельник – 0. Праздники пропускаются.
    Если найдена накладка, не сохраняется ни одного занятия.
    """
    end = (datetime.combine(date.min, begin) + LESSON_LENGTH).time()
    day = group.start_date
    # Нечётный час курса тоже требует отдельного занятия
    left = -(-group.course.hours // HOURS_IN_LESSON)
    lessons = []
    while left:
        if day.weekday() in days and (day.month, day.day) not in HOLIDAYS:
            lesson = Lesson(
                group=group,
                room=room,
                date=day,
                start_time=begin,
                end_time=end,
            )
            try:
                lesson.full_clean()
            except ValidationError as error:
                text = " ".join(error.messages)
                raise ValidationError(f"{day:%d.%m.%Y}: {text}") from error
            lesson.save()
            lessons.append(lesson)
            left -= 1
        day += timedelta(days=1)
    return lessons
