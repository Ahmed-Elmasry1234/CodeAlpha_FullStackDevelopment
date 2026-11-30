from django.contrib import admin, messages

from . import services
from .models import Order, OrderItem, Product


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "price", "stock", "active"]
    list_filter = ["category", "active"]
    search_fields = ["name"]
    prepopulated_fields = {"slug": ["name"]}


class ItemInline(admin.TabularInline):
    model = OrderItem
    fields = ["name", "price", "quantity"]
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


def status_action(status, label):
    def run(modeladmin, request, queryset):
        for order in queryset:
            try:
                services.move_order(order.pk, status)
            except services.RuleBroken as problem:
                modeladmin.message_user(request, f"{order}: {problem}", messages.WARNING)

    run.__name__ = f"make_{status}"
    return admin.action(description=label, permissions=["change"])(run)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "status", "total", "created_at"]
    list_filter = ["status"]
    inlines = [ItemInline]
    # Status changes go through the actions, so stock stays correct.
    readonly_fields = ["user", "status", "total", "created_at"]
    actions = [
        status_action("shipped", "Mark as shipped"),
        status_action("delivered", "Mark as delivered"),
        status_action("cancelled", "Cancel and return to stock"),
    ]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
