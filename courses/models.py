"""Справочники центра, учебные группы и расписание занятий."""

from django.core.exceptions import ValidationError
from django.core.validators import (
    FileExtensionValidator,
    MinValueValidator,
    RegexValidator,
)
from django.db import models
from django.db.models import F, Q
from django.urls import reverse

from content.validators import MaxSize


class Language(models.Model):
    name = models.CharField("название", max_length=50, unique=True)
    slug = models.SlugField("адрес страницы", unique=True)
    description = models.TextField("описание", blank=True)
    color = models.CharField(
        "цвет на сайте",
        max_length=7,
        default="#3D5A80",
        validators=[
            RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Укажите цвет вида #3D5A80.")
        ],
    )

    class Meta:
        verbose_name = "язык"
        verbose_name_plural = "языки"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("language", args=[self.slug])


class Level(models.Model):
    """Уровень владения языком (A1, A2, B1 и далее)."""

    code = models.CharField("код", max_length=5, unique=True)
    name = models.CharField("название", max_length=50)
    description = models.TextField("чему научится слушатель", blank=True)
    position = models.PositiveSmallIntegerField("порядок вывода", default=0)

    class Meta:
        verbose_name = "уровень"
        verbose_name_plural = "уровни"
        ordering = ["position", "code"]

    def __str__(self):
        return f"{self.code} – {self.name}"


class Course(models.Model):
    """Учебный курс по одному языку и одному уровню."""

    title = models.CharField("название", max_length=150)
    slug = models.SlugField("адрес страницы", unique=True)
    language = models.ForeignKey(
        Language,
        on_delete=models.PROTECT,
        related_name="courses",
        verbose_name="язык",
    )
    level = models.ForeignKey(
        Level,
        on_delete=models.PROTECT,
        related_name="courses",
        verbose_name="уровень",
    )
    description = models.TextField("описание")
    hours = models.PositiveSmallIntegerField(
        "академических часов", validators=[MinValueValidator(1)]
    )
    price = models.DecimalField(
        "стоимость, руб.",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    is_active = models.BooleanField("показывать на сайте", default=True)

    class Meta:
        verbose_name = "курс"
        verbose_name_plural = "курсы"
        ordering = ["language__name", "level__code"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("course", args=[self.slug])

    @property
    def hour_price(self):
        return self.price / self.hours


class Teacher(models.Model):
    full_name = models.CharField("ФИО", max_length=150)
    languages = models.ManyToManyField(
        Language, related_name="teachers", verbose_name="языки"
    )
    experience = models.PositiveSmallIntegerField("стаж, лет", default=0)
    about = models.TextField("о преподавателе", blank=True)
    photo = models.ImageField(
        "фотография",
        upload_to="teachers/",
        blank=True,
        validators=[
            FileExtensionValidator(["jpg", "jpeg", "png", "webp"]),
            MaxSize(5),
        ],
        help_text="JPG, PNG или WEBP, не больше 5 МБ.",
    )

    class Meta:
        verbose_name = "преподаватель"
        verbose_name_plural = "преподаватели"
        ordering = ["full_name"]

    def __str__(self):
        return self.full_name

    def get_absolute_url(self):
        return reverse("teacher", args=[self.pk])

    @property
    def initials(self):
        """Инициалы для карточки без фотографии."""
        return "".join(part[0] for part in self.full_name.split()[:2])


class Room(models.Model):
    number = models.CharField("номер", max_length=10, unique=True)
    seats = models.PositiveSmallIntegerField(
        "мест", validators=[MinValueValidator(1)]
    )
    floor = models.PositiveSmallIntegerField("этаж", default=1)
    equipment = models.CharField("оснащение", max_length=200, blank=True)

    class Meta:
        verbose_name = "аудитория"
        verbose_name_plural = "аудитории"
        ordering = ["number"]

    def __str__(self):
        return f"Ауд. {self.number}"


class Group(models.Model):
    """Учебная группа, которая проходит курс у одного преподавателя."""

    class Status(models.TextChoices):
        OPEN = "open", "Идёт набор"
        ACTIVE = "active", "Идут занятия"
        FINISHED = "finished", "Обучение завершено"

    code = models.CharField("шифр", max_length=20, unique=True)
    course = models.ForeignKey(
        Course,
        on_delete=models.PROTECT,
        related_name="groups",
        verbose_name="курс",
    )
    teacher = models.ForeignKey(
        Teacher,
        on_delete=models.PROTECT,
        related_name="groups",
        verbose_name="преподаватель",
    )
    capacity = models.PositiveSmallIntegerField(
        "мест в группе", default=10, validators=[MinValueValidator(1)]
    )
    start_date = models.DateField("дата начала")
    status = models.CharField(
        "статус", max_length=10, choices=Status.choices, default=Status.OPEN
    )
    textbook = models.CharField("учебник", max_length=150, blank=True)

    class Meta:
        verbose_name = "группа"
        verbose_name_plural = "группы"
        ordering = ["-start_date", "code"]

    def __str__(self):
        return self.code

    @property
    def next_status(self):
        """Статус, в который группу можно перевести дальше."""
        return {
            self.Status.OPEN: self.Status.ACTIVE,
            self.Status.ACTIVE: self.Status.FINISHED,
        }.get(self.status)

    @property
    def free_seats(self):
        taken = self.enrollments.filter(is_active=True).count()
        return max(self.capacity - taken, 0)


class Lesson(models.Model):
    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        related_name="lessons",
        verbose_name="группа",
    )
    room = models.ForeignKey(
        Room,
        on_delete=models.PROTECT,
        related_name="lessons",
        verbose_name="аудитория",
    )
    date = models.DateField("дата")
    start_time = models.TimeField("начало")
    end_time = models.TimeField("окончание")
    topic = models.CharField("тема", max_length=200, blank=True)
    homework = models.CharField(
        "домашнее задание", max_length=300, blank=True
    )

    class Meta:
        verbose_name = "занятие"
        verbose_name_plural = "занятия"
        ordering = ["date", "start_time"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")),
                name="lesson_end_after_start",
                violation_error_message=(
                    "Окончание занятия должно быть позже начала."
                ),
            ),
        ]

    def __str__(self):
        return f"{self.group} {self.date:%d.%m.%Y} {self.start_time:%H:%M}"

    def listeners(self):
        """Договоры слушателей, которые уже учились в день занятия."""
        return (
            self.group.enrollments.filter(contract_date__lte=self.date)
            .filter(Q(is_active=True) | Q(attendance__lesson=self))
            .select_related("client")
            .order_by("client__last_name", "client__first_name")
            .distinct()
        )

    def clean(self):
        """Аудитория, группа и преподаватель должны быть свободны."""
        if not (self.date and self.start_time and self.end_time):
            return
        # Занятия этого дня, которые пересекаются по времени с текущим
        same_time = Lesson.objects.filter(
            date=self.date,
            start_time__lt=self.end_time,
            end_time__gt=self.start_time,
        ).exclude(pk=self.pk)
        if self.room_id and same_time.filter(room_id=self.room_id).exists():
            raise ValidationError({"room": "Аудитория в это время занята."})
        if self.room_id and self.group_id:
            if self.group.capacity > self.room.seats:
                raise ValidationError(
                    {"room": "Группа не поместится в аудитории."}
                )
        if self.group_id:
            if same_time.filter(group_id=self.group_id).exists():
                raise ValidationError(
                    {"group": "У группы в это время другое занятие."}
                )
            if same_time.filter(
                group__teacher_id=self.group.teacher_id
            ).exists():
                raise ValidationError(
                    {"group": "Преподаватель в это время занят."}
                )
