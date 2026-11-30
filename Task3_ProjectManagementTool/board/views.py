from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from . import services
from .forms import CommentForm, ProjectForm, TaskForm
from .models import Project, Task


def my_project(request, pk):
    """A project the user belongs to. Other projects look as if they do not exist."""
    return get_object_or_404(Project.objects.select_related("owner"), pk=pk, members=request.user)


def my_task(request, pk):
    return get_object_or_404(
        Task.objects.select_related("project", "assignee", "created_by"),
        pk=pk,
        project__members=request.user,
    )


def columns_for(project):
    tasks = list(
        project.tasks.select_related("assignee")
        .annotate(comment_count=Count("comments"))
        .order_by(*Task._meta.ordering)
    )
    return [
        {"value": value, "label": label, "tasks": [t for t in tasks if t.status == value]}
        for value, label in Task.Status.choices
    ]


@login_required
def dashboard(request):
    form = ProjectForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        project = services.create_project(request.user, **form.cleaned_data)
        return redirect(project)
    projects = (
        Project.objects.filter(pk__in=request.user.projects.values("pk"))
        .annotate(
            total=Count("tasks", distinct=True),
            done=Count("tasks", filter=Q(tasks__status="done"), distinct=True),
            people=Count("members", distinct=True),
        )
        .order_by("name", "id")
    )
    tasks = (
        Task.objects.filter(assignee=request.user, project__members=request.user)
        .exclude(status="done")
        .select_related("project")
    )
    return render(request, "board/dashboard.html", {"projects": projects, "tasks": tasks, "form": form})


@login_required
def project_page(request, pk):
    project = my_project(request, pk)
    form = TaskForm(request.POST or None, project=project)
    if request.method == "POST" and form.is_valid():
        services.create_task(project, request.user, **form.cleaned_data)
        messages.success(request, "Task added.")
        return redirect(project)
    return render(
        request,
        "board/project.html",
        {
            "project": project,
            "columns": columns_for(project),
            "statuses": Task.Status.choices,
            "members": project.members.order_by("username"),
            "form": form,
        },
    )


@login_required
@require_GET
def project_columns(request, pk):
    """Only the columns, used to refresh an open board."""
    project = my_project(request, pk)
    return render(
        request,
        "board/_columns.html",
        {"columns": columns_for(project), "statuses": Task.Status.choices},
    )


@login_required
@require_POST
def member_add(request, pk):
    project = my_project(request, pk)
    try:
        user = services.add_member(project, request.user, request.POST.get("username", "")[:150])
        messages.success(request, f"{user.username} is now a member.")
    except services.RuleBroken as problem:
        messages.warning(request, str(problem))
    return redirect(project)


@login_required
@require_POST
def member_remove(request, pk, user_id):
    project = my_project(request, pk)
    user = get_object_or_404(project.members, pk=user_id)
    try:
        services.remove_member(project, request.user, user)
    except services.RuleBroken as problem:
        messages.warning(request, str(problem))
        return redirect(project)
    if user == request.user:
        messages.success(request, f"You left {project.name}.")
        return redirect("dashboard")
    messages.success(request, f"{user.username} was removed.")
    return redirect(project)


@login_required
@require_POST
def project_delete(request, pk):
    project = get_object_or_404(Project, pk=pk, owner=request.user)
    project.delete()
    messages.success(request, "Project deleted.")
    return redirect("dashboard")


@login_required
def task_page(request, pk):
    task = my_task(request, pk)
    request.user.notifications.filter(task=task, read=False).update(read=True)
    status = 200
    if request.method == "POST":
        form = TaskForm(request.POST, instance=Task.objects.get(pk=pk), project=task.project)
        if form.is_valid():
            try:
                version = int(request.POST.get("version", ""))
            except ValueError:
                version = 0
            try:
                services.update_task(pk, request.user, form.cleaned_data, expected_version=version)
                messages.success(request, "Task saved.")
                return redirect(task)
            except services.RuleBroken as problem:
                messages.warning(request, str(problem))
                task = my_task(request, pk)
                form = TaskForm(instance=task, project=task.project)
                status = 409
    else:
        form = TaskForm(instance=task, project=task.project)
    return render(
        request,
        "board/task.html",
        {
            "task": task,
            "project": task.project,
            "form": form,
            "comment_form": CommentForm(),
            "comments": task.comments.select_related("author"),
            "can_delete": request.user.pk in (task.project.owner_id, task.created_by_id),
        },
        status=status,
    )


@login_required
@require_GET
def task_comments(request, pk):
    task = my_task(request, pk)
    return render(request, "board/_comments.html", {"comments": task.comments.select_related("author")})


@login_required
@require_POST
def task_move(request, pk):
    task = my_task(request, pk)
    status = request.POST.get("status")
    ok = status in Task.Status.values
    if ok:
        services.update_task(task.pk, request.user, {"status": status})
    if request.headers.get("Accept", "").startswith("application/json"):
        return JsonResponse({"ok": ok}, status=200 if ok else 400)
    if not ok:
        messages.warning(request, "Choose a column.")
    return redirect(task.project)


@login_required
@require_POST
def comment_add(request, pk):
    task = my_task(request, pk)
    form = CommentForm(request.POST)
    if form.is_valid():
        services.add_comment(task, request.user, form.cleaned_data["text"])
    else:
        messages.warning(request, "A comment needs 1 to 1000 characters.")
    return redirect(task)


@login_required
@require_POST
def task_delete(request, pk):
    task = my_task(request, pk)
    project = task.project
    try:
        services.delete_task(task, request.user)
        messages.success(request, "Task deleted.")
    except services.RuleBroken as problem:
        messages.warning(request, str(problem))
        return redirect(task)
    return redirect(project)


@login_required
def notifications(request):
    if request.method == "POST":
        request.user.notifications.filter(read=False).update(read=True)
        return redirect("notifications")
    rows = request.user.notifications.select_related("task", "project")[:50]
    return render(request, "board/notifications.html", {"notifications": rows})


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        return redirect("dashboard")
    return render(request, "registration/register.html", {"form": form})
