from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from social.models import Comment, Follow, Like, Post

PEOPLE = {  # username: (display name, bio, posts)
    "demo_salma": (
        "Salma (demo)",
        "Example account. Likes databases.",
        ["Today I learned what a database index does.", "Study tip: explain the idea to a friend."],
    ),
    "demo_omar": (
        "Omar (demo)",
        "Example account. Learning web design.",
        ["My first page works on a phone screen."],
    ),
    "demo_laila": (
        "Laila (demo)",
        "Example account. Robotics club.",
        ["Our line follower finished the track."],
    ),
}


class Command(BaseCommand):
    help = "Add example people and posts (safe to run again). The accounts cannot log in."

    @transaction.atomic
    def handle(self, *args, **options):
        users = []
        for username, (name, bio, texts) in PEOPLE.items():
            user, new = get_user_model().objects.get_or_create(username=username)
            users.append(user)
            if new:
                user.set_unusable_password()
                user.save()
                user.profile.display_name, user.profile.bio = name, bio
                user.profile.save()
                for text in texts:
                    Post.objects.create(author=user, text=text)
        first, second, third = users
        for follower, followed in ((first, second), (second, first), (third, first)):
            Follow.objects.get_or_create(follower=follower, followed=followed)
        post = first.posts.order_by("id").first()
        if post:
            Like.objects.get_or_create(post=post, user=second)
            Comment.objects.get_or_create(
                post=post, author=second, text="Indexes made my search much faster."
            )
        self.stdout.write("Example people and posts are ready.")
