from django.urls import reverse

from .yardimci import SiteTestCase


class AramaTests(SiteTestCase):
    def ara(self, q, **params):
        return self.client.get(reverse("arama"), {"q": q, **params})

    def test_arama_kose_yazisi_ve_siir_bulur(self):
        self.haber(baslik="Kaçkar haberi")
        self.yazi(baslik="Kaçkar üzerine yazı")
        self.siir(baslik="Kaçkar türküsü")
        self.haber(baslik="Kaçkar taslak", aktif_mi=False)
        sonuclar = self.ara("Kaçkar").context["sonuclar"]
        self.assertEqual(sorted(s.tur for s in sonuclar), ["Haber", "Köşe Yazısı", "Şiir"])

    def test_arama_bos_sorgu(self):
        response = self.ara("   ")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["sonuclar"])

    def test_arama_sayfalama(self):
        for i in range(25):
            self.haber(baslik=f"Çoruh {i}")
        response = self.ara("Çoruh", page=2)
        self.assertEqual(len(response.context["sonuclar"]), 5)

    def test_arama_turkce_kucuk_harf(self):
        self.haber(baslik="Çoruh Nehri taştı")
        self.haber(baslik="İSTANBUL yolu")
        self.assertEqual(len(self.ara("çoruh").context["sonuclar"]), 1)
        self.assertEqual(len(self.ara("istanbul").context["sonuclar"]), 1)
