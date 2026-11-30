from django.contrib import admin

from bookings.models import Booking

# Register Booking models.


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "session",
        "member",
        "partner",
        "status",
        "spots_held",
        "created_at",
    )
    list_filter = ("status",)
