from django.test import SimpleTestCase

from haberler.models import facebook_dikey_mi, get_facebook_embed

from .yardimci import SiteTestCase


class FacebookEmbedTests(SimpleTestCase):
    def test_video_adresleri_taninir(self):
        for url in [
            "https://www.facebook.com/albersam2001/videos/123456789",
            "https://www.facebook.com/reel/987654321",
            "https://www.facebook.com/watch/?v=123",
            "https://m.facebook.com/watch?v=123",
            "https://fb.watch/abcDEF/",
            "https://www.facebook.com/share/v/1AbCd/",
        ]:
            embed = get_facebook_embed(url)
            self.assertIsNotNone(embed, url)
            self.assertTrue(embed.startswith("https://www.facebook.com/plugins/video.php?href=https%3A%2F%2F"))

    def test_video_olmayan_adresler_reddedilir(self):
        for url in [None, "", "https://www.youtube.com/watch?v=abc", "https://www.facebook.com/albersam2001/posts/pfbid1",
                    "https://kotusite.com/facebook.com/reel/1"]:
            self.assertIsNone(get_facebook_embed(url), url)

    def test_reels_dikey(self):
        self.assertTrue(facebook_dikey_mi("https://www.facebook.com/reel/1"))
        self.assertFalse(facebook_dikey_mi("https://www.facebook.com/x/videos/1"))


class DetayVideoTests(SiteTestCase):
    def test_detay_sayfasi_facebook_oynaticisi_gosterir(self):
        h = self.haber(baslik="Videolu haber", video_link="https://www.facebook.com/reel/555")
        metin = self.client.get(h.get_absolute_url()).content.decode()
        self.assertIn("facebook.com/plugins/video.php?href=", metin)
        self.assertIn("fb-video--dikey", metin)
        self.assertNotIn("youtube.com/embed", metin)

    def test_youtube_eskisi_gibi(self):
        h = self.haber(baslik="YouTube haberi", video_link="https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        metin = self.client.get(h.get_absolute_url()).content.decode()
        self.assertIn("youtube", metin)
        self.assertNotIn("plugins/video.php", metin)
