from django.contrib.auth.models import User
from django.urls import reverse

from haberler.models import Galeri, GaleriResim, Ilce, OzelGun, TarihiYer

from .yardimci import SiteTestCase, test_resmi


class TumSayfalarTests(SiteTestCase):
    """Her sayfa örnek veriyle hatasız açılmalı."""

    def setUp(self):
        self.ilce = Ilce.objects.create(isim="Hopa")
        self.h = self.haber(ilce=self.ilce, roportaj_mi=True, manset_mi=True, son_dakika=True, ozet="Özet")
        self.haber(baslik="Resimli", resim=test_resmi())
        self.y = self.yazi(manset_mi=True)
        self.s = self.siir(gunun_siiri_mi=True)
        self.g = Galeri.objects.create(baslik="Kaçkar", kapak_resmi=test_resmi())
        GaleriResim.objects.create(galeri=self.g, resim=test_resmi(), haftanin_fotografi_mi=True, aciklama="Kar")
        self.t = TarihiYer.objects.create(baslik="Artvin Kalesi", ilce="Merkez", resim=test_resmi(), enlem="41.18", boylam="41.82")
        self.o = OzelGun.objects.create(baslik="Yılbaşı", slug="yilbasi", anasayfada_goster=True)

    def urller(self):
        return [
            reverse("anasayfa"), reverse("anasayfa") + "?page=2",
            reverse("haber_detay", args=[self.h.pk]),
            reverse("kategori_haberleri", args=[self.kategori.pk]),
            reverse("ilce_haberleri", args=[self.ilce.pk]),
            reverse("yazi_detay", args=[self.y.pk]),
            reverse("siir_detay", args=[self.s.pk]), reverse("siir_listesi"),
            reverse("roportaj_listesi"), reverse("galeri_listesi"), reverse("galeri_detay", args=[self.g.pk]),
            reverse("tarihi_yerler_listesi"), reverse("tarihi_yer_detay", args=[self.t.slug]),
            reverse("ozel_gun_detay", args=["yilbasi"]),
            reverse("kimdir"), reverse("iletisim"), reverse("hakkimizda"),
            reverse("gizlilik_politikasi"), reverse("hizmet_sartlari"),
            reverse("arama"), reverse("arama") + "?q=Test",
            reverse("reklam_tarifesi"),
            reverse("account_login"), reverse("account_signup"),
            "/sitemap.xml", "/robots.txt", "/ads.txt", "/manifest.json", "/favicon.ico",
        ]

    def test_tum_sayfalar_200(self):
        for url in self.urller():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_profil_girisli_200(self):
        self.client.force_login(User.objects.create_user("okur", password="x-test-pass-1"))
        self.assertEqual(self.client.get(reverse("profil")).status_code, 200)

    def test_anasayfa_adsense_scripti_var(self):
        self.assertContains(self.client.get("/"), "ca-pub-2764358688362585")

    def test_resimsiz_haber_yer_tutucuyla(self):
        self.assertContains(self.client.get(reverse("kategori_haberleri", args=[self.kategori.pk])), "haber-kart--resimsiz")

    def test_olmayan_haber_404(self):
        self.assertEqual(self.client.get(reverse("haber_detay", args=[99999])).status_code, 404)


class AdminTests(SiteTestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser("sami-test", "s@example.com", "x-test-pass-1"))

    def test_admin_pano_200(self):
        self.haber(aktif_mi=False)
        response = self.client.get("/artvizyon-sami/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Yeni Haber Ekle")
        self.assertEqual(response.context["pano"]["taslak"], 1)

    def test_admin_haber_ekle_sayfasi_200(self):
        self.assertEqual(self.client.get("/artvizyon-sami/haberler/haber/add/").status_code, 200)

    def test_admin_haber_listesi_ve_reklam_200(self):
        self.haber()
        for url in ("/artvizyon-sami/haberler/haber/", "/artvizyon-sami/haberler/reklam/",
                    "/artvizyon-sami/haberler/reklam/add/", "/artvizyon-sami/haberler/reklamtarifesi/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)


class SitemapTests(SiteTestCase):
    def test_sitemap_dogru_alan_adini_kullanir(self):
        self.haber(icerik="<p>" + "kelime " * 200 + "</p>")
        response = self.client.get("/sitemap.xml")
        self.assertContains(response, "https://www.artvizyonhaber.com/haber/")
        self.assertNotContains(response, "example.com")


class RobotsTests(SiteTestCase):
    def test_robots_dogru_sitemap(self):
        r = self.client.get("/robots.txt")
        body = b"".join(r.streaming_content).decode()
        self.assertIn("Sitemap: https://www.artvizyonhaber.com/sitemap.xml", body)
        self.assertNotIn("artvinvizyonu.com", body)


class AnalyticsTests(SiteTestCase):
    def test_google_etiketi_her_sayfada(self):
        self.assertContains(self.client.get("/"), "GTM-WF5NQHL6")
