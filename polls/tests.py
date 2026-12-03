from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .forms import HOURLY_POLL_LIMIT
from .middleware import VOTER_COOKIE
from .models import Option, Poll, Vote
from .templatetags.poll_extras import ago, avatar_color, percent

User = get_user_model()
PASSWORD = "Gizli-Parola-2026"
FETCH = {"X-Requested-With": "fetch"}


def make_poll(author, question="Bu akşam ne yapsam?", options=("Sinema", "Restoran"), **kwargs):
    poll = Poll.objects.create(author=author, question=question, **kwargs)
    Option.objects.bulk_create(Option(poll=poll, text=text, order=i) for i, text in enumerate(options))
    return poll


class BaseTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user(username="deniz", email="deniz@example.com", password=PASSWORD)
        cls.other = User.objects.create_user(username="ali_k", email="ali@example.com", password=PASSWORD)
        cls.poll = make_poll(cls.author)
        cls.opt_a, cls.opt_b = cls.poll.options.all()

    def vote(self, option, poll=None, fetch=True, referer=None, **data):
        poll = poll or option.poll
        headers = dict(FETCH) if fetch else {}
        if referer:
            headers["Referer"] = referer
        return self.client.post(reverse("polls:vote", args=[poll.pk]), {"option": option.pk, **data}, headers=headers)

    def reset_voter_cookie(self):
        self.client.cookies.pop(VOTER_COOKIE, None)


# --- Ziyaretçi kimliği -------------------------------------------------------


class VoterIdMiddlewareTests(TestCase):
    def test_sets_cookie_once(self):
        response = self.client.get(reverse("polls:list"))
        cookie = response.cookies[VOTER_COOKIE]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertEqual(int(cookie["max-age"]), 365 * 24 * 60 * 60)
        response = self.client.get(reverse("polls:list"))
        self.assertNotIn(VOTER_COOKIE, response.cookies)

    def test_invalid_cookie_is_replaced(self):
        self.client.cookies[VOTER_COOKIE] = "bozuk-deger"
        response = self.client.get(reverse("polls:list"))
        self.assertIn(VOTER_COOKIE, response.cookies)


# --- Oy verme ----------------------------------------------------------------


class VoteTests(BaseTestCase):
    def test_visitor_can_vote_and_second_vote_is_rejected(self):
        response = self.vote(self.opt_a)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["ok"])
        self.assertIn("Senin seçimin", data["html"])
        self.assertIn(f'id="poll-{self.poll.pk}"', data["html"])

        vote = Vote.objects.get()
        self.assertIsNone(vote.user)
        self.assertEqual(vote.option, self.opt_a)

        response = self.vote(self.opt_b)
        self.assertEqual(response.status_code, 409)
        self.assertFalse(response.json()["ok"])
        self.assertIn("html", response.json())
        self.assertEqual(Vote.objects.count(), 1)

    def test_member_cannot_vote_twice_with_different_cookie(self):
        self.client.force_login(self.other)
        self.assertEqual(self.vote(self.opt_a).status_code, 200)
        self.assertEqual(Vote.objects.get().user, self.other)

        self.reset_voter_cookie()
        response = self.vote(self.opt_b)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Vote.objects.count(), 1)

    def test_author_can_vote_on_own_poll(self):
        self.client.force_login(self.author)
        self.assertEqual(self.vote(self.opt_b).status_code, 200)

    def test_option_from_another_poll_rejected(self):
        other_poll = make_poll(self.other, question="Hangi renk kılıf?", options=("Mor", "Yeşil"))
        response = self.vote(other_poll.options.first(), poll=self.poll)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["ok"])
        self.assertFalse(Vote.objects.exists())

    def test_missing_or_garbage_option_rejected(self):
        url = reverse("polls:vote", args=[self.poll.pk])
        for payload in ({}, {"option": "abc"}, {"option": "999999"}):
            with self.subTest(payload=payload):
                self.assertEqual(self.client.post(url, payload, headers=FETCH).status_code, 400)

    def test_vote_requires_post(self):
        self.assertEqual(self.client.get(reverse("polls:vote", args=[self.poll.pk])).status_code, 405)

    def test_vote_on_missing_poll_404(self):
        self.assertEqual(self.client.post(reverse("polls:vote", args=[999999]), {"option": 1}).status_code, 404)

    def test_without_js_redirects_back_with_message(self):
        list_url = "http://testserver" + reverse("polls:list") + "?sirala=populer"
        response = self.vote(self.opt_a, fetch=False, referer=list_url)
        self.assertRedirects(response, f"{list_url}#poll-{self.poll.pk}", fetch_redirect_response=False)
        response = self.client.get(reverse("polls:list"))
        self.assertContains(response, "Oyun kaydedildi!")
        self.assertContains(response, "Senin seçimin")

    def test_without_js_unsafe_referer_goes_to_detail(self):
        response = self.vote(self.opt_a, fetch=False, referer="https://evil.example.com/")
        self.assertRedirects(response, reverse("polls:detail", args=[self.poll.pk]), fetch_redirect_response=False)

    def test_without_js_second_vote_informs(self):
        self.vote(self.opt_a, fetch=False)
        self.vote(self.opt_b, fetch=False)
        self.assertEqual(Vote.objects.count(), 1)
        response = self.client.get(reverse("polls:detail", args=[self.poll.pk]))
        self.assertContains(response, "Bu ankete zaten oy vermişsin.")

    def test_vote_remembered_after_reload(self):
        self.vote(self.opt_a)
        response = self.client.get(reverse("polls:list"))
        self.assertContains(response, "Senin seçimin")
        self.assertNotContains(response, 'class="vote-form"')

    def test_detail_variant_preserved_in_fetch_response(self):
        response = self.vote(self.opt_a, detail="1")
        self.assertIn("poll-question--lg", response.json()["html"])

    def test_race_condition_integrity_error_is_409(self):
        Vote.objects.create(poll=self.poll, option=self.opt_a, voter_token="00000000-0000-0000-0000-000000000001")
        with mock.patch("polls.views.Vote.objects.create", side_effect=IntegrityError):
            response = self.vote(self.opt_b)
        self.assertEqual(response.status_code, 409)


