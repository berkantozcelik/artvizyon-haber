from django.db import models
from django.utils import timezone
from ckeditor_uploader.fields import RichTextUploadingField
from django.core.files.base import ContentFile
from django.utils.text import slugify 
import textwrap
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont, ImageOps
import re 
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from imagekit.models import ProcessedImageField
from imagekit.processors import ResizeToFit, ResizeToFill
from .araclar.gorsel import ProfesyonelKapak
from urllib.parse import urlparse, parse_qs, urlencode

# --- YARDIMCI FONKSİYON: FACEBOOK VİDEO GÖMME ---
FACEBOOK_VIDEO_REGEX = re.compile(
    r'^https?://(?:(?:www|m|web)\.)?(?:facebook\.com/(?:[^/?#]+/videos/|reel/|watch/?\?v=|share/[vr]/|video\.php)|fb\.watch/)',
    re.IGNORECASE,
)


def get_facebook_embed(url):
    """Herkese açık Facebook video/reel linkini Facebook'un gömme oynatıcısı adresine çevirir; değilse None."""
    if not url or not FACEBOOK_VIDEO_REGEX.search(url):
        return None
    temiz = url.split('#')[0]
    return 'https://www.facebook.com/plugins/video.php?' + urlencode({'href': temiz, 'show_text': 'false'})


def facebook_dikey_mi(url):
    """Reels dikey (9:16) oynatılır."""
    return bool(url) and ('/reel/' in url or '/share/r/' in url)


# --- YARDIMCI FONKSİYON: YOUTUBE EMBED ÇEVİRİCİ ---
YOUTUBE_ID_REGEX = re.compile(r'(?:youtu\.be/|youtube\.com/(?:watch\?v=|shorts/|live/|embed/)|v=)([A-Za-z0-9_-]{11})')

def get_youtube_embed(url):
    """
    YouTube linklerini (watch, shorts, live, youtu.be) embed formatına çevirir.
    Geçerli bir video ID bulunamazsa None döner.
    """
    if not url:
        return None

    match = YOUTUBE_ID_REGEX.search(url)
    if not match:
        return None

    video_id = match.group(1)

    # Başlangıç parametresi varsa koru
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    start = None
    if 'start' in query:
        try: start = int(query['start'][0])
        except (ValueError, TypeError): pass
    elif 't' in query:
        raw_t = query['t'][0]
        try: start = int(str(raw_t).rstrip('s'))
        except (ValueError, TypeError): pass

    params = {
        'rel': '0',
        'modestbranding': '1',
        'playsinline': '1',
    }
    if start is not None:
        params['start'] = str(start)

    query_string = urlencode(params)
    return f"https://www.youtube.com/embed/{video_id}?{query_string}"

class FotoKaynakMixin(models.Model):
    """
    Fotoğraf kaynağı alanını (zorunlu olmayan) modellere eklemek için kullanılır.
    """
    foto_kaynak = models.CharField(
        max_length=150,
        verbose_name="Fotoğraf Kaynağı",
        blank=True,
        null=True,
        help_text="Örn: AA, Anadolu Ajansı, Artvizyon Arşiv. Zorunlu değildir."
    )

    class Meta:
        abstract = True # Bu sınıfı veritabanında tablo olarak oluşturma, sadece miras alınsın
        
class Kategori(models.Model):
    isim = models.CharField(max_length=100, verbose_name="Kategori Adı")
    slug = models.SlugField(unique=True, verbose_name="Link Uzantısı", null=True, blank=True)
    
    def __str__(self): return self.isim
    class Meta: verbose_name_plural = "Kategoriler"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.isim)
        super().save(*args, **kwargs)

class Ilce(models.Model):
    isim = models.CharField(max_length=100, verbose_name="İlçe Adı")
    def __str__(self): return self.isim
    class Meta: verbose_name_plural = "İlçeler"

# ==========================================
# ✍️ KÖŞE YAZARLARI VE YAZILARI
# ==========================================

