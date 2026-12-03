from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import MinLengthValidator, RegexValidator
from django.db import models
from django.db.models.functions import Lower
from django.urls import reverse

RESERVED_USERNAMES = frozenset(
    {"admin", "kararsizim", "anket", "giris", "kayit", "cikis", "u", "static", "api", "root", "destek"}
)


def validate_not_reserved(value: str) -> None:
    if value.lower() in RESERVED_USERNAMES:
        raise ValidationError("Bu kullanıcı adı kullanılamaz, başka bir tane dener misin?", code="reserved")


username_validators = [
    MinLengthValidator(3, message="Kullanıcı adı en az 3 karakter olmalı."),
    RegexValidator(
        r"^[a-zA-Z0-9_]+$",
        message="Sadece harf, rakam ve alt çizgi kullanabilirsin.",
        code="invalid_username",
    ),
    validate_not_reserved,
]


class User(AbstractUser):
    """E-posta ile giriş yapan, kullanıcı adı herkese açık görünen kullanıcı."""

    username = models.CharField(
        "kullanıcı adı",
        max_length=20,
        validators=username_validators,
        help_text="3–20 karakter; harf, rakam ve alt çizgi.",
    )
    email = models.EmailField("e-posta", unique=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        verbose_name = "kullanıcı"
        verbose_name_plural = "kullanıcılar"
        constraints = [
            models.UniqueConstraint(
                Lower("username"),
                name="unique_username_case_insensitive",
                violation_error_message="Bu kullanıcı adı alınmış.",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.email:
            self.email = self.email.strip().lower()

    def __str__(self) -> str:
        return f"@{self.username}"

    def get_absolute_url(self) -> str:
        return reverse("accounts:profile", kwargs={"username": self.username})


class AuthAttempt(models.Model):
    """Giriş/kayıt denemelerinin sayacı (kaba kuvvet ve toplu kayıt koruması).

    Anahtar, IP adresi veya giriş tanımlayıcısının SHA-256 özetidir; ham IP/e-posta saklanmaz.
    """

    class Kind(models.TextChoices):
        LOGIN_FAIL_ID = "login_id", "Başarısız giriş (tanımlayıcı)"
        LOGIN_FAIL_IP = "login_ip", "Başarısız giriş (IP)"
        SIGNUP_IP = "signup_ip", "Kayıt (IP)"

    kind = models.CharField(max_length=16, choices=Kind.choices)
    key = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        indexes = [models.Index(fields=["kind", "key", "created_at"], name="authattempt_lookup")]

    def __str__(self) -> str:
        return f"{self.kind} @ {self.created_at:%Y-%m-%d %H:%M}"
