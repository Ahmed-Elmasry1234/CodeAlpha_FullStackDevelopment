"""Send live messages to open browser pages after the database change is saved."""

import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

log = logging.getLogger(__name__)


def project_group(project_id):
    return f"project_{project_id}"


def user_group(user_id):
    return f"user_{user_id}"


def _send(group, message):
    try:
        async_to_sync(get_channel_layer().group_send)(group, message)
    except Exception:  # a live update must never break a saved change
        log.exception("Could not send a live update to %s", group)


def board_changed(project_id, task_id=None):
    message = {"type": "board.changed", "task": task_id}
    transaction.on_commit(lambda: _send(project_group(project_id), message))


def notified(notification):
    def send():
        unread = notification.user.notifications.filter(read=False).count()
        message = {"type": "notify", "text": notification.text, "unread": unread}
        _send(user_group(notification.user_id), message)

    transaction.on_commit(send)
