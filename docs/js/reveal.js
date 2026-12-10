(function () {
  "use strict";

  if (!("IntersectionObserver" in window) ||
      window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  var nodes = document.querySelectorAll(
    ".reveal, .doc-hero__inner, .prose > section > :is(h2, h3, p, ul, ol, div, figure, details, pre), .site-footer .footer-inner"
  );
  var observer = new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      entry.target.classList.toggle("is-visible", entry.isIntersecting);
    });
  }, { rootMargin: "-2% 0px -3% 0px", threshold: 0 });

  nodes.forEach(function (node) {
    // A child marked for its own reveal already supplies the animation.
    if (!node.classList.contains("reveal") && node.querySelector(".reveal")) return;
    node.classList.add("reveal");
    observer.observe(node);
  });
  document.documentElement.classList.add("reveal-ready");
})();
