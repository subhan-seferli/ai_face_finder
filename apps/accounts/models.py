from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    email = models.EmailField("E-poçt", unique=True)
    display_name = models.CharField("Görünən ad", max_length=80, blank=True)

    REQUIRED_FIELDS = ["email"]

    def __str__(self):
        return self.display_name or self.username
