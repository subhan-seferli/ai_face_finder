from django.contrib import admin

from .models import ConsentLog, ConsentPhoto, FaceEmbedding


@admin.register(ConsentPhoto)
class ConsentPhotoAdmin(admin.ModelAdmin):
    list_display = ("id", "owner", "status", "is_searchable", "consent_version", "created_at")
    list_filter = ("status", "is_searchable")
    search_fields = ("owner__username", "owner__email")
    readonly_fields = ("id", "created_at", "consent_given_at")


@admin.register(FaceEmbedding)
class FaceEmbeddingAdmin(admin.ModelAdmin):
    # Vektorun özü admin-də göstərilmir
    list_display = ("photo", "det_score", "created_at")
    exclude = ("embedding",)


@admin.register(ConsentLog)
class ConsentLogAdmin(admin.ModelAdmin):
    list_display = ("user", "action", "photo_id", "ip_address", "created_at")
    list_filter = ("action",)

    def has_change_permission(self, request, obj=None):
        return False  # audit jurnalı dəyişdirilə bilməz