class KoseYazari(models.Model):
    ad_soyad = models.CharField(max_length=100, verbose_name="Ad Soyad")
    
    resim = ProcessedImageField(
        upload_to='yazarlar/',
        processors=[ResizeToFit(500, 500)],
        format='JPEG',
        options={'quality': 70},
        verbose_name="Yazar Resmi"
    )
    
    biyografi = models.TextField(blank=True, verbose_name="Kısa Biyografi")
    aktif_mi = models.BooleanField(default=True, verbose_name="Aktif mi?")
    basyazar_mi = models.BooleanField(default=False, verbose_name="Başyazar mı?")
    def __str__(self): return self.ad_soyad
    class Meta:
        verbose_name = "Yazar"
        verbose_name_plural = "Yazarlar"
    
    @property
    def son_yazisi(self):
        return self.yazilar.filter(aktif_mi=True).order_by('-yayin_tarihi').first()

class KoseYazisi(FotoKaynakMixin, models.Model): # <-- Buraya Mixin eklendi
    yazar = models.ForeignKey(KoseYazari, on_delete=models.CASCADE, related_name='yazilar', verbose_name="Yazar")
    baslik = models.CharField(max_length=200, verbose_name="Yazı Başlığı")
    icerik = RichTextUploadingField(verbose_name="Yazı İçeriği")
    okunma_sayisi = models.PositiveIntegerField(default=0, verbose_name="Okunma Sayısı")
    
    manset_mi = models.BooleanField(default=False, verbose_name="Manşette Gösterilsin mi?")
    
    manset_resmi = ProcessedImageField(
        upload_to='manset_yazilari/',
        processors=[ResizeToFit(1600, 1600), ProfesyonelKapak()],
        format='JPEG',
        options={'quality': 85, 'progressive': True},
        verbose_name="Manşet Görseli (Yatay)",
        blank=True, null=True
    )
    
    yayin_tarihi = models.DateTimeField(default=timezone.now, verbose_name="Yayınlanma Tarihi")
    aktif_mi = models.BooleanField(default=True, verbose_name="Yayında mı?")
    video_link = models.URLField(blank=True, null=True, verbose_name="Video Linki (YouTube)")

    def __str__(self): return f"{self.yazar.ad_soyad} - {self.baslik}"
    class Meta: verbose_name_plural = "Köşe Yazıları"; ordering = ['-yayin_tarihi']
    
    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('yazi_detay', kwargs={'pk': self.pk})
    
    @property
    def embed_video_url(self): return get_youtube_embed(self.video_link)
# ==========================================
# 📰 HABER MODELİ
# ==========================================

class HaberQuerySet(models.QuerySet):
    def yayinda(self):
        """Yayında işaretli ve yayın saati gelmiş haberler (ileri tarihli olanlar saati gelince görünür)."""
        return self.filter(aktif_mi=True, yayin_tarihi__lte=timezone.now())


class Haber(FotoKaynakMixin, models.Model): # <-- Buraya Mixin eklendi
    baslik = models.CharField(max_length=200, verbose_name="Haber Başlığı")
    ozet = models.TextField(verbose_name="Kısa Özet", blank=True)
    icerik = RichTextUploadingField(verbose_name="Haber İçeriği")
    okunma_sayisi = models.PositiveIntegerField(default=0, verbose_name="Okunma Sayısı")
    
    resim = ProcessedImageField(
        upload_to='haber_resimleri/',
        processors=[ResizeToFit(1600, 1600), ProfesyonelKapak()],
        format='JPEG',
        options={'quality': 85, 'progressive': True},
        verbose_name="Haber Resmi",
        blank=True
    )

    video_link = models.URLField(blank=True, null=True, verbose_name="Video Linki (YouTube)")
    
    # --- ESKİ ALAN KALDIRILDI, MIXIN DEVREDE ---
    roportaj_mi = models.BooleanField(default=False, verbose_name="Bu Bir Röportaj mı?")
    # ------------------------------------------

    son_dakika = models.BooleanField(default=False, verbose_name="Son Dakika Haberi mi?")
    ulusal_mi = models.BooleanField(default=False, verbose_name="Ulusal Haber mi?")
    manset_mi = models.BooleanField(default=False, verbose_name="Manşette Göster")

    kategori = models.ForeignKey(Kategori, on_delete=models.CASCADE, verbose_name="Kategori")
    ilce = models.ForeignKey(Ilce, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="İlçe (Varsa)")
    yayin_tarihi = models.DateTimeField(default=timezone.now, verbose_name="Yayınlanma Tarihi")
    aktif_mi = models.BooleanField(default=True, verbose_name="Yayında mı?")
    facebook_id = models.CharField(
        max_length=64, unique=True, null=True, blank=True, editable=False,
        verbose_name="Facebook gönderi kimliği",
        help_text="Facebook'tan otomatik aktarılan haberlerde dolar; aynı gönderinin iki kez yüklenmesini önler.",
    )

    objects = HaberQuerySet.as_manager()

    def __str__(self): return self.baslik
    class Meta: verbose_name_plural = "Haberler"; ordering = ['-yayin_tarihi']

    # Google'ın "düşük değerli içerik" değerlendirmesine girmesin diye vefat ilanları ve
    # bu sınırdan kısa haberler arama motorlarına kapatılır (sitede görünmeye devam eder).
    DIZIN_ALT_SINIR = 150

    @property
    def kelime_sayisi(self):
        from django.utils.html import strip_tags
        return len(strip_tags(self.icerik or "").split())

    @property
    def dizine_uygun(self):
        from django.conf import settings
        if self.kategori.isim == settings.VEFAT_KATEGORISI:
            return False
        return self.kelime_sayisi >= self.DIZIN_ALT_SINIR

    @property
    def zamanlanmis_mi(self):
        return self.aktif_mi and self.yayin_tarihi > timezone.now()

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('haber_detay', kwargs={'pk': self.pk})

    @property
    def youtube_embed_url(self):
        return get_youtube_embed(self.video_link)

    @property
    def facebook_embed_url(self):
        return get_facebook_embed(self.video_link)

    @property
    def facebook_dikey(self):
        return facebook_dikey_mi(self.video_link)

