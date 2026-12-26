"""Новости, вопросы и материалы в панели администратора."""

from django.contrib import admin, messages

from .models import Feedback, Material, News


@admin.register(News)
class NewsAdmin(admin.ModelAdmin):
    list_display = ("title", "published_at", "is_published")
    list_filter = ("is_published",)
    search_fields = ("title", "text")
    prepopulated_fields = {"slug": ("title",)}
    date_hierarchy = "published_at"
    actions = ("publish", "hide")

    @admin.action(description="Опубликовать выбранные новости")
    def publish(self, request, news):
        count = news.update(is_published=True)
        messages.success(request, f"Опубликовано новостей: {count}.")

    @admin.action(description="Снять выбранные новости с публикации")
    def hide(self, request, news):
        count = news.update(is_published=False)
        messages.success(request, f"Снято с публикации: {count}.")


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "created_at", "is_processed")
    list_filter = ("is_processed",)
    search_fields = ("name", "email", "text")
    actions = ("close",)

    @admin.action(description="Отметить, что ответ отправлен")
    def close(self, request, questions):
        count = questions.update(is_processed=True)
        messages.success(request, f"Закрыто вопросов: {count}.")


@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "uploaded_at")
    list_filter = ("course__language", "course")
    search_fields = ("title", "course__title")
    autocomplete_fields = ("course",)
