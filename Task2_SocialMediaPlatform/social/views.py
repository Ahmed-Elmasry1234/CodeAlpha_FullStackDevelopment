from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.paginator import Paginator
from django.db.models import Count, Exists, OuterRef, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import CommentForm, PostForm, ProfileForm
from .models import Comment, Follow, Like, Post, Profile

User = get_user_model()
PAGE_SIZE = 10


def posts_for(user):
    """Posts with like and comment counts, and whether this user liked each one."""
    posts = Post.objects.select_related("author__profile").annotate(
        like_count=Count("likes", distinct=True), comment_count=Count("comments", distinct=True)
    )
    if user.is_authenticated:
        posts = posts.annotate(liked=Exists(Like.objects.filter(post=OuterRef("pk"), user=user)))
    return posts.order_by("-created_at", "-id")


def page_of(request, items):
    return Paginator(items, PAGE_SIZE).get_page(request.GET.get("page"))


def suggestions(user, limit=5):
    """People this user does not follow yet."""
    people = Profile.objects.select_related("user").filter(user__is_active=True)
    if user.is_authenticated:
        people = people.exclude(user=user).exclude(user__followers__follower=user)
    return people.annotate(fans=Count("user__followers")).order_by("-fans", "user__username")[:limit]


def back(request, fallback):
    target = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure()):
        return redirect(target)
    return redirect(fallback)


def wants_json(request):
    return request.headers.get("Accept", "").startswith("application/json")


@login_required
def feed(request):
    form = PostForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.instance.author = request.user
        form.save()
        return redirect("feed")
    followed = Follow.objects.filter(follower=request.user).values("followed")
    posts = posts_for(request.user).filter(Q(author=request.user) | Q(author__in=followed))
    return render(
        request,
        "social/feed.html",
        {"form": form, "page": page_of(request, posts), "people": suggestions(request.user)},
    )


def explore(request):
    return render(
        request,
        "social/explore.html",
        {"page": page_of(request, posts_for(request.user)), "people": suggestions(request.user)},
    )


def search(request):
    query = request.GET.get("q", "").strip()[:50]
    people = []
    if query:
        people = (
            Profile.objects.select_related("user")
            .filter(
                Q(user__username__icontains=query) | Q(display_name__icontains=query), user__is_active=True
            )
            .order_by("user__username")[:30]
        )
    return render(request, "social/search.html", {"query": query, "people": people})


def person(username):
    return get_object_or_404(User.objects.select_related("profile"), username=username, is_active=True)


def profile(request, username):
    owner = person(username)
    is_following = request.user.is_authenticated and owner.followers.filter(follower=request.user).exists()
    return render(
        request,
        "social/profile.html",
        {
            "owner": owner,
            "page": page_of(request, posts_for(request.user).filter(author=owner)),
            "is_following": is_following,
            "follower_count": owner.followers.count(),
            "following_count": owner.following.count(),
        },
    )


def connections(request, username, kind):
    owner = person(username)
    if kind == "followers":
        filters = {"user__following__followed": owner}
    else:
        filters = {"user__followers__follower": owner}
    people = Profile.objects.select_related("user").filter(**filters).order_by("user__username")
    return render(
        request,
        "social/connections.html",
        {"owner": owner, "kind": kind, "page": Paginator(people, 30).get_page(request.GET.get("page"))},
    )


@login_required
def edit_profile(request):
    form = ProfileForm(request.POST or None, instance=request.user.profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile saved.")
        return redirect("profile", request.user.username)
    return render(request, "social/edit_profile.html", {"form": form})


@login_required
@require_POST
def follow(request, username):
    """Follow or unfollow. The form says which, so a repeated click changes nothing."""
    owner = person(username)
    action = request.POST.get("action")
    if owner == request.user or action not in ("follow", "unfollow"):
        raise Http404
    if action == "follow":
        Follow.objects.get_or_create(follower=request.user, followed=owner)
    else:
        Follow.objects.filter(follower=request.user, followed=owner).delete()
    if wants_json(request):
        return JsonResponse({"following": action == "follow", "followers": owner.followers.count()})
    return back(request, owner.profile.get_absolute_url())


@login_required
@require_POST
def like(request, pk):
    post = get_object_or_404(Post, pk=pk)
    action = request.POST.get("action")
    if action not in ("like", "unlike"):
        raise Http404
    if action == "like":
        Like.objects.get_or_create(post=post, user=request.user)
    else:
        Like.objects.filter(post=post, user=request.user).delete()
    if wants_json(request):
        return JsonResponse({"liked": action == "like", "likes": post.likes.count()})
    return back(request, post.get_absolute_url())


def post_detail(request, pk):
    post = get_object_or_404(posts_for(request.user), pk=pk)
    form = CommentForm(request.POST or None)
    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect(f"/accounts/login/?next={post.get_absolute_url()}")
        if form.is_valid():
            form.instance.author = request.user
            form.instance.post = post
            form.save()
            return redirect(post)
    return render(
        request,
        "social/post_detail.html",
        {"post": post, "form": form, "comments": post.comments.select_related("author__profile")},
    )


@login_required
@require_POST
def delete_post(request, pk):
    get_object_or_404(Post, pk=pk, author=request.user).delete()
    messages.success(request, "Post deleted.")
    return redirect("profile", request.user.username)


@login_required
@require_POST
def delete_comment(request, pk):
    """The comment writer, or the owner of the post, may remove a comment."""
    comment = get_object_or_404(Comment, Q(author=request.user) | Q(post__author=request.user), pk=pk)
    comment.delete()
    messages.success(request, "Comment deleted.")
    return redirect("post", comment.post_id)


def register(request):
    if request.user.is_authenticated:
        return redirect("feed")
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        messages.success(request, "Welcome. Tell people about yourself.")
        return redirect("edit-profile")
    return render(request, "registration/register.html", {"form": form})