class VoteConstraintTests(BaseTestCase):
    def test_db_blocks_duplicate_browser_vote(self):
        token = "11111111-1111-1111-1111-111111111111"
        Vote.objects.create(poll=self.poll, option=self.opt_a, voter_token=token)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Vote.objects.create(poll=self.poll, option=self.opt_b, voter_token=token)

    def test_db_blocks_duplicate_user_vote(self):
        Vote.objects.create(poll=self.poll, option=self.opt_a, voter_token="11111111-1111-1111-1111-111111111111", user=self.other)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Vote.objects.create(poll=self.poll, option=self.opt_b, voter_token="22222222-2222-2222-2222-222222222222", user=self.other)

    def test_anonymous_votes_with_different_tokens_allowed(self):
        Vote.objects.create(poll=self.poll, option=self.opt_a, voter_token="11111111-1111-1111-1111-111111111111")
        Vote.objects.create(poll=self.poll, option=self.opt_b, voter_token="22222222-2222-2222-2222-222222222222")
        self.assertEqual(Vote.objects.count(), 2)


# --- Sonuçlar ----------------------------------------------------------------


class ResultsTests(BaseTestCase):
    def add_votes(self, option, count):
        for i in range(count):
            Vote.objects.create(poll=option.poll, option=option, voter_token=f"00000000-0000-0000-0000-{i + 1 + option.pk * 1000:012d}")

    def test_results_hidden_before_voting(self):
        self.add_votes(self.opt_a, 3)
        for url in (reverse("polls:list"), reverse("polls:detail", args=[self.poll.pk])):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, 'class="vote-form"')
                self.assertNotContains(response, "option--result")
                self.assertNotContains(response, "option__pct")
                self.assertNotContains(response, "--pct")
                self.assertContains(response, "3 oy")

    def test_results_hidden_for_author_until_they_vote(self):
        self.add_votes(self.opt_a, 2)
        self.client.force_login(self.author)
        self.assertNotContains(self.client.get(reverse("polls:list")), "option__pct")

    def test_percentages(self):
        self.add_votes(self.opt_a, 2)
        self.vote(self.opt_b)  # toplam 3 → %67 / %33
        response = self.client.get(reverse("polls:detail", args=[self.poll.pk]))
        self.assertContains(response, "--pct: 67%")
        self.assertContains(response, "--pct: 33%")
        self.assertContains(response, "%67")
        self.assertContains(response, "👑", count=1)

    def test_percent_helper_handles_zero(self):
        self.assertEqual(percent(0, 0), 0)
        self.assertEqual(percent(None, 0), 0)
        self.assertEqual(percent(1, 3), 33)
        self.assertEqual(percent(2, 3), 67)

    def test_helpers(self):
        self.assertIn(avatar_color("deniz"), range(5))
        self.assertEqual(avatar_color("Deniz"), avatar_color("deniz"))
        self.assertEqual(ago(timezone.now()), "az önce")
        self.assertTrue(ago(timezone.now() - timedelta(hours=3)).endswith("önce"))


