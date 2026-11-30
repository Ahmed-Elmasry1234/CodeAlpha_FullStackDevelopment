from django import forms

from .models import Comment, Project, Task


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ["name", "description"]
        labels = {"name": "Project name"}


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ["title", "assignee", "due_date", "status", "description"]
        labels = {"assignee": "Assigned to", "due_date": "Due date"}
        widgets = {
            "due_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "description": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, project, **kwargs):
        super().__init__(*args, **kwargs)
        # Only members of this project can be chosen.
        self.fields["assignee"].queryset = project.members.order_by("username")
        self.fields["assignee"].empty_label = "Nobody yet"


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["text"]
        labels = {"text": "Write a comment"}
        widgets = {"text": forms.Textarea(attrs={"rows": 2})}
