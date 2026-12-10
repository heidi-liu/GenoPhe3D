/* ==========================================================================
   Language switch.

   Both languages are already in the static HTML (see css/i18n.css), so this
   file only has to:

     * read the remembered choice (or ?lang=zh in the URL),
     * put it on <html data-lang="...">, which is what CSS keys off,
     * keep the EN / 中文 buttons in sync,
     * remember the next choice in localStorage,
     * announce the change so page scripts can refresh dynamic text.

   Nothing is translated at runtime: no text is fetched, parsed or generated.
   ========================================================================== */

(function () {
  "use strict";

  var STORAGE_KEY = "genophe3d-lang";
  var root = document.documentElement;

  function readUrlLang() {
    try {
      var fromUrl = new URLSearchParams(window.location.search).get("lang");
      if (fromUrl === "zh" || fromUrl === "en") {
        return fromUrl;
      }
    } catch (error) {
      /* URLSearchParams unavailable - fall through to storage */
    }
    return null;
  }

  function readStoredLang() {
    try {
      var stored = window.localStorage.getItem(STORAGE_KEY);
      if (stored === "zh" || stored === "en") {
        return stored;
      }
    } catch (error) {
      /* storage blocked (private mode) - keep the default */
    }
    return null;
  }

  function current() {
    var value = root.getAttribute("data-lang");
    return value === "zh" ? "zh" : "en";
  }

  function syncButtons(lang) {
    var buttons = document.querySelectorAll("[data-lang-btn]");
    Array.prototype.forEach.call(buttons, function (button) {
      var active = button.getAttribute("data-lang-btn") === lang;
      button.setAttribute("aria-pressed", active ? "true" : "false");
    });
  }

  function apply(lang, options) {
    var next = lang === "zh" ? "zh" : "en";
    var persist = !options || options.persist !== false;

    root.setAttribute("data-lang", next);
    root.setAttribute("lang", next === "zh" ? "zh-CN" : "en");
    syncButtons(next);
    document.querySelectorAll("[data-localized-shot]").forEach(function (image) {
      var src = image.getAttribute("src").replace(/(Shots\/)(en|zh)\//, "$1" + next + "/");
      if (image.getAttribute("src") !== src) image.setAttribute("src", src);
      if (image.dataset.altZh) {
        image.dataset.altEn = image.dataset.altEn || image.alt;
        image.alt = next === "zh" ? image.dataset.altZh : image.dataset.altEn;
      }
    });

    if (persist) {
      try {
        window.localStorage.setItem(STORAGE_KEY, next);
      } catch (error) {
        /* ignore - the choice simply will not survive a reload */
      }
    }

    document.dispatchEvent(
      new CustomEvent("genophe3d:lang", { detail: { lang: next } })
    );
  }

  function bind() {
    /* The inline head script already painted the right language; this call
       only makes the state authoritative (and lets ?lang=en override a stored
       preference without a flash of the wrong language). */
    var fromUrl = readUrlLang();
    if (fromUrl) {
      apply(fromUrl);
    } else {
      apply(readStoredLang() || current(), { persist: false });
    }

    document.addEventListener("click", function (event) {
      var button = event.target.closest("[data-lang-btn]");
      if (!button) {
        return;
      }
      event.preventDefault();
      apply(button.getAttribute("data-lang-btn"));
    });

    /* Keep the button state correct in case a browser restores a cached page
       with a different root attribute than the one it painted with. */
    syncButtons(current());
  }

  window.GenoPhe3DLang = {
    current: current,
    apply: apply
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bind);
  } else {
    bind();
  }
})();
