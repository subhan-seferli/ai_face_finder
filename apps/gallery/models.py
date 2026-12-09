import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone
from pgvector.django import HnswIndex, VectorField
from .search_log import SearchLog  # noqa: E402,F401

def photo_upload_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "jpg"
    return f"photos/{instance.owner_id}/{uuid.uuid4().hex}.{ext}"


class ConsentPhoto(models.Model):
    """Sahibinin açıq razılığı ilə axtarış bazasına əlavə edilmiş şəkil."""

    class Status(models.TextChoices):
        PENDING = "pending", "Emal gözləyir"
        PROCESSED = "processed", "Emal olundu"
        NO_FACE = "no_face", "Üz tapılmadı"
        MULTIPLE_FACES = "multiple_faces", "Bir neçə üz tapıldı"
        ERROR = "error", "Xəta"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="photos"
    )
    image = models.ImageField(upload_to=photo_upload_path)

    # Razılıq: istifadəçi şəkildəki şəxsin özü olduğunu və razılığını təsdiqləyir
    consent_confirmed = models.BooleanField(default=False)
    consent_version = models.CharField(max_length=10)
    consent_given_at = models.DateTimeField(default=timezone.now)

    # Sahib istənilən vaxt şəkli axtarışdan gizlədə bilər (silmədən)
    is_searchable = models.BooleanField(default=True)

    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.owner} / {self.id}"


class FaceEmbedding(models.Model):
    """Şəkildəki üzün 512 ölçülü vektoru (InsightFace buffalo_l)."""

    photo = models.OneToOneField(
        ConsentPhoto, on_delete=models.CASCADE, related_name="embedding"
    )
    embedding = VectorField(dimensions=512)
    det_score = models.FloatField(help_text="Üz aşkarlama inamı (0-1)")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            HnswIndex(
                name="face_embedding_hnsw_cos",
                fields=["embedding"],
                m=16,
                ef_construction=64,
                opclasses=["vector_cosine_ops"],
            )
        ]


class ConsentLog(models.Model):
    """Razılığın verilməsi / geri götürülməsi üçün audit jurnalı."""

    class Action(models.TextChoices):
        GRANTED = "granted", "Razılıq verildi"
        HIDDEN = "hidden", "Axtarışdan gizlədildi"
        UNHIDDEN = "unhidden", "Axtarışa qaytarıldı"
        DELETED = "deleted", "Şəkil silindi"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="consent_logs"
    )
    photo_id = models.UUIDField(null=True, blank=True)  # şəkil silinsə də qalır
    action = models.CharField(max_length=20, choices=Action.choices)
    consent_version = models.CharField(max_length=10, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
