from django.contrib import admin

from .models import Course, Group, Language, Lesson, Level, Room, Teacher

admin.site.register(Level)
admin.site.register(Room)


@admin.register(Language)
class LanguageAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "language",
        "level",
        "hours",
        "price",
        "is_active",
    )
    list_filter = ("language", "level", "is_active")
    search_fields = ("title",)


@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = ("full_name", "experience")
    filter_horizontal = ("languages",)


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ("code", "course", "teacher", "start_date", "status")
    list_filter = ("status", "course__language")


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("group", "date", "start_time", "end_time", "room", "topic")
    list_filter = ("date", "room")
