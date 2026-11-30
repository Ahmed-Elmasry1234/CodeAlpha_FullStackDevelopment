from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from board import services
from board.models import Project

NAME = "Demo: graduation project"
TASKS = [  # title, status, days until due
    ("Collect requirements", "done", -7),
    ("Design the database", "doing", 3),
    ("Build the login page", "todo", 7),
    ("Write the report", "todo", 21),
]


class Command(BaseCommand):
    help = "Give one existing user an example project: python manage.py seed_demo <username>"

    def add_arguments(self, parser):
        parser.add_argument("username")

    def handle(self, *args, username, **options):
        user = get_user_model().objects.filter(username=username).first()
        if user is None:
            raise CommandError(f"No user is named {username}. Create it first.")
        if Project.objects.filter(owner=user, name=NAME).exists():
            self.stdout.write("The example project is already there.")
            return
        project = services.create_project(user, NAME, "Example tasks added by seed_demo.")
        for title, status, days in TASKS:
            services.create_task(
                project,
                user,
                title=title,
                status=status,
                assignee=user,
                due_date=timezone.localdate() + timedelta(days=days),
            )
        self.stdout.write("The example project is ready.")