# --- Anket oluşturma ---------------------------------------------------------


class PollCreateTests(BaseTestCase):
    url = reverse("polls:create")

    def setUp(self):
        self.client.force_login(self.author)

    def post(self, options, question="Hangi telefon kılıfını alsam?", description=""):
        return self.client.post(self.url, {"question": question, "description": description, "options": options})

    def test_visitor_redirected_to_login_with_notice(self):
        self.client.logout()
        response = self.client.get(self.url)
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={self.url}")
        response = self.client.get(response["Location"])
        self.assertContains(response, "Anket oluşturmak için giriş yapmalısın.")
        self.assertContains(response, f"{reverse('accounts:signup')}?next=/anket/yeni/")

    def test_page_renders_five_option_inputs(self):
        response = self.client.get(self.url)
        self.assertContains(response, 'name="options"', count=6)  # 5 alan + JS şablonu

    def test_valid_counts_succeed(self):
        for count in (2, 3, 5):
            with self.subTest(count=count):
                options = [f"Seçenek {i}" for i in range(count)]
                response = self.post(options)
                poll = Poll.objects.latest("created_at")
                self.assertRedirects(response, reverse("polls:detail", args=[poll.pk]))
                self.assertEqual(list(poll.options.values_list("text", "order")), [(o, i) for i, o in enumerate(options)])
                self.assertEqual(poll.author, self.author)

    def test_one_option_rejected(self):
        response = self.post(["Tek"])
        self.assertEqual(response.status_code, 200)
        self.assertIn("options", response.context["form"].errors)

    def test_six_options_rejected(self):
        response = self.post([f"S{i}" for i in range(6)])
        self.assertIn("options", response.context["form"].errors)

    def test_duplicate_options_rejected_case_and_space_insensitive(self):
        response = self.post(["Mor", "  mor "])
        self.assertIn("Aynı seçeneği iki kez yazmışsın.", response.context["form"].errors["options"])

    def test_blank_options_are_dropped(self):
        response = self.post(["", "Kırmızı", "   ", "Mavi", ""])
        poll = Poll.objects.latest("created_at")
        self.assertRedirects(response, reverse("polls:detail", args=[poll.pk]))
        self.assertEqual([o.text for o in poll.options.all()], ["Kırmızı", "Mavi"])

    def test_long_option_rejected(self):
        response = self.post(["a" * 81, "b"])
        self.assertIn("options", response.context["form"].errors)

    def test_question_and_description_validation(self):
        response = self.post(["A", "B"], question="Kısa")
        self.assertIn("question", response.context["form"].errors)
        response = self.post(["A", "B"], description="x" * 501)
        self.assertIn("description", response.context["form"].errors)

    def test_form_keeps_input_on_error(self):
        response = self.post(["Mor", "mor", "Yeşil"], question="Hangi renk kılıf alsam?")
        self.assertContains(response, 'value="Hangi renk kılıf alsam?"')
        self.assertContains(response, 'value="Yeşil"')
        self.assertFalse(Poll.objects.filter(question="Hangi renk kılıf alsam?").exists())

    def test_hourly_limit(self):
        for i in range(HOURLY_POLL_LIMIT - 1):  # setUpTestData'da 1 anket zaten var
            make_poll(self.author, question=f"Soru numarası {i}")
        response = self.post(["A", "B"])
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].non_field_errors())

        Poll.objects.filter(author=self.author).update(created_at=timezone.now() - timedelta(hours=2))
        response = self.post(["A", "B"])
        self.assertEqual(response.status_code, 302)

    def test_new_poll_appears_first_in_feed(self):
        self.post(["Evet", "Hayır"], question="En yeni soru bu mu?")
        polls = self.client.get(reverse("polls:list")).context["polls"]
        self.assertEqual(polls[0].question, "En yeni soru bu mu?")


# --- Akış ve detay -----------------------------------------------------------


