# Kararsızım — Proje Planı ve Claude Code Rehberi

> Bu dosya projenin tek kaynak belgesidir. Repoda `docs/PLAN.md` yolunda durur.
> Claude Code her fazda önce bu dosyayı okur, **yalnızca istenen fazı** uygular ve faz bitince durur.

---

## 1. Proje Özeti

**Kararsızım**, kullanıcıların kararsız kaldıkları konularda topluluğa danışmasını sağlayan basit bir anket platformudur.

- Kullanıcı bir soru sorar (ör. *"Bu akşam sinemaya mı gitsem, restorana mı?"*) ve **en az 2, en fazla 5** seçenek ekler.
- Platformdaki **her anket herkese açıktır**; takip, arkadaşlık, kişiselleştirilmiş akış **yoktur**.
- **Üye olmayanlar** anketleri görüntüleyebilir ve **oy verebilir**.
- **Anket oluşturmak için üyelik zorunludur.**
- Kayıt: **e-posta + parola + kullanıcı adı**. Anketlerde **yalnızca kullanıcı adı** görünür; e-posta hiçbir yerde herkese açık gösterilmez.

**Slogan önerisi:** *"Karar veremedin mi? Sor, herkes oylasın."*

**İlk hedef:** Çalışan, canlıda (Vercel) yayında bir **prototip**. Karmaşık teknolojilerden kaçınılır; sonraki adımlar faz faz eklenir.

---

## 2. Teknoloji Yığını

| Katman | Seçim | Not |
|---|---|---|
| Dil | Python 3.13 | `.python-version` dosyasıyla sabitlenir |
| Framework | Django 5.2 (LTS) | `Django>=5.2,<6.0` |
| Veritabanı (canlı) | Supabase (PostgreSQL) | Django doğrudan Postgres'e bağlanır; Supabase JS/Auth **kullanılmaz** |
| Veritabanı (yerel) | SQLite | `DATABASE_URL` tanımlı değilse otomatik devreye girer |
| Postgres sürücüsü | `psycopg[binary]` (v3) | |
| Ayar yönetimi | `dj-database-url`, `python-dotenv` | |
| Frontend | Django şablonları + sade HTML / CSS / JavaScript | Framework yok, build adımı yok, aynı repo |
| Deploy | Vercel (Python runtime, Django sıfır-konfigürasyon desteği) | Vercel `manage.py`'yi algılar, `STATIC_ROOT` varsa `collectstatic`'i kendisi çalıştırır |

**`requirements.txt` (bu kadar, fazlası eklenmez):**
```
Django>=5.2,<6.0
psycopg[binary]>=3.2
dj-database-url>=2.2
python-dotenv>=1.0
```

> Kural: Bu listeye yeni bir paket eklemek gerekirse Claude Code önce **gerekçesiyle birlikte sorar**, kendiliğinden eklemez.

---

## 3. Kapsam

### Prototipte VAR
- Kayıt ol / giriş yap / çıkış yap (giriş: e-posta **veya** kullanıcı adı + parola)
- Anket oluşturma (soru, opsiyonel açıklama, 2–5 seçenek)
- Ana sayfada tüm anketlerin akışı (Yeni / Popüler sıralaması, sayfalama)
- Akıştaki kartlar üzerinden ve detay sayfasından doğrudan oy verme
- Üye olmayan kullanıcıların oy verebilmesi (çerez tabanlı ziyaretçi kimliği)
- Oy verdikten sonra sonuçların yüzde çubuklarıyla gösterilmesi
- Herkese açık kullanıcı profili (`/u/<kullanici_adi>/`): o kişinin anketleri
- Kendi anketini silme
- Anket linkini kopyalama (paylaş)
- Django admin paneli

### Prototipte YOK (bilinçli olarak dışarıda)
Takip sistemi, yorumlar, beğeniler, bildirimler, e-posta doğrulama, şifre sıfırlama, görsel yükleme, anket bitiş süresi, kategoriler/etiketler, arama, oy değiştirme, karanlık mod, sosyal giriş. (Bkz. §12 Gelecek Fazlar)

---

## 4. Kullanıcı Rolleri ve Kurallar

| Eylem | Ziyaretçi (üye değil) | Üye |
|---|---|---|
| Anketleri görme | ✅ | ✅ |
| Oy verme | ✅ (anket başına 1) | ✅ (anket başına 1) |
| Sonuçları görme | Oy verdikten sonra | Oy verdikten sonra |
| Anket oluşturma | ❌ → giriş sayfasına yönlendirilir | ✅ |
| Anket silme | ❌ | Yalnızca kendi anketi |
| Profil görme | ✅ | ✅ |

**İş kuralları:**
1. Bir ziyaretçi/üye bir ankette **yalnızca bir kez** oy verebilir; oy **değiştirilemez** (prototip).
2. Sonuçlar oy verilmeden **gizlidir** (önyargıyı önlemek için). Bu kural anket sahibi için de geçerlidir.
3. Kullanıcı kendi anketine oy verebilir.
4. Seçenekler bir anket içinde birbirinin aynısı olamaz (büyük/küçük harf ve baştaki/sondaki boşluklar yok sayılarak).
5. Anket oluşturulduktan sonra **düzenlenemez** (oylar başladıktan sonra seçeneklerin değişmesi adaletsiz olur); sadece silinebilir.
6. E-posta adresi hiçbir şablonda, JSON yanıtında veya profil sayfasında gösterilmez (admin paneli hariç).

---

## 5. Veri Modeli

### 5.1 `accounts.User` (özel kullanıcı modeli — **projenin en başında** kurulmalı)
`AbstractUser`'dan türetilir.

