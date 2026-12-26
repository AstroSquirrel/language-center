"""Заявки на обучение, договоры, посещаемость и оплаты."""

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import connection, models
from django.db.models import Exists, OuterRef, Sum
from django.utils import timezone

from courses.models import Course, Group, Lesson


def locked(model):
    """Записи модели, а внутри транзакции – с блокировкой строк.

    Благодаря блокировке два сотрудника не займут одно и то же место
    и не примут оплату дважды, даже если нажмут кнопку одновременно.
    """
    if connection.in_atomic_block:
        return model.objects.select_for_update()
    return model.objects.all()


class Application(models.Model):
    """Заявка на обучение, которую слушатель отправляет с сайта."""

    class Status(models.TextChoices):
        NEW = "new", "Новая"
        IN_WORK = "in_work", "В работе"
        APPROVED = "approved", "Одобрена"
        REJECTED = "rejected", "Отклонена"
        CANCELLED = "cancelled", "Отменена"

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="applications",
        verbose_name="слушатель",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.PROTECT,
        related_name="applications",
        verbose_name="курс",
    )
    comment = models.TextField("пожелания", blank=True)
    status = models.CharField(
        "статус", max_length=10, choices=Status.choices, default=Status.NEW
    )
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="processed_applications",
        verbose_name="менеджер",
    )
    answer = models.TextField("ответ менеджера", blank=True)
    enrollment = models.OneToOneField(
        "Enrollment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="application",
        verbose_name="договор",
    )
    created_at = models.DateTimeField("создана", auto_now_add=True)
    updated_at = models.DateTimeField("изменена", auto_now=True)

    class Meta:
        verbose_name = "заявка"
        verbose_name_plural = "заявки"
        ordering = ["-created_at"]
        constraints = [
            # Повторное нажатие кнопки не создаёт вторую необработанную заявку
            models.UniqueConstraint(
                fields=["client", "course"],
                condition=models.Q(status__in=["new", "in_work"]),
                name="one_open_application_per_course",
                violation_error_message=(
                    "Заявка на этот курс уже рассматривается."
                ),
            ),
        ]

    def __str__(self):
        return f"Заявка № {self.pk}"

    @property
    def is_open(self):
        """Заявка ещё ждёт решения менеджера."""
        return self.status in (self.Status.NEW, self.Status.IN_WORK)

    @property
    def can_be_cancelled(self):
        """Слушатель может отменить заявку, пока её не начали рассматривать."""
        return self.status == self.Status.NEW


class Enrollment(models.Model):
    """Договор: зачисление слушателя в учебную группу."""

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="enrollments",
        limit_choices_to={"role": "client"},
        verbose_name="слушатель",
    )
    group = models.ForeignKey(
        Group,
        on_delete=models.PROTECT,
        related_name="enrollments",
        verbose_name="группа",
    )
    contract_number = models.CharField(
        "номер договора", max_length=20, unique=True
    )
    contract_date = models.DateField(
        "дата договора", default=timezone.localdate
    )
    price = models.DecimalField(
        "стоимость по договору, руб.",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    is_active = models.BooleanField("обучается", default=True)

    class Meta:
        verbose_name = "договор"
        verbose_name_plural = "договоры"
        ordering = ["-contract_date", "contract_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["client", "group"],
                name="client_once_in_group",
                violation_error_message="Слушатель уже зачислен в эту группу.",
            ),
        ]

    def __str__(self):
        return f"Договор {self.contract_number}"

    def clean(self):
        """Проверяет слушателя, группу, свободные места и стоимость."""
        if self.client_id and not self.client.is_client:
            raise ValidationError(
                {"client": "Зачислить можно только слушателя."}
            )
        if self.group_id and self.is_active:
            self.check_group()
        if self.pk and self.price is not None and self.price < self.paid:
            raise ValidationError(
                {"price": "По договору уже оплачено больше."}
            )

    def check_group(self):
        """Группа не закрыта, в ней есть место, занятия не совпадают."""
        group = locked(Group).get(pk=self.group_id)
        if self._state.adding and group.status == Group.Status.FINISHED:
            raise ValidationError(
                {"group": "Обучение в этой группе завершено."}
            )
        others = Enrollment.objects.filter(is_active=True).exclude(pk=self.pk)
        if others.filter(group=group).count() >= group.capacity:
            raise ValidationError({"group": "В группе нет свободных мест."})
        same_time = Lesson.objects.filter(
            group__enrollments__in=others.filter(client_id=self.client_id),
            date=OuterRef("date"),
            start_time__lt=OuterRef("end_time"),
            end_time__gt=OuterRef("start_time"),
        ).exclude(group=group)
        if group.lessons.filter(Exists(same_time)).exists():
            raise ValidationError(
                {
                    "group": "Занятия совпадают по времени "
                    "с другой группой слушателя."
                }
            )

    @staticmethod
    def next_number(year):
        """Следующий свободный номер договора: ИЯ-2026-001, ИЯ-2026-002…"""
        prefix = f"ИЯ-{year}-"
        numbers = Enrollment.objects.filter(
            contract_number__startswith=prefix
        ).values_list("contract_number", flat=True)
        used = [
            int(number.removeprefix(prefix))
            for number in numbers
            if number.removeprefix(prefix).isdecimal()
        ]
        return f"{prefix}{max(used, default=0) + 1:03}"

    @property
    def paid(self):
        """Сумма всех оплат по договору."""
        return self.payments.aggregate(total=Sum("amount"))[
            "total"
        ] or Decimal("0")

    @property
    def debt(self):
        """Остаток к оплате."""
        return self.price - self.paid


