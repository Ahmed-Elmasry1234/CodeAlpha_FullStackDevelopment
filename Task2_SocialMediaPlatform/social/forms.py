from django import forms

from .models import Comment, Post, Profile


class PostForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = ["text"]
        labels = {"text": "New post"}
        widgets = {"text": forms.Textarea(attrs={"rows": 3, "maxlength": 500, "data-count": "post-count"})}


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["text"]
        labels = {"text": "Your comment"}


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["display_name", "bio", "location"]
        widgets = {"bio": forms.Textarea(attrs={"rows": 3, "maxlength": 160})}
