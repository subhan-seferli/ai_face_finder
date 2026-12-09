from django.conf import settings
from django.db import models


class SearchQuery(models.Model):
    """Axtarış tarixçəsi. Sorğu şəkli SAXLANMIR, yalnız metadata saxlanır."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="searches"
    )
    face_detected = models.BooleanField(default=False)
    results_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class SearchResult(models.Model):
    query = models.ForeignKey(
        SearchQuery, on_delete=models.CASCADE, related_name="results"
    )
    photo = models.ForeignKey(
        "gallery.ConsentPhoto", on_delete=models.CASCADE, related_name="appearances"
    )
    similarity = models.FloatField(help_text="Cosine oxşarlığı faizlə (0-100)")
    rank = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["rank"]