# ==========================================
# 🎄 ÖZEL GÜN VE TEBRİK MESAJLARI
# ==========================================

class OzelGun(models.Model):
    baslik = models.CharField(max_length=200, verbose_name="Özel Gün Adı (Örn: 2025 Yılbaşı)")
    slug = models.SlugField(unique=True, verbose_name="Link Uzantısı (Otomatik)")
    aciklama = models.TextField(blank=True, verbose_name="Sayfa Üst Yazısı / Artvizyon Mesajı")
    
    kapak_resmi = ProcessedImageField(
        upload_to='ozel_gunler/',
        processors=[ResizeToFit(1000, 800)],
        format='JPEG',
        options={'quality': 70},
        blank=True,
        verbose_name="Sayfa Kapak Resmi"
    )
    
    aktif_mi = models.BooleanField(default=True, verbose_name="Aktif mi?")
    anasayfada_goster = models.BooleanField(default=False, verbose_name="Anasayfada Slayt Olarak Göster")
    olusturulma_tarihi = models.DateTimeField(auto_now_add=True)

    def __str__(self): return self.baslik
    class Meta: verbose_name_plural = "Özel Gün Yönetimi"

class TebrikMesaji(models.Model):
    ozel_gun = models.ForeignKey(OzelGun, on_delete=models.CASCADE, related_name='mesajlar')
    ad_soyad = models.CharField(max_length=100, verbose_name="Kişi / Kurum Adı")
    unvan = models.CharField(max_length=150, blank=True, verbose_name="Ünvanı")
    mesaj_metni = models.TextField(blank=True, verbose_name="Mesajı")
    
    resim = ProcessedImageField(
        upload_to='tebrikler/',
        processors=[ResizeToFit(600, 600)],
        format='JPEG',
        options={'quality': 70},
        verbose_name="Kişi Fotoğrafı"
    )
    
    instagram_gorseli = models.ImageField(upload_to='instagram_postlari/', blank=True, null=True, verbose_name="Hazır Post")
    video_link = models.URLField(blank=True, null=True, verbose_name="Video Linki (Varsa)")
    sira = models.PositiveIntegerField(default=0, verbose_name="Sıralama")

    def __str__(self): return self.ad_soyad
    class Meta: ordering = ['sira']
    
    @property
    def embed_video_url(self): return get_youtube_embed(self.video_link)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.resim and not self.instagram_gorseli:
            self.instagram_gorseli_olustur()

    def instagram_gorseli_olustur(self):
        try:
            W, H = 1080, 1080
            img = Image.new('RGB', (W, H), color='#0f2c1f')
            draw = ImageDraw.Draw(img)
            draw.rectangle([(20, 20), (W-20, H-20)], outline="#D4AF37", width=15)
            
            try:
                font_baslik = ImageFont.truetype("Arial", 60)
                font_isim = ImageFont.truetype("Arial", 55)
                font_unvan = ImageFont.truetype("Arial", 35)
                font_mesaj = ImageFont.truetype("Arial", 40)
            except:
                font_baslik = ImageFont.load_default()
                font_isim = ImageFont.load_default()
                font_unvan = ImageFont.load_default()
                font_mesaj = ImageFont.load_default()

            draw.text((W/2, 100), "ARTVİZYON HABER", font=font_baslik, fill="#D4AF37", anchor="mm")
            draw.text((W/2, 170), "YENİ YIL ÖZEL", font=font_unvan, fill="white", anchor="mm")

            if self.resim:
                kisi_img = Image.open(self.resim.path).convert("RGBA")
                size = (450, 450)
                mask = Image.new('L', size, 0)
                draw_mask = ImageDraw.Draw(mask)
                draw_mask.ellipse((0, 0) + size, fill=255)
                kisi_img = ImageOps.fit(kisi_img, size, centering=(0.5, 0.5))
                kisi_img.putalpha(mask)
                img.paste(kisi_img, (int((W-450)/2), 250), kisi_img)
                draw.ellipse((int((W-450)/2), 250, int((W-450)/2)+450, 700), outline="#D4AF37", width=8)

            draw.text((W/2, 760), self.ad_soyad.upper(), font=font_isim, fill="white", anchor="mm")
            draw.text((W/2, 820), self.unvan, font=font_unvan, fill="#cccccc", anchor="mm")

            mesaj = f'"{self.mesaj_metni}"'
            lines = textwrap.wrap(mesaj, width=40)
            y_text = 900
            for line in lines:
                draw.text((W/2, y_text), line, font=font_mesaj, fill="#D4AF37", anchor="mm")
                y_text += 50

            buffer = BytesIO()
            img.save(buffer, format='JPEG', quality=95)
            self.instagram_gorseli.save(f'insta_{self.id}.jpg', ContentFile(buffer.getvalue()), save=False)
            super().save(update_fields=['instagram_gorseli'])
            
        except Exception as e:
            print(f"HATA: {e}")

