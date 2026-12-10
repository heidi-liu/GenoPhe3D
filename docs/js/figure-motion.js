(function () {
  "use strict";

  var preference = window.matchMedia("(prefers-reduced-motion: reduce)");

  function bindTilt(hitArea, surface) {
    if (!surface) return;
    surface.classList.add("tilt-surface");
    var frame = 0;
    var pointer;

    function reset() {
      window.cancelAnimationFrame(frame);
      frame = 0;
      surface.classList.remove("is-tilting");
    }

    hitArea.addEventListener("pointermove", function (event) {
      if (preference.matches || event.pointerType === "touch") return;
      pointer = event;
      if (frame) return;
      frame = window.requestAnimationFrame(function () {
        frame = 0;
        var bounds = hitArea.getBoundingClientRect();
        if (!bounds.width || !bounds.height) return;
        var x = Math.max(-1, Math.min(1, 2 * (pointer.clientX - bounds.left) / bounds.width - 1));
        var y = Math.max(-1, Math.min(1, 2 * (pointer.clientY - bounds.top) / bounds.height - 1));
        var distance = Math.hypot(x, y);
        surface.style.setProperty("--tilt-axis-x", String(-y));
        surface.style.setProperty("--tilt-axis-y", String(x));
        surface.style.setProperty("--tilt-angle", Math.min(distance * 6, 8) + "deg");
        surface.style.setProperty("--light-x", (50 + x * 44) + "%");
        surface.style.setProperty("--light-y", (50 + y * 44) + "%");
        surface.classList.add("is-tilting");
      });
    }, { passive: true });
    hitArea.addEventListener("pointerleave", reset);
    hitArea.addEventListener("pointercancel", reset);
  }

  document.querySelectorAll("[data-tilt-frame], .figure__frame, .diagram").forEach(function (area) {
    bindTilt(area, area.querySelector("[data-tilt-surface], :scope > img, :scope > svg"));
  });

  var dialog = document.getElementById("lightbox");
  if (!dialog || !dialog.showModal) return;

  var media = dialog.querySelector(".lightbox__media");
  var caption = dialog.querySelector("figcaption");
  var close = dialog.querySelector(".lightbox__close");
  var trigger;

  function cloneDiagram(diagram) {
    var clone = diagram.cloneNode(true);
    clone.querySelectorAll("[id]").forEach(function (node) {
      node.id = "preview-" + node.id;
    });
    clone.querySelectorAll("[marker-start], [marker-mid], [marker-end], [fill], [stroke], [clip-path], [mask], [filter]").forEach(function (node) {
      Array.from(node.attributes).forEach(function (attr) {
        if (attr.value.indexOf("url(#") !== -1) {
          node.setAttribute(attr.name, attr.value.replace(/url\(#([^)]*)\)/g, "url(#preview-$1)"));
        }
      });
    });
    clone.removeAttribute("style");
    clone.removeAttribute("class");
    clone.removeAttribute("tabindex");
    clone.removeAttribute("aria-haspopup");
    clone.setAttribute("role", "img");
    return clone;
  }

  function show(triggerNode, original) {
    if (dialog.open) return;
    trigger = triggerNode;
    if (original.tagName === "IMG") {
      var image = document.createElement("img");
      image.src = original.currentSrc || original.src;
      image.alt = original.alt;
      media.replaceChildren(image);
    } else {
      media.replaceChildren(cloneDiagram(original));
    }
    var label = original.closest("figure")?.querySelector("figcaption");
    var language = document.documentElement.dataset.lang === "zh" ? "zh" : "en";
    caption.textContent = label?.querySelector(".i18n-" + language)?.textContent.trim()
      || label?.textContent.trim() || original.alt || original.getAttribute("aria-label") || "";
    close.setAttribute("aria-label", language === "zh" ? "关闭预览" : "Close preview");
    dialog.showModal();
    document.documentElement.classList.add("preview-open");
  }

  close.addEventListener("click", function () { dialog.close(); });
  dialog.addEventListener("click", function (event) {
    if (event.target === dialog) dialog.close();
  });
  dialog.addEventListener("close", function () {
    document.documentElement.classList.remove("preview-open");
    media.replaceChildren();
    if (trigger) trigger.focus({ preventScroll: true });
  });

  document.querySelectorAll(".zoom-preview, .figure__frame > img, .diagram > svg").forEach(function (node) {
    var original = node.matches(".zoom-preview") ? node.querySelector("img") : node;
    if (!original || node.closest("a")) return;
    if (node.tagName !== "BUTTON") {
      node.setAttribute("tabindex", "0");
      node.setAttribute("role", "button");
      node.setAttribute("aria-haspopup", "dialog");
      node.addEventListener("keydown", function (event) {
        if (event.key !== "Enter" && event.key !== " ") return;
        event.preventDefault();
        show(node, original);
      });
    }
    node.addEventListener("click", function (event) {
      if (!event.defaultPrevented) show(node, original);
    });
  });
})();
