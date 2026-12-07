from datetime import timedelta

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from haberler.models import Haber, Kategori

from .yardimci import GECICI_MEDIA, SiteTestCase, test_resmi

ANAHTAR = "test-anahtar-123"


@override_settings(HABER_API_TOKEN=ANAHTAR)
class HaberApiTests(SiteTestCase):
    def setUp(self):
        import os
        os.makedirs(GECICI_MEDIA, exist_ok=True)
        Image.new("RGB", (64, 64), "green").save(f"{GECICI_MEDIA}/site-logo.png")

    def gonder(self, anahtar=ANAHTAR, **veri):
        veri.setdefault("facebook_id", "fb_1")
        veri.setdefault("baslik", "Hopa'da yol çalışması")
        veri.setdefault("icerik", "<p>Metin</p>")
        veri.setdefault("kategori", "Gündem")
        return self.client.post(reverse("api_haber_yukle"), veri, HTTP_AUTHORIZATION=f"Bearer {anahtar}")

    def test_anahtarsiz_istek_reddedilir(self):
        self.assertEqual(self.gonder(anahtar="yanlis").status_code, 401)
        self.assertEqual(Haber.objects.count(), 0)

    @override_settings(HABER_API_TOKEN="")
    def test_anahtar_tanimsizsa_kapali(self):
        self.assertEqual(self.gonder(anahtar="").status_code, 401)

    def test_fotolu_haber_yuklenir_kapak_16_9(self):
        r = self.gonder(foto=test_resmi())
        self.assertEqual(r.status_code, 201)
        h = Haber.objects.get()
        self.assertEqual(h.facebook_id, "fb_1")
        self.assertEqual(r.json()["resim"], h.resim.url)
        im = Image.open(h.resim.path)
        self.assertAlmostEqual(im.width / im.height, 16 / 9, delta=0.02)

    def test_fotosuz_haber_yazili_kart(self):
        self.gonder()
        self.assertEqual(Image.open(Haber.objects.get().resim.path).size, (1600, 900))

    def test_ayni_gonderi_iki_kez_yuklenmez(self):
        self.gonder()
        r = self.gonder()
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["var_olan"])
        self.assertEqual(Haber.objects.count(), 1)

    def test_zamanli_haber_saatinde_gorunur(self):
        ileri = (timezone.now() + timedelta(hours=3)).isoformat()
        self.gonder(yayin_tarihi=ileri)
        h = Haber.objects.get()
        self.assertTrue(h.zamanlanmis_mi)
        self.assertEqual(self.client.get(h.get_absolute_url()).status_code, 404)

    def test_taslak(self):
        self.gonder(taslak="1")
        self.assertFalse(Haber.objects.get().aktif_mi)

    def test_bilinmeyen_kategori_400(self):
        self.assertEqual(self.gonder(kategori="Yok Böyle").status_code, 400)

    def test_vefat_kategorisi_mansete_cikmaz(self):
        self.gonder(kategori="Vefat", baslik="Emekli öğretmen vefat etti")
        h = Haber.objects.get()
        self.assertEqual(h.kategori.isim, "Vefat")
        self.assertFalse(h.manset_mi)
        self.assertContains(self.client.get("/"), "Vefat ve Taziye")

    def test_resim_olmayan_dosya_reddedilir(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        r = self.gonder(foto=SimpleUploadedFile("x.jpg", b"resim degil", content_type="image/jpeg"))
        self.assertEqual(r.status_code, 400)

    def test_sozluk(self):
        r = self.client.get(reverse("api_sozluk"), HTTP_AUTHORIZATION=f"Bearer {ANAHTAR}")
        self.assertIn("Gündem", r.json()["kategoriler"])
        self.assertIn("Vefat", r.json()["kategoriler"])

    def test_facebook_video_linki_kaydedilir(self):
        link = "https://www.facebook.com/albersam2001/videos/123456789"
        r = self.gonder(video_link=link)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Haber.objects.get().video_link, link)

    def test_gecersiz_video_linki_reddedilir(self):
        r = self.gonder(video_link="https://ornek.com/video.mp4")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Haber.objects.count(), 0)

    def test_kapak_guncellenir(self):
        self.gonder()
        eski = Haber.objects.get().resim.name
        r = self.client.post(reverse("api_kapak_guncelle"), {"facebook_id": "fb_1", "foto": test_resmi()},
                             HTTP_AUTHORIZATION=f"Bearer {ANAHTAR}")
        self.assertEqual(r.status_code, 200)
        self.assertNotEqual(Haber.objects.get().resim.name, eski)

    def test_kapak_guncelleme_yetki_ve_bilinmeyen(self):
        self.assertEqual(self.client.post(reverse("api_kapak_guncelle"), {"facebook_id": "fb_1"}).status_code, 401)
        r = self.client.post(reverse("api_kapak_guncelle"), {"facebook_id": "yok", "foto": test_resmi()},
                             HTTP_AUTHORIZATION=f"Bearer {ANAHTAR}")
        self.assertEqual(r.status_code, 404)

    def test_haber_guncellenir(self):
        self.gonder()
        h = Haber.objects.get()
        r = self.client.post(reverse("api_haber_guncelle"),
                             {"facebook_id": "fb_1", "baslik": "Yeni başlık", "icerik": "<p>Yeni metin</p>",
                              "video_link": "https://www.facebook.com/reel/123"},
                             HTTP_AUTHORIZATION=f"Bearer {ANAHTAR}")
        self.assertEqual(r.status_code, 200)
        g = Haber.objects.get()
        self.assertEqual((g.baslik, g.icerik, g.video_link), ("Yeni başlık", "<p>Yeni metin</p>", "https://www.facebook.com/reel/123"))
        self.assertEqual((g.ozet, g.yayin_tarihi, g.resim.name), (h.ozet, h.yayin_tarihi, h.resim.name))

    def test_haber_guncelleme_yetki_ve_bilinmeyen(self):
        self.assertEqual(self.client.post(reverse("api_haber_guncelle"), {"facebook_id": "fb_1"}).status_code, 401)
        r = self.client.post(reverse("api_haber_guncelle"), {"facebook_id": "yok", "baslik": "x"},
                             HTTP_AUTHORIZATION=f"Bearer {ANAHTAR}")
        self.assertEqual(r.status_code, 404)
