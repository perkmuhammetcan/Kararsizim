from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

User = get_user_model()

PASSWORD = "Gizli-Parola-2026"


def signup_data(**overrides):
    data = {
        "username": "deniz",
        "email": "deniz@example.com",
        "password1": PASSWORD,
        "password2": PASSWORD,
        "website": "",
    }
    data.update(overrides)
    return data


class SignupTests(TestCase):
    url = reverse("accounts:signup")

    def test_page_renders(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Anketlerinde bu isim görünecek.")
        self.assertContains(response, "Kimseyle paylaşılmaz, sadece giriş için.")

    def test_valid_signup_creates_user_and_logs_in(self):
        response = self.client.post(self.url, signup_data(email="Deniz@Example.COM"))
        self.assertRedirects(response, reverse("polls:create"))
        user = User.objects.get(username="deniz")
        self.assertEqual(user.email, "deniz@example.com")  # küçük harfe çevrildi
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_signup_redirects_to_safe_next(self):
        response = self.client.post(self.url, signup_data(next="/giris/"))
        self.assertRedirects(response, "/giris/", fetch_redirect_response=False)

    def test_signup_ignores_external_next(self):
        response = self.client.post(self.url, signup_data(next="https://evil.example.com/"))
        self.assertRedirects(response, reverse("polls:create"))

    def test_invalid_usernames_rejected(self):
        for bad in ["ab", "a" * 21, "deniz kaya", "deniz-k", "çiçek", "admin", "Kayit", "U"]:
            with self.subTest(username=bad):
                response = self.client.post(self.url, signup_data(username=bad))
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors.get("username"))
        self.assertFalse(User.objects.exists())

    def test_valid_username_edge_cases(self):
        for i, good in enumerate(["abc", "a" * 20, "Ali_K_99"]):
            with self.subTest(username=good):
                response = self.client.post(self.url, signup_data(username=good, email=f"u{i}@example.com"))
                self.assertEqual(response.status_code, 302)
                self.client.logout()

    def test_username_case_insensitive_duplicate_rejected(self):
        User.objects.create_user(username="Deniz", email="ilk@example.com", password=PASSWORD)
        response = self.client.post(self.url, signup_data(username="deniz"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("username", response.context["form"].errors)
        self.assertEqual(User.objects.count(), 1)

    def test_duplicate_email_rejected_case_insensitive(self):
        User.objects.create_user(username="ilk", email="deniz@example.com", password=PASSWORD)
        response = self.client.post(self.url, signup_data(email="DENIZ@example.com"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("email", response.context["form"].errors)
        self.assertEqual(User.objects.count(), 1)

    def test_password_mismatch_and_weak_password(self):
        response = self.client.post(self.url, signup_data(password2="baska-parola-123"))
        self.assertIn("password2", response.context["form"].errors)
        response = self.client.post(self.url, signup_data(password1="12345678", password2="12345678"))
        self.assertIn("password2", response.context["form"].errors)
        self.assertFalse(User.objects.exists())

    def test_honeypot_silently_rejects(self):
        response = self.client.post(self.url, signup_data(website="http://spam.example"))
        self.assertRedirects(response, reverse("polls:list"))
        self.assertFalse(User.objects.exists())
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_form_keeps_input_on_error(self):
        response = self.client.post(self.url, signup_data(username="ab"))
        self.assertContains(response, 'value="deniz@example.com"')


class UsernameConstraintTests(TestCase):
    def test_db_rejects_case_insensitive_duplicate(self):
        User.objects.create_user(username="Deniz", email="a@example.com", password=PASSWORD)
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(username="deniz", email="b@example.com", password=PASSWORD)


class LoginLogoutTests(TestCase):
    url = reverse("accounts:login")

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="Deniz", email="deniz@example.com", password=PASSWORD)

    def assertLoggedIn(self):
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_login_with_email(self):
        response = self.client.post(self.url, {"username": "Deniz@Example.com", "password": PASSWORD})
        self.assertRedirects(response, reverse("polls:list"))
        self.assertLoggedIn()

    def test_login_with_username_case_insensitive(self):
        response = self.client.post(self.url, {"username": "deniz", "password": PASSWORD})
        self.assertRedirects(response, reverse("polls:list"))
        self.assertLoggedIn()

    def test_login_respects_next(self):
        response = self.client.post(self.url, {"username": "deniz", "password": PASSWORD, "next": "/kayit/"})
        self.assertRedirects(response, "/kayit/", fetch_redirect_response=False)

    def test_wrong_password_shows_generic_error(self):
        for identifier in ["deniz", "deniz@example.com", "yok_boyle_biri", "yok@example.com"]:
            with self.subTest(identifier=identifier):
                response = self.client.post(self.url, {"username": identifier, "password": "yanlis-parola"})
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Bilgiler eşleşmedi, tekrar dener misin?")
                self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:logout"))
        self.assertEqual(response.status_code, 405)
        self.assertLoggedIn()

    def test_logout(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("polls:list"))
        self.assertNotIn("_auth_user_id", self.client.session)


class HeaderAndPrivacyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="Deniz", email="gizli@example.com", password=PASSWORD)

    def test_anonymous_header_links(self):
        response = self.client.get(reverse("polls:list"))
        self.assertContains(response, reverse("accounts:login"))
        self.assertContains(response, reverse("accounts:signup"))
        self.assertNotContains(response, reverse("accounts:logout"))

    def test_member_header_shows_username_not_email(self):
        self.client.force_login(self.user)
        for name in ["polls:list"]:
            response = self.client.get(reverse(name))
            self.assertContains(response, "@Deniz")
            self.assertContains(response, reverse("accounts:logout"))
            self.assertNotContains(response, "gizli@example.com")
            self.assertNotContains(response, 'href="/giris/"')

    def test_logged_in_user_redirected_away_from_auth_pages(self):
        self.client.force_login(self.user)
        self.assertRedirects(self.client.get(reverse("accounts:signup")), reverse("polls:list"))
        self.assertRedirects(self.client.get(reverse("accounts:login")), reverse("polls:list"))

    def test_404_page(self):
        with self.settings(DEBUG=False):
            response = self.client.get("/yok-boyle-bir-sayfa/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Belki o da kararsızdı.", status_code=404)


class ThrottleTests(TestCase):
    login_url = reverse("accounts:login")
    signup_url = reverse("accounts:signup")

    def setUp(self):
        from . import throttle

        self.throttle = throttle
        User.objects.create_user(username="deniz", email="deniz@example.com", password=PASSWORD)

    def _login(self, password, identifier="deniz", ip="10.0.0.1"):
        return self.client.post(
            self.login_url, {"username": identifier, "password": password}, REMOTE_ADDR=ip
        )

    def test_identifier_locked_after_repeated_failures(self):
        for _ in range(self.throttle.LOGIN_MAX_PER_IDENTIFIER):
            self._login("yanlis-parola")
        # Doğru parola bile kilit süresince kabul edilmez.
        response = self._login(PASSWORD)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Çok fazla başarısız deneme")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_lock_applies_case_insensitively_and_from_other_ips(self):
        for i in range(self.throttle.LOGIN_MAX_PER_IDENTIFIER):
            self._login("yanlis", identifier="DENIZ", ip=f"10.0.1.{i}")
        response = self._login(PASSWORD, identifier="deniz", ip="10.9.9.9")
        self.assertContains(response, "Çok fazla başarısız deneme")

    def test_ip_locked_after_many_failures_across_accounts(self):
        for i in range(self.throttle.LOGIN_MAX_PER_IP):
            self._login("yanlis", identifier=f"kullanici{i}")
        response = self._login(PASSWORD)
        self.assertContains(response, "Çok fazla başarısız deneme")

    def test_success_clears_identifier_failures(self):
        for _ in range(self.throttle.LOGIN_MAX_PER_IDENTIFIER - 1):
            self._login("yanlis")
        response = self._login(PASSWORD)
        self.assertEqual(response.status_code, 302)
        self.client.logout()
        self._login("yanlis")
        response = self._login(PASSWORD)
        self.assertEqual(response.status_code, 302)

    def test_admin_login_is_throttled_too(self):
        User.objects.create_superuser(username="yonetici", email="y@example.com", password=PASSWORD)
        admin_login = reverse("admin:login")
        for _ in range(self.throttle.LOGIN_MAX_PER_IDENTIFIER):
            self.client.post(admin_login, {"username": "yonetici", "password": "yanlis"})
        self.client.post(admin_login, {"username": "yonetici", "password": PASSWORD})
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_no_raw_identifier_or_ip_stored(self):
        from .models import AuthAttempt

        self._login("yanlis", identifier="deniz@example.com", ip="10.0.0.42")
        keys = list(AuthAttempt.objects.values_list("key", flat=True))
        self.assertTrue(keys)
        for key in keys:
            self.assertNotIn("deniz", key)
            self.assertNotIn("10.0.0.42", key)

    def test_signup_limited_per_ip(self):
        for i in range(self.throttle.SIGNUP_MAX_PER_IP):
            self.client.post(
                self.signup_url, signup_data(username=f"uye{i}", email=f"uye{i}@example.com")
            )
            self.client.logout()
        response = self.client.post(self.signup_url, signup_data(username="fazla", email="fazla@example.com"))
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "çok fazla hesap açıldı", status_code=429)
        self.assertFalse(User.objects.filter(username="fazla").exists())


class SecurityHeaderTests(TestCase):
    def test_csp_and_permissions_policy_present(self):
        response = self.client.get(reverse("polls:list"))
        csp = response.headers["Content-Security-Policy"]
        self.assertIn("script-src 'self'", csp)
        self.assertIn("frame-ancestors 'none'", csp)
        self.assertIn("camera=()", response.headers["Permissions-Policy"])


# --- Faz 4: profil -----------------------------------------------------------


class ProfileTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from polls.models import Option, Poll, Vote

        cls.user = User.objects.create_user(username="Deniz_K", email="gizli.adres@example.com", password=PASSWORD)
        cls.other = User.objects.create_user(username="ali", email="ali@example.com", password=PASSWORD)
        cls.polls = []
        for i in range(3):
            poll = Poll.objects.create(author=cls.user, question=f"Soru {i}?")
            Option.objects.bulk_create([Option(poll=poll, text="A", order=0), Option(poll=poll, text="B", order=1)])
            cls.polls.append(poll)
        other_poll = Poll.objects.create(author=cls.other, question="Başkasının sorusu?")
        Option.objects.create(poll=other_poll, text="X", order=0)
        option = cls.polls[0].options.first()
        Vote.objects.create(poll=cls.polls[0], option=option, voter_token="11111111-1111-1111-1111-111111111111")
        Vote.objects.create(poll=cls.polls[0], option=option, voter_token="22222222-2222-2222-2222-222222222222")

    def url(self, username="Deniz_K"):
        return reverse("accounts:profile", args=[username])

    def test_profile_shows_stats_and_only_own_polls(self):
        response = self.client.get(self.url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "@Deniz_K")
        self.assertEqual(response.context["poll_count"], 3)
        self.assertEqual(response.context["vote_count"], 2)
        self.assertContains(response, "Soru 0?")
        self.assertNotContains(response, "Başkasının sorusu?")
        self.assertContains(response, "tarihinden beri burada")

    def test_profile_never_contains_email(self):
        for viewer in (None, self.user, self.other):
            if viewer:
                self.client.force_login(viewer)
            response = self.client.get(self.url())
            self.assertNotContains(response, "gizli.adres")
            self.assertNotContains(response, "@example.com")

    def test_case_insensitive_lookup_redirects_to_canonical(self):
        response = self.client.get(self.url("deniz_k"))
        self.assertRedirects(response, self.url(), status_code=301)

    def test_unknown_user_404(self):
        self.assertEqual(self.client.get(self.url("yok_boyle_biri")).status_code, 404)

    def test_inactive_user_404(self):
        User.objects.filter(pk=self.other.pk).update(is_active=False)
        self.assertEqual(self.client.get(self.url("ali")).status_code, 404)

    def test_card_author_links_to_profile(self):
        response = self.client.get(reverse("polls:list"))
        self.assertContains(response, f'href="{self.url()}"')

    def test_header_links_to_own_profile(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("polls:list"))
        self.assertContains(response, f'class="nav-user" href="{self.url()}"')

    def test_empty_states(self):
        response = self.client.get(self.url("ali"))
        self.assertContains(response, "Başkasının sorusu?")
        new = User.objects.create_user(username="yeni", email="yeni@example.com", password=PASSWORD)
        self.assertContains(self.client.get(self.url("yeni")), "Henüz soru sormamış.")
        self.client.force_login(new)
        self.assertContains(self.client.get(self.url("yeni")), "Henüz anketin yok.")

    def test_query_count_is_constant(self):
        self.client.get(self.url())  # oturum/çerez ısınması
        with self.assertNumQueries(6):
            self.client.get(self.url())


class PageMetaTests(TestCase):
    def test_favicon_canonical_and_og_on_pages(self):
        for name in ("polls:list", "accounts:login", "accounts:signup"):
            response = self.client.get(reverse(name))
            self.assertContains(response, 'rel="icon"')
            self.assertContains(response, 'rel="canonical"')
            self.assertContains(response, 'property="og:url"')
            self.assertContains(response, 'property="og:locale" content="tr_TR"')


class CreateSuperuserMessageTests(TestCase):
    def test_duplicate_email_message_is_turkish(self):
        from accounts.management.commands.createsuperuser import Command

        User.objects.create_user(username="var", email="var@example.com", password=PASSWORD)
        error = Command()._validate_username("var@example.com", "e-posta", "default")
        self.assertTrue(error.startswith("Hata: Bu e-posta zaten kayıtlı"))
