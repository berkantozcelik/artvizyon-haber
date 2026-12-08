from django.contrib.auth.models import User
from django.urls import reverse

from haberler.models import Yorum

from .yardimci import SiteTestCase


class TaslakGorunurlukTests(SiteTestCase):
    def setUp(self):
        self.editor = User.objects.create_user("editor", password="x-test-pass-1", is_staff=True)

    def _kontrol(self, url):
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.editor)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_taslak_haber_okura_404_editore_200(self):
        self._kontrol(reverse("haber_detay", args=[self.haber(aktif_mi=False).pk]))

    def test_taslak_yazi_okura_404_editore_200(self):
        self._kontrol(reverse("yazi_detay", args=[self.yazi(aktif_mi=False).pk]))

    def test_taslak_siir_okura_404_editore_200(self):
        self._kontrol(reverse("siir_detay", args=[self.siir(aktif_mi=False).pk]))

    def test_taslak_okunma_sayisini_artirmaz_editor_bakinca(self):
        haber = self.haber(aktif_mi=False)
        self.client.force_login(self.editor)
        self.client.get(reverse("haber_detay", args=[haber.pk]))
        haber.refresh_from_db()
        self.assertEqual(haber.okunma_sayisi, 0)


class YorumTests(SiteTestCase):
    def test_girissiz_yorum_login_sayfasina_yonlenir(self):
        url = reverse("haber_detay", args=[self.haber().pk])
        response = self.client.post(url, {"govde": "Merhaba"})
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response["Location"])
        self.assertEqual(Yorum.objects.count(), 0)

    def test_girissiz_yazi_yorumu_hata_vermez(self):
        url = reverse("yazi_detay", args=[self.yazi().pk])
        response = self.client.post(url, {"govde": "Merhaba"})
        self.assertEqual(response.status_code, 302)

    def test_isimsiz_kullanici_yorumu_kullanici_adiyla(self):
        user = User.objects.create_user("okur42", password="x-test-pass-1")
        self.client.force_login(user)
        self.client.post(reverse("haber_detay", args=[self.haber().pk]), {"govde": "Güzel haber"})
        self.assertEqual(Yorum.objects.get().isim, "okur42")

    def test_adli_kullanici_yorumu_ad_soyadla(self):
        user = User.objects.create_user("okur", password="x-test-pass-1", first_name="Ali", last_name="Veli")
        self.client.force_login(user)
        self.client.post(reverse("haber_detay", args=[self.haber().pk]), {"govde": "Güzel"})
        self.assertEqual(Yorum.objects.get().isim, "Ali Veli")

    def test_siir_yorumu_kaydedilir(self):
        user = User.objects.create_user("okur", password="x-test-pass-1")
        self.client.force_login(user)
        siir = self.siir()
        response = self.client.post(reverse("siir_detay", args=[siir.pk]), {"govde": "Çok güzel"})
        self.assertEqual(response.status_code, 302)
        yorum = Yorum.objects.get()
        self.assertEqual(yorum.siir, siir)
        self.assertFalse(yorum.aktif)


class ZamanliYayinTests(SiteTestCase):
    def test_ileri_tarihli_haber_okura_gorunmez(self):
        from datetime import timedelta
        from django.utils import timezone
        h = self.haber(baslik="Gelecek Haber", yayin_tarihi=timezone.now() + timedelta(hours=2))
        self.assertEqual(self.client.get(reverse("haber_detay", args=[h.pk])).status_code, 404)
        self.assertNotContains(self.client.get("/"), "Gelecek Haber")
        self.assertNotContains(self.client.get("/sitemap.xml"), f"/haber/{h.pk}/")

    def test_saati_gelen_haber_gorunur(self):
        from datetime import timedelta
        from django.utils import timezone
        h = self.haber(baslik="Az Önceki Haber", yayin_tarihi=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.client.get(reverse("haber_detay", args=[h.pk])).status_code, 200)
        self.assertContains(self.client.get("/"), "Az Önceki Haber")

    def test_editor_ileri_tarihli_haberi_onizler(self):
        from datetime import timedelta
        from django.utils import timezone
        h = self.haber(yayin_tarihi=timezone.now() + timedelta(hours=2))
        self.client.force_login(User.objects.create_user("ed", password="x-test-pass-1", is_staff=True))
        self.assertEqual(self.client.get(reverse("haber_detay", args=[h.pk])).status_code, 200)


class FacebookOnizlemeTests(SiteTestCase):
    def test_zamanli_haberin_og_etiketleri_yalniz_facebook_tarayicisina_acik(self):
        from datetime import timedelta
        from django.utils import timezone
        h = self.haber(baslik="Yarının haberi", yayin_tarihi=timezone.now() + timedelta(hours=2))
        url = f"/haber/{h.pk}/"
        self.assertEqual(self.client.get(url).status_code, 404)
        r = self.client.get(url, HTTP_USER_AGENT="facebookexternalhit/1.1")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'og:title" content="Yarının haberi"')
        self.assertNotContains(r, h.icerik)

    def test_taslak_facebook_tarayicisina_da_kapali(self):
        from datetime import timedelta
        from django.utils import timezone
        h = self.haber(aktif_mi=False, yayin_tarihi=timezone.now() + timedelta(hours=2))
        r = self.client.get(f"/haber/{h.pk}/", HTTP_USER_AGENT="facebookexternalhit/1.1")
        self.assertEqual(r.status_code, 404)


class DizinlemeTests(SiteTestCase):
    """Vefat ilanları ve kısa haberler Google'a kapalı, site haritasında yok."""

    def _haber(self, kategori, kelime):
        from haberler.models import Haber, Kategori
        k, _ = Kategori.objects.get_or_create(isim=kategori)
        return Haber.objects.create(baslik=f"{kategori} {kelime}", icerik="<p>" + "kelime " * kelime + "</p>",
                                    kategori=k, aktif_mi=True)

    def test_kisa_ve_vefat_haberleri_noindex(self):
        uzun = self._haber("Gündem", 200)
        kisa = self._haber("Gündem", 60)
        vefat = self._haber("Vefat", 200)
        self.assertContains(self.client.get(uzun.get_absolute_url()), 'content="max-image-preview:large"')
        for h in (kisa, vefat):
            self.assertContains(self.client.get(h.get_absolute_url()), 'content="noindex, follow"')
        harita = self.client.get("/sitemap.xml").content.decode()
        self.assertIn(uzun.get_absolute_url(), harita)
        self.assertNotIn(kisa.get_absolute_url(), harita)
        self.assertNotIn(vefat.get_absolute_url(), harita)

    def test_kunye_hakkimizdaya_yonlenir(self):
        yanit = self.client.get("/kunye/")
        self.assertEqual(yanit.status_code, 301)
        self.assertEqual(yanit["Location"], "/hakkimizda/#kunye")
