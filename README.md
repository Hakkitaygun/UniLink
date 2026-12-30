# UniLink Backend

Üniversite öğrencilerinin proje, yarışma ve girişim ilanlarıyla ekip arkadaşı bulduğu platformun API'si.

Proje iki parçadan oluşuyor: **platformun kendisi** (ilan, başvuru, kontenjan) ve platformun arkasına
yazılan **davranış tabanlı uyarlanabilir güvenlik çerçevesi** — bitirme projesinin mühendislik katkısı bu
ikincisi. Çerçeve, kimlik doğrulaması geçen ama davranışı zararlı olan istekleri yakalamayı hedefliyor:
kural motoru ile makine öğrenmesi tabanlı anomali tespitini tek bir risk puanında birleştiriyor.

Java 25 · Spring Boot 4.1.1 · PostgreSQL 16 · Flyway · Python (FastAPI, scikit-learn)

---

## Çalıştırma

### Her şeyiyle birlikte

Gereken tek şey **Docker Desktop**.

```
docker compose --profile full up --build
```

İlk çalıştırma birkaç dakika sürer. Sonra:

| Ne | Adres |
|---|---|
| API | http://localhost:8080 |
| API dokümantasyonu (Swagger) | http://localhost:8080/swagger-ui.html |
| Giden e-postalar (Mailpit) | http://localhost:8025 |

- Durdurmak: `Ctrl+C`, sonra `docker compose --profile full down` (veriler kalır; silmek için sonuna `-v`).
- Backend kodu değişince `--build` ile yeniden çalıştır.
- Port çakışması varsa 8080, 8025, 1025, 5433 portlarının boş olduğundan emin ol.

ML servisi de bu komutla birlikte ayağa kalkar; ayrıca bir şey çalıştırmaya gerek yok.
Backend, ML sağlıklı olana kadar başlamaz — böylece "çalışıyor ama ML'siz" durumu sessizce oluşamaz.

Backend'i **IDE'den** çalıştırmak istersen profilsiz başlat:

```
docker compose up
```

Bu, veritabanını, Mailpit'i ve ML servisini ayağa kaldırır. ML'in portu dışarı açık olduğu için
IDE'deki backend varsayılan `app.security.ml.base-url` değeriyle (`http://127.0.0.1:8000`) ona ulaşır.

ML'in bağlandığını backend logundan doğrula:

```
ML servisi ayakta — http://ml:8000 (model: knn, eşik: 2.049)
  ML ekseni ip: ok, eşik 2.049
  ML ekseni user: ok, eşik 1.1107
```

Bunun yerine `ML servisi KAPALI` satırını görüyorsan sistem yalnızca kural motoruyla çalışıyordur.

> **Sürüm uyarısı:** Modeller scikit-learn 1.9.1 ile eğitildi ve `ml/requirements.txt` bu sürümü
> sabitler. Farklı bir sürümle açılırsa `InconsistentVersionWarning` verir ve sonuçlar sessizce
> kayabilir. Modelleri yeniden eğitirsen requirements dosyasını da güncelle.

---

## Güvenlik çerçevesi

Güvenlik, katmanların içine dağıtılmış bir kod değil; onları kesen ayrı bir katman. İstek zincirindeki sıra:

```
CORS → risk değerlendirmesi → kimlik doğrulama ve yetki → servis katmanı (sahiplik denetimi)
```

Risk filtresi anahtarı kendi içinde doğrular, yani doğrulanmamış bir kimliğe hiçbir noktada güvenilmez.
Her istek, yanıt üretildikten **sonra** `security_events` tablosuna bir olay olarak yazılır — kullanıcının
beklediği süreye hiçbir şey eklenmez.

### Kural motoru

Beş kural, kayan zaman pencereleri üzerinde sayar (`application.properties` ile ayarlanabilir):

| Kural | Eşik | Pencere | Puan |
|---|---|---|---|
| Başarısız giriş | 5 | 600 sn | +20 |
| Hesap kilitleme | 5 | 900 sn | +40 |
| Yüksek istek hızı | 100 | 10 sn | +20 |
| Kaynak yoklama | 5 | 60 sn | +30 |
| Yönetim ucu yoklaması | 3 | 600 sn | +40 |

