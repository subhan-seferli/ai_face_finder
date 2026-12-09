from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class PageTests(TestCase):
    def test_public_pages_render(self):
        for name in ("home", "login-page", "register-page", "privacy"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_private_pages_redirect_when_anonymous(self):
        for name in ("gallery", "history"):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302, name)
            self.assertIn("/login/", r["Location"])

    def test_private_pages_render_when_logged_in(self):
        User = get_user_model()
        User.objects.create_user("ali", "ali@example.com", "Str0ng-Test-Pass!")
        self.client.login(username="ali", password="Str0ng-Test-Pass!")
        for name in ("gallery", "history"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
