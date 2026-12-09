from django.urls import path

from . import views

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("login/", views.LoginPageView.as_view(), name="login-page"),
    path("register/", views.RegisterPageView.as_view(), name="register-page"),
    path("gallery/", views.GalleryView.as_view(), name="gallery"),
    path("history/", views.HistoryView.as_view(), name="history"),
    path("privacy/", views.PrivacyView.as_view(), name="privacy"),
]