Puanlar üç **kimlik kovasında** tutulur: `user:<uuid>`, `ip:<adres>`, `account:<e-posta özeti>`.
Yaptırım anında **tek bir kova okunur** — geçerli bir anahtar varsa kullanıcı, yoksa IP. Hesap kovası
yalnızca kilitleme içindir, karar üretmez. Böylece kampüs NAT'ı arkasındaki bir saldırgan IP'yi kritik
banda çıkarsa bile aynı adresten giren masum kullanıcı sisteme girebilir.

Puan son olaydan sonra 60 saniye sabit tutulur, ardından 10 dakikalık yarı ömürle üstel olarak azalır,
tavan 100'dür.

### Risk bantları

| Bant | Aralık | Yaptırım |
|---|---|---|
| LOW | 0–29 | Yok |
| MEDIUM | 30–59 | Dakikada 30 istek kotası |
| HIGH | 60–79 | Yazma işlemleri kısıtlanır |
| CRITICAL | 80+ | Erişim 15 dakika engellenir (HTTP 429 + `Retry-After`) |

Giriş uçlarında tam engel yerine kademeli yavaşlatma uygulanır (HIGH 2 sn, CRITICAL 5 sn).
`/api/auth/logout` ve `/api/auth/refresh` hiçbir bantta kapatılmaz.

### Makine öğrenmesi katmanı

Modelin girdisi tek bir istek değil, **bir kimliğin 60 saniyelik davranışı**. Her pencereden on öznitelik
çıkarılır (tanım: `ml/features.sql` — Java ve Python bu tanımı birebir uygular):

istek sayısı · farklı yol sayısı · 4xx hata oranı · 401 sayısı · 403 sayısı · 404 sayısı ·
başarısız giriş sayısı · farklı giriş kimliği sayısı · yazma oranı · yönetim yolu vuruşları

Aynı yöntem **iki kimlik ekseninde ayrı** eğitilir, çünkü ortak bir adresin arkasında onlarca kişi
olabildiği için IP ekseninde olağan sayılan hacim tek kullanıcı için anormaldir:

| Eksen | Model | Eşik |
|---|---|---|
| `ip` | `models/knn_ip.joblib` | 2,0490 |
| `user` | `models/knn_user.joblib` | 1,1107 |

Yöntem k en yakın komşu (k = 10); anomali ölçüsü, eğitim kümesindeki en yakın on komşuya olan
uzaklıkların ortalamasıdır. **Eğitim yalnızca normal veriyle yapılır** — saldırı verisi modele hiç
gösterilmez; model böylece bilinen saldırıları tanıyan bir sınıflandırıcı değil, normalden sapmayı ölçen
bir detektör olur. Eşik, doğrulama kümesindeki normal pencerelerin %99'luk dilimidir.

Ham uzaklık 0–1 aralığına ölçeklenir: `m = clip((d − τ) / s, 0, 1)`, `s = τ − d50`.

### Hibrit puan

```
risk = min(100, kural puanı + 40 × ml_skoru)
```

Katsayının 40 olması, tek bir dakikalık gözlemin hiçbir kural tetiklenmeden kullanıcıyı doğrudan kritik
banda taşımasını engeller. ML servisi erişilemezse (800 ms zaman aşımı) o turun katkısı sıfır sayılır ve
sistem yalnızca kural motoruyla çalışmaya devam eder.

### Ölçüm sonuçları

14 saldırı varyantı, 74.255 saldırı olayı, 248.139 normal olay üzerinde olay bazlı yakalama:

| Katman | Yakalama | Yanlış pozitif |
|---|---|---|
| Kural motoru | 0,385 | 0,000 |
| ML — IP ekseni | 0,887 | 0,017 |
| ML — kullanıcı ekseni | 0,725 | 0,003 |
| ML — iki eksen birlikte | 0,979 | 0,020 |
| **Hibrit** | **0,982** | **0,020** |

Kural motoru dört varyantta tamamen kör (yakalama 0,000) ve bu dört varyant tüm saldırı olaylarının
yaklaşık yarısını oluşturuyor — makine öğrenmesi katmanının varlık gerekçesi doğrudan bu.

---

## Uçlar

