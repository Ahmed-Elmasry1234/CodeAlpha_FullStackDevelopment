from datetime import timedelta
from io import StringIO

from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from config.asgi import application
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase, TransactionTestCase
from django.utils import timezone

from . import services
from .models import Comment, Notification, Project, Task

User = get_user_model()
PASSWORD = "test-only-Passw0rd!x"


class Base(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", password=PASSWORD)
        self.member = User.objects.create_user("member", password=PASSWORD)
        self.outsider = User.objects.create_user("outsider", password=PASSWORD)
        self.project = services.create_project(self.owner, "Robot arm")
        services.add_member(self.project, self.owner, "member")
        self.task = services.create_task(self.project, self.owner, title="Order motors")
        Notification.objects.all().delete()
        self.client.force_login(self.owner)

    def edit(self, **changes):
        self.task.refresh_from_db()
        data = {
            "title": self.task.title,
            "status": self.task.status,
            "assignee": self.task.assignee_id or "",
            "due_date": "",
            "description": "",
            "version": self.task.version,
        }
        return self.client.post(f"/tasks/{self.task.pk}/", data | changes)

    def notes(self, user):
        return [n.text for n in user.notifications.all()]


class ProjectTests(Base):
    def test_register_and_create_project(self):
        self.client.logout()
        data = {"username": "newone", "password1": PASSWORD, "password2": PASSWORD}
        self.assertRedirects(self.client.post("/accounts/register/", data), "/")
        response = self.client.post("/", {"name": "Poster", "description": ""})
        project = Project.objects.get(name="Poster")
        self.assertRedirects(response, f"/projects/{project.pk}/")
        self.assertEqual(list(project.members.values_list("username", flat=True)), ["newone"])

    def test_add_member_notifies(self):
        response = self.client.post(f"/projects/{self.project.pk}/members/", {"username": "OUTSIDER"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.project.members.filter(pk=self.outsider.pk).exists())
        self.assertEqual(self.notes(self.outsider), ["owner added you to Robot arm"])

    def test_add_member_rules(self):
        for name in ("nobody", "member"):
            self.client.post(f"/projects/{self.project.pk}/members/", {"username": name})
        self.client.force_login(self.member)
        self.client.post(f"/projects/{self.project.pk}/members/", {"username": "outsider"})
        self.assertEqual(self.project.members.count(), 2)

    def test_outsiders_see_nothing(self):
        self.client.force_login(self.outsider)
        p, t = self.project.pk, self.task.pk
        for url in (f"/projects/{p}/", f"/projects/{p}/columns/", f"/tasks/{t}/", f"/tasks/{t}/comments/"):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        posts = (
            f"/tasks/{t}/move/",
            f"/tasks/{t}/comments/add/",
            f"/tasks/{t}/delete/",
            f"/projects/{p}/members/",
            f"/projects/{p}/delete/",
            f"/projects/{p}/members/{self.member.pk}/remove/",
        )
        for url in posts:
            self.assertEqual(self.client.post(url, {"status": "done", "text": "x"}).status_code, 404, url)
        self.assertNotContains(self.client.get("/"), "Robot arm")

    def test_removed_member_loses_access_and_tasks(self):
        services.update_task(self.task.pk, self.owner, {"assignee": self.member})
        self.client.post(f"/projects/{self.project.pk}/members/{self.member.pk}/remove/")
        self.task.refresh_from_db()
        self.assertIsNone(self.task.assignee)
        self.assertEqual(self.notes(self.member), [])
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(f"/tasks/{self.task.pk}/").status_code, 404)

    def test_member_can_leave_but_owner_cannot(self):
        self.client.post(f"/projects/{self.project.pk}/members/{self.owner.pk}/remove/")
        self.client.force_login(self.member)
        response = self.client.post(f"/projects/{self.project.pk}/members/{self.member.pk}/remove/")
        self.assertRedirects(response, "/")
        self.assertEqual(list(self.project.members.all()), [self.owner])

    def test_only_owner_deletes_project(self):
        self.client.force_login(self.member)
        self.assertEqual(self.client.post(f"/projects/{self.project.pk}/delete/").status_code, 404)
        self.client.force_login(self.owner)
        self.client.post(f"/projects/{self.project.pk}/delete/")
        self.assertEqual((Project.objects.count(), Task.objects.count()), (0, 0))


class TaskTests(Base):
    def test_create_and_assign(self):
        data = {
            "title": "Draw circuit",
            "status": "todo",
            "assignee": self.member.pk,
            "due_date": "2030-01-15",
            "description": "In KiCad",
        }
        self.client.post(f"/projects/{self.project.pk}/", data)
        task = Task.objects.get(title="Draw circuit")
        self.assertEqual((task.assignee, task.created_by), (self.member, self.owner))
        self.assertEqual(self.notes(self.member), ["owner assigned you “Draw circuit” in Robot arm"])
        self.assertContains(self.client.get(f"/projects/{self.project.pk}/"), "Draw circuit")

    def test_cannot_assign_an_outsider(self):
        response = self.edit(assignee=self.outsider.pk)
        self.assertIn("assignee", response.context["form"].errors)
        with self.assertRaises(services.RuleBroken):
            services.update_task(self.task.pk, self.owner, {"assignee": self.outsider})

    def test_edit_task(self):
        self.assertEqual(self.edit(title="Order two motors", due_date="2030-02-01").status_code, 302)
        self.task.refresh_from_db()
        self.assertEqual((self.task.title, self.task.version), ("Order two motors", 2))

    def test_old_form_does_not_overwrite_new_changes(self):
        old = self.task.version
        services.update_task(self.task.pk, self.member, {"title": "Changed by member"})
        response = self.edit(title="Old form", version=old)
        self.assertEqual(response.status_code, 409)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "Changed by member")

    def test_move_between_columns(self):
        services.update_task(self.task.pk, self.owner, {"assignee": self.member})
        Notification.objects.all().delete()
        url = f"/tasks/{self.task.pk}/move/"
        response = self.client.post(url, {"status": "doing"}, headers={"accept": "application/json"})
        self.assertEqual(response.json(), {"ok": True})
        self.assertEqual(self.notes(self.member), ["owner moved “Order motors” to In progress"])
        self.assertEqual(self.notes(self.owner), [])
        bad = self.client.post(url, {"status": "lost"}, headers={"accept": "application/json"})
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(self.client.get(url).status_code, 405)
        columns = self.client.get(f"/projects/{self.project.pk}/columns/").context["columns"]
        self.assertEqual([len(c["tasks"]) for c in columns], [0, 1, 0])

    def test_comments_notify_people_in_the_thread(self):
        self.client.force_login(self.member)
        self.client.post(f"/tasks/{self.task.pk}/comments/add/", {"text": "Which size?"})
        self.assertEqual(self.notes(self.owner), ["member commented on “Order motors”: Which size?"])
        self.client.force_login(self.owner)
        self.client.post(f"/tasks/{self.task.pk}/comments/add/", {"text": "NEMA 17"})
        self.assertEqual(len(self.notes(self.member)), 1)
        self.client.post(f"/tasks/{self.task.pk}/comments/add/", {"text": "  "})
        self.assertEqual(Comment.objects.count(), 2)

    def test_opening_a_task_marks_its_notifications_read(self):
        services.add_comment(self.task, self.member, "Ping")
        self.assertContains(self.client.get("/notifications/"), "Ping")
        self.assertEqual(self.client.get("/").context["unread_count"], 1)
        self.client.get(f"/tasks/{self.task.pk}/")
        self.assertEqual(self.client.get("/").context["unread_count"], 0)

    def test_mark_all_read(self):
        services.add_comment(self.task, self.member, "Ping")
        self.client.post("/notifications/")
        self.assertFalse(Notification.objects.filter(read=False).exists())

    def test_delete_rules(self):
        self.client.force_login(self.member)
        self.client.post(f"/tasks/{self.task.pk}/delete/")
        self.assertEqual(Task.objects.count(), 1)
        self.client.force_login(self.owner)
        self.client.post(f"/tasks/{self.task.pk}/delete/")
        self.assertEqual(Task.objects.count(), 0)

    def test_user_text_is_escaped(self):
        services.add_comment(self.task, self.member, "<img src=x onerror=alert(1)>")
        page = self.client.get(f"/tasks/{self.task.pk}/comments/")
        self.assertNotContains(page, "<img src=x")

    def test_overdue(self):
        self.task.due_date = timezone.localdate() - timedelta(days=1)
        self.assertTrue(self.task.overdue)
        self.task.status = "done"
        self.assertFalse(self.task.overdue)

    def test_csrf_token_is_required(self):
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.owner)
        self.assertEqual(strict.post(f"/tasks/{self.task.pk}/move/", {"status": "done"}).status_code, 403)

    def test_seed_and_admin(self):
        for _ in range(2):
            call_command("seed_demo", "member", stdout=StringIO())
        self.assertEqual(Task.objects.filter(project__owner=self.member).count(), 4)
        self.client.force_login(User.objects.create_superuser("boss", password=PASSWORD))
        for model in ("project", "task", "comment", "notification"):
            self.assertEqual(self.client.get(f"/admin/board/{model}/").status_code, 200, model)


