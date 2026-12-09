from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

User = get_user_model()
PASSWORD = "Str0ng-Test-Pass!"


class AuthFlowTests(APITestCase):
    def register(self, username="ali", email="ali@example.com"):
        return self.client.post(
            reverse("auth-register"),
            {"username": username, "email": email, "password": PASSWORD},
            format="json",
        )

    def test_register_logs_in_and_hides_password(self):
        r = self.register()
        self.assertEqual(r.status_code, 201)
        self.assertNotIn("password", r.data)
        self.assertEqual(self.client.get(reverse("auth-me")).status_code, 200)

    def test_duplicate_email_rejected(self):
        self.register()
        r = self.register(username="veli", email="ALI@example.com")
        self.assertEqual(r.status_code, 400)

    def test_weak_password_rejected(self):
        r = self.client.post(
            reverse("auth-register"),
            {"username": "x", "email": "x@example.com", "password": "123"},
            format="json",
        )
        self.assertEqual(r.status_code, 400)

    def test_login_by_email_and_wrong_password(self):
        User.objects.create_user("ali", "ali@example.com", PASSWORD)
        ok = self.client.post(
            reverse("auth-login"),
            {"identifier": "ali@example.com", "password": PASSWORD},
            format="json",
        )
        self.assertEqual(ok.status_code, 200)
        self.client.post(reverse("auth-logout"))
        bad = self.client.post(
            reverse("auth-login"),
            {"identifier": "ali", "password": "wrong"},
            format="json",
        )
        self.assertEqual(bad.status_code, 400)

    def test_me_requires_auth(self):
        self.assertEqual(self.client.get(reverse("auth-me")).status_code, 403)

    def test_delete_account_needs_correct_password(self):
        self.register()
        bad = self.client.delete(reverse("auth-me"), {"password": "nope"}, format="json")
        self.assertEqual(bad.status_code, 400)
        ok = self.client.delete(reverse("auth-me"), {"password": PASSWORD}, format="json")
        self.assertEqual(ok.status_code, 204)
        self.assertFalse(User.objects.filter(username="ali").exists())
