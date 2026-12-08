# Facebook → artvizyonhaber.com günlük aktarım talimatı

Bu dosyayı her sabahki zamanlanmış görev (ve elle çalıştıran kişi) adım adım izler.
Kuralları değiştirmek için bu dosyayı düzenleyin.

## Kaynak ve hedef
- Kaynak: Gazeteci Sami Özçelik'in kişisel Facebook profili — https://www.facebook.com/albersam2001
  (Mac'teki Chrome'da açık Facebook oturumuyla, Claude in Chrome üzerinden yalnızca okunur).
- Haber sayfası: "Artvizyon Haber" — https://www.facebook.com/profile.php?id=100088358121748
  (sayfaya paylaşım tarayıcıdan YAPILMAZ; ileride resmi Graph API ile site tarafından yapılacak).
- Hedef: https://www.artvizyonhaber.com — `scripts/fb_yukle.py` ile, anahtar `~/.artvizyon/api-anahtari`.
- Çalışma klasörü: `~/.artvizyon/tur-YYYY-AA-GG/` (fotoğraflar, plan.json, rapor.md).
- Durum dosyası: `~/.artvizyon/son-tur.json` → `{"son_calisma": "ISO zaman", "islenen": ["facebook_id", ...]}`.
  Yoksa son 24 saat taranır.

## Adımlar
1. **Tarayıcı.** Önce Claude in Chrome (`mcp__claude-in-chrome__*`) bağlı mı bak; bağlıysa onu kullan.
   Bağlı değilse Chrome kapalı olabilir: `open -a "Google Chrome"` çalıştır; eklenti geç bağlanabilir,
   **2 dakika boyunca her 20 sn'de bir** `list_connected_browsers` ile tekrar bak (Monitor/until-döngüsüyle bekle).
   (Görev Mac geç açıldığında da çalışabilir; toplama `son-tur.json`'daki son çalışmadan itibaren
   yapıldığı için arada kalan paylaşım kaçmaz, yayın saatleri de bir sonraki tam saatten başlar.)
   Değilse Claude'un iç tarayıcısını (`mcp__Claude_Browser__*`) kullan; görünümü 1366×1000 yap.
2. **Giriş kontrolü.** Profili aç. Facebook giriş ekranı, "doğrulama", "şüpheli giriş" ya da CAPTCHA çıkarsa
   **hiçbir şey yükleme**, şifre girmeye veya doğrulamayı geçmeye çalışma. Rapora
   "Facebook'a giriş gerekiyor — Berkant'ın tarayıcıda giriş yapması lazım" yaz ve dur.
3. **Toplama.** `scripts/fb_topla.js` içeriğini sayfada çalıştır. Sayfayı 8'er tık aşağı kaydırıp her
   seferinde `window.__topla()` çağır; son çalışmadan (yoksa 24 saat) daha eski gönderilere ulaşınca dur.
   Gönderi saatleri "Xdk / Xs / Xg" kısaltmalarından anlaşılır; emin olmak için gerekirse ekran görüntüsü al.
   Sonra `window.__sonuc()` ile listeyi al.
4. **Eleme — haber OLMAYANLAR atlanır:**
   - `site_linki: true` olanlar veya metni "Haberin detayları websitemde" gibi siteye yönlendirenler
     (haber zaten sitede).
   - Başlığı sitede zaten olan gönderiler: `https://www.artvizyonhaber.com/arama/?q=<başlıktan 2-3 ayırt edici kelime>`
     ile kontrol et.
   - Metni olmayan ya da tek satırlık videolar/reels (sohbet, kedi videosu vb.), kişisel paylaşımlar
     (doğum günü, selfie), alıntı/meme görselleri ("X dersi:" gibi), başkasının paylaşımını paylaşma.
   - `son-tur.json` içindeki `islenen` listesinde olanlar.
   - **Videolu haberler alınır:** videosu olan ama gerçek haber metni de olan gönderi (`video: true`)
     normal haber gibi yazılır; plana `"video_link": <toplanan video_link>` eklenir, site haberin
     sayfasında Facebook oynatıcısını gösterir. Kapak için gönderideki video önizleme görseli (`imgs`)
     kullanılır; önizleme yoksa reel sayfasını açıp videoyu durdur ve videodan bir kare yakala (zoom,
     arayüz düğmeleri kadrajda olmasın), onu `foto` yap. Videolu haber yazılı kapakla yüklenmez
     (kullanıcı kararı, 2026-12-08). `video_link` boşsa (bulunamadıysa) haber videosuz
     yüklenir ve raporda belirtilir. Gönderi metninde başka Facebook video linkleri de varsa
     bunları metinde **kendi paragrafına** (`<p>LINK</p>`) koy; site onları da yerinde oynatıcıya çevirir.
   - Kararsız kaldıkların → **taslak** olarak yükle (`"taslak": true`) ve raporda belirt.
