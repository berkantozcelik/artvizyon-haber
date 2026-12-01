from io import BytesIO

from PIL import Image

from haberler.araclar.gorsel import kapak_olustur, profesyonel_kapak

from .yardimci import SiteTestCase, test_resmi


def resim(g, y):
    return Image.new("RGB", (g, y), (120, 160, 90))


class GorselTests(SiteTestCase):
    def test_yatay_foto_16_9_kirpilir(self):
        g, y = kapak_olustur(resim(800, 600)).size
        self.assertAlmostEqual(g / y, 16 / 9, delta=0.01)
        self.assertEqual(y, 450)

    def test_dikey_foto_kirpilmaz_genisletilir(self):
        g, y = kapak_olustur(resim(480, 600)).size
        self.assertEqual(y, 600)
        self.assertAlmostEqual(g / y, 16 / 9, delta=0.01)

    def test_kucuk_dikey_foto_en_az_450(self):
        self.assertEqual(kapak_olustur(resim(100, 200)).size[1], 450)

    def test_png_seffaf_jpeg_olur(self):
        im = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
        b = BytesIO(); im.save(b, "PNG")
        self.assertEqual(Image.open(BytesIO(profesyonel_kapak(b.getvalue()))).format, "JPEG")

    def test_haber_kaydinda_resim_16_9_olur(self):
        h = self.haber(resim=test_resmi())
        im = Image.open(h.resim.path)
        self.assertAlmostEqual(im.width / im.height, 16 / 9, delta=0.02)
