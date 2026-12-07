from django.urls import reverse

from .yardimci import SiteTestCase


class AnasayfaTests(SiteTestCase):
    def test_anasayfa_ignores_yazar_without_son_yazisi(self):
        self.yazar(ad_soyad="Yazısı Olmayan Yazar", aktif_mi=True)
        response = self.client.get(reverse("anasayfa"))
        self.assertEqual(response.status_code, 200)


class SiirKutusuTests(SiteTestCase):
    def test_kisa_siir_tam_gosterilir(self):
        self.siir(siir_metni="<p>bir<br>iki<br>üç</p>", gunun_siiri_mi=True)
        self.assertTrue(self.client.get("/").context["gunun_siiri_kisa"])

    def test_uzun_siir_kisaltilir(self):
        self.siir(siir_metni="<p>" + "<br>".join(f"dize {i}" for i in range(12)) + "</p>", gunun_siiri_mi=True)
        self.assertFalse(self.client.get("/").context["gunun_siiri_kisa"])


class SonHaberlerTests(SiteTestCase):
    def test_son_haberler_en_yeni_manset_haberiyle_baslar(self):
        from datetime import timedelta
        from django.utils import timezone
        for i in range(10):
            self.haber(baslik=f"Manşet {i}", manset_mi=True, yayin_tarihi=timezone.now() - timedelta(hours=i))
        liste = list(self.client.get("/").context["haberler"])
        self.assertEqual(liste[0].baslik, "Manşet 0")

    def test_son_haberler_bolumu_en_yeni_haberi_gosterir(self):
        from datetime import timedelta
        from django.utils import timezone
        for i in range(6):
            h = self.haber(baslik=f"Haber {i}", yayin_tarihi=timezone.now() - timedelta(hours=i))
        html = self.client.get("/").content.decode()
        bolum = html[html.index("Son Haberler</h2>"):]
        self.assertIn("Haber 0", bolum[:3000])
