from django.contrib.sitemaps import Sitemap
from django.urls import reverse
from .models import Haber, KoseYazisi, Siir, TarihiYer, Galeri

class StaticViewSitemap(Sitemap):
    protocol = "https"
    priority = 0.6
    changefreq = 'daily'

    def items(self):
        return [
            'anasayfa', 
            'hakkimizda', 
            'gizlilik_politikasi', 
            'hizmet_sartlari', 
            'iletisim', 
            'kimdir', 
            'galeri_listesi', 
            'siir_listesi', 
            'roportaj_listesi', 
            'tarihi_yerler_listesi'
        ]

    def location(self, item):
        return reverse(item)

class HaberSitemap(Sitemap):
    protocol = "https"
    changefreq = "hourly"
    priority = 0.9

    def items(self):
        # noindex olan (vefat / kısa) haberler site haritasına girmez.
        return [h for h in Haber.objects.yayinda().select_related("kategori") if h.dizine_uygun]

    def lastmod(self, obj):
        return obj.yayin_tarihi

class KoseYazisiSitemap(Sitemap):
    protocol = "https"
    changefreq = "daily"
    priority = 0.8

    def items(self):
        return KoseYazisi.objects.filter(aktif_mi=True)

    def lastmod(self, obj):
        return obj.yayin_tarihi

class SiirSitemap(Sitemap):
    protocol = "https"
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        return Siir.objects.filter(aktif_mi=True)

    def lastmod(self, obj):
        return obj.yayin_tarihi

class TarihiYerSitemap(Sitemap):
    protocol = "https"
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        return TarihiYer.objects.filter(aktif_mi=True)

class GaleriSitemap(Sitemap):
    protocol = "https"
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        return Galeri.objects.all().order_by('-yayin_tarihi')

    def lastmod(self, obj):
        return obj.yayin_tarihi