# ==========================================
# 🎭 DİĞER MODELLER
# ==========================================

class Galeri(models.Model):
    baslik = models.CharField(max_length=200, verbose_name="Galeri Başlığı")
    kapak_resmi = ProcessedImageField(
        upload_to='galeri_kapak/',
        processors=[ResizeToFit(800, 600)],
        format='JPEG',
        options={'quality': 60},
        verbose_name="Kapak Resmi"
    )
    yayin_tarihi = models.DateTimeField(default=timezone.now)
    def __str__(self): return self.baslik
    class Meta: verbose_name_plural = "Fotoğraf Galerileri"

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('galeri_detay', kwargs={'pk': self.pk})

class GaleriResim(models.Model):
    galeri = models.ForeignKey(Galeri, on_delete=models.CASCADE, related_name='resimler')
    resim = ProcessedImageField(
        upload_to='galeri_resimleri/',
        processors=[ResizeToFit(1024, 768)], 
        format='JPEG',
        options={'quality': 70}
    )
    aciklama = models.CharField(max_length=200, blank=True, verbose_name="Resim Açıklaması (Opsiyonel)")
    haftanin_fotografi_mi = models.BooleanField(default=False, verbose_name="Haftanın Fotoğrafı")

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.haftanin_fotografi_mi:
            self.__class__.objects.exclude(pk=self.pk).update(haftanin_fotografi_mi=False)

