from django.conf import settings
from django.db import models


class SearchLog(models.Model):
    """Axtarış tarixçəsi. Axtarış şəkli SAXLANMIR, yalnız nəticənin xülasəsi."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="search_logs"
    )
    face_detected = models.BooleanField(default=False)
    result_count = models.PositiveIntegerField(default=0)
    top_similarity = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
