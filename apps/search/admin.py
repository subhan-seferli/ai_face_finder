from django.contrib import admin

from .models import SearchQuery, SearchResult


class SearchResultInline(admin.TabularInline):
    model = SearchResult
    extra = 0
    readonly_fields = ("photo", "similarity", "rank")
    can_delete = False


@admin.register(SearchQuery)
class SearchQueryAdmin(admin.ModelAdmin):
    list_display = ("user", "face_detected", "results_count", "created_at")
    inlines = [SearchResultInline]