class Siir(FotoKaynakMixin, models.Model): # <-- Buraya Mixin eklendi
    baslik = models.CharField(max_length=200, verbose_name="Şiir Başlığı")
    yazar = models.ForeignKey(
        KoseYazari,
        on_delete=models.SET_NULL,
        null=True,
        verbose_name="Yazar",
    )
    sair = models.CharField(max_length=100, verbose_name="Şair", blank=True)
    siir_metni = RichTextUploadingField(verbose_name="Şiir Metni")
    okunma_sayisi = models.PositiveIntegerField(default=0, verbose_name="Okunma Sayısı")
    
    resim = ProcessedImageField(
        upload_to='siir_resimleri/',
        processors=[ResizeToFit(600, 600)],
        format='JPEG',
        options={'quality': 60},
        verbose_name="Şiir Görseli",
        blank=True
    )
    
    gunun_siiri_mi = models.BooleanField(default=False, verbose_name="Günün Şiiri Olarak Ayarla")
    
    yayin_tarihi = models.DateTimeField(default=timezone.now, verbose_name="Eklenme Tarihi")
    aktif_mi = models.BooleanField(default=True, verbose_name="Yayında mı?")

    def __str__(self):
        yazar_adi = self.yazar.ad_soyad if self.yazar else self.sair
        return f"{yazar_adi} - {self.baslik}" if yazar_adi else self.baslik
    class Meta: verbose_name_plural = "Şiir Köşesi"; ordering = ['-yayin_tarihi']

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('siir_detay', kwargs={'pk': self.pk})

    def save(self, *args, **kwargs):
        if self.gunun_siiri_mi:
            Siir.objects.filter(gunun_siiri_mi=True).exclude(id=self.id).update(gunun_siiri_mi=False)
        if self.yazar and not self.sair:
            self.sair = self.yazar.ad_soyad
        super().save(*args, **kwargs)

class EczaneLinki(models.Model):
    ilce_adi = models.CharField(max_length=50, verbose_name="İlçe Adı (Örn: Hopa)")
    url = models.URLField(verbose_name="Eczane Listesi Linki")
    sira = models.PositiveIntegerField(default=0)
    def __str__(self): return self.ilce_adi
    class Meta: verbose_name_plural = "Nöbetçi Eczane Linkleri"; ordering = ['sira']

class Yorum(models.Model):
    haber = models.ForeignKey(Haber, on_delete=models.CASCADE, related_name='yorumlar', null=True, blank=True)
    kose_yazisi = models.ForeignKey(KoseYazisi, on_delete=models.CASCADE, related_name='yorumlar', null=True, blank=True)
    siir = models.ForeignKey(Siir, on_delete=models.CASCADE, related_name='yorumlar', null=True, blank=True)
    isim = models.CharField(max_length=80, verbose_name="Ad Soyad")
    email = models.EmailField(verbose_name="E-posta", blank=True)
    govde = models.TextField(verbose_name="Yorumunuz")
    olusturulma_tarihi = models.DateTimeField(auto_now_add=True)
    aktif = models.BooleanField(default=False, verbose_name="Yayınlansın mı?")
    def __str__(self): return f"Yorum: {self.isim}"
    class Meta:
        ordering = ['-olusturulma_tarihi']
        verbose_name_plural = "Yorumlar"

class Destekci(models.Model):
    PAKETLER = (('okur', 'Okur Destekçisi'), ('gonul', 'Gönül Dostu'), ('sponsor', 'Ana Sponsor'))
    isim = models.CharField(max_length=100, verbose_name="Destekçi Adı / Firma")
    email = models.EmailField(blank=True)
    paket = models.CharField(max_length=20, choices=PAKETLER, default='okur')
    baslangic_tarihi = models.DateTimeField(auto_now_add=True)
    bitis_tarihi = models.DateTimeField(null=True, blank=True, verbose_name="Destek Bitiş Tarihi")
    aktif_mi = models.BooleanField(default=False)
    def __str__(self): return self.isim
    class Meta: verbose_name_plural = "Aboneler ve Destekçiler"

