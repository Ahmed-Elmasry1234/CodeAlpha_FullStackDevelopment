from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("projects/<int:pk>/", views.project_page, name="project"),
    path("projects/<int:pk>/columns/", views.project_columns, name="columns"),
    path("projects/<int:pk>/members/", views.member_add, name="member-add"),
    path("projects/<int:pk>/members/<int:user_id>/remove/", views.member_remove, name="member-remove"),
    path("projects/<int:pk>/delete/", views.project_delete, name="project-delete"),
    path("tasks/<int:pk>/", views.task_page, name="task"),
    path("tasks/<int:pk>/move/", views.task_move, name="task-move"),
    path("tasks/<int:pk>/comments/", views.task_comments, name="comments"),
    path("tasks/<int:pk>/comments/add/", views.comment_add, name="comment-add"),
    path("tasks/<int:pk>/delete/", views.task_delete, name="task-delete"),
    path("notifications/", views.notifications, name="notifications"),
    path("accounts/register/", views.register, name="register"),
]
