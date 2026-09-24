/* ==========================================================================
   GenoPhe3D — language switching
   English is authored directly in the HTML, so the page is complete and
   readable with JavaScript disabled. Chinese lives in data-zh* attributes
   and is swapped in when the reader asks for it. The choice persists in
   localStorage and can be forced with ?lang=en or ?lang=zh.
   ========================================================================== */

(function () {
  "use strict";

  var STORE_KEY = "genophe3d-lang";
  var LANGS = ["en", "zh"];

  /* Each rule maps an attribute holding a Chinese value to the property it
     replaces, plus the getter used once to remember the English original. */
  var RULES = [
    {
      attr: "data-zh",
      capture: function (el) {
        return el.textContent;
      },
      apply: function (el, value) {
        el.textContent = value;
      }
    },
    {
      attr: "data-zh-html",
      capture: function (el) {
        return el.innerHTML;
      },
      apply: function (el, value) {
        el.innerHTML = value;
      }
    },
    {
      attr: "data-zh-content",
      capture: function (el) {
        return el.getAttribute("content") || "";
      },
      apply: function (el, value) {
        el.setAttribute("content", value);
      }
    },
    {
      attr: "data-zh-aria",
      capture: function (el) {
        return el.getAttribute("aria-label") || "";
      },
      apply: function (el, value) {
        el.setAttribute("aria-label", value);
      }
    },
    {
      attr: "data-zh-alt",
      capture: function (el) {
        return el.getAttribute("alt") || "";
      },
      apply: function (el, value) {
        el.setAttribute("alt", value);
      }
    },
    {
      attr: "data-zh-title",
      capture: function (el) {
        return el.getAttribute("title") || "";
      },
      apply: function (el, value) {
        el.setAttribute("title", value);
      }
    }
  ];

  var root = document.documentElement;

  /* --- reading and writing the preference ------------------------------ */

  function readStore() {
    try {
      var value = window.localStorage.getItem(STORE_KEY);
      return LANGS.indexOf(value) === -1 ? null : value;
    } catch (error) {
      /* Private mode or blocked storage — fall back to the URL / default. */
      return null;
    }
  }

  function writeStore(lang) {
    try {
      window.localStorage.setItem(STORE_KEY, lang);
    } catch (error) {
      /* Nothing to do; the choice simply will not persist. */
    }
  }

  function readUrl() {
    var match = /[?&]lang=(en|zh)(?:&|$)/.exec(window.location.search);
    return match ? match[1] : null;
  }

  function initialLang() {
    var fromUrl = readUrl();
    if (fromUrl) {
      writeStore(fromUrl);
      return fromUrl;
    }
    return readStore() || "en";
  }

  /* --- swapping the copy ----------------------------------------------- */

  function applyLang(lang) {
    RULES.forEach(function (rule) {
      var nodes = document.querySelectorAll("[" + rule.attr + "]");
      var memo = "__en_" + rule.attr;

      Array.prototype.forEach.call(nodes, function (el) {
        if (!(memo in el)) {
          el[memo] = rule.capture(el);
        }
        var value = lang === "zh" ? el.getAttribute(rule.attr) : el[memo];
        rule.apply(el, value);
      });
    });

    root.setAttribute("lang", lang === "zh" ? "zh-CN" : "en");
    root.setAttribute("data-lang", lang);

    var buttons = document.querySelectorAll("[data-lang-btn]");
    Array.prototype.forEach.call(buttons, function (button) {
      var isCurrent = button.getAttribute("data-lang-btn") === lang;
      button.setAttribute("aria-pressed", isCurrent ? "true" : "false");
    });

    /* Let the rest of the page react — the screenshot gallery keeps its
       own copy in both languages. */
    document.dispatchEvent(
      new CustomEvent("genophe3d:lang", { detail: { lang: lang } })
    );
  }

  function setLang(lang) {
    if (LANGS.indexOf(lang) === -1) {
      return;
    }
    writeStore(lang);
    applyLang(lang);
  }

  /* --- wiring ----------------------------------------------------------- */

  function init() {
    applyLang(initialLang());

    /* Content is hidden while the Chinese copy is being swapped in; the
       swap is done, so nothing should stay hidden any longer. */
    root.classList.remove("i18n-pending");

    document.addEventListener("click", function (event) {
      var button = event.target.closest("[data-lang-btn]");
      if (!button) {
        return;
      }
      event.preventDefault();
      setLang(button.getAttribute("data-lang-btn"));
    });

    /* Expose a tiny hook for the gallery and for manual testing. */
    window.GenoPhe3D = window.GenoPhe3D || {};
    window.GenoPhe3D.lang = function () {
      return root.getAttribute("data-lang") || "en";
    };
    window.GenoPhe3D.setLang = setLang;
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
