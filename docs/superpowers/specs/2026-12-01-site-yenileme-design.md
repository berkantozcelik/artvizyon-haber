# Artvizyon Haber — Site Yenileme Tasarımı

Tarih: 2026-12-01 · Durum: onay bekliyor

## Amaç ve neden

Artvizyon Haber (Gzt. Sami Özçelik) Artvin'in yerel haber sitesi. Şu anki görünüm "blog sayfası" gibi duruyor;
hedef, profesyonel bir yerel gazete görünümü: Artvin'i andıran renkler, şık ve okunaklı, mobilde rahat.
Ayrıca Sami Bey reklam toplayacak: reklamları kolayca yayına alabilmek ve fiyat listesiyle satabilmek gerekiyor.
Kod sahibinin kendi deyişiyle "messy"; yeniden düzenleme serbest.

## Hedefler

1. **Yeni tema**: profesyonel gazete düzeni, Artvin paleti, mobil öncelikli.
2. **Hata düzeltmeleri** (aşağıdaki liste).
3. **Reklam yönetimi**: panelden eklenen, tarihe göre kendiliğinden açılıp kapanan, gösterim/tıklama sayan reklamlar.
4. **Reklam tarifesi sayfası**: konum × boyut × süre fiyat tablosu, yazdırılabilir (PDF olarak kaydedilebilir).
5. **Editör paneli**: Sami Bey'in haber girmesini hızlandırmak; taslak/yayın ayrımı.
6. **Hatasız, kolay arayüz** (kullanıcının açık isteği): her sayfa için otomatik testler; her sayfa
   masaüstü ve mobilde tarayıcıda kontrol edilir; okur ve editör için az tıklamalı, açık akışlar.
7. **Bakım**: gereksiz paketlerin atılması (PythonAnywhere'deki 1,2 GB'ın ana sebebi), güvenlik ayarları.

## Hedef olmayanlar

- Facebook → site otomasyonu (sonraki iş; bu tasarım sadece onun için gereken "taslak" durumunu hazırlar).
- Veritabanı değişimi (SQLite kalır), barındırma değişimi (PythonAnywhere kalır).
- Mevcut içeriğin (haberler, yazarlar, şiirler, galeriler, tarihi yerler) silinmesi veya taşınması.

## Kesinlikle olmaması gerekenler