| Alan | Uçlar |
|---|---|
| Kimlik | `POST /api/auth/{register, login, refresh, logout, verify-email, resend-verification, forgot-password, reset-password}` |
| Profil | `GET/PUT /api/users/me` · `PUT /api/users/me/technologies` · `POST /api/users/me/password` |
| İlanlar | `GET/POST /api/postings` · `GET/PUT/DELETE /api/postings/{id}` · `GET /api/users/me/postings` (kendi ilanlarım) |
| Başvurular | `POST /api/postings/{postingId}/applications` · `GET /api/applications/mine` · `GET /api/postings/{postingId}/applications` · `POST /api/applications/{id}/{accept,reject,withdraw}` · `GET /api/applications/incoming/pending-count` |
| Kaydedilenler | `GET /api/saved-postings` · `PUT/DELETE /api/saved-postings/{postingId}` |
| Teknolojiler | `GET /api/technologies?query=spr` |
| Yönetim | `GET /api/admin/security/summary` · `GET /api/admin/security/risky-clients` (ADMIN rolü) |

Hepsi Swagger'da görünür; yeni uç eklendikçe sayfa kendiliğinden güncellenir.

---

## Kimlik doğrulama

`/api/auth/**` dışındaki **tüm uçlar** token ister:

```
Authorization: Bearer <accessToken>
```

1. `POST /api/auth/login` → `accessToken` (15 dk) ve `refreshToken` (7 gün) döner.
2. Bir istek **401** dönerse `POST /api/auth/refresh` ile `{ "refreshToken": "..." }` gönder, yeni token çifti gelir.
   Refresh token **tek kullanımlıktır**: her yenilemede gelen yenisini sakla, eskisi geçersiz olur.
3. Yenileme de 401 dönerse kullanıcıyı giriş sayfasına yönlendir.
4. Çıkışta `POST /api/auth/logout` ile `{ "refreshToken": "..." }` gönder ve token'ları sil.

Erişim anahtarı sunucuda saklanmaz. Yenileme anahtarı, e-posta doğrulama ve şifre sıfırlama token'ları
yalnızca SHA-256 özetiyle tutulur. Parolalar BCrypt ile saklanır.

### E-postadaki linkler (frontend sayfaları gerekli)

| Sayfa | Ne yapar |
|---|---|
| `/verify-email?token=...` | Açılınca token'ı `POST /api/auth/verify-email` ile `{ "token": "..." }` olarak gönderir; 204 = doğrulandı, 400 = geçersiz/süresi dolmuş |
| `/reset-password?token=...` | Yeni şifreyi alır, `POST /api/auth/reset-password` ile `{ "token": "...", "newPassword": "..." }` gönderir |

Akışlar:
- **Kayıt:** `POST /api/auth/register` (201) → mail gelir → kullanıcı linke tıklar → doğrulama → giriş yapabilir.
  Doğrulanmamış hesap girişte 403 alır; `POST /api/auth/resend-verification` ile yeniden mail istenir.
- **Şifremi unuttum:** `POST /api/auth/forgot-password` ile `{ "email": "..." }`. Hesap olsun olmasın her zaman 202 döner.
- Sadece `.edu.tr` e-postalar kayıt olabilir. Şifre 8–72 karakter.

---

## Hata biçimi

Tüm hatalar aynı JSON ile gelir:

```json
{
  "timestamp": "2026-10-17T11:00:00Z",
  "status": 400,
  "error": "Bad Request",
  "message": "Gönderilen bilgilerde hatalar var.",
  "path": "/api/users/me",
  "fieldErrors": { "githubUrl": "GitHub bağlantısı https://github.com/ ile başlamalıdır." }
}
```

`message` kullanıcıya gösterilebilir, Türkçedir. `fieldErrors` sadece form doğrulama hatalarında bulunur.

Güvenlik katmanının döndürdüğü özel durumlar:

| Durum | Anlamı |
|---|---|
| 429 + `Retry-After` | Risk bandı yaptırımı (kota, yavaşlatma veya engel) |
| 409 | Kontenjan dolu |
| 404 (403 yerine) | Sahiplik denetimi başarısız — kaynağın varlığı sızdırılmaz |

---

## Genel kurallar

- Tarihler ISO-8601 UTC (`2026-12-31T20:59:59Z`).
- Sayfa yüklenince kullanıcının profili: `GET /api/users/me`.
- Teknoloji önerileri: `GET /api/technologies?query=spr` (boşsa hepsi). Profile/ilana teknoloji **isimle**
  gönderilir, listede yoksa yenisi eklenir.
- CORS: `http://localhost:3000`, `http://localhost:5173` (`app.cors.allowed-origins`).

---

## Testler

```
./mvnw test
```

| Test | Kapsamı |
|---|---|
| `SchemaMigrationTest` | Flyway göçlerinin temiz veritabanında çalışması |
| `ApplicationQuotaConcurrencyTest` | Aynı role eşzamanlı başvuruda kontenjanın aşılmaması |
| `RiskBandTest` | Puan → bant eşlemesi |
| `RiskScoreStoreTest` | Puan birikimi, sabit tutma ve üstel sönüm |
| `LoginIdentifierTest` | Giriş kimliği özetleme |

