from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from polls.models import Vote
from polls.views import POLLS_PER_PAGE, attach_card_state, poll_queryset, voted_options

from . import throttle
from .forms import LoginForm, SignupForm
from .models import User

SIGNUP_LIMIT_MESSAGE = "Bu bağlantıdan kısa sürede çok fazla hesap açıldı. Biraz sonra tekrar dener misin?"


def _safe_next(request) -> str | None:
    next_url = request.POST.get("next") or request.GET.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return next_url
    return None


@sensitive_post_parameters("password1", "password2")
@require_http_methods(["GET", "POST"])
def signup(request):
    if request.user.is_authenticated:
        return redirect("polls:list")

    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            if form.is_bot:
                # Honeypot doldu: hesap oluşturmadan sessizce ana sayfaya dön.
                return redirect("polls:list")
            if throttle.signup_limited(request):
                form.add_error(None, SIGNUP_LIMIT_MESSAGE)
                return render(
                    request, "accounts/signup.html", {"form": form, "next": _safe_next(request) or ""}, status=429
                )
            user = form.save()
            throttle.record_signup(request)
            login(request, user, backend="accounts.backends.EmailOrUsernameBackend")
            messages.success(request, f"Aramıza hoş geldin, @{user.username}! 🎉")
            return redirect(_safe_next(request) or reverse("polls:create"))
    else:
        form = SignupForm()

    return render(request, "accounts/signup.html", {"form": form, "next": _safe_next(request) or ""})


class LoginView(auth_views.LoginView):
    form_class = LoginForm
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"Tekrar hoş geldin, @{form.get_user().username}! 👋")
        return response


class LogoutView(auth_views.LogoutView):
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        messages.success(request, "Çıkış yaptın. Görüşmek üzere! 👋")
        return response


def profile(request, username):
    """Herkese açık profil: kullanıcının anketleri ve kısa istatistikler. E-posta asla gösterilmez."""
    author = get_object_or_404(User, username__iexact=username, is_active=True)
    if author.username != username:
        # /u/DENIZ/ → /u/deniz/ : tek bir kanonik adres olsun.
        return redirect(author, permanent=True)

    queryset = poll_queryset().filter(author=author).order_by("-created_at")
    page = Paginator(queryset, POLLS_PER_PAGE).get_page(request.GET.get("sayfa"))
    polls = list(page.object_list)
    attach_card_state(polls, voted_options(request, (poll.pk for poll in polls)))

    context = {
        "profile_user": author,
        "polls": polls,
        "page": page,
        "poll_count": page.paginator.count,
        "vote_count": Vote.objects.filter(poll__author=author).count(),
        "is_own_profile": request.user == author,
    }
    return render(request, "accounts/profile.html", context)
