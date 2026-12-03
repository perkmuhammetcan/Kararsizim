from datetime import timedelta

from django import forms
from django.utils import timezone

from .models import MAX_OPTIONS, MIN_OPTIONS, Poll

OPTION_MAX_LENGTH = 80
HOURLY_POLL_LIMIT = 10


class PollForm(forms.Form):
    question = forms.CharField(
        label="Soru",
        min_length=5,
        max_length=200,
        error_messages={
            "required": "Bir soru yazmalısın.",
            "min_length": "Soru en az %(limit_value)d karakter olmalı.",
            "max_length": "Soru en fazla %(limit_value)d karakter olabilir.",
        },
        widget=forms.TextInput(attrs={"placeholder": "Bu akşam sinemaya mı gitsem, restorana mı?", "autofocus": True}),
    )
    description = forms.CharField(
        label="Açıklama",
        required=False,
        max_length=500,
        error_messages={"max_length": "Açıklama en fazla %(limit_value)d karakter olabilir."},
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "İstersen biraz detay ver (isteğe bağlı)"}),
    )
    # Seçenekler aynı isimle (name="options") birden fazla input olarak gelir; değerleri __init__'te
    # getlist ile okunur. Bu alan yalnızca hataları "options" anahtarına bağlamak için var.
    options = forms.Field(required=False, label="Seçenekler")

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.option_values: list[str] = [""] * MIN_OPTIONS
        self.cleaned_options: list[str] = []
        if self.is_bound:
            self.option_values = [value.strip() for value in self.data.getlist("options")][:MAX_OPTIONS + 5]

    def clean(self):
        cleaned = super().clean()

        options = [value for value in self.option_values if value]
        errors = []
        if len(options) < MIN_OPTIONS:
            errors.append(f"En az {MIN_OPTIONS} seçenek yazmalısın.")
        elif len(options) > MAX_OPTIONS:
            errors.append(f"En fazla {MAX_OPTIONS} seçenek ekleyebilirsin.")
        if any(len(option) > OPTION_MAX_LENGTH for option in options):
            errors.append(f"Her seçenek en fazla {OPTION_MAX_LENGTH} karakter olabilir.")
        folded = [option.casefold() for option in options]
        if len(set(folded)) != len(folded):
            errors.append("Aynı seçeneği iki kez yazmışsın.")

        if errors:
            self.add_error("options", errors)
        else:
            self.cleaned_options = options

        if self.user is not None:
            since = timezone.now() - timedelta(hours=1)
            if Poll.objects.filter(author=self.user, created_at__gte=since).count() >= HOURLY_POLL_LIMIT:
                self.add_error(
                    None,
                    forms.ValidationError(
                        "Son bir saatte çok fazla anket oluşturdun. Biraz mola verip tekrar dener misin? ☕",
                        code="rate_limited",
                    ),
                )
        return cleaned

    @property
    def option_rows(self) -> list[str]:
        """Şablonda gösterilecek seçenek alanları: her zaman 5 (JS boş fazlalıkları kaldırır)."""
        rows = list(self.option_values[:MAX_OPTIONS])
        while len(rows) < MAX_OPTIONS:
            rows.append("")
        return rows
