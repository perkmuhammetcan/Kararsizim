from django import forms
from django.contrib.auth.forms import AuthenticationForm, BaseUserCreationForm, UserChangeForm
from django.core.exceptions import ValidationError

from . import throttle
from .models import User

USERNAME_TAKEN = "Bu kullanıcı adı alınmış, başka bir tane dener misin?"
EMAIL_TAKEN = "Bu e-posta ile zaten bir hesap var. Giriş yapmayı dener misin?"


class CaseInsensitiveUniqueMixin:
    """Kullanıcı adı (harf duyarsız) ve e-posta benzersizliğini form seviyesinde kontrol eder."""

    def _others(self):
        qs = User.objects.all()
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        return qs

    def clean_username(self):
        username = self.cleaned_data.get("username", "").strip()
        if username and self._others().filter(username__iexact=username).exists():
            raise forms.ValidationError(USERNAME_TAKEN, code="username_taken")
        return username

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip().lower()
        if email and self._others().filter(email__iexact=email).exists():
            raise forms.ValidationError(EMAIL_TAKEN, code="email_taken")
        return email


class SignupForm(CaseInsensitiveUniqueMixin, BaseUserCreationForm):
    password1, password2 = BaseUserCreationForm.create_password_fields(
        label1="Parola", label2="Parola (tekrar)"
    )
    # Honeypot: insanlar görmez, botlar doldurur. Doluysa kayıt sessizce reddedilir.
    website = forms.CharField(required=False, label="Web siten")

    class Meta:
        model = User
        fields = ("username", "email")
        labels = {"username": "Kullanıcı adı", "email": "E-posta"}
        help_texts = {
            "username": "3–20 karakter; harf, rakam ve alt çizgi. Anketlerinde bu isim görünecek.",
            "email": "Kimseyle paylaşılmaz, sadece giriş için.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {"autocomplete": "username", "maxlength": 20, "autocapitalize": "none", "spellcheck": "false"}
        )
        self.fields["email"].widget.attrs.update({"autocomplete": "email"})
        self.fields["password1"].help_text = "En az 8 karakter; çok yaygın veya sadece rakamdan oluşan parolalar olmaz."
        self.fields["password2"].help_text = ""
        self.fields["website"].widget.attrs.update({"autocomplete": "off", "tabindex": "-1"})

    @property
    def is_bot(self) -> bool:
        return bool(self.cleaned_data.get("website"))


class LoginForm(AuthenticationForm):
    username = forms.CharField(
        label="E-posta veya kullanıcı adı",
        max_length=254,
        widget=forms.TextInput(
            attrs={"autofocus": True, "autocomplete": "username", "autocapitalize": "none", "spellcheck": "false"}
        ),
    )
    password = forms.CharField(
        label="Parola",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    error_messages = {
        "invalid_login": "Bilgiler eşleşmedi, tekrar dener misin?",
        "inactive": "Bu hesap aktif değil.",
        "throttled": "Çok fazla başarısız deneme oldu. Biraz bekleyip ({minutes} dk) tekrar dener misin?",
    }

    def clean(self):
        # Kilit varken genel "bilgiler eşleşmedi" yerine net bir mesaj göster.
        if throttle.login_locked(self.request, self.cleaned_data.get("username", "")):
            minutes = int(throttle.LOGIN_WINDOW.total_seconds() // 60)
            raise ValidationError(
                self.error_messages["throttled"].format(minutes=minutes), code="throttled"
            )
        return super().clean()


# --- Admin formları ---------------------------------------------------------


class AdminUserCreationForm(CaseInsensitiveUniqueMixin, BaseUserCreationForm):
    class Meta:
        model = User
        fields = ("username", "email")


class AdminUserChangeForm(CaseInsensitiveUniqueMixin, UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"
