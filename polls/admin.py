from django.contrib import admin
from django.db.models import Count

from .models import Option, Poll, Vote


class OptionInline(admin.TabularInline):
    model = Option
    extra = 0
    min_num = 2
    max_num = 5
    fields = ("order", "text")


@admin.register(Poll)
class PollAdmin(admin.ModelAdmin):
    list_display = ("question", "author", "created_at", "vote_total")
    list_select_related = ("author",)
    search_fields = ("question", "author__username")
    date_hierarchy = "created_at"
    raw_id_fields = ("author",)
    inlines = [OptionInline]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_vote_total=Count("votes"))

    @admin.display(description="oy", ordering="_vote_total")
    def vote_total(self, obj):
        return obj._vote_total


@admin.register(Vote)
class VoteAdmin(admin.ModelAdmin):
    list_display = ("poll", "option", "user", "voter_token", "created_at")
    list_select_related = ("poll", "option", "user")
    raw_id_fields = ("poll", "option", "user")
    readonly_fields = ("created_at",)
