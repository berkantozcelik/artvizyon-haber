// Register service worker and handle add-to-home prompt
(function() {
  if (!("serviceWorker" in navigator)) return;
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/static/js/sw.js").catch((err) => console.warn("SW registration failed", err));
  });

  let deferredPrompt;
  const installBanner = document.getElementById("pwa-install");
  const installBtn = document.getElementById("pwa-install-btn");
  const installClose = document.getElementById("pwa-install-close");

  // Bant sadece telefonda, çerez bildirimi kabul edildikten sonra ve kapatılmamışsa gösterilir.
  const uygun = () => {
    let kabul = false, kapali = false;
    try { kabul = !!localStorage.getItem("cookies_accepted"); kapali = !!localStorage.getItem("pwa_kapatildi"); } catch (e) {}
    return window.matchMedia("(max-width: 767px)").matches && kabul && !kapali;
  };
  const goster = () => { if (deferredPrompt && installBanner && uygun()) installBanner.classList.add("show"); };

  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferredPrompt = e;
    goster();
  });
  document.addEventListener("click", (e) => {
    if (e.target && e.target.id === "cerez-kabul") setTimeout(goster, 1500);
  });

  if (installBtn) {
    installBtn.addEventListener("click", async () => {
      if (!deferredPrompt) return;
      deferredPrompt.prompt();
      await deferredPrompt.userChoice;
      deferredPrompt = null;
      installBanner.classList.remove("show");
    });
  }

  if (installClose) {
    installClose.addEventListener("click", () => {
      if (installBanner) installBanner.classList.remove("show");
      try { localStorage.setItem("pwa_kapatildi", "1"); } catch (e) {}
    });
  }
})();
