# Site Yenileme Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Artvizyon Haber'i profesyonel bir yerel gazete görünümüne taşımak, hataları düzeltmek, reklam yönetimi + tarife eklemek, editör panelini sadeleştirmek.

**Architecture:** Mevcut Django projesi korunur (modeller, veriler, URL'ler). Şablonlar tek tasarım sistemine (`static/css/site.css` + `templates/partials/`) göre yeniden yazılır. Reklamlar yeni `Reklam` / `ReklamTarifesi` modelleri, bir template tag (`{% reklam 'konum' %}`) ve `/r/<id>/` tıklama yönlendirmesiyle çalışır.

**Tech Stack:** Django 5.2, SQLite, Bootstrap 5.3 (sadece ızgara + bileşenler), Jazzmin, django-imagekit, django-ckeditor, django-allauth, django-reversion.

**Spec:** `docs/superpowers/specs/2026-12-01-site-yenileme-design.md`

## Global Constraints

- Mevcut URL'ler değişmez: `/haber/<pk>/`, `/yazi/<pk>/`, `/siir/<pk>/`, `/kategori/<pk>/`, `/ilce/<pk>/`, `/galeri/…`, `/tarihi-yerler/…`, `/ozel-gun/<slug>/`, `/artvizyon-sami/`.
- `ads.txt`, `robots.txt`, AdSense script'i (`ca-pub-9242343756755861`) korunur.
- Renkler: `#1F4D3A` orman, `#0E7C86` Çoruh, `#2B3440` Kaçkar, `#F7F5F0` kağıt, `#C62828` son dakika.
- Yazı tipleri: Source Serif 4 (başlık), Inter (metin).
- Yeni migration'lar mevcut geçmişin üzerine eklenir, eski migration değiştirilmez.
- `requirements.txt` sadece kullanılan paketler.

## Review Focus

1. Resmi olmayan haber (resim boş) → her kartta düzgün bir yer tutucu, kırık görsel yok. (Task 3 testi)
2. Taslak (aktif_mi=False) içerik → okura 404, giriş yapmış editöre önizleme. (Task 1 testi)
3. Süresi bitmiş / henüz başlamamış reklam → gösterilmez; konumda reklam yoksa boş alan bırakılmaz. (Task 4 testi)
4. 375 px genişlikte hiçbir sayfada yatay kaydırma yok. (Task 6 tarayıcı kontrolü)
5. Boş arama / sadece boşluk → hata yok, "arama terimi girin" mesajı. (Task 2 testi)

---

### Task 1: Görünürlük ve yorum hataları

**Files:** Modify `haberler/views.py`, `artvinvizyonu/urls.py`, `haberler/urls.py` (sil), `haberler/context_processors.py` (sil). Test: `haberler/tests.py`

**Produces:** `yayinda_veya_editor(qs, request)` yardımcı fonksiyonu; yorum kaydı için `_yorum_kaydet(request, form, **hedef)`.

- [ ] Test: `test_taslak_haber_okura_404` (aktif_mi=False → 404), `test_taslak_haber_editore_200` (staff → 200), aynı ikisi KoseYazisi ve Siir için.
- [ ] Test: `test_girissiz_yorum_login_sayfasina_yonlenir` (POST → 302, `Location` `/accounts/login/` içerir).
- [ ] Test: `test_isimsiz_kullanici_yorumu_kullanici_adiyla` (first/last boş → `yorum.isim == username`).
- [ ] Test: `test_siir_yorumu_kaydedilir` (POST → Yorum.siir dolu, aktif=False).
- [ ] Uygula; `redirect('account_login')`; tekrarlanan `ckeditor/` ve `include('haberler.urls')` kaldır.
- [ ] `python manage.py test haberler` → PASS.

### Task 2: Arama

**Files:** Modify `haberler/views.py:arama`, `templates/arama.html`. Test: `haberler/tests.py`

- [ ] Test: `test_arama_kose_yazisi_ve_siir_bulur`, `test_arama_bos_sorgu` (q="  " → 200, sonuç yok), `test_arama_sayfalama` (25 haber → sayfa 2'de 5 sonuç, sayfa boyu 20).
- [ ] Uygula: üç modeli ayrı sorgula, `yayin_tarihi`'ne göre birleştir, `Paginator(…, 20)`; her sonuçta `tur` etiketi ("Haber" / "Köşe Yazısı" / "Şiir").
- [ ] Testler PASS.

### Task 3: Tasarım sistemi + base + anasayfa (önce kullanıcıya örnek gösterilir)

**Files:** Rewrite `static/css/site.css`, `templates/base.html`, `templates/anasayfa.html`. Create `templates/partials/haber_kart.html`, `partials/ust_bar.html`, `partials/footer.html`. Test: `haberler/tests.py`

**Produces:** `partials/haber_kart.html` (context: `haber`, `boyut` ∈ {"buyuk","orta","liste"}); CSS değişkenleri `--orman --coruh --kackar --kagit --sondakika`.

- [ ] Test: `test_anasayfa_200_resimsiz_haberle` (resimsiz haber varken 200 ve `haber-kart--resimsiz` sınıfı), `test_anasayfa_adsense_scripti_var`.
- [ ] Uygula. Satır içi `<style>` yok; tüm stil `site.css`'te.
- [ ] Tarayıcıda masaüstü + 375 px ekran görüntüsü → kullanıcıya göster, onay al.

### Task 4: Reklam sistemi

**Files:** Modify `haberler/models.py`, `haberler/admin.py`, `artvinvizyonu/urls.py`. Create `haberler/reklam.py` (seçim mantığı), `haberler/templatetags/reklam_tags.py`, `templates/partials/reklam.html`, migration. Test: `haberler/tests.py`

**Produces:**
- `Reklam(ad, reklamveren, gorsel, gorsel_mobil, link, konum, baslangic, bitis, aktif_mi, gosterim, tiklama, notlar)`; `Reklam.KONUMLAR` = `ust_banner, manset_alti, haber_arasi, haber_ici, yan_kare, yan_dikey, mobil_alt`.
- `Reklam.objects.yayinda(konum) -> QuerySet` (aktif, baslangic ≤ şimdi ≤ bitis).
- `reklam_sec(konum) -> Reklam | None` (yayında olanlar arasından rastgele; gösterimi `F()` ile +1).
- Template tag `{% reklam 'konum' %}`; view `reklam_tikla(request, pk)` → tıklama +1, 302 link'e. URL adı `reklam_tikla`, yol `r/<int:pk>/`.
- [ ] Test: `test_suresi_bitmis_reklam_gosterilmez`, `test_baslamamis_reklam_gosterilmez`, `test_yayindaki_reklam_secilir_ve_gosterim_artar`, `test_tiklama_sayilir_ve_yonlenir`, `test_reklam_yoksa_tag_bos_doner`.
- [ ] Uygula; admin listesinde kalan gün, gösterim, tıklama, tıklama oranı sütunları; bitimine ≤7 gün kalanlar vurgulu.
- [ ] Testler PASS.

### Task 5: Reklam tarifesi

**Files:** Modify `haberler/models.py`, `haberler/admin.py`, `haberler/views.py`, urls. Create `templates/reklam_tarifesi.html`, migration (+ başlangıç verisi data migration). Test: `haberler/tests.py`

**Produces:** `ReklamTarifesi(konum, boyut_masaustu, boyut_mobil, aciklama, fiyat_haftalik, fiyat_aylik, fiyat_3ay, fiyat_6ay, sira, aktif_mi)`; view `reklam_tarifesi`, yol `reklam/`, URL adı `reklam_tarifesi`.
- [ ] Trafik: PythonAnywhere erişim kayıtlarından aylık tekil ziyaretçi / sayfa görüntüleme; Türkiye yerel haber sitesi tarifelerini araştır; başlangıç fiyatlarını belirle.
- [ ] Test: `test_tarife_sayfasi_200_ve_fiyatlar_gorunur`.
- [ ] Uygula; `@media print` düzeni; footer'a "Reklam Ver" linki.

### Task 6: Kalan şablonlar

**Files:** Rewrite `detay.html, yazi_detay.html, siir_detay.html, siir_listesi.html, kategori.html, roportaj_listesi.html, galeri_listesi.html, galeri_detay.html, tarihi_yerler_listesi.html, tarihi_yer_detay.html, ozel_gun_detay.html, kimdir.html, hakkimizda.html, iletisim.html, gizlilik.html, hizmet_sartlari.html, profil.html, arama.html` + allauth giriş/kayıt sayfaları (`templates/account/`).

- [ ] Test: `test_tum_sayfalar_200` (her URL için örnek veriyle GET → 200).
- [ ] Haber detayında `{% reklam 'haber_ici' %}`, yan sütunda `yan_kare`; listelerde 5 haberde bir `haber_arasi`.
- [ ] Tarayıcı: her sayfa 1280 px ve 375 px; `scrollWidth <= innerWidth`, kırık görsel yok, konsol hatası yok.

### Task 7: Editör paneli

**Files:** Modify `haberler/admin.py` (HaberAdmin fieldsets), `static/css/admin-custom.css`, `artvinvizyonu/settings.py` (JAZZMIN), create `templates/admin/index.html` (pano).

- [ ] HaberAdmin: üstte başlık, özet, resim, içerik, kategori, ilçe, Yayında; "Gelişmiş" katlanır: manşet, son dakika, ulusal, röportaj, video, foto kaynağı, tarih. Listede "Sitede gör" linki (taslakta da çalışır, Task 1 sayesinde).
- [ ] Pano: bugün eklenen haberler, onay bekleyen yorum sayısı, 7 gün içinde biten reklamlar.
- [ ] Test: `test_admin_haber_ekle_sayfasi_200`, `test_admin_pano_200` (superuser ile).

### Task 8: Ayarlar, paketler, yayın

**Files:** Modify `artvinvizyonu/settings.py`, `requirements.txt`, `.gitignore`.

- [ ] SECRET_KEY ortam değişkeninden (yoksa ve DEBUG kapalıysa hata), ALLOWED_HOSTS `artvizyonhaber.com,www.artvizyonhaber.com,<pa-kullanıcı>.pythonanywhere.com`, `SECURE_PROXY_SSL_HEADER`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `CSRF_TRUSTED_ORIGINS`.
- [ ] requirements: Django, django-allauth, django-ckeditor, django-imagekit, django-jazzmin, django-reversion, pillow, requests (+ bağımlılıkları pip ile çözülür).
- [ ] `python manage.py check --deploy` uyarılarını gözden geçir; tüm testler PASS.
- [ ] PythonAnywhere: DB yedeği → git pull → yeni sanal ortam (sadece gerekli paketler) → migrate → collectstatic → reload. Eski sanal ortam, pip önbelleği, gereksiz dosyalar temizlenir; disk kullanımı önce/sonra raporlanır.
- [ ] www'suz alan adı: PythonAnywhere'de sertifika/yönlendirme.
