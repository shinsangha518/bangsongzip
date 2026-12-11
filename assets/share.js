/* 방송집템 공유 바 — 링크 복사 / navigator.share 공유. 외부 라이브러리 없음. */
(function () {
  "use strict";

  var bars = document.querySelectorAll("[data-share]");
  if (!bars.length) return;

  function track(name, params) {
    if (typeof window.gtag === "function") window.gtag("event", name, params);
  }

  function canonicalUrl() {
    var link = document.querySelector('link[rel="canonical"]');
    var url = (link && link.href) ? link.href : window.location.href;
    return url.split("#")[0].split("?")[0];
  }

  function legacyCopy(text) {
    var area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "absolute";
    area.style.left = "-9999px";
    document.body.appendChild(area);
    area.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (err) { ok = false; }
    document.body.removeChild(area);
    return ok;
  }

  function copyLink(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text).then(function () {
        return true;
      }, function () {
        return legacyCopy(text);
      });
    }
    return Promise.resolve(legacyCopy(text));
  }

  function feedbackOf(bar) {
    return bar.querySelector(".share-feedback");
  }

  function say(bar, message) {
    var el = feedbackOf(bar);
    if (!el) return;
    el.textContent = message;
    el.removeAttribute("hidden");
    window.clearTimeout(el._timer);
    el._timer = window.setTimeout(function () {
      el.textContent = "";
      el.setAttribute("hidden", "");
    }, 2600);
  }

  function copied(bar, ok) {
    say(bar, ok ? "링크를 복사했어요!" : "주소창의 주소를 복사해 주세요.");
  }

  Array.prototype.forEach.call(bars, function (bar) {
    var copyBtn = bar.querySelector("[data-share-copy]");
    var shareBtn = bar.querySelector("[data-share-native]");
    var url = canonicalUrl();

    if (copyBtn) {
      copyBtn.addEventListener("click", function () {
        track("click_share", { method: "copy" });
        copyLink(url).then(function (ok) { copied(bar, ok); });
      });
    }

    if (shareBtn) {
      if (!navigator.share) shareBtn.setAttribute("aria-label", "링크 복사(공유 미지원 환경)");
      shareBtn.addEventListener("click", function () {
        track("click_share", { method: navigator.share ? "native" : "copy" });
        var data = {
          title: document.title,
          text: document.title,
          url: url
        };
        if (navigator.share) {
          navigator.share(data).catch(function (err) {
            if (err && err.name === "AbortError") return;
            copyLink(url).then(function (ok) { copied(bar, ok); });
          });
          return;
        }
        copyLink(url).then(function (ok) { copied(bar, ok); });
      });
    }
  });
})();
