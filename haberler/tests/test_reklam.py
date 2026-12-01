from datetime import timedelta

from django.template import Context, Template
from django.urls import reverse
from django.utils import timezone

from haberler.models import Reklam
from haberler.reklam import reklam_sec

from .yardimci import SiteTestCase, test_resmi


class ReklamTests(SiteTestCase):
    def reklam(self, **kw):
        simdi = timezone.now()
        kw.setdefault("ad", "Lüks Artvin")
        kw.setdefault("gorsel", test_resmi("r.jpg"))
        kw.setdefault("link", "https://example.com/")
        kw.setdefault("konum", "yan_kare")
        kw.setdefault("baslangic", simdi - timedelta(days=1))
        kw.setdefault("bitis", simdi + timedelta(days=10))
        return Reklam.objects.create(**kw)

    def test_suresi_bitmis_reklam_gosterilmez(self):
        simdi = timezone.now()
        self.reklam(baslangic=simdi - timedelta(days=10), bitis=simdi - timedelta(days=1))
        self.assertIsNone(reklam_sec("yan_kare"))

    def test_baslamamis_reklam_gosterilmez(self):
        self.reklam(baslangic=timezone.now() + timedelta(days=1))
        self.assertIsNone(reklam_sec("yan_kare"))

    def test_pasif_reklam_gosterilmez(self):
        self.reklam(aktif_mi=False)
        self.assertIsNone(reklam_sec("yan_kare"))

    def test_baska_konumdaki_reklam_gosterilmez(self):
        self.reklam(konum="ust_banner")
        self.assertIsNone(reklam_sec("yan_kare"))

    def test_yayindaki_reklam_secilir_ve_gosterim_artar(self):
        r = self.reklam()
        self.assertEqual(reklam_sec("yan_kare"), r)
        r.refresh_from_db()
        self.assertEqual(r.gosterim, 1)

    def test_tiklama_sayilir_ve_yonlenir(self):
        r = self.reklam(link="https://luksartvin.com/")
        response = self.client.get(reverse("reklam_tikla", args=[r.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "https://luksartvin.com/")
        r.refresh_from_db()
        self.assertEqual(r.tiklama, 1)

    def test_suresi_bitmis_reklam_tiklamasi_yine_yonlenir(self):
        simdi = timezone.now()
        r = self.reklam(baslangic=simdi - timedelta(days=10), bitis=simdi - timedelta(days=1))
        self.assertEqual(self.client.get(reverse("reklam_tikla", args=[r.pk])).status_code, 302)

    def test_reklam_yoksa_tag_bos_doner(self):
        html = Template("{% load reklam_tags %}[{% reklam 'yan_kare' %}]").render(Context({}))
        self.assertEqual(html.strip(), "[]")

    def test_reklam_tag_link_ve_gorsel_basar(self):
        r = self.reklam()
        html = Template("{% load reklam_tags %}{% reklam 'yan_kare' %}").render(Context({}))
        self.assertIn(reverse("reklam_tikla", args=[r.pk]), html)
        self.assertIn(r.gorsel.url, html)
        self.assertIn("sponsored", html)

    def test_kalan_gun(self):
        r = self.reklam(bitis=timezone.now() + timedelta(days=3, hours=1))
        self.assertEqual(r.kalan_gun, 3)

    def test_ortaya_reklam_ikinci_paragraftan_sonra(self):
        self.reklam(konum="haber_ici")
        icerik = "".join(f"<p>p{i}</p>" for i in range(6))
        html = Template("{% load reklam_tags %}{{ icerik|ortaya_reklam:'haber_ici' }}").render(Context({"icerik": icerik}))
        self.assertLess(html.index("p1"), html.index("reklam--haber_ici"))
        self.assertLess(html.index("reklam--haber_ici"), html.index("p2"))

    def test_ortaya_reklam_reklam_yoksa_icerik_ayni(self):
        html = Template("{% load reklam_tags %}{{ icerik|ortaya_reklam:'haber_ici' }}").render(Context({"icerik": "<p>a</p>"}))
        self.assertEqual(html, "<p>a</p>")


class TarifeTests(SiteTestCase):
    def test_tarife_sayfasi_200_ve_fiyatlar_gorunur(self):
        response = self.client.get(reverse("reklam_tarifesi"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Üst Banner")
        self.assertContains(response, "5.000 ₺")