# ==========================================
# 🏛️ TARİHİ VE TURİSTİK YERLER (GÜNCELLENDİ)
# ==========================================
class TarihiYer(models.Model):
    # --- YENİ EKLENEN İLÇE SEÇENEKLERİ ---
    ILCE_SECENEKLERI = (
        ('Merkez', 'Merkez'),
        ('Arhavi', 'Arhavi'),
        ('Borçka', 'Borçka'),
        ('Hopa', 'Hopa'),
        ('Şavşat', 'Şavşat'),
        ('Yusufeli', 'Yusufeli'),
        ('Ardanuç', 'Ardanuç'),
        ('Murgul', 'Murgul'),
        ('Kemalpaşa', 'Kemalpaşa'),
    )
    
    baslik = models.CharField(max_length=200, verbose_name="Yer Adı (Örn: Artvin Kalesi)")
    slug = models.SlugField(unique=True, verbose_name="Link Uzantısı", null=True, blank=True)
    
    # --- YENİ EKLENEN ALAN ---
    ilce = models.CharField(
        max_length=50, 
        choices=ILCE_SECENEKLERI, 
        default='Merkez', 
        verbose_name="Bulunduğu İlçe"
    )
    # -------------------------

    ozet = models.TextField(verbose_name="Kısa Tanıtım (Listede görünür)", blank=True)
    icerik = RichTextUploadingField(verbose_name="Detaylı Bilgi")
    enlem = models.CharField(max_length=50, verbose_name="Enlem (Latitude)", blank=True, null=True, help_text="Örn: 41.1828")
    boylam = models.CharField(max_length=50, verbose_name="Boylam (Longitude)", blank=True, null=True, help_text="Örn: 41.8183")
    
    harita_ikonu = ProcessedImageField(
        upload_to='harita_ikonlari/',
        processors=[ResizeToFit(200, 200)], 
        format='PNG', 
        options={'quality': 90},
        blank=True, null=True,
        verbose_name="Harita İkonu (3D Görünümlü PNG)",
        help_text="Arka planı şeffaf, izometrik/3D görünümlü bir PNG yükleyin."
    )
    
    resim = ProcessedImageField(
        upload_to='tarihi_yerler/',
        processors=[ResizeToFit(1000, 800)],
        format='JPEG',
        options={'quality': 70},
        verbose_name="Kapak Fotoğrafı"
    )
    
    harita_konumu = models.CharField(max_length=500, blank=True, verbose_name="Google Maps Embed Linki (İsteğe Bağlı)")
    sira = models.PositiveIntegerField(default=0, verbose_name="Sıralama (Önce çıkması için)")
    aktif_mi = models.BooleanField(default=True)

    def __str__(self): return f"{self.baslik} ({self.ilce})"
    class Meta: verbose_name_plural = "Tarihi ve Turistik Yerler"; ordering = ['sira']

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('tarihi_yer_detay', kwargs={'slug': self.slug})

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.baslik)
        super().save(*args, **kwargs)

        # ==========================================
# 👤 KULLANICI PROFİL MODELİ (Eksik Olan Bu)
# ==========================================
class Profil(models.Model):
    # Her kullanıcının sadece BİR profili olsun (OneToOne)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profil', verbose_name="Kullanıcı")
    
    # Profil Resmi (Otomatik kırpılır)
    resim = ProcessedImageField(
        upload_to='profil_resimleri/',
        processors=[ResizeToFill(300, 300)], # 300x300 kare yapar
        format='JPEG',
        options={'quality': 80},
        blank=True, null=True,
        verbose_name="Profil Resmi"
    )
    
    telefon = models.CharField(max_length=15, blank=True, verbose_name="Telefon Numarası")
    biyografi = models.TextField(blank=True, max_length=500, verbose_name="Kısa Biyografi")

    def __str__(self):
        return f"{self.user.username} Profili"

    class Meta:
        verbose_name = "Kullanıcı Profili"
        verbose_name_plural = "Kullanıcı Profilleri"

# haberler/models.py dosyasının EN ALTINA yapıştır (Eskisini silip bunu koy):

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import Profil  # Profil modelini import ettiğinden emin ol

@receiver(post_save, sender=User)
def create_or_update_user_profile(sender, instance, created, **kwargs):
    if created:
        # get_or_create: Varsa getirir, yoksa oluşturur. Hata vermez.
        Profil.objects.get_or_create(user=instance)
    else:
        # Kullanıcı güncelleniyorsa, profilin var olduğundan emin ol ve kaydet
        if hasattr(instance, 'profil'):
            instance.profil.save()
        else:
            # Nadir durum: Kullanıcı var ama profili silinmişse oluştur.
            Profil.objects.get_or_create(user=instance)


# ==========================================
# 📣 REKLAMLAR
# ==========================================

class ReklamQuerySet(models.QuerySet):
    def yayinda(self, konum=None):
        simdi = timezone.now()
        qs = self.filter(aktif_mi=True, baslangic__lte=simdi, bitis__gte=simdi)
        return qs.filter(konum=konum) if konum else qs


