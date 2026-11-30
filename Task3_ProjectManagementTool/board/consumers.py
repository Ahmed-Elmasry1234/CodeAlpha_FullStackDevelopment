"""WebSocket connections: one for an open project, one for notifications."""

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from . import live
from .models import Project


class GroupConsumer(AsyncJsonWebsocketConsumer):
    """Join one group and pass its messages to the browser. Browsers only listen."""

    group = None

    async def allowed(self):
        return self.scope["user"].is_authenticated

    def group_name(self):
        raise NotImplementedError

    async def connect(self):
        if not await self.allowed():
            await self.close()
            return
        self.group = self.group_name()
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if self.group:
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None, **kwargs):
        pass  # nothing sent by the browser is used


class ProjectConsumer(GroupConsumer):
    async def allowed(self):
        user = self.scope["user"]
        if not user.is_authenticated:
            return False
        project_id = self.scope["url_route"]["kwargs"]["pk"]
        return await database_sync_to_async(Project.objects.filter(pk=project_id, members=user).exists)()

    def group_name(self):
        return live.project_group(self.scope["url_route"]["kwargs"]["pk"])

    async def board_changed(self, event):
        # Membership may have ended after the socket opened.
        if not await self.allowed():
            await self.send_json({"kind": "removed"})
            await self.close()
            return
        await self.send_json({"kind": "board", "task": event["task"]})


class NotificationConsumer(GroupConsumer):
    def group_name(self):
        return live.user_group(self.scope["user"].pk)

    async def notify(self, event):
        await self.send_json({"kind": "notify", "text": event["text"], "unread": event["unread"]})
