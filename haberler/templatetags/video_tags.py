from django import template
import re
import html

from haberler.models import facebook_dikey_mi, get_facebook_embed, get_youtube_embed

register = template.Library()

@register.filter
def youtube_gom(value):
    """
    Yazı içindeki [video=LINK] etiketlerini bulur ve
    YouTube (Normal + Shorts) iframe koduna çevirir.
    """
    if not value:
        return ""

    # [video=...] kalıbını yakalar
    pattern = re.compile(r'\[video=(.*?)\]')

    def cevirici(match):
        link = html.unescape(match.group(1).strip())
        if get_facebook_embed(link):
            return facebook_oynatici(link)
        embed_url = get_youtube_embed(link)
        if not embed_url:
            return ""
        return f'''
        <div class="video-container" style="position: relative; padding-bottom: 56.25%; height: 0; overflow: hidden; max-width: 100%; margin: 30px 0; border-radius: 8px; border: 1px solid #eee; background-color: #000;">
            <iframe 
                src="{embed_url}" 
                style="position: absolute; top: 0; left: 0; width: 100%; height: 100%;" 
                frameborder="0" loading="lazy"
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                referrerpolicy="strict-origin-when-cross-origin"
                allowfullscreen>
            </iframe>
        </div>
        '''

    value = pattern.sub(cevirici, value)
    # Kendi paragrafında tek başına duran Facebook video linki (düz yazı ya da <a>) -> oynatıcı
    return TEK_LINK_PARAGRAF.sub(_paragraf_cevir, value)


TEK_LINK_PARAGRAF = re.compile(
    r'<p[^>]*>\s*(?:<a[^>]*href="([^"]+)"[^>]*>[^<]*</a>|(https?://[^\s<]+))\s*(?:<br\s*/?>\s*)?</p>',
    re.IGNORECASE,
)


def facebook_oynatici(link):
    embed = html.escape(get_facebook_embed(link))
    sinif = "fb-video fb-video--dikey" if facebook_dikey_mi(link) else "fb-video"
    return (f'<div class="{sinif} my-4"><iframe src="{embed}" loading="lazy" scrolling="no" '
            'allow="autoplay; clipboard-write; encrypted-media; picture-in-picture; web-share" '
            'allowfullscreen></iframe></div>')


def _paragraf_cevir(m):
    link = html.unescape(m.group(1) or m.group(2))
    return facebook_oynatici(link) if get_facebook_embed(link) else m.group(0)


@register.filter
def first_stanza(value):
    if not value:
        return ""
    text = value.strip()
    match = re.search(r'<p[^>]*>.*?</p>', text, flags=re.IGNORECASE | re.DOTALL)
    if match:
        return match.group(0)
    parts = re.split(r'(?:<br\s*/?>\s*){2,}', text, maxsplit=1, flags=re.IGNORECASE)
    if parts:
        return parts[0]
    parts = re.split(r'\n\s*\n', text, maxsplit=1)
    return parts[0] if parts else text