class Reklam(models.Model):
    KONUMLAR = [
        ('ust_banner', 'Üst Banner (logonun altı) — 970×90 / mobil 320×100'),
        ('manset_alti', 'Manşet Altı — 728×90'),
        ('haber_arasi', 'Haber Listesi Arası — 300×250'),
        ('haber_ici', 'Haber Detayı, Yazı İçi — 728×90 veya 300×250'),
        ('yan_kare', 'Yan Sütun Kare — 300×250'),
        ('yan_dikey', 'Yan Sütun Dikey — 300×600'),
        ('mobil_alt', 'Mobil Alt Sabit Şerit — 320×50'),
    ]

    ad = models.CharField(max_length=120, verbose_name="Reklam Adı")
    reklamveren = models.CharField(max_length=150, blank=True, verbose_name="Reklamveren (Firma / Kişi)")
    gorsel = models.ImageField(upload_to='reklamlar/', verbose_name="Görsel (Masaüstü)")
    gorsel_mobil = models.ImageField(upload_to='reklamlar/', blank=True, verbose_name="Görsel (Mobil, isteğe bağlı)")
    link = models.CharField(
        max_length=500, blank=True, verbose_name="Tıklanınca Gideceği Adres",
        help_text="Web sitesi (https://…), telefon (tel:+90…) veya WhatsApp (https://wa.me/90…). Boş bırakılabilir.",
    )
    konum = models.CharField(max_length=20, choices=KONUMLAR, verbose_name="Sitedeki Yeri")
    baslangic = models.DateTimeField(default=timezone.now, verbose_name="Başlangıç")
    bitis = models.DateTimeField(verbose_name="Bitiş")
    aktif_mi = models.BooleanField(default=True, verbose_name="Aktif mi?")
    gosterim = models.PositiveIntegerField(default=0, editable=False, verbose_name="Gösterim")
    tiklama = models.PositiveIntegerField(default=0, editable=False, verbose_name="Tıklama")
    notlar = models.TextField(blank=True, verbose_name="Notlar (ücret, iletişim vb. — sitede görünmez)")
    olusturulma = models.DateTimeField(auto_now_add=True)

    objects = ReklamQuerySet.as_manager()

    class Meta:
        verbose_name = "Reklam"
        verbose_name_plural = "Reklamlar"
        ordering = ['-baslangic']

    def __str__(self):
        return self.ad

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.link and not self.link.startswith(('https://', 'http://', 'tel:', 'mailto:')):
            raise ValidationError({'link': "Adres https://, http://, tel: veya mailto: ile başlamalı."})
        if self.bitis and self.baslangic and self.bitis <= self.baslangic:
            raise ValidationError({'bitis': "Bitiş tarihi başlangıçtan sonra olmalı."})

    @property
    def kalan_gun(self):
        return (self.bitis - timezone.now()).days

    @property
    def yayinda_mi(self):
        simdi = timezone.now()
        return self.aktif_mi and self.baslangic <= simdi <= self.bitis


class ReklamTarifesi(models.Model):
    konum = models.CharField(max_length=20, choices=Reklam.KONUMLAR, unique=True, verbose_name="Konum")
    baslik = models.CharField(max_length=100, verbose_name="Başlık (tarifede görünen ad)")
    boyut_masaustu = models.CharField(max_length=30, verbose_name="Boyut (Masaüstü)")
    boyut_mobil = models.CharField(max_length=30, blank=True, verbose_name="Boyut (Mobil)")
    aciklama = models.CharField(max_length=250, blank=True, verbose_name="Kısa Açıklama")
    fiyat_haftalik = models.PositiveIntegerField(verbose_name="1 Hafta (TL)")
    fiyat_aylik = models.PositiveIntegerField(verbose_name="1 Ay (TL)")
    fiyat_3ay = models.PositiveIntegerField(verbose_name="3 Ay (TL)")
    fiyat_6ay = models.PositiveIntegerField(verbose_name="6 Ay (TL)")
    sira = models.PositiveIntegerField(default=0, verbose_name="Sıra")
    aktif_mi = models.BooleanField(default=True, verbose_name="Tarifede Göster")

    class Meta:
        verbose_name = "Reklam Tarifesi"
        verbose_name_plural = "Reklam Tarifesi"
        ordering = ['sira']

    def __str__(self):
        return self.baslik
