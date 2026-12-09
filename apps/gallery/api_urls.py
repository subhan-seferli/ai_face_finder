from django.urls import path

from . import api_views

urlpatterns = [
    path("gallery/photos/", api_views.PhotoListCreateView.as_view()),
    path("gallery/photos/<uuid:pk>/", api_views.PhotoDetailView.as_view()),
    path("search/", api_views.SearchView.as_view()),
    path("search/history/", api_views.SearchHistoryView.as_view()),
]
