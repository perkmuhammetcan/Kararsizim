from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Prefetch, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from .forms import PollForm
from .models import Option, Poll, Vote

POLLS_PER_PAGE = 15
SORT_NEW = "yeni"
SORT_POPULAR = "populer"


# --- Yardımcılar -------------------------------------------------------------


def poll_queryset():
    """Kart çizmek için gereken her şeyi sabit sayıda sorguyla getirir (N+1 yok)."""
    return (
        Poll.objects.select_related("author")
        .annotate(total_votes=Count("votes", distinct=True))
        .prefetch_related(
            Prefetch(
                "options",
                queryset=Option.objects.annotate(vote_count=Count("votes")).order_by("order"),
            )
        )
    )


def _voter_filter(request) -> Q:
    condition = Q(voter_token=request.voter_id)
    if request.user.is_authenticated:
        condition |= Q(user=request.user)
    return condition


def voted_options(request, poll_ids) -> dict[int, int]:
    """Mevcut ziyaretçinin verilen anketlerdeki oyları, tek sorguyla: {poll_id: option_id}."""
    poll_ids = list(poll_ids)
    if not poll_ids:
        return {}
    rows = Vote.objects.filter(_voter_filter(request), poll_id__in=poll_ids).values_list("poll_id", "option_id")
    return dict(rows)


def attach_card_state(polls, voted: dict[int, int]):
    """Kart şablonunun ihtiyaç duyduğu ziyaretçiye özel alanları anketlere ekler."""
    for poll in polls:
        poll.user_choice = voted.get(poll.pk)
        options = list(poll.options.all())
        poll.max_votes = max((option.vote_count for option in options), default=0)
    return polls


def render_card(request, poll, *, detail=False) -> str:
    return render_to_string("polls/_poll_card.html", {"poll": poll, "detail": detail}, request=request)


def _wants_json(request) -> bool:
    return request.headers.get("X-Requested-With") == "fetch"


# --- View'lar ---------------------------------------------------------------


def poll_list(request):
    sort = request.GET.get("sirala", SORT_NEW)
    if sort not in (SORT_NEW, SORT_POPULAR):
        sort = SORT_NEW

    queryset = poll_queryset()
    if sort == SORT_POPULAR:
        queryset = queryset.order_by("-total_votes", "-created_at")
    else:
        queryset = queryset.order_by("-created_at")

    page = Paginator(queryset, POLLS_PER_PAGE).get_page(request.GET.get("sayfa"))
    polls = list(page.object_list)
    attach_card_state(polls, voted_options(request, (poll.pk for poll in polls)))

    return render(request, "polls/poll_list.html", {"polls": polls, "page": page, "sort": sort})


def poll_detail(request, pk):
    poll = get_object_or_404(poll_queryset(), pk=pk)
    attach_card_state([poll], voted_options(request, [poll.pk]))
    return render(request, "polls/poll_detail.html", {"poll": poll})


@require_http_methods(["GET", "POST"])
def poll_create(request):
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())

    if request.method == "POST":
        form = PollForm(request.POST, user=request.user)
        if form.is_valid():
            with transaction.atomic():
                poll = Poll.objects.create(
                    author=request.user,
                    question=form.cleaned_data["question"],
                    description=form.cleaned_data["description"],
                )
                Option.objects.bulk_create(
                    Option(poll=poll, text=text, order=index) for index, text in enumerate(form.cleaned_options)
                )
            messages.success(request, "Anketin yayında! Linki paylaş, herkes oylasın. 🎉")
            return redirect(poll)
    else:
        form = PollForm(user=request.user)

    return render(request, "polls/poll_create.html", {"form": form})


@require_POST
def poll_vote(request, pk):
    poll = get_object_or_404(Poll, pk=pk)
    wants_json = _wants_json(request)
    detail = request.POST.get("detail") == "1"

    try:
        option_id = int(request.POST.get("option", ""))
    except ValueError:
        option_id = None
    option = Option.objects.filter(pk=option_id, poll=poll).first() if option_id else None

    if option is None:
        error = "Bu seçenek bu ankete ait değil."
        if wants_json:
            return JsonResponse({"ok": False, "error": error}, status=400)
        messages.error(request, error)
        return _redirect_back(request, poll)

    if Vote.objects.filter(_voter_filter(request), poll=poll).exists():
        created = False
    else:
        try:
            with transaction.atomic():
                Vote.objects.create(
                    poll=poll,
                    option=option,
                    voter_token=request.voter_id,
                    user=request.user if request.user.is_authenticated else None,
                )
            created = True
        except IntegrityError:
            created = False  # Aynı anda gelen ikinci istek: zaten oy verilmiş say.

    if wants_json:
        fresh = poll_queryset().get(pk=poll.pk)
        attach_card_state([fresh], voted_options(request, [fresh.pk]))
        html = render_card(request, fresh, detail=detail)
        if created:
            return JsonResponse({"ok": True, "html": html})
        return JsonResponse({"ok": False, "error": "Bu ankete zaten oy vermişsin.", "html": html}, status=409)

    if created:
        messages.success(request, "Oyun kaydedildi! 🗳️")
    else:
        messages.info(request, "Bu ankete zaten oy vermişsin.")
    return _redirect_back(request, poll)


@require_POST
def poll_delete(request, pk):
    if not request.user.is_authenticated:
        return redirect_to_login(reverse("polls:detail", args=[pk]))
    # Başkasının anketi de "yok" sayılır (404): anketin sahibini ele vermemek için 403 yerine.
    poll = get_object_or_404(Poll, pk=pk, author=request.user)
    poll.delete()
    messages.success(request, "Anketin silindi. 🗑️")
    return redirect(request.user)


def _redirect_back(request, poll):
    referer = request.META.get("HTTP_REFERER", "")
    if referer and url_has_allowed_host_and_scheme(
        referer, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(f"{referer.split('#')[0]}#poll-{poll.pk}")
    return redirect(f"{poll.get_absolute_url()}")
