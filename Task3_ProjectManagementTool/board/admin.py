from django.contrib import admin

from .models import Comment, Notification, Project, Task


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "created_at"]
    filter_horizontal = ["members"]


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ["title", "project", "status", "assignee", "due_date"]
    list_filter = ["status"]
    search_fields = ["title"]


admin.site.register([Comment, Notification])
