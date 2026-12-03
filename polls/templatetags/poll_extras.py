from datetime import timedelta

from django import template
from django.utils import timezone
from django.utils.timesince import timesince

register = template.Library()

AVATAR_COLORS = 5


@register.filter
def avatar_color(username: str) -> int:
    """Kullanıcı adından deterministik renk indeksi (0–4) üretir."""
    return sum(username.lower().encode()) % AVATAR_COLORS


@register.filter
def initial(username: str) -> str:
    return username[:1].upper()


@register.simple_tag
def percent(count, total) -> int:
    """Yüzdeyi tam sayıya yuvarlar; toplam 0 ise 0 döner."""
    if not total:
        return 0
    return round((count or 0) * 100 / total)


@register.filter
def ago(value) -> str:
    """'3 saat önce' gibi kısa göreli zaman."""
    if not value:
        return ""
    if timezone.now() - value < timedelta(minutes=1):
        return "az önce"
    return f"{timesince(value, depth=1)} önce"