class WebSocketTests(TransactionTestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", password=PASSWORD)
        self.member = User.objects.create_user("member", password=PASSWORD)
        self.project = services.create_project(self.owner, "Live")
        services.add_member(self.project, self.owner, "member")

    def socket(self, path, user=None, origin=b"http://127.0.0.1"):
        headers = [(b"origin", origin), (b"host", b"127.0.0.1")]
        if user:
            client = Client()
            client.force_login(user)
            headers.append((b"cookie", f"sessionid={client.cookies['sessionid'].value}".encode()))
        return WebsocketCommunicator(application, path, headers=headers)

    async def test_member_receives_board_changes_and_notifications(self):
        make = database_sync_to_async(self.socket)
        board = await make(f"/ws/projects/{self.project.pk}/", self.member)
        bell = await make("/ws/notifications/", self.member)
        self.assertTrue((await board.connect())[0])
        self.assertTrue((await bell.connect())[0])
        task = await database_sync_to_async(services.create_task)(
            self.project, self.owner, title="Wire it", assignee=self.member
        )
        self.assertEqual(await board.receive_json_from(), {"kind": "board", "task": task.pk})
        message = await bell.receive_json_from()
        self.assertEqual(message["text"], "owner assigned you “Wire it” in Live")
        self.assertEqual(message["unread"], 2)
        await board.disconnect()
        await bell.disconnect()

    async def test_removed_member_is_disconnected(self):
        board = await database_sync_to_async(self.socket)(f"/ws/projects/{self.project.pk}/", self.member)
        await board.connect()
        await database_sync_to_async(services.remove_member)(self.project, self.owner, self.member)
        self.assertEqual(await board.receive_json_from(), {"kind": "removed"})
        self.assertEqual((await board.receive_output())["type"], "websocket.close")

    async def test_refused_connections(self):
        outsider = await database_sync_to_async(User.objects.create_user)("outsider")
        make = database_sync_to_async(self.socket)
        path = f"/ws/projects/{self.project.pk}/"
        for socket in (
            await make(path),
            await make(path, outsider),
            await make("/ws/notifications/"),
            await make(path, self.member, origin=b"http://evil.example"),
        ):
            self.assertFalse((await socket.connect())[0])
