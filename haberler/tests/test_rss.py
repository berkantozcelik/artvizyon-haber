from datetime import timedelta

from django.utils import timezone

from .yardimci import SiteTestCase, test_resmi


class RssTests(SiteTestCase):
    def test_yayindaki_haber_resmiyle_gorunur(self):
        self.haber(baslik="Hopa'da yol çalışması", ozet="Kısa özet", resim=test_resmi())
        r = self.client.get("/rss/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("application/rss+xml", r["Content-Type"])
        metin = r.content.decode()
        self.assertIn("Hopa'da yol çalışması", metin)
        self.assertIn("Kısa özet", metin)
        self.assertIn("<media:content", metin)
        self.assertIn("<enclosure", metin)
        self.assertIn("https://", metin)

    def test_taslak_ve_zamanlanmis_haber_gorunmez(self):
        self.haber(baslik="Taslak haber", aktif_mi=False)
        self.haber(baslik="Yarının haberi", yayin_tarihi=timezone.now() + timedelta(hours=2))
        metin = self.client.get("/rss/").content.decode()
        self.assertNotIn("Taslak haber", metin)
        self.assertNotIn("Yarının haberi", metin)

    def test_ozet_yoksa_icerikten_duz_metin(self):
        self.haber(baslik="Özetsiz", icerik="<p>Birinci <strong>paragraf</strong></p>")
        self.assertIn("Birinci paragraf", self.client.get("/rss/").content.decode())

    def test_kategori_beslemesi(self):
        from haberler.models import Kategori
        spor = Kategori.objects.create(isim="Spor")
        self.haber(baslik="Artvin Spor kazandı", kategori=spor)
        self.haber(baslik="Gündem haberi")
        metin = self.client.get(f"/rss/{spor.slug}/").content.decode()
        self.assertIn("Artvin Spor kazandı", metin)
        self.assertNotIn("Gündem haberi", metin)
        self.assertEqual(self.client.get("/rss/olmayan-kategori/").status_code, 404)

    def test_tam_metin_beslemesi(self):
        self.haber(baslik="Uzun haber", icerik='<p>Tam metin burada.</p><img src="/media/a.jpg">', resim=test_resmi())
        metin = self.client.get("/rss/tam/").content.decode()
        self.assertIn("<content:encoded>", metin)
        self.assertIn("Tam metin burada.", metin)
        self.assertIn("https://www.artvizyonhaber.com/media/a.jpg", metin)
        self.assertNotIn("<content:encoded>", self.client.get("/rss/").content.decode())

    def test_kisa_ozet_metinle_tamamlanir(self):
        self.haber(baslik="Kısa", ozet="Kısa özet.", icerik="<p>" + "Uzun metin cümlesi. " * 30 + "</p>")
        metin = self.client.get("/rss/").content.decode()
        self.assertIn("Kısa özet. Uzun metin cümlesi.", metin)
