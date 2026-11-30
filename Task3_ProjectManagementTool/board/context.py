def unread(request):
    """Number of unread notifications, shown in the header."""
    if not request.user.is_authenticated:
        return {}
    return {"unread_count": request.user.notifications.filter(read=False).count()}
