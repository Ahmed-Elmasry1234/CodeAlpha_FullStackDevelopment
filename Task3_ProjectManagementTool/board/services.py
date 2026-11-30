"""Every change to projects and tasks goes through these functions."""

from django.contrib.auth import get_user_model
from django.db import transaction

from . import live
from .models import Comment, Notification, Project, Task

User = get_user_model()


class RuleBroken(Exception):
    """The action is not allowed; the message explains why."""


def require_member(project, user):
    if not project.members.filter(pk=user.pk).exists():
        raise RuleBroken("Only project members can do this.")


def notify(users, actor, project, text, task=None):
    """Tell each user once. Nobody is told about their own action."""
    ids = {user.pk for user in users if user and user.pk != actor.pk}
    for user in project.members.filter(pk__in=ids):
        note = Notification.objects.create(
            user=user, project=project, task=task, text=f"{actor.username} {text}"[:300]
        )
        live.notified(note)


@transaction.atomic
def create_project(owner, name, description=""):
    project = Project.objects.create(owner=owner, name=name, description=description)
    project.members.add(owner)
    return project


@transaction.atomic
def add_member(project, actor, username):
    if actor.pk != project.owner_id:
        raise RuleBroken("Only the project owner can add people.")
    user = User.objects.filter(username__iexact=username.strip(), is_active=True).first()
    if user is None:
        raise RuleBroken(f"No account is named “{username}”.")
    if project.members.filter(pk=user.pk).exists():
        raise RuleBroken(f"{user.username} is already a member.")
    project.members.add(user)
    notify([user], actor, project, f"added you to {project.name}")
    live.board_changed(project.pk)
    return user


@transaction.atomic
def remove_member(project, actor, user):
    if actor.pk not in (project.owner_id, user.pk):
        raise RuleBroken("Only the project owner can remove other people.")
    if user.pk == project.owner_id:
        raise RuleBroken("The owner cannot leave. Delete the project instead.")
    require_member(project, user)
    project.members.remove(user)
    for task in project.tasks.filter(assignee=user):
        task.assignee = None
        task.version += 1
        task.save(update_fields=["assignee", "version"])
    Notification.objects.filter(user=user, project=project).delete()
    live.board_changed(project.pk)


@transaction.atomic
def create_task(project, actor, **fields):
    require_member(project, actor)
    if fields.get("assignee"):
        require_member(project, fields["assignee"])
    task = Task.objects.create(project=project, created_by=actor, **fields)
    notify([task.assignee], actor, project, f"assigned you “{task.title}” in {project.name}", task)
    live.board_changed(project.pk, task.pk)
    return task


@transaction.atomic
def update_task(task_id, actor, changes, expected_version=None):
    task = Task.objects.select_for_update().select_related("project").get(pk=task_id)
    require_member(task.project, actor)
    if expected_version is not None and expected_version != task.version:
        raise RuleBroken("Someone else changed this task. Check the new details and save again.")
    changed = {name for name, value in changes.items() if getattr(task, name) != value}
    if not changed:
        return task
    for name in changed:
        setattr(task, name, changes[name])
    if "assignee" in changed and task.assignee:
        require_member(task.project, task.assignee)
    task.version += 1
    task.save(update_fields=[*changed, "version"])

    project = task.project
    if "assignee" in changed:
        notify([task.assignee], actor, project, f"assigned you “{task.title}” in {project.name}", task)
    if "status" in changed:
        people = [task.assignee, task.created_by]
        if "assignee" in changed:
            people = [task.created_by] if task.created_by != task.assignee else []
        notify(people, actor, project, f"moved “{task.title}” to {task.get_status_display()}", task)
    live.board_changed(project.pk, task.pk)
    return task


@transaction.atomic
def delete_task(task, actor):
    require_member(task.project, actor)
    if actor.pk not in (task.project.owner_id, task.created_by_id):
        raise RuleBroken("Only the task creator or the project owner can delete a task.")
    project_id, task_id = task.project_id, task.pk
    task.delete()
    live.board_changed(project_id, task_id)


@transaction.atomic
def add_comment(task, actor, text):
    require_member(task.project, actor)
    comment = Comment.objects.create(task=task, author=actor, text=text)
    people = [task.assignee, task.created_by, *(c.author for c in task.comments.select_related("author"))]
    notify(people, actor, task.project, f"commented on “{task.title}”: {text[:80]}", task)
    live.board_changed(task.project_id, task.pk)
    return comment