Veritabanı gerektiren testler **Testcontainers** ile ayağa kalkar (`support/TestcontainersConfig`),
ayrı bir kurulum gerekmez — Docker açık olması yeterli.

Uçtan uca doğrulama hâlâ **elle** yapılıyor (Postman koleksiyonları) ve sürekli entegrasyon kurulu değil.

---

## `ml/` klasörü

| Dosya | Ne yapar |
|---|---|
| `generate_normal.py` | Sentetik normal trafik üretir (450 istemci, 24 saat, tohum 42) |
| `generate_attacks.py` | 14 varyantta saldırı trafiği üretir (363 saldırgan, tohum 7) |
| `features.sql` | On özniteliğin tek doğruluk kaynağı; Java ve Python aynı tanımı uygular |
| `build_features.py`, `build_features_user.py` | CSV olaylardan pencere bazlı öznitelik tablosu |
| `train_two_axes.py` | IP ve kullanıcı eksenlerinde kNN eğitimi, eşik kalibrasyonu |
| `compare_layers_v3.py` | Katmanların (kural / ML / hibrit) aynı veri üzerinde karşılaştırması |
| `ml_service.py` | FastAPI skorlama servisi |
| `models/` | Eğitilmiş modeller ve `model_meta_v3.json` |

Veri üretimi yeniden çalıştırılabilir:

```
python generate_normal.py --clients 450 --seed 42 --v3 --out data/v3/normal_events.csv
python generate_attacks.py --seed 7 --v3 --out data/v3/attack_events.csv
```

> `status_code = 429` olayları hiçbir özniteliğe girmez. Üretseydik model kendi yaptırımının izini
> öğrenirdi ve ölçüm dairesel olurdu.

---

## Bilinen sınırlamalar

1. **Eğitim ve ölçüm verisi üretilmiştir.** Gerçek kullanımda yakalama oranlarının düşmesi, yanlış
   pozitifin yükselmesi beklenir.
2. **Risk puanları uygulama belleğindedir.** Yeniden başlatma puanları ve etkin engelleri sıfırlar;
   birden fazla uygulama örneği ortak puan paylaşmaz.
3. **Karar üretimi hataya karşı açık uçludur.** Beklenmeyen bir hatada istek engellenmez — kullanılabilirlik
   korunur ama güvenlik katmanı sessizce devre dışı kalabilir.
4. **Giriş uçlarındaki yavaşlatma süreleri ölçülmemiştir.** 2 ve 5 saniye makul kabul edilerek seçildi.
5. **Kimlik doldurma çiftliği varyantı çözülmemiştir** (yakalama 0,614). Az sayıda denemeyi çok sayıda
   kimliğe yaydığı için iki eksende de normal görünüyor.
6. **Sürekli entegrasyon kurulu değildir** ve uçtan uca doğrulama elle yapılmaktadır.

## İkinci dönem planı

| Çalışma | Hedeflediği sınırlama |
|---|---|
| Risk puanlarının paylaşılan bir önbelleğe (Redis) taşınması | 2 |
| Testcontainers entegrasyon testleri + sürekli entegrasyon | 6 |
| IP ekseninde farklı kullanıcı sayısı özniteliği; gerekirse hesap bazlı üçüncü eksen | 5 |
| Yavaşlatma sürelerinin ölçüme dayalı ayarlanması | 4 |
| Hataya açık uçluluğun yapılandırılabilir hale getirilmesi ve ayrı alarm | 3 |
| Küçük ölçekli gerçek kullanıcı pilotu, gerçek trafikte yanlış pozitif ölçümü | 1 |

---

## Repoda ne nerede

| Yol | İçerik |
|---|---|
| `src/main/java/.../security/` | Güvenlik çerçevesi: filtreler, kural motoru, ML istemcisi, olay kaydı |
| `src/main/resources/db/migration/` | Flyway göçleri (V1 şema, V2 teknoloji tohumu, V3 güvenlik olayları) |
| `ml/` | Veri üretimi, eğitim, karşılaştırma, skorlama servisi |
| `FRONTEND_REHBERI.md` | Frontend geliştirici rehberi — ekranlar ve API sözleşmesi |
| `demo_seed.sql` | Demo verisi |
