from django.urls import path, re_path

from . import views

urlpatterns = [
    path("", views.feed, name="feed"),
    path("explore/", views.explore, name="explore"),
    path("search/", views.search, name="search"),
    path("settings/profile/", views.edit_profile, name="edit-profile"),
    path("accounts/register/", views.register, name="register"),
    path("posts/<int:pk>/", views.post_detail, name="post"),
    path("posts/<int:pk>/like/", views.like, name="like"),
    path("posts/<int:pk>/delete/", views.delete_post, name="delete-post"),
    path("comments/<int:pk>/delete/", views.delete_comment, name="delete-comment"),
    path("people/<str:username>/", views.profile, name="profile"),
    path("people/<str:username>/follow/", views.follow, name="follow"),
    re_path(
        r"^people/(?P<username>[^/]+)/(?P<kind>followers|following)/$",
        views.connections,
        name="connections",
    ),
]
