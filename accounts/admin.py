from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from accounts.models import User

# Register Account models.

admin.site.register(User, UserAdmin)