5. **Haber yazımı (her biri için):**
   - **Babanın üslubunu koru.** Birinci tekil anlatım ("ziyaret ettim", "başarılar diliyorum"), ünlemler,
     yetkiliye seslenmeler kalır. Bilgi ekleme, yorum ekleme, cümle uydurma.
   - Sadece yazım, imla, noktalama ve paragraf düzeni düzeltilir; tekrar eden kelimeler, boşluk hataları,
     "bir kaç→birkaç", "hala→hâlâ" gibi.
   - **Başka kaynağın metni aynen kopyalanmaz** (AdSense "düşük değerli içerik" reddi, kullanıcı kararı
     2026-12-08). Babanın paylaştığı metin başka bir siteden, gazeteciden, kurum/parti/dernek
     açıklamasından geliyorsa (imza "Haber: …", "… Haber Merkezi", "Kaynak", basın bülteni dili):
     olayı **kendi cümlelerinle** anlat (ne oldu, kim, nerede, ne zaman), en önemli 1-3 alıntıyı tırnakla
     koru, gerekiyorsa sitedeki önceki ilgili habere `<a href="/haber/N/">` ile bağla, sonda kaynağı yaz.
     Bilgi uydurma kuralı aynen geçerli: yalnız kaynakta ve sitedeki önceki haberlerde olan bilgi.
     Babanın kendi yorumu/notu varsa onu üslubuyla ayrı paragrafta koru.
   - **Uzunluk:** vefat ilanları ve 150 kelimeden kısa haberler sitede `noindex` olur (Google'a kapalı).
     Kısa bir duyuruyu şişirme; ama aynı konudaki birkaç paylaşımı (ör. aynı yolun heyelanı) tek haberde
     birleştir.
   - **Başlık:** büyük harf kullanılmaz, normal yazım ("Artvin Hollywood'a Taşınıyor"); emoji ve "..!" yok;
     en fazla ~90 karakter.
   - **Özet:** 1-2 cümle, metnin ilk paragrafından.
   - **İçerik:** HTML; her paragraf `<p>`, ara başlıklar `<h3>`, alıntılar `<blockquote>`, maddeler `<ul><li>`.
     Hashtag satırlarını sil. Başka kaynaktan alındıysa sona `<p><em>Kaynak: …</em></p>`.
   - Afiş/davetiye görselindeki tarih-saat-yer bilgisini oku ve metne yaz (görseli indirip bak).
   - **Kategori:** `python3 scripts/fb_yukle.py --sozluk` listesinden seç (Gündem, Ekonomi, Eğitim, Spor,
     Sağlık, Çevre, Kültür & Sanat, Magazin, Gurbetteki Artvin, Vefat). Vefat/taziye haberleri → **Vefat**.
   - **İlçe:** metinde geçiyorsa sözlükteki adıyla (Merkez, Hopa, Borçka, …), yoksa boş.
6. **Görsel.** Gönderinin ilk fotoğrafını al ve `foto` alanına yolunu yaz. Facebook resim adresleri araç
   çıktısında gizlendiği için `curl` çoğu zaman olmaz: fotoğrafa tıklayıp büyük görüntüleyicide aç, fareyi
   resmin dışına çek, resmin sınırlarını `getBoundingClientRect()` ile bul ve `computer zoom` (`save_to_disk`,
   `scale: 1`) ile o bölgeyi kaydet; dosyayı JPEG olarak çalışma klasörüne yaz. Fotoğraf yüklemeden sonra
   bulunursa `python3 scripts/fb_kapak.py <tur-klasörü> <facebook_id> <foto>` kapağı değiştirir (zamanlı
   sayfa gönderisini de yeniler).
   Gönderide fotoğraf yoksa ama etkinlik afişi veya davetiye varsa **afişi kapak yap** (kullanıcı kararı,
   2026-12-06: yazılı kart yerine afiş tercih edilir). Hiç görsel yoksa foto verme (site başlıklı kart üretir).
   Yapay zekâ ile görsel üretme, fotoğrafı değiştirme.
7. **Plan.** `plan.json` yaz (alanlar: facebook_id, baslik, ozet, icerik, kategori, ilce, foto, foto_kaynak, taslak).
   Sıralama: zamana duyarlı olanlar (yaklaşan etkinlik, son dakika) önce, sonra en yeniden eskiye.
8. **Yükleme.** Önce deneme: `python3 scripts/fb_yukle.py <plan.json> --ilk 07:00`, sonra
   `python3 scripts/fb_yukle.py <plan.json> --ilk 07:00 --gonder`. (07:00 geçtiyse araç bir sonraki tam saatten başlar.)
   `~/.artvizyon/fb-sayfa.json` varsa araç her yeni haberi Artvizyon Haber sayfasına da link paylaşımı olarak (kapak önizlemeli, tıklayınca haber açılır)
   sitedeki yayın saatine zamanlar; bu resmi Graph API ile olur, tarayıcıdan paylaşım yapılmaz.
9. **Kayıt ve rapor.** `son-tur.json`'u güncelle (yüklenen ve bilerek atlanan tüm facebook_id'leri ekle).
   `rapor.md` yaz: yüklenenler (saat, başlık, link, sayfa durumu), taslaklar (neden), atlananlar (tek satırlık neden).
   Son mesajda aynı özeti Türkçe ve kısa ver.

## Asla
- Facebook'ta beğenme, yorum, paylaşım, mesaj, arkadaşlık, ayar değiştirme gibi hiçbir işlem yapma; sadece oku.
  Chrome'daki oturum babanındır; onun adına hiçbir şey yapılmaz.
- Şifre/doğrulama kodu girme, CAPTCHA geçmeye çalışma.
- Sitede mevcut haberleri silme veya değiştirme.