class Attendance(models.Model):
    """Отметка о посещении занятия и оценка."""

    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE,
        related_name="attendance",
        verbose_name="занятие",
    )
    enrollment = models.ForeignKey(
        Enrollment,
        on_delete=models.CASCADE,
        related_name="attendance",
        verbose_name="договор",
    )
    is_present = models.BooleanField("присутствовал", default=True)
    grade = models.PositiveSmallIntegerField(
        "оценка",
        null=True,
        blank=True,
        validators=[MinValueValidator(2), MaxValueValidator(5)],
    )

    class Meta:
        verbose_name = "отметка о посещении"
        verbose_name_plural = "журнал посещаемости"
        constraints = [
            models.UniqueConstraint(
                fields=["lesson", "enrollment"], name="one_mark_per_lesson"
            ),
        ]

    def __str__(self):
        return f"{self.enrollment.client} – {self.lesson}"

    def clean(self):
        """Отметка ставится только слушателю группы этого занятия."""
        if self.lesson_id and self.enrollment_id:
            if self.lesson.group_id != self.enrollment.group_id:
                raise ValidationError(
                    "Слушатель не состоит в группе этого занятия."
                )
        if self.grade and not self.is_present:
            raise ValidationError(
                {"grade": "Отсутствующему оценка не ставится."}
            )


class Payment(models.Model):
    """Оплата по договору."""

    class Method(models.TextChoices):
        CASH = "cash", "Наличные"
        CARD = "card", "Банковская карта"
        TRANSFER = "transfer", "Безналичный перевод"

    enrollment = models.ForeignKey(
        Enrollment,
        on_delete=models.PROTECT,
        related_name="payments",
        verbose_name="договор",
    )
    amount = models.DecimalField(
        "сумма, руб.",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    method = models.CharField("способ", max_length=10, choices=Method.choices)
    paid_at = models.DateField("дата", default=timezone.localdate)

    class Meta:
        verbose_name = "оплата"
        verbose_name_plural = "оплаты"
        ordering = ["-paid_at"]

    def __str__(self):
        return f"{self.enrollment}: {self.amount} руб."

    def clean(self):
        """Сумма оплат не может быть больше стоимости договора."""
        if self.enrollment_id and self.amount:
            locked(Enrollment).get(pk=self.enrollment_id)
            others = self.enrollment.payments.exclude(pk=self.pk)
            total = others.aggregate(total=Sum("amount"))["total"] or Decimal(
                "0"
            )
            if total + self.amount > self.enrollment.price:
                raise ValidationError(
                    {"amount": "Сумма больше остатка по договору."}
                )
