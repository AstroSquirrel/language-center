"""Новости, обращения с формы обратной связи и учебные материалы."""

from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.urls import reverse
from django.utils import timezone

from courses.models import Course

from .validators import MaxSize, validate_content

MATERIAL_TYPES = ["pdf", "docx", "xlsx", "pptx", "mp3"]


class News(models.Model):
    """Новость на сайте центра."""

    title = models.CharField("заголовок", max_length=200)
    slug = models.SlugField("адрес страницы", unique=True)
    text = models.TextField("текст")
    published_at = models.DateTimeField(
        "дата публикации", default=timezone.now
    )
    is_published = models.BooleanField("опубликована", default=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="news",
        verbose_name="автор",
    )

    class Meta:
        verbose_name = "новость"
        verbose_name_plural = "новости"
        ordering = ["-published_at"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("news_item", args=[self.slug])


class Feedback(models.Model):
    """Обращение посетителя через форму обратной связи."""

    name = models.CharField("имя", max_length=100)
    email = models.EmailField("электронная почта")
    text = models.TextField("сообщение", max_length=2000)
    created_at = models.DateTimeField("получено", auto_now_add=True)
    is_processed = models.BooleanField("обработано", default=False)

    class Meta:
        verbose_name = "обращение"
        verbose_name_plural = "обращения"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name}, {self.created_at:%d.%m.%Y}"


class Material(models.Model):
    """Файл с учебными материалами курса."""

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="materials",
        verbose_name="курс",
    )
    title = models.CharField("название", max_length=150)
    file = models.FileField(
        "файл",
        upload_to="materials/%Y/%m/",
        validators=[
            FileExtensionValidator(MATERIAL_TYPES),
            MaxSize(20),
            validate_content,
        ],
    )
    uploaded_at = models.DateTimeField("загружен", auto_now_add=True)

    class Meta:
        verbose_name = "учебный материал"
        verbose_name_plural = "учебные материалы"
        ordering = ["course", "title"]

    def __str__(self):
        return self.title

    @property
    def size(self):
        """Размер файла в байтах или None, если файла нет на диске."""
        try:
            return self.file.size
        except FileNotFoundError:
            return None


@receiver(post_delete, sender=Material)
def delete_file(instance, **kwargs):
    """Вместе с записью о материале удаляет файл с диска."""
    if instance.file:
        instance.file.delete(save=False)
