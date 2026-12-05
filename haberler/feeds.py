"""RSS beslemeleri: haber uygulamaları (Bundle, Flipboard, Feedly vb.) haberleri buradan çeker.

/rss/                  -> son 50 haber
/rss/<kategori-slug>/  -> o kategorinin son 50 haberi
Yalnızca yayında olan (saati gelmiş) haberler görünür; zamanlanmış haberler saati gelince eklenir.
"""
from django.contrib.sites.models import Site
from django.contrib.syndication.views import Feed
from django.shortcuts import get_object_or_404
from django.utils.feedgenerator import Enclosure, Rss201rev2Feed
from django.utils.html import strip_tags
from django.utils.text import Truncator

from .models import Haber, Kategori

ADET = 50


class ResimliRss(Rss201rev2Feed):
    """Standart RSS 2.0 + her haberin kapak resmi için <media:content> (çoğu uygulama bunu okur)."""

    def rss_attributes(self):
        nitelikler = super().rss_attributes()
        nitelikler["xmlns:media"] = "http://search.yahoo.com/mrss/"
        return nitelikler

    def add_item_elements(self, handler, item):
        super().add_item_elements(handler, item)
        if item.get("resim_url"):
            handler.addQuickElement("media:content", "", {"url": item["resim_url"], "medium": "image",
                                                          "type": "image/jpeg"})


class SonHaberler(Feed):
    feed_type = ResimliRss
    link = "/"
    description = "Artvin'den son dakika ve yerel haberler — Gazeteci Sami Özçelik"
    language = "tr"

    def get_object(self, request, slug=None):
        return get_object_or_404(Kategori, slug=slug) if slug else None

    def title(self, kategori):
        return f"Artvizyon Haber — {kategori.isim}" if kategori else "Artvizyon Haber"

    def items(self, kategori):
        qs = Haber.objects.yayinda().select_related("kategori")
        if kategori:
            qs = qs.filter(kategori=kategori)
        return qs.order_by("-yayin_tarihi")[:ADET]

    def item_title(self, haber):
        return haber.baslik

    def item_description(self, haber):
        metin = haber.ozet or strip_tags(haber.icerik)
        return Truncator(" ".join(metin.split())).chars(400)

    def item_pubdate(self, haber):
        return haber.yayin_tarihi

    def item_categories(self, haber):
        return [haber.kategori.isim]

    def item_author_name(self, haber):
        return "Artvizyon Haber"

    def _resim_url(self, haber):
        if not haber.resim:
            return None
        return f"https://{Site.objects.get_current().domain}{haber.resim.url}"

    def item_enclosures(self, haber):
        url = self._resim_url(haber)
        if not url:
            return []
        try:
            boyut = str(haber.resim.size)
        except OSError:
            boyut = "0"
        return [Enclosure(url, boyut, "image/jpeg")]

    def item_extra_kwargs(self, haber):
        return {"resim_url": self._resim_url(haber)}
