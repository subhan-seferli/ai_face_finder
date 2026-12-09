import io
import shutil
import tempfile
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from apps.faces.engine import DetectedFace

from .models import ConsentLog, ConsentPhoto, FaceEmbedding
from .search_log import SearchLog

TMP_MEDIA = tempfile.mkdtemp()


def make_png(color=(200, 50, 50)):
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color).save(buf, format="PNG")
    return SimpleUploadedFile("t.png", buf.getvalue(), content_type="image/png")


def face(first=1.0):
    vec = [0.0] * 512
    vec[0] = first
    return DetectedFace(embedding=vec, det_score=0.99, area=100.0)


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class GalleryApiTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="tester", password="Str0ng-pass-123"
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def upload(self, **extra):
        data = {"image": make_png(), "consent": "true"}
        data.update(extra)
        return self.client.post("/api/gallery/photos/", data, format="multipart")

    def test_login_required(self):
        anon = APIClient()
        self.assertIn(anon.get("/api/gallery/photos/").status_code, (401, 403))
        self.assertIn(anon.post("/api/search/").status_code, (401, 403))

    def test_upload_requires_consent(self):
        r = self.upload(consent="")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(ConsentPhoto.objects.count(), 0)

    @mock.patch("apps.gallery.api_views.analyze", return_value=[])
    def test_upload_no_face(self, _):
        self.assertEqual(self.upload().status_code, 400)
        self.assertEqual(ConsentPhoto.objects.count(), 0)

    @mock.patch("apps.gallery.api_views.analyze", return_value=[face(), face()])
    def test_upload_multiple_faces(self, _):
        self.assertEqual(self.upload().status_code, 400)
        self.assertEqual(ConsentPhoto.objects.count(), 0)

    @mock.patch("apps.gallery.api_views.analyze", return_value=[face()])
    def test_upload_hide_delete(self, _):
        r = self.upload()
        self.assertEqual(r.status_code, 201)
        pid = r.json()["id"]
        self.assertEqual(FaceEmbedding.objects.count(), 1)
        self.assertEqual(len(self.client.get("/api/gallery/photos/").json()), 1)

        r = self.client.patch(
            f"/api/gallery/photos/{pid}/", {"is_searchable": False}, format="json"
        )
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["is_searchable"])

        r = self.client.delete(f"/api/gallery/photos/{pid}/")
        self.assertEqual(r.status_code, 204)
        self.assertEqual(ConsentPhoto.objects.count(), 0)
        actions = set(ConsentLog.objects.values_list("action", flat=True))
        self.assertEqual(actions, {"granted", "hidden", "deleted"})

    @mock.patch("apps.gallery.api_views.analyze", return_value=[face()])
    def test_search_and_history(self, _):
        self.upload()
        r = self.client.post(
            "/api/search/", {"image": make_png()}, format="multipart"
        )
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertTrue(body["face_detected"])
        self.assertEqual(len(body["results"]), 1)
        self.assertGreater(body["results"][0]["similarity"], 99)
        self.assertEqual(SearchLog.objects.count(), 1)
        self.assertEqual(len(self.client.get("/api/search/history/").json()), 1)

    @mock.patch("apps.gallery.api_views.analyze", return_value=[face()])
    def test_hidden_photo_not_searchable(self, _):
        pid = self.upload().json()["id"]
        self.client.patch(
            f"/api/gallery/photos/{pid}/", {"is_searchable": False}, format="json"
        )
        r = self.client.post("/api/search/", {"image": make_png()}, format="multipart")
        self.assertEqual(r.json()["results"], [])
