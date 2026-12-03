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

## Canlıya alma (Supabase + Vercel)

Canlı ortam: **Supabase** (PostgreSQL, Frankfurt `eu-central-1`) + **Vercel** (Python runtime, `fra1`).

### Mimari notlar

- Django, Supabase'e kendi rolüyle (`django_app`) bağlanır. Tablolar bu rolün sahipliğindedir; Supabase'in Data API rolleri (`anon`, `authenticated`) tablolara erişemez.
- Tüm `public` tablolarında RLS açıktır (politika yok). Bir event trigger, ileride oluşturulacak tablolarda da RLS'i otomatik açar. Tablo sahibi RLS'ten etkilenmediği için Django normal çalışır.
- Supabase Auth/Storage/JS istemcisi kullanılmaz; kullanıcı yönetimi tamamen Django'dadır.

### Bağlantı dizeleri: hangisi nerede?

Sırlar repoda değil, yerelde **`.env.production`** dosyasındadır (gitignore'da). İçinde:

| Değişken | Ne için | Supabase modu |
|---|---|---|
| `DATABASE_URL` | Uygulama (Vercel) | **Transaction pooler**, port **6543** |
| `DATABASE_URL_MIGRATE` | Yerelden migration / `createsuperuser` | **Session pooler**, port **5432** |
| `DJANGO_SECRET_KEY` | Canlı Django anahtarı | – |

Kullanıcı adı formatı `django_app.<proje-ref>`, host `aws-0-eu-central-1.pooler.supabase.com`.

### Migration ve yönetim komutları (canlı veritabanı)

`manage_prod.py`, `.env.production`'ı yükleyip Session pooler ile çalışır. Model değiştiğinde:

```powershell
python manage.py makemigrations
python manage_prod.py migrate
```

Admin kullanıcısı oluşturmak için:

```powershell
python manage_prod.py createsuperuser
```

> Migration'lar Vercel build'inde **otomatik çalışmaz**; her model değişikliğinden sonra yukarıdaki komutu yerelden çalıştır.

### Vercel ortam değişkenleri

Vercel → Proje → Settings → Environment Variables (Production):

| Değişken | Değer |
|---|---|
| `DJANGO_SECRET_KEY` | `.env.production` içindeki değer |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_ALLOWED_HOSTS` | `.vercel.app` (+ varsa özel alan adı) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://<proje-adı>.vercel.app` (tam adres; joker kullanılmaz) |
| `DATABASE_URL` | `.env.production` içindeki **Transaction pooler** (6543) değeri |
| `DJANGO_ADMIN_URL` | `.env.production` içindeki değer (tahmin edilmesi zor admin yolu) |

Ortam değişkeni değiştirdikten sonra yeniden deploy etmek gerekir. `main` dalına her push otomatik deploy tetikler.

### Statik dosyalar

`STATIC_ROOT` tanımlı olduğu için Vercel build sırasında `collectstatic`'i kendisi çalıştırır ve dosyaları CDN'den sunar. Yerelde denemek için:

```powershell
python manage_prod.py collectstatic --noinput   # çıktı: staticfiles/ (gitignore'da)
```

## Güvenlik önlemleri

- **Kaba kuvvet koruması:** Aynı hesaba 15 dakikada 5, aynı IP'den 15 dakikada 20 başarısız girişten sonra giriş (admin dahil) geçici olarak kilitlenir. Aynı IP'den saatte en fazla 5 hesap açılabilir. Sayaçlar veritabanında (`accounts_authattempt`) IP/e-posta yerine özet (hash) olarak tutulur, 1 günden eski kayıtlar silinir.
- **Güvenlik başlıkları:** Content-Security-Policy (yalnızca kendi betikleri + Google Fonts), Permissions-Policy, `X-Frame-Options: DENY`, nosniff, Referrer-Policy.
- **Admin adresi:** Canlıda `/admin/` değil, `DJANGO_ADMIN_URL` ile verilen gizli yol kullanılır.
- **Bağımlılıklar:** `.github/dependabot.yml` haftalık güvenlik güncellemesi önerir.
- **Sırlar:** Hiçbir sır repoda tutulmaz; yalnızca yerel `.env` / `.env.production` ve Vercel ortam değişkenlerinde bulunur.

## Klasör yapısı

```
config/      Django proje ayarları ve kök URL'ler
accounts/    Özel kullanıcı modeli, e-posta/kullanıcı adı ile giriş, kayıt/giriş/çıkış
polls/       Anketler, oylama ve ziyaretçi kimliği (VoterIdMiddleware)
templates/   Django şablonları (base, partials, sayfalar)
static/      main.css (tasarım sistemi), main.js
docs/        PLAN.md — proje planı
```