class FeedTests(BaseTestCase):
    def test_empty_feed(self):
        Poll.objects.all().delete()
        response = self.client.get(reverse("polls:list"))
        self.assertContains(response, "Burası çok sessiz…")

    def test_popular_sorting(self):
        newer = make_poll(self.other, question="Daha yeni ama oysuz anket")
        Vote.objects.create(poll=self.poll, option=self.opt_a, voter_token="11111111-1111-1111-1111-111111111111")
        new_order = [p.pk for p in self.client.get(reverse("polls:list")).context["polls"]]
        popular = [p.pk for p in self.client.get(reverse("polls:list"), {"sirala": "populer"}).context["polls"]]
        self.assertEqual(new_order, [newer.pk, self.poll.pk])
        self.assertEqual(popular, [self.poll.pk, newer.pk])

    def test_invalid_sort_falls_back_to_new(self):
        response = self.client.get(reverse("polls:list"), {"sirala": "xyz"})
        self.assertEqual(response.context["sort"], "yeni")

    def test_pagination(self):
        for i in range(16):
            make_poll(self.other, question=f"Sayfalama sorusu {i}")
        page1 = self.client.get(reverse("polls:list"))
        self.assertEqual(len(page1.context["polls"]), 15)
        page2 = self.client.get(reverse("polls:list"), {"sayfa": 2})
        self.assertEqual(len(page2.context["polls"]), 2)
        self.assertEqual(self.client.get(reverse("polls:list"), {"sayfa": "abc"}).status_code, 200)

    def test_feed_query_count_is_constant(self):
        self.client.get(reverse("polls:list"))  # ziyaretçi çerezini al
        with self.assertNumQueries(4):
            self.client.get(reverse("polls:list"))
        for i in range(14):
            poll = make_poll(self.other, question=f"Performans sorusu {i}", options=("A", "B", "C"))
            Vote.objects.create(poll=poll, option=poll.options.first(), voter_token=f"00000000-0000-0000-0000-{i + 1:012d}")
        with self.assertNumQueries(4):
            self.client.get(reverse("polls:list"))
        with self.assertNumQueries(4):
            self.client.get(reverse("polls:list"), {"sirala": "populer"})

    def test_feed_does_not_leak_email(self):
        response = self.client.get(reverse("polls:list"))
        self.assertContains(response, "@deniz")
        self.assertNotContains(response, "deniz@example.com")


class DetailTests(BaseTestCase):
    def test_detail_page(self):
        response = self.client.get(reverse("polls:detail", args=[self.poll.pk]))
        self.assertContains(response, "← Tüm anketler")
        self.assertContains(response, '<meta property="og:title" content="Bu akşam ne yapsam?">', html=False)
        self.assertContains(response, "<title>Bu akşam ne yapsam? · Kararsızım</title>", html=False)
        self.assertContains(response, "poll-question--lg")

    def test_missing_poll_404(self):
        self.assertEqual(self.client.get(reverse("polls:detail", args=[999999])).status_code, 404)


# --- Faz 4: silme ------------------------------------------------------------


class DeleteTests(BaseTestCase):
    def url(self, poll=None):
        return reverse("polls:delete", args=[(poll or self.poll).pk])

    def test_owner_can_delete_and_is_redirected_to_profile(self):
        self.vote(self.opt_a)
        self.client.force_login(self.author)
        response = self.client.post(self.url(), follow=True)
        self.assertRedirects(response, reverse("accounts:profile", args=["deniz"]))
        self.assertContains(response, "Anketin silindi.")
        self.assertFalse(Poll.objects.filter(pk=self.poll.pk).exists())
        self.assertFalse(Option.objects.filter(poll_id=self.poll.pk).exists())
        self.assertFalse(Vote.objects.filter(poll_id=self.poll.pk).exists())

    def test_other_user_gets_404(self):
        self.client.force_login(self.other)
        response = self.client.post(self.url())
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Poll.objects.filter(pk=self.poll.pk).exists())

    def test_anonymous_is_sent_to_login(self):
        response = self.client.post(self.url())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith(reverse("accounts:login")))
        self.assertTrue(Poll.objects.filter(pk=self.poll.pk).exists())

    def test_get_not_allowed(self):
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(self.url()).status_code, 405)
        self.assertTrue(Poll.objects.filter(pk=self.poll.pk).exists())

    def test_missing_poll_404(self):
        self.client.force_login(self.author)
        self.assertEqual(self.client.post(reverse("polls:delete", args=[99999])).status_code, 404)

    def test_delete_button_only_for_owner(self):
        delete_url = self.url()
        self.assertNotContains(self.client.get(reverse("polls:list")), delete_url)
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse("polls:list")), delete_url)
        self.client.force_login(self.author)
        response = self.client.get(reverse("polls:list"))
        self.assertContains(response, delete_url)
        self.assertContains(response, "data-confirm=")

    def test_delete_button_survives_fetch_vote(self):
        self.client.force_login(self.author)
        response = self.vote(self.opt_a)
        self.assertIn(self.url(), response.json()["html"])
