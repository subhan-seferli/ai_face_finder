import logging

from django.db import transaction
from pgvector.django import CosineDistance
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.faces.engine import EngineUnavailable, analyze

from .models import ConsentLog, ConsentPhoto, FaceEmbedding
from .search_log import SearchLog

logger = logging.getLogger(__name__)

CONSENT_VERSION = "1.0"
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MIN_SIMILARITY = 0.25  # bundan aşağı oxşarlıq nəticədə göstərilmir
MAX_RESULTS = 12
TRUE_VALUES = ("true", "on", "1", "yes")


def _err(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({"detail": message}, status=code)


def _ip(request):
    return request.META.get("REMOTE_ADDR")


def _photo_dict(request, photo):
    return {
        "id": str(photo.id),
        "image_url": request.build_absolute_uri(photo.image.url),
        "is_searchable": photo.is_searchable,
        "status": photo.status,
        "created_at": photo.created_at.isoformat(),
    }


def _read_image(request):
    """Yüklənmiş faylı yoxlayır. (bytes, xəta_cavabı) qaytarır."""
    f = request.FILES.get("image")
    if f is None:
        return None, None, _err("Şəkil seçilməyib.")
    if f.size > MAX_UPLOAD_BYTES:
        return None, None, _err("Şəkil çox böyükdür (maksimum 8 MB).")
    data = f.read()
    f.seek(0)
    return f, data, None


def _analyze(data):
    """(üzlər, xəta_cavabı) qaytarır."""
    try:
        return analyze(data), None
    except ValueError as exc:
        return None, _err(str(exc))
    except EngineUnavailable as exc:
        logger.error("Üz mühərriki əlçatmazdır: %s", exc)
        return None, _err(
            "Üz tanıma modulu hazır deyil. Serverdə insightface quraşdırılmalıdır.",
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class PhotoListCreateView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        photos = ConsentPhoto.objects.filter(owner=request.user)
        return Response([_photo_dict(request, p) for p in photos])

    def post(self, request):
        consent = any(
            str(request.data.get(key, "")).lower() in TRUE_VALUES
            for key in ("consent", "consent_confirmed")
        )
        if not consent:
            return _err("Razılığı təsdiq etmədən şəkil əlavə etmək olmaz.")

        f, data, error = _read_image(request)
        if error:
            return error

        faces, error = _analyze(data)
        if error:
            return error
        if not faces:
            return _err("Şəkildə üz tapılmadı. Üzün aydın göründüyü şəkil seçin.")
        if len(faces) > 1:
            return _err(
                "Şəkildə bir neçə üz tapıldı. Yalnız sizin üzünüz olan şəkil yükləyin."
            )

        face = faces[0]
        with transaction.atomic():
            photo = ConsentPhoto.objects.create(
                owner=request.user,
                image=f,
                consent_confirmed=True,
                consent_version=CONSENT_VERSION,
                status=ConsentPhoto.Status.PROCESSED,
            )
            FaceEmbedding.objects.create(
                photo=photo, embedding=face.embedding, det_score=face.det_score
            )
            ConsentLog.objects.create(
                user=request.user,
                photo_id=photo.id,
                action=ConsentLog.Action.GRANTED,
                consent_version=CONSENT_VERSION,
                ip_address=_ip(request),
            )
        return Response(_photo_dict(request, photo), status=status.HTTP_201_CREATED)


class PhotoDetailView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def _get(self, request, pk):
        return ConsentPhoto.objects.filter(owner=request.user, pk=pk).first()

    def patch(self, request, pk):
        photo = self._get(request, pk)
        if photo is None:
            return _err("Şəkil tapılmadı.", status.HTTP_404_NOT_FOUND)
        if "is_searchable" not in request.data:
            return _err("is_searchable sahəsi göndərilməyib.")
        value = request.data.get("is_searchable")
        new_value = value if isinstance(value, bool) else str(value).lower() in TRUE_VALUES
        if new_value != photo.is_searchable:
            photo.is_searchable = new_value
            photo.save(update_fields=["is_searchable"])
            ConsentLog.objects.create(
                user=request.user,
                photo_id=photo.id,
                action=ConsentLog.Action.UNHIDDEN if new_value else ConsentLog.Action.HIDDEN,
                consent_version=photo.consent_version,
                ip_address=_ip(request),
            )
        return Response(_photo_dict(request, photo))

    def delete(self, request, pk):
        photo = self._get(request, pk)
        if photo is None:
            return _err("Şəkil tapılmadı.", status.HTTP_404_NOT_FOUND)
        ConsentLog.objects.create(
            user=request.user,
            photo_id=photo.id,
            action=ConsentLog.Action.DELETED,
            consent_version=photo.consent_version,
            ip_address=_ip(request),
        )
        photo.delete()  # signals.py faylı da diskdən silir
        return Response(status=status.HTTP_204_NO_CONTENT)


class SearchView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        _, data, error = _read_image(request)
        if error:
            return error

        faces, error = _analyze(data)
        if error:
            return error

        if not faces:
            SearchLog.objects.create(user=request.user, face_detected=False)
            return Response({"face_detected": False, "results": []})

        query_vec = faces[0].embedding  # ən böyük üz
        rows = (
            FaceEmbedding.objects.filter(
                photo__is_searchable=True,
                photo__consent_confirmed=True,
                photo__status=ConsentPhoto.Status.PROCESSED,
            )
            .select_related("photo")
            .annotate(distance=CosineDistance("embedding", query_vec))
            .order_by("distance")[:MAX_RESULTS]
        )

        results = []
        for row in rows:
            sim = 1.0 - float(row.distance)
            if sim < MIN_SIMILARITY:
                continue
            results.append(
                {
                    "image_url": request.build_absolute_uri(row.photo.image.url),
                    "similarity": round(sim * 100, 1),  # faiz
                }
            )

        SearchLog.objects.create(
            user=request.user,
            face_detected=True,
            result_count=len(results),
            top_similarity=results[0]["similarity"] if results else None,
        )
        return Response({"face_detected": True, "results": results})


class SearchHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        logs = SearchLog.objects.filter(user=request.user)[:50]
        return Response(
            [
                {
                    "id": log.id,
                    "created_at": log.created_at.isoformat(),
                    "face_detected": log.face_detected,
                    "result_count": log.result_count,
                    "top_similarity": log.top_similarity,
                }
                for log in logs
            ]
        )
