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