- Mevcut haber linkleri (`/haber/<id>/` vb.) kırılmamalı: Google'daki ve Facebook'ta paylaşılmış linkler çalışmaya devam etmeli.
- AdSense doğrulaması (ads.txt, robots.txt, AdSense script'i) bozulmamalı.
- Sami Bey'in alıştığı panel adresi ve giriş akışı habersizce değişmemeli.

## Yaklaşımlar

- **A — Mevcut Django projesinde şablonları baştan yazmak (seçilen).** Modeller ve veriler kalır, tüm şablonlar tek
  bir tasarım sistemine göre yeniden yazılır, view'lar temizlenir. Veri kaybı yok, linkler korunur.
- B — WordPress gibi hazır bir sisteme geçmek: içerik taşıma, link kırılması ve yeni barındırma gerektirir; elenmiştir.
- C — Sadece CSS ile renk değiştirmek: dağınık şablon yapısı ve satır içi stiller yüzünden "profesyonel" hedefini tutturamaz; elenmiştir.

## Tasarım

### Görsel dil (benim kararım)
- **Renkler** — Artvin'den:
  - Orman yeşili `#1F4D3A` (ana renk: üst şerit, başlık vurguları)
  - Çoruh turkuazı `#0E7C86` (linkler, ikincil vurgu)
  - Kaçkar kayası `#2B3440` (metin, alt bilgi)
  - Kağıt beyazı `#F7F5F0` (zemin), saf beyaz kartlar
  - Son dakika kırmızısı `#C62828` (sadece son dakika ve canlı)
- **Yazı tipleri**: başlıklar serif (Source Serif 4), metin sans (Inter). Türkçe karakter desteği tam.
- **Düzen**: ince üst şerit (tarih, hava, sosyal medya) → logo + arama → yapışkan kategori menüsü
  (mobilde hamburger, yatay taşma yok) → son dakika şeridi. Anasayfa: büyük manşet + yan manşetler,
  "Son Haberler" ızgarası, köşe yazarları şeridi, kategori blokları, galeri/şiir/rehber blokları.
- Haber detay: geniş okunaklı metin sütunu, paylaş butonları, ilgili haberler, yan sütun.
- Satır içi `<style>` blokları tek `site.css` dosyasında toplanır; Bootstrap 5 ızgara için kalır.

### Hata düzeltmeleri
- Yayından kaldırılmış haber/köşe yazısı/şiir linkle açılmasın (editör hariç).
- Girişsiz yorum denemesi hata vermesin (`login` → `account_login`).
- İsimsiz yorum: ad soyad boşsa kullanıcı adı yazılsın.
- Şiir yorumları kaydedilsin.
- Arama: haber + köşe yazısı + şiir, sayfalama.
- Mobil menü taşması, büyük başlık alanı.
- Tekrarlanan URL'ler (`ckeditor/` iki kez, `haberler.urls`), ölü `context_processors.py`.
- Ayarlar: gizli anahtar ve ALLOWED_HOSTS ortam değişkeninden, HTTPS/güvenli çerez ayarları.
- `requirements.txt` sadece gerçekten kullanılan paketler.
- (Sunucu tarafı, kod dışı) `artvizyonhaber.com` www'suz adres için sertifika/yönlendirme; panel şifresinin değişmesi.

### Reklam sistemi
- Yeni model **Reklam**: ad, reklamveren, görsel (masaüstü), görsel (mobil, isteğe bağlı), link, konum,
  başlangıç, bitiş, aktif, gösterim sayısı, tıklama sayısı, not.
- Konumlar: üst banner (970×90 / mobil 320×100), manşet altı (728×90), haber arası (yerel kart, 300×250),
  haber içi (728×90 / 300×250), yan sütun (300×250 ve 300×600), mobil alt sabit şerit (320×50).
- Aynı konumda birden fazla reklam varsa sırayla döner. Reklam yoksa AdSense ya da hiçbir şey gösterilir.
- Tıklama `/r/<id>/` üzerinden sayılıp yönlendirilir; gösterim sayımı hafif tutulur.
- Panelde: bitmek üzere olan reklamlar uyarısı, reklam başına gösterim/tıklama raporu.

### Reklam tarifesi
- `/reklam/` sayfası: konum × süre (1 hafta, 1 ay, 3 ay, 6 ay) fiyat tablosu, boyutlar, örnek yerleşim çizimi,
  iletişim. Yazdırma için ayrı düzen.
- Fiyatlar panelden düzenlenebilir (model **ReklamTarifesi**), böylece Sami Bey rakamları kendisi değiştirebilir.
- İlk rakamlar: sitenin trafiği (PythonAnywhere erişim kayıtları) ve Türkiye'deki benzer yerel haber
  sitelerinin güncel tarifelerine göre benim önerim. Son karar Sami Bey'in.

### Editör paneli
- Jazzmin kalır, yeni renklerle uyumlu hale gelir.
- Haber formu sadeleşir: en sık kullanılan alanlar üstte (başlık, özet, resim, içerik, kategori, ilçe),
  seyrek olanlar katlanır bölümde.
- Haber durumu: Taslak / Yayında (mevcut `aktif_mi` alanı üzerinden) + "sitede önizle" linki.
- Panel anasayfası: bugünün haberleri, onay bekleyen yorumlar, bitmek üzere olan reklamlar.

## Kısıtlar
- PythonAnywhere (muhtemelen ücretsiz/başlangıç planı): disk kotası, sadece izinli dış adreslere erişim.
- Django 5.2, SQLite, mevcut migration geçmişi korunur.
- Yayına alma: yerelde test → git → PythonAnywhere'de çekme, migrate, collectstatic, yeniden yükleme.

## Kurucuya bırakılanlar
- Bileşenlerin tam ölçüleri, ikonlar, boş durum metinleri.
- Satır içi stillerin hangi sınıflara dönüşeceği.
