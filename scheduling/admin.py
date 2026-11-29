from django.contrib import admin

from scheduling.models import Session

# Register your models here.


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ("title", "club", "activity_type", "starts_at", "capacity")
    list_filter = ("club", "activity_type")
