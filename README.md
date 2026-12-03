# Kararsızım 🤔

> Karar veremedin mi? Sor, herkes oylasın.

Kullanıcıların kararsız kaldıkları konularda topluluğa danıştığı basit bir anket platformu.
Projenin tek kaynak belgesi: [docs/PLAN.md](docs/PLAN.md).

**Teknolojiler:** Python 3.13 · Django 5.2 · SQLite (yerel) / Supabase PostgreSQL (canlı) · sade HTML/CSS/JS · Vercel

## Yerelde kurulum (Windows / PowerShell)

```powershell
# 1. Sanal ortam (Python 3.13)
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Paketler
python -m pip install -r requirements.txt

# 3. Ortam değişkenleri
Copy-Item .env.example .env
# .env içindeki DJANGO_SECRET_KEY değerini değiştir. Rastgele bir anahtar için:
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"

# 4. Veritabanı (DATABASE_URL boşsa SQLite kullanılır)
python manage.py migrate
python manage.py createsuperuser   # admin paneli için (isteğe bağlı)

# 5. Çalıştır
python manage.py runserver
```

Site: <http://127.0.0.1:8000/> · Admin: <http://127.0.0.1:8000/admin/>

macOS / Linux'ta sanal ortamı `python3.13 -m venv .venv && source .venv/bin/activate` ile kur, `.env` dosyasını `cp .env.example .env` ile oluştur.

> Not: Bazı Windows makinelerinde Uygulama Denetimi `.venv\Scripts\django-admin.exe` gibi araçları engelleyebilir. O durumda `python -m django ...` ve `python manage.py ...` kullan.

## Testler

```powershell
python manage.py test
python manage.py check
```

## Klasör yapısı

```
config/      Django proje ayarları ve kök URL'ler
accounts/    Özel kullanıcı modeli, e-posta/kullanıcı adı ile giriş, kayıt/giriş/çıkış
polls/       Anketler, oylama ve ziyaretçi kimliği (VoterIdMiddleware)
templates/   Django şablonları (base, partials, sayfalar)
static/      main.css (tasarım sistemi), main.js
docs/        PLAN.md — proje planı
```