| Alan | Tip | Kural |
|---|---|---|
| `email` | EmailField | `unique=True`, kaydederken küçük harfe çevrilir |
| `username` | CharField(20) | 3–20 karakter, regex `^[a-zA-Z0-9_]+$`, **büyük/küçük harf duyarsız benzersiz** (`UniqueConstraint(Lower("username"))`) |
| `date_joined` | (AbstractUser'dan) | Profilde "Katılım: Aralık 2026" gibi gösterilir |

- `USERNAME_FIELD = "email"`, `REQUIRED_FIELDS = ["username"]`
- `first_name` / `last_name` kullanılmaz (formlarda yok).
- Rezerve kullanıcı adları reddedilir: `admin, kararsizim, anket, giris, kayit, cikis, u, static, api, root, destek`.
- `settings.AUTH_USER_MODEL = "accounts.User"`

**Kimlik doğrulama backend'i:** `accounts/backends.py` içinde, giriş alanına yazılan değer `@` içeriyorsa e-posta, içermiyorsa kullanıcı adı (harf duyarsız) olarak arayan küçük bir `ModelBackend` alt sınıfı.

### 5.2 `polls.Poll`
| Alan | Tip | Kural |
|---|---|---|
| `author` | FK → User | `on_delete=CASCADE`, `related_name="polls"` |
| `question` | CharField(200) | zorunlu, min 5 karakter |
| `description` | TextField | opsiyonel, max 500 karakter |
| `created_at` | DateTimeField | `auto_now_add=True`, index'li |

`Meta.ordering = ["-created_at"]`

### 5.3 `polls.Option`
| Alan | Tip | Kural |
|---|---|---|
| `poll` | FK → Poll | `on_delete=CASCADE`, `related_name="options"` |
| `text` | CharField(80) | zorunlu |
| `order` | PositiveSmallIntegerField | 0–4, renk eşlemesi için kullanılır |

`Meta.ordering = ["order"]`, `UniqueConstraint(poll, order)`

### 5.4 `polls.Vote`
| Alan | Tip | Kural |
|---|---|---|
| `poll` | FK → Poll | `on_delete=CASCADE`, `related_name="votes"` |
| `option` | FK → Option | `on_delete=CASCADE`, `related_name="votes"` |
| `voter_token` | UUIDField | **zorunlu**, ziyaretçi çerezinden gelir |
| `user` | FK → User | `null=True`, giriş yapmış kullanıcıda dolu |
| `created_at` | DateTimeField | `auto_now_add=True` |

**Kısıtlar:**
- `UniqueConstraint(fields=["poll", "voter_token"], name="one_vote_per_browser")`
- `UniqueConstraint(fields=["poll", "user"], condition=Q(user__isnull=False), name="one_vote_per_user")`
- View tarafında `option.poll_id == poll.id` kontrolü yapılır.

### 5.5 Ziyaretçi kimliği (oy tekrarını önleme)
- `polls/middleware.py` içinde `VoterIdMiddleware`: her istekte `kararsizim_vid` çerezini okur; yoksa `uuid4()` üretir.
- Değer `request.voter_id` olarak view'lara verilir; yanıtta çerez yoksa set edilir.
- Çerez ayarları: `max_age=365 gün`, `httponly=True`, `samesite="Lax"`, `secure=not DEBUG`.
- Oy kaydında **hem** `voter_token` **hem** (varsa) `user` yazılır. "Zaten oy verdi mi?" kontrolü: `voter_token` eşleşmesi **VEYA** (`user` giriş yapmışsa) `user` eşleşmesi.
- Bilinen sınır (prototip için kabul edilir): Çerezi silen veya farklı tarayıcı kullanan bir ziyaretçi tekrar oy verebilir. Ciddi kötüye kullanım önlemleri ileriki fazlara bırakılır.

---

## 6. Sayfalar ve URL'ler

URL'ler Türkçe, kod (model, değişken, fonksiyon adları) İngilizce olacak.

| URL | View | Erişim | Açıklama |
|---|---|---|---|
| `/` | `poll_list` | herkes | Akış. `?sirala=yeni` (varsayılan) veya `?sirala=populer`, `?sayfa=N`, sayfa başına 15 anket |
| `/anket/yeni/` | `poll_create` | üye | Anket oluşturma formu |
| `/anket/<int:pk>/` | `poll_detail` | herkes | Tek anket (paylaşılabilir link) |
| `/anket/<int:pk>/oy/` | `poll_vote` | herkes, **POST** | Oy verme |
| `/anket/<int:pk>/sil/` | `poll_delete` | sahibi, **POST** | Silme |
| `/u/<str:username>/` | `profile` | herkes | Kullanıcının herkese açık profili ve anketleri |
| `/kayit/` | `signup` | ziyaretçi | Kayıt formu |
| `/giris/` | `login` | ziyaretçi | Giriş formu (`next` parametresi desteklenir) |
| `/cikis/` | `logout` | üye, **POST** | Çıkış |
| `/admin/` | Django admin | superuser | Canlıda yol `DJANGO_ADMIN_URL` ile gizlenir (bkz. §11.3) |

- `LOGIN_URL = "accounts:login"`, `LOGIN_REDIRECT_URL = "polls:list"`
- Üye olmayan biri "Anket oluştur"a tıklarsa: `/giris/?next=/anket/yeni/` sayfasına yönlendirilir ve üstte *"Anket oluşturmak için giriş yapmalısın. Hesabın yok mu? Kayıt ol"* mesajı görünür.
- Kayıt başarılı olunca kullanıcı otomatik giriş yapar ve `next` varsa oraya, yoksa `/anket/yeni/` sayfasına gider.
- **Popüler** sıralaması (prototip): toplam oy sayısına göre azalan, eşitlikte en yeni önce.

### 6.1 Oy verme akışı
1. Kart üzerinde seçenekler, her biri bir `<form method="post">` içindeki buton olarak render edilir (**JS kapalıyken de çalışır**).
2. JS açıksa `main.js` submit'i yakalar, `fetch` ile POST atar (`X-Requested-With: fetch` başlığı + CSRF token).
3. Sunucu oyu `transaction.atomic()` içinde kaydeder; `IntegrityError` yakalanırsa "zaten oy verdin" kabul edilir.
4. Fetch isteğine yanıt: `{"ok": true, "html": "<güncellenmiş kart HTML'i>"}`. Kart HTML'i, sayfadaki ile **aynı partial şablondan** (`polls/_poll_card.html`) `render_to_string` ile üretilir — böylece görünüm mantığı tek yerde kalır.
   - Zaten oy verilmişse: HTTP 409 + aynı formatta `html` (sonuçlarla birlikte).
   - Geçersiz seçenek: HTTP 400 + `{"ok": false, "error": "..."}`.
5. JS kartın `outerHTML`'ini değiştirir; sonuç çubukları 0'dan hedef yüzdeye animasyonla dolar.
6. JS kapalıysa: normal POST → `messages` ile bilgi → geldiği sayfaya (`HTTP_REFERER` güvenliyse, değilse detay sayfasına) redirect.

### 6.2 Sorgu performansı (N+1 olmamalı)
Akış ve profil sayfalarında:
```python
Poll.objects.select_related("author")
    .annotate(total_votes=Count("votes"))
    .prefetch_related(Prefetch("options", queryset=Option.objects.annotate(vote_count=Count("votes")).order_by("order")))
```
Mevcut ziyaretçinin o sayfadaki anketlerden hangilerine oy verdiği **tek bir sorguyla** çekilir (`{poll_id: option_id}` sözlüğü) ve şablona verilir.

---

## 7. Formlar ve Doğrulama

### Kayıt formu
- Alanlar: **Kullanıcı adı**, **E-posta**, **Parola**, **Parola (tekrar)**
- Kullanıcı adı ipucu: *"3–20 karakter; harf, rakam ve alt çizgi. Anketlerinde bu isim görünecek."*
- E-posta ipucu: *"Kimseyle paylaşılmaz, sadece giriş için."*
- Django'nun varsayılan parola doğrulayıcıları aktif (min 8 karakter vb.); `LANGUAGE_CODE="tr"` olduğu için hata mesajları Türkçe gelir.
- Görünmez **honeypot** alanı (ör. `website`); doluysa kayıt sessizce reddedilir.

### Giriş formu
- Alanlar: **E-posta veya kullanıcı adı**, **Parola**
- Hatalı girişte genel mesaj: *"Bilgiler eşleşmedi, tekrar dener misin?"* (hangi alanın yanlış olduğu söylenmez)

### Anket oluşturma formu
- **Soru** (zorunlu, 5–200 karakter, canlı karakter sayacı)
- **Açıklama** (opsiyonel, max 500 karakter, sayaçlı)
- **Seçenekler**: sayfa 2 boş seçenek alanıyla açılır. "+ Seçenek ekle" butonu 5'e kadar alan ekler (5'te gizlenir); 2'den fazla alan varken her alanın yanında "×" kaldır butonu görünür.
- Seçenek alanları aynı isimle gönderilir: `name="options"` → sunucuda `request.POST.getlist("options")`.
- **Sunucu tarafı doğrulama (JS'ye güvenilmez):** boşluklar kırpılır, boş olanlar atılır; kalan sayı 2–5 arası olmalı; her biri max 80 karakter; tekrar eden seçenek olmamalı (`casefold()` ile karşılaştırma).
- Hata durumunda form, kullanıcının yazdıklarıyla birlikte geri gelir.
- Basit kötüye kullanım sınırı: bir kullanıcı **son 1 saatte en fazla 10 anket** oluşturabilir (veritabanından sayılarak; serverless ortamda bellek içi cache güvenilmez).
- Kaydetme `transaction.atomic()` içinde: önce `Poll`, sonra `Option`'lar (`bulk_create`).

---

## 8. Arayüz ve Tasarım Sistemi

### 8.1 Hedef his
Gençlere hitap eden, **açık zeminli**, **canlı renklerin yumuşak tonlarıyla** boyanmış, **temiz** ve **eğlenceli** bir arayüz. Kalabalık değil; bol boşluk, büyük yuvarlak köşeler, renkli ama yorucu olmayan yüzeyler. Mobil öncelikli.

### 8.2 Renk paleti (CSS değişkenleri — `static/css/main.css` başında)
```css
:root {
  --bg: #FFF9F2;          /* sıcak krem zemin */
  --surface: #FFFFFF;     /* kart yüzeyi */
  --ink: #1E1B2E;         /* ana metin (koyu mor-lacivert) */
  --muted: #6B6880;       /* ikincil metin */
  --line: #EEE7F7;        /* ince kenarlıklar */

  --purple: #7C3AED;      /* ana marka rengi */
  --pink:   #FF4F8B;
  --orange: #FF8A3D;
  --teal:   #12C2A9;
  --blue:   #3B82F6;
  --yellow: #FFC93C;      /* sadece vurgu/rozet; metin rengi olarak kullanılmaz */

  --grad-primary: linear-gradient(135deg, var(--purple), var(--pink));
  --radius: 20px;
  --radius-pill: 999px;
  --shadow: 0 6px 24px rgba(124, 58, 237, .08);
  --shadow-hover: 0 10px 32px rgba(124, 58, 237, .16);
}
```

**Seçenek renkleri:** Her anketteki seçenekler `order` değerine göre sabit renk alır:
`0 → --purple`, `1 → --pink`, `2 → --orange`, `3 → --teal`, `4 → --blue`.
Şablonda `class="option opt-{{ option.order }}"` verilir; CSS'te her sınıf `--c` değişkenini set eder. Tonlu zemin: `background: color-mix(in srgb, var(--c) 12%, white);` kenarlık: `color-mix(in srgb, var(--c) 35%, white)`.

### 8.3 Tipografi
- Başlıklar: **Bricolage Grotesque** (700–800)
- Gövde: **Plus Jakarta Sans** (400/500/600/700)
- Google Fonts'tan `<link>` ile, `display=swap`. Türkçe karakterlerin (ğ, ü, ş, ı, İ, ö, ç) doğru göründüğü kontrol edilmeli.
- Temel font boyutu 16px; anket sorusu kartta ~1.25rem, detay sayfasında ~1.75rem.

### 8.4 Bileşenler
- **Header:** solda logo (🤔 + "Kararsızım" kelime logosu, "ı" harfi mor), sağda gradient "＋ Anket oluştur" butonu. Ziyaretçide "Giriş yap" (metin link) ve "Kayıt ol" (çerçeveli buton); üyede `@kullanici_adi` (profil linki) ve "Çıkış". Mobilde sade kalır, gerekirse kullanıcı linkleri tek satıra sıkışır.
- **Arka plan dekoru:** sayfanın köşelerinde sabit, bulanık (blur ~80px), düşük opaklıklı mor/pembe/turkuaz renk lekeleri (`position: fixed`, `pointer-events: none`, `z-index: -1`).
- **Anket kartı (`_poll_card.html`):**
  - Üst satır: renkli yuvarlak avatar (kullanıcı adının baş harfi; renk kullanıcı adından deterministik seçilir) + `@kullanici_adi` (profil linki) + "· 3 saat önce" (`timesince` + "önce").
  - Soru (kalın, büyük), varsa açıklama (muted).
  - **Oy verilmemişse:** seçenekler tam genişlikte, tonlu, hap şeklinde butonlar; hover'da hafif yukarı kalkma ve renk koyulaşması.
  - **Oy verilmişse:** her seçenek bir sonuç çubuğu: tonlu zemin üzerinde seçeneğin renginde dolan bar, sağda `%42`, seçilen seçenekte "✓ Senin seçimin" rozeti, önde olan seçenekte 👑.
  - Alt satır: "🗳️ 23 oy" · "🔗 Paylaş" (linki kopyalar, "Link kopyalandı!" toast'u) · (sahibiyse) "Sil".
  - Kart: beyaz, `--radius`, `--shadow`, ince `--line` kenarlık.
- **Sekmeler (Yeni / Popüler):** hap şeklinde iki buton; aktif olan gradient dolgulu.
- **Butonlar:** birincil = gradient + beyaz metin + pill; ikincil = beyaz zemin + mor kenarlık.
- **Form alanları:** büyük (min 48px yükseklik), yuvarlak (14px), odaklanınca mor halka (`outline` veya `box-shadow`).
- **Mesajlar (Django messages):** sağ altta (mobilde altta ortalı) beliren, 4 sn sonra kaybolan toast'lar; başarı = turkuaz ton, hata = pembe ton.
- **Boş durumlar:** büyük emoji + kısa metin + aksiyon. Ör. akış boşsa: *"🦗 Burası çok sessiz… İlk soruyu sen sor!"* + "Anket oluştur" butonu.
- **404 sayfası:** *"🤷 Bu sayfayı bulamadık. Belki o da kararsızdı."* + Ana sayfa butonu.

### 8.5 Erişilebilirlik ve detaylar
- Tüm etkileşimli öğeler klavye ile kullanılabilir, `:focus-visible` stili belirgin.
- Metin/zemin kontrastı en az WCAG AA (metin her zaman `--ink` veya `--muted`; renkli zeminler tonlu/açık).
- `prefers-reduced-motion` aktifse animasyonlar kapatılır.
- Dokunma hedefleri min 44×44px.
- İçerik genişliği masaüstünde max ~680px (tek kolon akış), ortalı.
- `<html lang="tr">`, sayfa başlıkları anlamlı (`<title>Bu akşam ne yapsam? · Kararsızım</title>`).
- Paylaşım için temel Open Graph etiketleri (`og:title` = anket sorusu, `og:description`).

### 8.6 Akış sayfası kaba yerleşim (mobil)
```
┌───────────────────────────────┐
│ 🤔 Kararsızım     [＋ Anket]  │
├───────────────────────────────┤
│ Karar veremedin mi?           │
│ Sor, herkes oylasın.          │
│ ( Yeni )( Popüler )           │
├───────────────────────────────┤
│ ● @deniz · 2 saat önce        │
│ Bu akşam sinema mı restoran mı│
│ [ 🟣 Sinema               ]   │
│ [ 🩷 Restoran             ]   │
│ 🗳️ 12 oy        🔗 Paylaş     │
├───────────────────────────────┤
│ ● @ali_k · 5 saat önce        │
│ Hangi renk telefon kılıfı?    │
│ ▓▓▓▓▓▓▓▓░░ Mor   ✓   %64 👑   │
│ ▓▓▓░░░░░░░ Yeşil       %36    │
│ 🗳️ 25 oy        🔗 Paylaş     │
└───────────────────────────────┘
```

---

## 9. JavaScript (`static/js/main.js`)

Tek dosya, framework yok, `<script src defer>` ile yüklenir. Sayfa JS olmadan da çalışır (progressive enhancement).

1. **Oy verme:** `.vote-form` submit'lerini event delegation ile yakala → `fetch` POST (CSRF token'ı formdaki gizli inputtan) → yanıttaki `html` ile kartı değiştir → çubukları animasyonla doldur. İstek sırasında butonları devre dışı bırak; hata olursa toast göster.
2. **Anket oluşturma formu:** seçenek ekle/kaldır (min 2, max 5), karakter sayaçları, boş seçenekleri gönderimden önce uyar.
3. **Paylaş:** `navigator.clipboard.writeText(mutlakURL)` → "Link kopyalandı!" toast'u. Mobilde `navigator.share` varsa onu kullan.
4. **Silme onayı:** silme formunda `confirm("Bu anketi silmek istediğine emin misin? Geri alınamaz.")` (prototip için yeterli).
5. **Toast'lar:** Django messages'ı ve JS kaynaklı mesajları aynı toast bileşeniyle göster, otomatik kapat.

---

## 10. Klasör Yapısı

```
kararsizim/
├── docs/PLAN.md
├── README.md
├── manage.py
├── requirements.txt
├── .python-version          # 3.13
├── .env.example
├── .gitignore               # .env, db.sqlite3, staticfiles/, __pycache__/, .venv/
├── vercel.json              # (Faz 3) sadece bölge ayarı
├── config/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── accounts/
│   ├── models.py  forms.py  views.py  urls.py  admin.py  backends.py
│   └── tests.py
├── polls/
│   ├── models.py  forms.py  views.py  urls.py  admin.py  middleware.py
│   ├── templatetags/poll_extras.py   # gerekirse (avatar rengi, yüzde vb.)
│   └── tests.py
├── templates/
│   ├── base.html
│   ├── 404.html
│   ├── partials/ (_header.html, _messages.html, _empty_state.html)
│   ├── accounts/ (signup.html, login.html, profile.html)
│   └── polls/ (poll_list.html, poll_detail.html, poll_create.html, _poll_card.html)
└── static/
    ├── css/main.css
    ├── js/main.js
    └── img/favicon.svg
```

---

## 11. Ayarlar ve Ortam Değişkenleri

### 11.1 `.env.example`
```
DJANGO_SECRET_KEY=degistir-beni
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DJANGO_CSRF_TRUSTED_ORIGINS=
# Boş bırakılırsa yerelde SQLite kullanılır
DATABASE_URL=
```

### 11.2 `settings.py` ana noktalar
- `.env` dosyası `python-dotenv` ile yüklenir.
- `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` ortam değişkenlerinden okunur. `DEBUG` varsayılanı **False**.
- `LANGUAGE_CODE = "tr"`, `TIME_ZONE = "Europe/Istanbul"`, `USE_I18N = True`, `USE_TZ = True`
- `TEMPLATES["DIRS"] = [BASE_DIR / "templates"]`
- `STATIC_URL = "/static/"`, `STATICFILES_DIRS = [BASE_DIR / "static"]`, `STATIC_ROOT = BASE_DIR / "staticfiles"` (Vercel `STATIC_ROOT`'u görünce `collectstatic`'i kendisi çalıştırır ve dosyaları CDN'den sunar)
- `WSGI_APPLICATION = "config.wsgi.application"` (ASGI ayarı **tanımlanmaz**; Vercel ikisi birden varsa ASGI'yi seçer, biz WSGI ile kalıyoruz)
- `MIDDLEWARE` içine `polls.middleware.VoterIdMiddleware` (SessionMiddleware ve AuthenticationMiddleware'den sonra)
- `AUTHENTICATION_BACKENDS = ["accounts.backends.EmailOrUsernameBackend"]`

**Veritabanı:**
```python
import dj_database_url

# dj_database_url.config() "DATABASE_URL=" (tanımlı ama boş) durumunda boş sözlük döndürür;
# bu yüzden boş değer de SQLite'a düşecek şekilde parse() kullanılır.
DATABASES = {
    "default": dj_database_url.parse(
        os.environ.get("DATABASE_URL", "").strip() or f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=0,          # serverless: bağlantıyı istekler arası tutma
    )
}
if DATABASES["default"]["ENGINE"] == "django.db.backends.postgresql":
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True   # Supabase transaction pooler için şart
    DATABASES["default"].setdefault("OPTIONS", {})
    DATABASES["default"]["OPTIONS"].update({
        "sslmode": "require",
        "prepare_threshold": None,   # transaction modunda prepared statement desteklenmez
    })
```

**Canlı ortam güvenliği (`DEBUG=False` iken):**
```python
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
```

### 11.3 Vercel ortam değişkenleri (Faz 3)
| Değişken | Değer |
|---|---|
| `DJANGO_SECRET_KEY` | Yeni, uzun, rastgele bir anahtar |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_ALLOWED_HOSTS` | `.vercel.app` (+ varsa özel alan adı) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://<proje-adı>.vercel.app` (tam adres; joker `*.vercel.app` kullanılmaz) |
| `DATABASE_URL` | Supabase **Transaction pooler** bağlantı dizesi (port **6543**) |
| `DJANGO_ADMIN_URL` | Tahmin edilmesi zor admin yolu, ör. `yonetim-<rastgele>/` (boşsa `admin/`) |

### 11.4 Supabase notları
- Supabase'in sadece **Postgres veritabanı** kullanılır; Supabase Auth, Storage ve JS istemcisi kullanılmaz. Kullanıcı yönetimi tamamen Django'dadır.
- Bağlantı dizesi Supabase panelinde **Connect** butonundan alınır:
  - **Uygulama (Vercel) için:** *Transaction pooler* — `...pooler.supabase.com:6543/postgres` (serverless fonksiyonlar için önerilen mod, IPv4 uyumlu).
  - **Migration için (yerelden çalıştırılır):** *Session pooler* — aynı host, port **5432**.
- Migration'lar Vercel build'inde **otomatik çalışmaz**. Her model değişikliğinden sonra yerelden:
  ```bash
  DATABASE_URL="<session-pooler-url>" python manage.py migrate
  ```
- Supabase, `public` şemasındaki tabloları otomatik bir REST API (Data API) ile dışarı açar. Django tabloları da `public` şemasında olacağı için, deploy sonrası **Supabase panelinden Data API'yi kapat** veya tüm tablolarda **RLS'i aç** (politika eklemeden). Django tablo sahibi `postgres` rolüyle bağlandığı için bu Django'yu etkilemez ama dışarıdan anonim erişimi kapatır.
- Supabase projesi ve Vercel fonksiyonları **aynı bölgeye yakın** olmalı (ör. Supabase: *Central EU (Frankfurt)*, Vercel: `fra1`). Gecikmeyi ciddi azaltır.

---

## 12. Fazlar

Her faz sonunda: uygulama çalışır durumda olmalı, testler geçmeli, değişiklikler commit'lenmeli (`git commit -m "Faz N: ..."`). Claude Code bir faz bitmeden sonrakine geçmez.

---

### FAZ 0 — Hazırlık (senin yapacakların, kod yok)
- [ ] Bilgisayarda Python 3.13 ve Git kurulu olsun.
- [ ] Boş bir `kararsizim` klasörü oluştur, içine bu dosyayı `docs/PLAN.md` olarak koy, `git init` yap.
- [ ] GitHub'da boş bir repo aç (Faz 3'te Vercel'e bağlanacak).
- [ ] Supabase hesabı aç, **Frankfurt** bölgesinde yeni proje oluştur, veritabanı parolasını güvenli bir yere kaydet. (Faz 3'e kadar kullanılmayacak.)
- [ ] Vercel hesabı aç (GitHub ile giriş yapmak işi kolaylaştırır).

---

### FAZ 1 — Proje İskeleti, Tasarım Sistemi ve Kullanıcı Sistemi

**Hedef:** Yerelde (SQLite) çalışan, tasarım dilini taşıyan, kayıt/giriş/çıkış yapılabilen bir Django projesi.

**Görevler:**
1. Sanal ortam, `requirements.txt`, `.python-version`, `.gitignore`, `.env.example`, `README.md` (kurulum adımlarıyla).
2. `config` adlı Django projesi; `accounts` ve `polls` uygulamaları (polls bu fazda boş kalabilir).
3. §11.2'deki ayarların tamamı (veritabanı bloğu dahil; yerelde SQLite'a düşmeli).
4. **Özel kullanıcı modeli** (§5.1) — ilk `migrate`'ten **önce** kurulmalı. E-posta/kullanıcı adı ile giriş backend'i. Admin kaydı (`UserAdmin` özelleştirilmiş).
5. Kayıt, giriş, çıkış view'ları ve şablonları (§7). Kayıt sonrası otomatik giriş.
6. `base.html`, header, toast mesajları, arka plan dekoru, 404 sayfası.
7. `main.css`: §8'deki tüm CSS değişkenleri, tipografi, butonlar, form alanları, kart, toast, boş durum stilleri. `main.js`: toast mantığı.
8. Geçici bir ana sayfa (`/`): boş durum bileşeniyle *"Yakında burada anketler olacak"*.
9. Testler: kayıt (geçerli/geçersiz kullanıcı adı, harf duyarsız tekrar kullanıcı adı, tekrar e-posta), e-posta ile giriş, kullanıcı adı ile giriş, çıkış.

**Kabul kriterleri:**
- `python manage.py runserver` ile site açılıyor; renkler, fontlar ve kart stilleri §8'e uygun.
- Kayıt olunabiliyor, `Deniz` varken `deniz` kullanıcı adı reddediliyor.
- Hem e-posta hem kullanıcı adı ile giriş yapılabiliyor.
- Header'da giriş durumuna göre doğru linkler görünüyor; e-posta hiçbir yerde görünmüyor.
- `python manage.py test` başarılı.

---

### FAZ 2 — Anketler ve Oylama (çekirdek özellik)

**Hedef:** Anket oluşturma, akış, detay sayfası ve ziyaretçi dahil herkesin oy verebilmesi.

**Görevler:**
1. `Poll`, `Option`, `Vote` modelleri ve kısıtları (§5.2–5.4), migration'lar, admin kayıtları (Poll admin'inde Option'lar inline).
2. `VoterIdMiddleware` (§5.5).
3. Anket oluşturma sayfası ve formu (§7), saatlik limit dahil. Ziyaretçi erişimi giriş sayfasına `next` ile yönlenmeli ve bilgilendirme mesajı göstermeli.
4. `_poll_card.html` partial'ı: oy verilmemiş / oy verilmiş iki hali (§8.4).
5. Akış sayfası (§6): Yeni/Popüler sekmeleri, sayfalama (15'er), boş durum, N+1'siz sorgular (§6.2).
6. Detay sayfası: büyük kart + "← Tüm anketler" linki + OG etiketleri.
7. Oy verme endpoint'i ve akışı (§6.1) — hem JS'li (fetch + JSON `html`) hem JS'siz (form POST + redirect).
8. `main.js`: oy verme, seçenek ekle/kaldır, karakter sayaçları, paylaş butonu.
9. Testler:
   - Ziyaretçi oy verebiliyor; aynı çerezle ikinci oy reddediliyor (409).
   - Üye oy verebiliyor; aynı kullanıcı farklı çerezle tekrar oy veremiyor.
   - Başka anketin seçeneğiyle oy verilemiyor (400).
   - Anket oluşturma: 1 seçenek → hata, 6 seçenek → hata, tekrar eden seçenek → hata, 2–5 geçerli seçenek → başarılı.
   - Ziyaretçi `/anket/yeni/`'ye girince giriş sayfasına yönleniyor.
   - Sonuçlar oy verilmeden HTML'de yer almıyor; yüzdeler doğru hesaplanıyor (toplam 0 iken bölme hatası yok).
   - Akış sayfası sabit sayıda sorguyla render oluyor (`assertNumQueries`).

**Kabul kriterleri:**
- Üye 2–5 seçenekli anket oluşturabiliyor ve anket akışın en üstünde görünüyor.
- Gizli sekmede (üye değilken) akıştaki karttan tek tıkla oy verilebiliyor, sayfa yenilenmeden sonuç çubukları animasyonla görünüyor.
- Sayfa yenilendiğinde oy hatırlanıyor, sonuçlar görünmeye devam ediyor.
- JS kapatıldığında da oy verme ve anket oluşturma çalışıyor.
- Mobil genişlikte (375px) her şey düzgün.
- Tüm testler geçiyor.

---

### FAZ 3 — Supabase + Vercel ile Canlıya Alma (prototip yayında)

**Hedef:** Prototipin Supabase veritabanıyla Vercel'de çalışması.

**Görevler (Claude Code):**
1. Ayarların canlı ortama hazır olduğunu doğrula (§11.2 güvenlik bloğu, `DEBUG=False` varsayılanı, `STATIC_ROOT`).
2. `vercel.json` oluştur — sadece bölge:
   ```json
   { "regions": ["fra1"] }
   ```
3. `python manage.py check --deploy` çalıştır, çıkan uyarıları değerlendir/düzelt.
4. `README.md`'ye "Canlıya alma" bölümü ekle: aşağıdaki adımlar + migration komutu.
5. `DEBUG=False` ile yerelde bir kez `collectstatic` çalıştırıp statik dosyaların toplandığını doğrula (çıktı klasörü `.gitignore`'da).

**Görevler (sen, Claude Code'un rehberliğinde):**
1. Supabase → **Connect** → *Session pooler* URL'si ile yerelden `migrate` çalıştır, ardından `createsuperuser`.
2. GitHub'a push et, Vercel'de **Add New Project** → repoyu seç. (Vercel `manage.py`'yi görüp Django olarak algılar.)
3. Vercel proje ayarlarına §11.3'teki ortam değişkenlerini ekle (`DATABASE_URL` = *Transaction pooler*, port 6543).
4. Deploy et. İlk deploy sonrası gerçek alan adını `DJANGO_CSRF_TRUSTED_ORIGINS`'e yazıp yeniden deploy et.
5. Supabase panelinde Data API'yi kapat veya tablolarda RLS'i aç (§11.4).

**Kabul kriterleri:**
- `https://<proje>.vercel.app` açılıyor, CSS/JS/fontlar yükleniyor, admin paneli stilli.
- Canlıda kayıt, giriş, anket oluşturma ve (gizli sekmede) ziyaretçi olarak oy verme çalışıyor.
- Veriler Supabase tablolarında görünüyor.
- CSRF hatası yok, çerezler `Secure`.

---

### FAZ 4 — Profil, Silme ve Cilalama

**Hedef:** Prototipi "kullanılabilir ürün" hissine yaklaştırmak.

**Görevler:**
1. Profil sayfası `/u/<username>/` (harf duyarsız eşleşme): büyük avatar, `@kullanici_adi`, katılım tarihi ("Aralık 2026"), anket sayısı, toplam aldığı oy, anketlerinin listesi (aynı kart, sayfalı). E-posta **gösterilmez**. Olmayan kullanıcıda 404.
2. Anket silme (sadece sahibi, POST, onay penceresi), silince profile yönlendirme + toast.
3. Kartta sahibine özel "Sil" aksiyonu.
4. Mikro etkileşimler: oy sonrası küçük bir "pop" animasyonu, öndeki seçenekte 👑, buton basılma efekti. `prefers-reduced-motion`'a saygı.
5. Favicon (SVG, 🤔 temalı basit bir ikon), `<title>` ve OG etiketlerinin tüm sayfalarda düzgünlüğü.
6. Erişilebilirlik turu: klavye ile tüm akış, focus stilleri, form hata mesajlarının `aria-describedby` ile bağlanması, kontrast kontrolü.
7. Boş durum ve hata metinlerinin gözden geçirilmesi (samimi, kısa, Türkçe).
8. Testler: profil sayfası e-posta içermiyor; başkasının anketini silme 403/404; sahibi silebiliyor.

**Kabul kriterleri:**
- Kartlardaki kullanıcı adına tıklayınca profil açılıyor.
- Kullanıcı kendi anketini silebiliyor, başkasınınkini silemiyor.
- Lighthouse (mobil) erişilebilirlik skoru ≥ 90.
- Canlıya yeniden deploy edildi ve çalışıyor.

---

### Gelecek Fazlar (prototip sonrası fikir havuzu — şimdilik yapılmayacak)
- **Faz 5 — Hesap işlemleri:** şifre sıfırlama ve e-posta doğrulama (e-posta servisi gerekir, ör. Resend), hesap silme.
- **Faz 6 — Anket zenginleştirme:** bitiş süresi (1 saat / 1 gün / 1 hafta), anket sahibinin "Kararımı verdim ✅" işaretlemesi, kategoriler/etiketler, arama.
- **Faz 7 — Topluluk güvenliği:** anket şikâyet etme, basit küfür filtresi, IP/çerez tabanlı daha güçlü oy kötüye kullanım önlemleri, rate limiting (ör. Upstash Redis).
- **Faz 8 — Etkileşim:** oy değiştirme, "rastgele anket" butonu, paylaşım için dinamik OG görseli, karanlık mod.

---

## 13. Claude Code Çalışma Kuralları

1. Her oturumda önce `docs/PLAN.md`'yi oku. **Sadece istenen fazı** uygula; kapsam dışı özellik ekleme.
2. Plan ile çelişen veya belirsiz bir durum olursa **varsayım yapmadan önce sor**; küçük ve geri alınabilir kararlarda makul varsayımı yap ve faz sonu özetinde belirt.
3. Kod (model, değişken, fonksiyon, dosya adları) **İngilizce**; arayüz metinleri, URL'ler ve kullanıcıya dönük mesajlar **Türkçe**. Arayüz metinlerinde samimi, "sen" dili kullan.
4. §2'deki paket listesinin dışına çıkma; gerekirse gerekçesiyle sor.
5. Frontend: framework, CSS kütüphanesi (Tailwind, Bootstrap vb.) veya build aracı **yok**. Tek `main.css`, tek `main.js`.
6. Her form sunucu tarafında doğrulanır; JS sadece deneyimi iyileştirir.
7. Sırlar (`SECRET_KEY`, veritabanı parolası) asla koda veya commit'e girmez; `.env` her zaman `.gitignore`'da.
8. Her faz sonunda: `python manage.py test` çalıştır, `python manage.py check` temiz olsun, kabul kriterlerini tek tek kontrol et, ardından kısa bir özet ver: ne yapıldı, hangi varsayımlar yapıldı, kullanıcının elle yapması gereken bir şey var mı.
9. Faz bitince değişiklikleri `Faz N: <kısa açıklama>` mesajıyla commit'le. (Push'u kullanıcı yapar.)

---

## 14. Claude Code'a Yapıştırılacak Promptlar

> Her fazı **yeni bir Claude Code oturumunda** veya bir önceki faz tamamen bittikten sonra başlat.

### Faz 1 promptu
```
docs/PLAN.md dosyasını baştan sona dikkatlice oku. Bu, "Kararsızım" adlı Django projesinin tek kaynak belgesi.

Şimdi SADECE "FAZ 1 — Proje İskeleti, Tasarım Sistemi ve Kullanıcı Sistemi" bölümünü uygula.
- §5.1'deki özel kullanıcı modelini ilk migrate'ten önce kur.
- §8'deki tasarım sistemini (renkler, fontlar, bileşenler) main.css'te eksiksiz kur; sonraki fazlar bunun üzerine inşa edilecek.
- §11.2'deki ayarları uygula; DATABASE_URL yoksa SQLite kullanılmalı.
- §13'teki çalışma kurallarına uy.

Bitince testleri çalıştır, Faz 1 kabul kriterlerini tek tek kontrol et, "Faz 1: ..." mesajıyla commit'le ve bana kısa bir özet ver. Faz 2'ye geçme.
```

### Faz 2 promptu
```
docs/PLAN.md dosyasını tekrar oku. Faz 1 tamamlandı.

Şimdi SADECE "FAZ 2 — Anketler ve Oylama" bölümünü uygula.
Özellikle dikkat et:
- §5.5 ziyaretçi kimliği ve §5.4'teki veritabanı kısıtları (oy tekrarını DB seviyesinde engelle).
- §6.1 oy akışı: kart HTML'i tek bir partial'dan (_poll_card.html) üretilmeli; fetch yanıtı bu partial'ın render edilmiş halini döndürmeli. JS kapalıyken de her şey çalışmalı.
- §6.2 sorgu performansı (N+1 olmasın, assertNumQueries ile test et).
- §7 anket formu doğrulaması tamamen sunucu tarafında yapılmalı.
- §8.2 seçenek renkleri ve §8.4 kart tasarımı.

Bitince testleri çalıştır, kabul kriterlerini kontrol et, "Faz 2: ..." ile commit'le ve özet ver. Faz 3'e geçme.
```

### Faz 3 promptu
```
docs/PLAN.md dosyasını tekrar oku. Faz 1 ve 2 tamamlandı.

Şimdi "FAZ 3 — Supabase + Vercel ile Canlıya Alma" bölümünü uygula.
- "Görevler (Claude Code)" kısmını sen yap.
- "Görevler (sen ...)" kısmı benim yapacağım adımlar: bunları README.md'ye adım adım, kopyala-yapıştır komutlarıyla yaz ve bana da sırayla anlat. Supabase'den hangi bağlantı dizesini (Session pooler mı, Transaction pooler mı) nerede kullanacağımı açıkça belirt.
- Ben adımları yaparken bir hata alırsam (ör. bağlantı, CSRF, statik dosya) birlikte çözeceğiz.

Kod değişikliklerini "Faz 3: ..." ile commit'le.
```

### Faz 4 promptu
```
docs/PLAN.md dosyasını tekrar oku. Faz 1–3 tamamlandı ve uygulama Vercel'de canlı.

Şimdi SADECE "FAZ 4 — Profil, Silme ve Cilalama" bölümünü uygula.
Model değişikliği gerekirse migration'ı oluştur ve Supabase'e nasıl uygulayacağımı (Session pooler URL'si ile migrate) bana hatırlat.

Bitince testleri çalıştır, kabul kriterlerini kontrol et, "Faz 4: ..." ile commit'le ve özet ver.
```

### Hata ayıklama / küçük değişiklik için genel prompt
```
docs/PLAN.md'yi oku. Şu sorunu/değişikliği ele al: <açıklama>.
Plandaki kurallara (§13) uy, kapsamı genişletme. Değişiklik planı etkiliyorsa docs/PLAN.md'yi de güncelle.
```
