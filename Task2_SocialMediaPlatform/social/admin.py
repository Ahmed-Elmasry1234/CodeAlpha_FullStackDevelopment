from django.contrib import admin

from .models import Comment, Follow, Like, Post, Profile


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ["id", "author", "text", "created_at"]
    search_fields = ["text", "author__username"]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ["id", "author", "post_id", "text", "created_at"]
    search_fields = ["text", "author__username"]


admin.site.register([Profile, Follow, Like])
