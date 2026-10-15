/* ==========================================================================
   Behaviour of the documentation pages.

   Everything here is progressive: the pages are complete, readable static
   HTML without it. The script adds the header state, the mobile drawer, the
   on-page table of contents highlight, copy buttons, image zoom and the
   scroll-reveal animation that the landing page also uses.
   ========================================================================== */

(function () {
  "use strict";

  var root = document.documentElement;
  var reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function lang() {
    return root.getAttribute("data-lang") === "zh" ? "zh" : "en";
  }

  /* Text of an element as the visitor currently sees it: the hidden half of a
     language pair is dropped before reading. */
  function visibleText(node) {
    if (!node) {
      return "";
    }
    var clone = node.cloneNode(true);
    var active = lang() === "zh" ? "i18n-zh" : "i18n-en";
    var other = lang() === "zh" ? "i18n-en" : "i18n-zh";
    Array.prototype.forEach.call(clone.querySelectorAll("." + other), function (n) {
      n.parentNode.removeChild(n);
    });
    Array.prototype.forEach.call(clone.querySelectorAll("." + active), function (n) {
      n.replaceWith(document.createTextNode(n.textContent));
    });
    return (clone.textContent || "").replace(/\s+/g, " ").trim();
  }

  /* ---------------------------------------------------------------- */
  /* Header state, progress bar, back-to-top                          */
  /* ---------------------------------------------------------------- */
  var header = document.getElementById("site-header");
  var progress = document.querySelector(".scroll-progress");
  var toTop = document.getElementById("to-top");

  function onScroll() {
    var scrollTop = window.scrollY || root.scrollTop;
    var docHeight = root.scrollHeight - window.innerHeight;
    var ratio = docHeight > 0 ? scrollTop / docHeight : 0;

    if (header) {
      header.classList.toggle("scrolled", scrollTop > 16);
    }
    if (progress) {
      progress.style.width = (ratio * 100).toFixed(2) + "%";
    }
    if (toTop) {
      toTop.classList.toggle("is-visible", scrollTop > 560);
    }
  }

  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  if (toTop) {
    toTop.addEventListener("click", function () {
      window.scrollTo({ top: 0, behavior: reducedMotion ? "auto" : "smooth" });
    });
  }

  /* ---------------------------------------------------------------- */
  /* Sidebar drawer (small screens)                                   */
  /* ---------------------------------------------------------------- */
  var sidebar = document.getElementById("doc-sidebar");
  var scrim = document.getElementById("doc-scrim");
  var toggle = document.getElementById("doc-sidebar-toggle");
  var menuToggle = document.getElementById("menu-toggle");

  function drawer(open) {
    if (!sidebar) {
      return;
    }
    sidebar.classList.toggle("is-open", open);
    if (scrim) {
      scrim.classList.toggle("is-visible", open);
    }
    if (toggle) {
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    }
    if (menuToggle) {
      menuToggle.classList.toggle("is-open", open);
      menuToggle.setAttribute("aria-expanded", open ? "true" : "false");
    }
    document.body.style.overflow = open ? "hidden" : "";
  }

  [toggle, menuToggle].forEach(function (button) {
    if (!button) {
      return;
    }
    button.addEventListener("click", function () {
      drawer(!sidebar.classList.contains("is-open"));
    });
  });

  if (scrim) {
    scrim.addEventListener("click", function () {
      drawer(false);
    });
  }

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      drawer(false);
      closeLightbox();
    }
  });

  /* Leaving the drawer behind when the viewport grows again would lock the
     page scroll, so reset it at the breakpoint. */
  var wide = window.matchMedia("(min-width: 1101px)");
  var onWide = function (event) {
    if (event.matches) {
      drawer(false);
    }
  };
  if (wide.addEventListener) {
    wide.addEventListener("change", onWide);
  }

  /* ---------------------------------------------------------------- */
  /* On-page table of contents                                        */
  /* ---------------------------------------------------------------- */
  var tocLinks = Array.prototype.slice.call(document.querySelectorAll(".doc-toc a[href^='#']"));
  var tocTargets = tocLinks
    .map(function (link) {
      return document.getElementById(decodeURIComponent(link.getAttribute("href").slice(1)));
    })
    .filter(Boolean);

  if (tocLinks.length && tocTargets.length && "IntersectionObserver" in window) {
    var visible = new Map();

    var spy = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          visible.set(entry.target.id, entry.isIntersecting ? entry.boundingClientRect.top : null);
        });

        var bestId = null;
        var bestTop = Infinity;
        visible.forEach(function (top, id) {
          if (top === null) {
            return;
          }
          if (top < bestTop) {
            bestTop = top;
            bestId = id;
          }
        });

        if (!bestId) {
          return;
        }

        tocLinks.forEach(function (link) {
          var isCurrent = decodeURIComponent(link.getAttribute("href").slice(1)) === bestId;
          link.classList.toggle("is-current", isCurrent);
          if (isCurrent) {
            link.setAttribute("aria-current", "location");
          } else {
            link.removeAttribute("aria-current");
          }
        });
      },
      { rootMargin: "-15% 0px -70% 0px", threshold: [0, 1] }
    );

    tocTargets.forEach(function (target) {
      spy.observe(target);
    });
  }

  /* Tapping a link in the drawer should close it. */
  if (sidebar) {
    Array.prototype.forEach.call(sidebar.querySelectorAll("a"), function (link) {
      link.addEventListener("click", function () {
        if (window.matchMedia("(max-width: 1100px)").matches) {
          drawer(false);
        }
      });
    });
  }

  /* ---------------------------------------------------------------- */
  /* Copy buttons on every code block                                 */
  /* ---------------------------------------------------------------- */
  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text);
    }
    var area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "readonly");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    try {
      document.execCommand("copy");
    } catch (error) {
      /* nothing else we can do */
    }
    document.body.removeChild(area);
    return Promise.resolve();
  }

  Array.prototype.forEach.call(document.querySelectorAll(".prose pre"), function (block) {
    var code = block.querySelector("code");
    if (!code) {
      return;
    }

    var button = document.createElement("button");
    button.type = "button";
    button.className = "copy-btn";
    button.innerHTML =
      '<span class="i18n-en">Copy</span><span class="i18n-zh">复制</span>';
    button.addEventListener("click", function () {
      copyText(code.textContent).then(function () {
        button.classList.add("is-done");
        button.innerHTML =
          '<span class="i18n-en">Copied</span><span class="i18n-zh">已复制</span>';
        window.setTimeout(function () {
          button.classList.remove("is-done");
          button.innerHTML =
            '<span class="i18n-en">Copy</span><span class="i18n-zh">复制</span>';
        }, 1600);
      });
    });

    block.appendChild(button);
  });

  /* ---------------------------------------------------------------- */
  /* Image zoom                                                       */
  /* ---------------------------------------------------------------- */
  var lightbox = document.getElementById("lightbox");
  var lightboxImage = lightbox ? lightbox.querySelector("img") : null;
  var lightboxCaption = lightbox ? lightbox.querySelector(".lightbox__caption") : null;

  function openLightbox(image, caption) {
    if (!lightbox || !lightboxImage) {
      return;
    }
    lightboxImage.src = image.currentSrc || image.src;
    lightboxImage.alt = image.alt || "";
    if (lightboxCaption) {
      lightboxCaption.textContent = caption || image.alt || "";
    }
    lightbox.classList.add("is-open");
    lightbox.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
  }

  function closeLightbox() {
    if (!lightbox || !lightbox.classList.contains("is-open")) {
      return;
    }
    lightbox.classList.remove("is-open");
    lightbox.setAttribute("aria-hidden", "true");
    document.body.style.overflow = "";
  }

  if (lightbox) {
    lightbox.addEventListener("click", function (event) {
      if (event.target === lightbox || event.target.closest(".lightbox__close")) {
        closeLightbox();
      }
    });

    Array.prototype.forEach.call(
      document.querySelectorAll(".prose .figure__frame img"),
      function (image) {
        image.addEventListener("click", function () {
          var figure = image.closest("figure");
          var caption = figure ? visibleText(figure.querySelector("figcaption")) : "";
          openLightbox(image, caption);
        });
      }
    );
  }

  /* Expose the two helpers for pages that need them later. */
  window.GenoPhe3DDocs = {
    closeLightbox: closeLightbox,
    visibleText: visibleText
  };

  /* ---------------------------------------------------------------- */
  /* Scroll reveal (same classes as the landing page)                 */
  /* ---------------------------------------------------------------- */
  var revealNodes = document.querySelectorAll(".reveal");

  if (!("IntersectionObserver" in window) || reducedMotion) {
    Array.prototype.forEach.call(revealNodes, function (node) {
      node.classList.add("is-visible");
    });
  } else {
    var observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.06, rootMargin: "0px 0px -6% 0px" }
    );

    Array.prototype.forEach.call(revealNodes, function (node) {
      observer.observe(node);
    });
  }
})();
