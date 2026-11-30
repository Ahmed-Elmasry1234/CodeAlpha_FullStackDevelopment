from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import Client, TestCase

from .models import Comment, Follow, Like, Post

User = get_user_model()
PASSWORD = "test-only-Passw0rd!x"
JSON = {"accept": "application/json"}


class Base(TestCase):
    def setUp(self):
        self.mona = User.objects.create_user("mona", password=PASSWORD)
        self.ali = User.objects.create_user("ali", password=PASSWORD)
        self.post = Post.objects.create(author=self.ali, text="Hello from Ali")
        self.client.force_login(self.mona)

    def follow(self, name="ali", action="follow", **extra):
        return self.client.post(f"/people/{name}/follow/", {"action": action}, **extra)


class AccountAndProfileTests(Base):
    def test_register_creates_a_profile(self):
        self.client.logout()
        data = {"username": "sara", "password1": PASSWORD, "password2": PASSWORD}
        self.assertRedirects(self.client.post("/accounts/register/", data), "/settings/profile/")
        self.assertEqual(User.objects.get(username="sara").profile.name, "sara")

    def test_weak_password_is_refused(self):
        self.client.logout()
        data = {"username": "weak", "password1": "1234", "password2": "1234"}
        self.assertEqual(self.client.post("/accounts/register/", data).status_code, 200)
        self.assertFalse(User.objects.filter(username="weak").exists())

    def test_edit_profile(self):
        self.client.post("/settings/profile/", {"display_name": "Mona H", "bio": "Hi", "location": "Suez"})
        self.assertContains(self.client.get("/people/mona/"), "Mona H")
        long_bio = self.client.post("/settings/profile/", {"bio": "x" * 161})
        self.assertIn("bio", long_bio.context["form"].errors)

    def test_unknown_or_disabled_person(self):
        self.assertEqual(self.client.get("/people/nobody/").status_code, 404)
        User.objects.filter(pk=self.ali.pk).update(is_active=False)
        self.assertEqual(self.client.get("/people/ali/").status_code, 404)

    def test_search(self):
        found = self.client.get("/search/?q=AL")
        self.assertEqual([p.user.username for p in found.context["people"]], ["ali"])
        self.assertContains(self.client.get("/search/?q=zzz"), "Nobody matches")


class FollowTests(Base):
    def test_follow_changes_the_feed(self):
        self.assertNotContains(self.client.get("/"), "Hello from Ali")
        self.assertEqual(self.follow(headers=JSON).json(), {"following": True, "followers": 1})
        self.assertContains(self.client.get("/"), "Hello from Ali")
        self.assertEqual(self.follow(action="unfollow", headers=JSON).json()["followers"], 0)
        self.assertNotContains(self.client.get("/"), "Hello from Ali")

    def test_repeated_follow_counts_once(self):
        self.follow()
        self.follow()
        self.assertEqual(Follow.objects.count(), 1)

    def test_self_follow_is_impossible(self):
        self.assertEqual(self.follow("mona").status_code, 404)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Follow.objects.create(follower=self.mona, followed=self.mona)

    def test_follower_and_following_lists(self):
        self.follow()
        followers = self.client.get("/people/ali/followers/").context["page"]
        self.assertEqual([p.user for p in followers], [self.mona])
        following = self.client.get("/people/mona/following/").context["page"]
        self.assertEqual([p.user for p in following], [self.ali])

    def test_suggestions_hide_people_already_followed(self):
        names = [p.user.username for p in self.client.get("/").context["people"]]
        self.assertEqual(names, ["ali"])
        self.follow()
        self.assertEqual(list(self.client.get("/").context["people"]), [])


class PostTests(Base):
    def test_write_a_post(self):
        self.assertRedirects(self.client.post("/", {"text": "My first post"}), "/")
        self.assertContains(self.client.get("/"), "My first post")

    def test_empty_and_long_posts_are_refused(self):
        for text in ("", "   ", "x" * 501):
            self.client.post("/", {"text": text})
        self.assertEqual(Post.objects.count(), 1)

    def test_html_is_shown_as_text(self):
        self.client.post("/", {"text": "<script>alert(1)</script>"})
        page = self.client.get("/")
        self.assertNotContains(page, "<script>alert(1)</script>")
        self.assertContains(page, "&lt;script&gt;alert(1)&lt;/script&gt;")

    def test_like_once_and_unlike(self):
        url = f"/posts/{self.post.pk}/like/"
        for _ in range(2):
            data = self.client.post(url, {"action": "like"}, headers=JSON).json()
        self.assertEqual(data, {"liked": True, "likes": 1})
        self.assertTrue(self.client.get("/explore/").context["page"][0].liked)
        self.assertEqual(self.client.post(url, {"action": "unlike"}, headers=JSON).json()["likes"], 0)
        self.assertEqual(self.client.post(url, {"action": "x"}).status_code, 404)

    def test_counts_stay_correct_with_likes_and_comments_together(self):
        for user in (self.mona, self.ali):
            Like.objects.create(post=self.post, user=user)
            Comment.objects.create(post=self.post, author=user, text="a")
        Comment.objects.create(post=self.post, author=self.ali, text="b")
        shown = self.client.get("/explore/").context["page"][0]
        self.assertEqual((shown.like_count, shown.comment_count), (2, 3))

    def test_comment_and_delete_rules(self):
        self.client.post(f"/posts/{self.post.pk}/", {"text": "Nice"})
        comment = Comment.objects.get()
        third = User.objects.create_user("third", password=PASSWORD)
        self.client.force_login(third)
        self.assertEqual(self.client.post(f"/comments/{comment.pk}/delete/").status_code, 404)
        self.client.force_login(self.ali)  # owner of the post
        self.client.post(f"/comments/{comment.pk}/delete/")
        self.assertEqual(Comment.objects.count(), 0)

    def test_only_the_author_deletes_a_post(self):
        url = f"/posts/{self.post.pk}/delete/"
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.force_login(self.ali)
        self.client.post(url)
        self.assertEqual(Post.objects.count(), 0)

    def test_visitors_read_but_cannot_write(self):
        self.client.logout()
        self.assertContains(self.client.get("/explore/"), "Hello from Ali")
        self.assertEqual(self.client.get("/people/ali/").status_code, 200)
        self.assertEqual(self.client.get("/").status_code, 302)
        self.client.post(f"/posts/{self.post.pk}/", {"text": "spam"})
        self.client.post(f"/posts/{self.post.pk}/like/", {"action": "like"})
        self.follow()
        self.assertEqual((Comment.objects.count(), Like.objects.count(), Follow.objects.count()), (0, 0, 0))

    def test_pages(self):
        Post.objects.bulk_create(Post(author=self.ali, text=f"n{i}") for i in range(14))
        self.assertEqual(len(self.client.get("/explore/").context["page"]), 10)
        self.assertEqual(len(self.client.get("/explore/?page=2").context["page"]), 5)

    def test_csrf_token_is_required(self):
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.mona)
        self.assertEqual(strict.post(f"/posts/{self.post.pk}/like/", {"action": "like"}).status_code, 403)

    def test_admin_and_seed(self):
        call_command("seed_demo", stdout=StringIO())
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(User.objects.filter(username__startswith="demo_").count(), 3)
        self.assertEqual(Post.objects.filter(author__username__startswith="demo_").count(), 4)
        self.client.force_login(User.objects.create_superuser("boss", password=PASSWORD))
        for model in ("post", "comment", "profile", "follow", "like"):
            self.assertEqual(self.client.get(f"/admin/social/{model}/").status_code, 200, model)
