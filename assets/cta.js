/* 방송집템 — CTA 클릭 계측(GA4)과 모바일 하단 구매 바. 외부 라이브러리 없음.
 * 이벤트: click_original_product(원상품) / click_alternative_product(대체템·대안)
 *  — 어느 버튼이든 data-ga-event 값이 그대로 gtag('event', ...)로 전송된다.
 * (공유 클릭 click_share 는 share.js 에서 보낸다) */
(function () {
  "use strict";

  function track(name, params) {
    if (typeof window.gtag === "function") {
      window.gtag("event", name, params);
    }
  }

  Array.prototype.forEach.call(document.querySelectorAll("[data-ga-event]"), function (el) {
    el.addEventListener("click", function () {
      track(el.getAttribute("data-ga-event"), {
        item_slug: el.getAttribute("data-ga-item") || "",
        placement: el.getAttribute("data-ga-placement") || "",
        link_url: el.href || ""
      });
    });
  });

  /* 모바일 하단 구매 바 — 첫 화면 CTA를 지나 스크롤하면 나타나고, × 로 닫으면
   * 이번 방문(탭 세션) 동안은 다시 뜨지 않는다. */
  var bar = document.querySelector("[data-sticky]");
  if (!bar) return;

  var KEY = "bz-sticky-dismissed:" + location.pathname;
  var dismissed = false;
  try { dismissed = window.sessionStorage.getItem(KEY) === "1"; } catch (e) { dismissed = false; }

  if (dismissed) {
    if (bar.parentNode) bar.parentNode.removeChild(bar);
    return;
  }

  var closeBtn = bar.querySelector("[data-sticky-close]");
  if (closeBtn) {
    closeBtn.addEventListener("click", function () {
      bar.removeAttribute("data-sticky-on");
      document.body.classList.remove("has-sticky");
      try { window.sessionStorage.setItem(KEY, "1"); } catch (e) { /* 저장 불가 환경 무시 */ }
      if (bar.parentNode) bar.parentNode.removeChild(bar);
    });
  }

  function onScroll() {
    var y = window.pageYOffset || document.documentElement.scrollTop || 0;
    var on = y > 420;
    if (on) {
      bar.setAttribute("data-sticky-on", "");
    } else {
      bar.removeAttribute("data-sticky-on");
    }
    document.body.classList.toggle("has-sticky", on);
  }

  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();
})();
