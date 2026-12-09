from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView


class HomeView(TemplateView):
    template_name = "home.html"


class LoginPageView(TemplateView):
    template_name = "login.html"


class RegisterPageView(TemplateView):
    template_name = "register.html"


class PrivacyView(TemplateView):
    template_name = "privacy.html"


class GalleryView(LoginRequiredMixin, TemplateView):
    template_name = "gallery.html"
    login_url = "/login/"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["consent_version"] = settings.CONSENT_VERSION
        return ctx


class HistoryView(LoginRequiredMixin, TemplateView):
    template_name = "history.html"
    login_url = "/login/"
