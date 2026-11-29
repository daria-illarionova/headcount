from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """A Headcount member. A custom model from day one, so it can grow safely."""
