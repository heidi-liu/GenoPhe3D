/* ==========================================================================
   GenoPhe3D — shared page chrome

   Everything that behaves the same on the landing page and on the
   documentation pages: the top bar, the mobile drawer, the reading
   progress rule, back-to-top, reveal-on-scroll, and the "you are here"
   highlighting for both the header nav and a document's table of
   contents. Each piece is a no-op when its markup is absent.
   ========================================================================== */

(function () {
  "use strict";

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)")
    .matches;

  /* ---------------------------------------------------------------- */
  /* Top bar, progress rule, back to top                              */
  /* ---------------------------------------------------------------- */

  var topbar = document.getElementById("topbar");
  var progress = document.getElementById("progress");
  var toTop = document.getElementById("to-top");

  function onScroll() {
    var y = window.scrollY || document.documentElement.scrollTop;
    var span = document.documentElement.scrollHeight - window.innerHeight;

    if (topbar) {
      topbar.classList.toggle("is-stuck", y > 16);
    }
    if (progress) {
      progress.style.width = ((span > 0 ? y / span : 0) * 100).toFixed(2) + "%";
    }
    if (toTop) {
      toTop.classList.toggle("is-visible", y > 700);
    }
  }

  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll);
  onScroll();

  if (toTop) {
    toTop.addEventListener("click", function () {
      window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
    });
  }

  /* ---------------------------------------------------------------- */
  /* Mobile drawer                                                    */
  /* ---------------------------------------------------------------- */

  var burger = document.getElementById("burger");
  var drawer = document.getElementById("drawer");

  function setDrawer(open) {
    if (!burger || !drawer) {
      return;
    }
    drawer.classList.toggle("is-open", open);
    burger.setAttribute("aria-expanded", open ? "true" : "false");
    drawer.setAttribute("aria-hidden", open ? "false" : "true");
  }

  if (burger && drawer) {
    burger.addEventListener("click", function () {
      setDrawer(burger.getAttribute("aria-expanded") !== "true");
    });

    Array.prototype.forEach.call(drawer.querySelectorAll("a"), function (link) {
      link.addEventListener("click", function () {
        setDrawer(false);
      });
    });

    document.addEventListener("click", function (event) {
      if (!drawer.classList.contains("is-open")) {
        return;
      }
      if (drawer.contains(event.target) || burger.contains(event.target)) {
        return;
      }
      setDrawer(false);
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape") {
        setDrawer(false);
      }
    });
  }

  /* ---------------------------------------------------------------- */
  /* Reveal on scroll                                                 */
  /* ---------------------------------------------------------------- */

  var revealables = document.querySelectorAll(".reveal");

  if ("IntersectionObserver" in window && !reduceMotion) {
    var revealer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-in");
            revealer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.1, rootMargin: "0px 0px -6% 0px" }
    );

    Array.prototype.forEach.call(revealables, function (el) {
      revealer.observe(el);
    });
  } else {
    Array.prototype.forEach.call(revealables, function (el) {
      el.classList.add("is-in");
    });
  }

  /* ---------------------------------------------------------------- */
  /* Current section in the header navigation                         */
  /* ---------------------------------------------------------------- */

  var navLinks = Array.prototype.slice.call(
    document.querySelectorAll(".topbar__nav a[href^='#']")
  );

  if ("IntersectionObserver" in window && navLinks.length) {
    var navWatcher = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) {
            return;
          }
          var hash = "#" + entry.target.id;
          navLinks.forEach(function (link) {
            if (link.getAttribute("href") === hash) {
              link.setAttribute("aria-current", "true");
            } else {
              link.removeAttribute("aria-current");
            }
          });
        });
      },
      { rootMargin: "-46% 0px -50% 0px", threshold: 0 }
    );

    navLinks.forEach(function (link) {
      var section = document.querySelector(link.getAttribute("href"));
      if (section) {
        navWatcher.observe(section);
      }
    });
  }

  /* ---------------------------------------------------------------- */
  /* Current heading in a document's table of contents                */
  /* ---------------------------------------------------------------- */

  var tocLinks = Array.prototype.slice.call(
    document.querySelectorAll(".toc a[href^='#']")
  );

  if ("IntersectionObserver" in window && tocLinks.length) {
    var byId = {};
    tocLinks.forEach(function (link) {
      byId[link.getAttribute("href").slice(1)] = link;
    });

    var headings = Object.keys(byId)
      .map(function (id) {
        return document.getElementById(id);
      })
      .filter(Boolean);

    var tocWatcher = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) {
            return;
          }
          var link = byId[entry.target.id];
          if (!link) {
            return;
          }
          tocLinks.forEach(function (other) {
            other.classList.toggle("is-active", other === link);
          });
        });
      },
      { rootMargin: "-10% 0px -75% 0px", threshold: 0 }
    );

    headings.forEach(function (heading) {
      tocWatcher.observe(heading);
    });
  }

  /* ---------------------------------------------------------------- */
  /* Pointer-tracked depth                                            */
  /*                                                                  */
  /* Three related effects, all skipped unless the reader has a real   */
  /* pointer and has not asked for reduced motion:                     */
  /*   [data-tilt]        rotate toward the cursor                     */
  /*   [data-pointer]     publish the cursor as --spot-x / --spot-y    */
  /*   [data-magnetic]    drift a few pixels toward the cursor         */
  /* ---------------------------------------------------------------- */

  var pointerFine = window.matchMedia("(hover: hover) and (pointer: fine)")
    .matches;

  if (pointerFine && !reduceMotion) {
    /* --- tilt ------------------------------------------------------- */

    var lerp = 0.12;

    Array.prototype.forEach.call(
      document.querySelectorAll("[data-tilt]"),
      function (el) {
        var max = parseFloat(el.getAttribute("data-tilt")) || 6;
        var target = { x: 0, y: 0 };
        var shown = { x: 0, y: 0 };
        var running = false;

        function frame() {
          shown.x += (target.x - shown.x) * lerp;
          shown.y += (target.y - shown.y) * lerp;

          var settled =
            Math.abs(target.x - shown.x) < 0.02 &&
            Math.abs(target.y - shown.y) < 0.02;

          if (settled && target.x === 0 && target.y === 0) {
            /* Fully at rest: drop the inline transform so CSS hover and
               layout stay authoritative again. */
            el.style.transform = "";
            running = false;
            return;
          }

          el.style.transform =
            "perspective(1200px) rotateX(" +
            shown.x.toFixed(2) +
            "deg) rotateY(" +
            shown.y.toFixed(2) +
            "deg)";

          window.requestAnimationFrame(frame);
        }

        function wake() {
          if (!running) {
            running = true;
            window.requestAnimationFrame(frame);
          }
        }

        el.addEventListener(
          "pointermove",
          function (event) {
            var box = el.getBoundingClientRect();
            var px = (event.clientX - box.left) / box.width - 0.5;
            var py = (event.clientY - box.top) / box.height - 0.5;
            target.x = -py * max * 2;
            target.y = px * max * 2;
            wake();
          },
          { passive: true }
        );

        el.addEventListener("pointerleave", function () {
          target.x = 0;
          target.y = 0;
          wake();
        });
      }
    );

    /* --- spotlight and pointer position ------------------------------ */

    Array.prototype.forEach.call(
      document.querySelectorAll("[data-pointer], [data-spotlight]"),
      function (el) {
        el.addEventListener(
          "pointermove",
          function (event) {
            var box = el.getBoundingClientRect();
            var x = ((event.clientX - box.left) / box.width) * 100;
            var y = ((event.clientY - box.top) / box.height) * 100;
            el.style.setProperty("--spot-x", x.toFixed(2) + "%");
            el.style.setProperty("--spot-y", y.toFixed(2) + "%");
          },
          { passive: true }
        );
      }
    );

    /* --- magnetic pull ----------------------------------------------- */

    Array.prototype.forEach.call(
      document.querySelectorAll("[data-magnetic]"),
      function (el) {
        var pull = parseFloat(el.getAttribute("data-magnetic")) || 4;

        el.addEventListener(
          "pointermove",
          function (event) {
            var box = el.getBoundingClientRect();
            var dx = (event.clientX - (box.left + box.width / 2)) / box.width;
            var dy = (event.clientY - (box.top + box.height / 2)) / box.height;
            el.style.transform =
              "translate3d(" +
              (dx * pull * 2).toFixed(2) +
              "px," +
              (dy * pull * 2).toFixed(2) +
              "px,0)";
          },
          { passive: true }
        );

        el.addEventListener("pointerleave", function () {
          el.style.transform = "";
        });
      }
    );
  }
})();
