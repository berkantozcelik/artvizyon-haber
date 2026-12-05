// Facebook profil sayfasında çalıştırılır (tarayıcı aracının javascript özelliğiyle).
// window.__topla() her çağrıldığında ekranda görünen gönderileri window.__toplanan içine ekler;
// sayfa aşağı kaydırıldıkça tekrar çağrılmalıdır. Sonunda window.__sonuc() JSON döndürür.
window.__toplanan = window.__toplanan || {};
window.__topla = () => {
  const MESAJ = 'div[data-ad-preview="message"], div[data-ad-comet-preview="message"]';
  for (const b of [...document.querySelectorAll('div[role=button]')]
    .filter(b => b.innerText.trim() === 'Daha fazlasını gör' && b.closest(MESAJ))) b.click();
  for (const m of document.querySelectorAll(MESAJ)) {
    let k = m;
    for (let i = 0; i < 12 && k; i++) {
      k = k.parentElement;
      if (k && k.querySelector('a[href*="/posts/"], a[href*="/photos/"], a[href*="/videos/"], a[href*="/reel/"]') && k.querySelector('img')) break;
    }
    if (!k) continue;
    const link = [...k.querySelectorAll('a[href]')].map(a => a.href)
      .find(h => /\/posts\/pfbid|\/photos\/|\/videos\/|\/reel\//.test(h)) || '';
    const harici = [...k.querySelectorAll('a[href]')].map(a => a.href)
      .find(h => /artvizyonhaber\.com/.test(h) || /l\.facebook\.com\/l\.php\?u=https?%3A%2F%2F(www\.)?artvizyonhaber/.test(h)) || '';
    const imgs = [...k.querySelectorAll('img')].filter(i => i.naturalWidth >= 300 && !m.contains(i)).map(i => i.src);
    const zaman = [...k.querySelectorAll('a[href] span, a[aria-label]')]
      .map(e => e.getAttribute('aria-label') || e.innerText)
      .find(t => /^\d+\s?(dk|s|g|d)$/.test((t || '').trim())) || '';
    const video = !!k.querySelector('video') || /\/reel\/|\/videos\//.test(link);
    // Videonun kendi adresi (siteye Facebook oynatıcısıyla gömülür)
    const video_link = (video && ([...k.querySelectorAll('a[href]')].map(a => a.href)
      .find(h => /facebook\.com\/(?:[^/?#]+\/videos\/\d+|reel\/\d+|watch\/?\?v=\d+)/.test(h)) || '')
      .replace(/(\/videos\/\d+|\/reel\/\d+)[^]*$/, '$1')) || '';
    const metin = m.innerText.replace(/Daha azını gör$/, '').trim();
    const id = (link.match(/pfbid\w+|reel\/\d+|videos\/\d+|photos\/[^/]+\/\d+/) || [''])[0] || ('metin:' + metin.slice(0, 40));
    window.__toplanan[id] = { id, link: link.split('?')[0], zaman, video, video_link, site_linki: !!harici, imgs: imgs.slice(0, 4), metin };
  }
  return Object.keys(window.__toplanan).length;
};
window.__sonuc = () => JSON.stringify(Object.values(window.__toplanan));
