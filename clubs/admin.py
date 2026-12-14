from django.contrib import admin

from clubs.models import Club, Membership

# Register Club models.

admin.site.register(Club)


# Register Membership model in Clubs to assign roles in the admin
@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("club", "user", "role", "created_at")
    list_filter = ("role", "club")
