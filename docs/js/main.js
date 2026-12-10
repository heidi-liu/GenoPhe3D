(function () {
  "use strict";

  var reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------------------------------------------------------------- */
  /* Language helper                                                  */
  /* ---------------------------------------------------------------- */
  /* The language itself is switched by js/i18n.js, which moves a
     data-lang attribute on <html>; the strings below are the only text
     this script owns, so it picks the matching half itself. */
  function lang() {
    return document.documentElement.getAttribute("data-lang") === "zh" ? "zh" : "en";
  }

  function pick(value) {
    if (value && typeof value === "object") {
      return value[lang()] || value.en || "";
    }
    return value || "";
  }

  /* ---------------------------------------------------------------- */
  /* Screenshot gallery data                                          */
  /* ---------------------------------------------------------------- */
  var SHOTS = [
    {
      title: { en: "Project management", zh: "项目管理" },
      desc: {
        en: "Create or open a project. Every step writes into one project folder, so inputs and outputs are filled in automatically.",
        zh: "创建或打开项目。所有步骤都写入同一个项目文件夹，因此输入与输出路径会自动填好。"
      },
      panel: "panel-projects.html",
      views: [
        { file: "projects", en: "Project workspace", zh: "项目工作区" }
      ]
    },
    {
      title: { en: "Settings & environment", zh: "设置与环境" },
      desc: {
        en: "Switch language, inspect built-in data, check the runtime environment, and reset advanced parameters from one dialog.",
        zh: "在同一个对话框中切换语言、查看内置数据、检查运行环境并重置高级参数。"
      },
      panel: "panel-settings.html",
      views: [
        { file: "settings", en: "Interface language", zh: "界面语言" }
      ]
    },
    {
      title: { en: "Image segmentation", zh: "图像分割" },
      desc: {
        en: "YOLO segmentation of sole, margins, and epipodium, with area metrics, region masks, and representative colour patches.",
        zh: "用 YOLO 分割足底、唇边与上足，并给出面积指标、区域掩膜与代表性颜色块。"
      },
      panel: "panel-step1.html",
      views: [
        { file: "segmentation-run", en: "Run configuration", zh: "运行配置" },
        { file: "segmentation-results", en: "Masks and colours", zh: "掩膜色块" }
      ]
    },
    {
      title: { en: "Colour calibration", zh: "颜色校正" },
      desc: {
        en: "Camera colours are corrected into final CIE L*a*b* phenotypes using measured sole Lab values and a colour card.",
        zh: "利用足底实测 Lab 与标准色卡，把相机颜色校正为最终的 CIE L*a*b* 表型。"
      },
      panel: "panel-step2.html",
      views: [
        { file: "calibration-run", en: "Run configuration", zh: "运行配置" },
        { file: "calibration-results", en: "Calibrated Lab values", zh: "校正色值" }
      ]
    },
    {
      title: { en: "Phenotype prediction", zh: "表型预测" },
      desc: {
        en: "The Multi-ResNet ensemble predicts candidate colours and reports prediction-versus-observed accuracy.",
        zh: "Multi-ResNet 集成模型预测候选群体颜色，并给出预测与观测的精度对比。"
      },
      panel: "panel-step3.html",
      views: [
        { file: "prediction-run", en: "Run configuration", zh: "运行配置" },
        { file: "prediction-results", en: "Predictions and accuracy", zh: "预测精度" }
      ]
    },
    {
      title: { en: "Model interpretation", zh: "模型解释" },
      desc: {
        en: "SHAP contributions, top SNP rankings, and a GWAS Manhattan plot explain the predictions.",
        zh: "通过 SHAP 贡献、重要位点排序与 GWAS 曼哈顿图解释预测结果。"
      },
      panel: "panel-step4.html",
      views: [
        { file: "interpretation-inputs", en: "Input files", zh: "输入文件" },
        { file: "interpretation-shap", en: "SHAP heatmap and ranking", zh: "位点热图" },
        { file: "interpretation-gwas", en: "Manhattan plot and SNP table", zh: "关联结果" }
      ]
    }
  ];

  var shotItems = Array.prototype.slice.call(document.querySelectorAll(".shot-item"));
  var shotImage = document.getElementById("shot-image");
  var shotTitle = document.getElementById("shot-title");
  var shotDesc = document.getElementById("shot-desc");
  var shotCounter = document.getElementById("shot-counter");
  var shotPrev = document.getElementById("shot-prev");
  var shotNext = document.getElementById("shot-next");
  var viewerFrame = document.getElementById("viewer-frame");
  var shotViews = document.getElementById("shot-views");
  var shotLink = document.getElementById("shot-link");
  var shotOpen = document.getElementById("shot-open");
  var currentShot = 0;
  var currentView = 0;


  function setShot(index, viewIndex) {
    currentShot = index;
    currentView = viewIndex;
    var shot = SHOTS[index];
    var view = shot.views[viewIndex];
    var src = "Shots/" + lang() + "/" + view.file + ".webp";

    shotItems.forEach(function (item, i) {
      var active = i === index;
      item.classList.toggle("is-active", active);
      item.setAttribute("aria-pressed", String(active));
    });

    shotViews.replaceChildren();
    if (shot.views.length > 1) {
      shot.views.forEach(function (option, i) {
        var button = document.createElement("button");
        button.type = "button";
        var icon = document.createElement("img");
        icon.className = "glass-icon";
        icon.src = "assets/icons/image.svg";
        icon.alt = "";
        button.append(icon, pick(option));
        button.setAttribute("aria-pressed", String(i === viewIndex));
        button.addEventListener("click", function () {
          setShot(index, i);
          shotViews.children[i].focus();
        });
        shotViews.appendChild(button);
      });
    }

    if (shotImage.getAttribute("src") !== src) {
      shotImage.src = src;
    }
    shotImage.alt = "GenoPhe3D · " + pick(shot.title) + " · " + pick(view);
    shotLink.href = "docs/" + shot.panel;
    shotTitle.textContent = pick(shot.title);
    shotDesc.textContent = pick(shot.desc);
    var precedingViews = SHOTS.slice(0, index).reduce(function (total, module) {
      return total + module.views.length;
    }, 0);
    var position = precedingViews + viewIndex + 1;
    var total = SHOTS.reduce(function (sum, module) { return sum + module.views.length; }, 0);
    shotCounter.textContent = position + " / " + total;
    shotCounter.style.setProperty("--shot-progress", (position / total * 100) + "%");
  }

  function moveShot(direction) {
    var nextView = currentView + direction;
    if (nextView >= 0 && nextView < SHOTS[currentShot].views.length) {
      setShot(currentShot, nextView);
      return;
    }
    var nextShot = (currentShot + direction + SHOTS.length) % SHOTS.length;
    setShot(nextShot, direction < 0 ? SHOTS[nextShot].views.length - 1 : 0);
  }

  if (shotItems.length) {
    document.addEventListener("genophe3d:lang", function () {
      setShot(currentShot, currentView);
    });

    shotItems.forEach(function (item) {
      item.addEventListener("click", function () {
        setShot(Number(item.dataset.index), 0);
      });
    });

    shotPrev.addEventListener("click", function () { moveShot(-1); });
    shotNext.addEventListener("click", function () { moveShot(1); });
    document.querySelector(".gallery").addEventListener("keydown", function (event) {
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
      event.preventDefault();
      if (shotViews.contains(document.activeElement)) shotNext.focus();
      moveShot(event.key === "ArrowLeft" ? -1 : 1);
    });

    shotImage.addEventListener("load", function () {
      if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches && shotImage.animate) {
        shotImage.animate([{ opacity: 0.62 }, { opacity: 1 }], { duration: 220, easing: "ease-out" });
      }
    });
    setShot(0, 0);
  }

  /* Touch: tap the screenshot to open it full size, swipe to change shots */
  if (viewerFrame && shotImage) {
    var viewerSurface = viewerFrame;
    var touchStart = null;
    var suppressShotClick = false;

    shotOpen.addEventListener("click", function (event) {
      if (suppressShotClick) event.preventDefault();
    }, true);

    viewerSurface.addEventListener("touchstart", function (event) {
      touchStart = event.touches.length === 1 ? event.changedTouches[0] : null;
    }, { passive: true });

    viewerSurface.addEventListener("touchend", function (event) {
      if (!touchStart) return;
      var deltaX = event.changedTouches[0].clientX - touchStart.clientX;
      var deltaY = event.changedTouches[0].clientY - touchStart.clientY;
      touchStart = null;
      if (Math.abs(deltaX) > 44 && Math.abs(deltaX) > Math.abs(deltaY) * 1.35) {
        suppressShotClick = true;
        moveShot(deltaX < 0 ? 1 : -1);
        window.setTimeout(function () { suppressShotClick = false; }, 350);
      }
    }, { passive: true });
  }

  /* ---------------------------------------------------------------- */
  /* Scroll behaviour: header, progress, to-top                       */
  /* ---------------------------------------------------------------- */
  var header = document.getElementById("site-header");
  var progress = document.querySelector(".scroll-progress");
  var toTop = document.getElementById("to-top");

  function onScroll() {
    var scrollTop = window.scrollY || document.documentElement.scrollTop;
    var docHeight = document.documentElement.scrollHeight - window.innerHeight;
    var ratio = docHeight > 0 ? scrollTop / docHeight : 0;

    header.classList.toggle("scrolled", scrollTop > 24);
    progress.style.width = (ratio * 100).toFixed(2) + "%";
    toTop.classList.toggle("is-visible", scrollTop > 640);
  }

  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  /* Scroll-driven parallax for ambient orbs and the hero */
  var orbWraps = Array.prototype.slice.call(document.querySelectorAll(".orb-wrap"));
  var hero = document.querySelector(".hero");
  var heroContent = document.querySelector(".hero-content");
  var heroGlows = Array.prototype.slice.call(document.querySelectorAll(".hero-glow"));
  var parallaxTicking = false;

  function updateParallax() {
    if (reducedMotion) {
      parallaxTicking = false;
      return;
    }

    var scrollTop = window.scrollY || document.documentElement.scrollTop;

    orbWraps.forEach(function (wrap) {
      var speed = Number(wrap.dataset.speed || 0);
      wrap.style.transform = "translate3d(0," + (scrollTop * speed).toFixed(1) + "px,0)";
    });

    if (hero && heroContent) {
      heroGlows.forEach(function (glow, index) {
        glow.style.transform = "translate3d(0," + (scrollTop * (0.12 + index * 0.05)).toFixed(1) + "px,0)";
      });
    }

    parallaxTicking = false;
  }

  function requestParallax() {
    if (!parallaxTicking) {
      parallaxTicking = true;
      window.requestAnimationFrame(updateParallax);
    }
  }

  window.addEventListener("scroll", requestParallax, { passive: true });
  window.addEventListener("resize", requestParallax);
  requestParallax();

  toTop.addEventListener("click", function () {
    window.scrollTo({ top: 0, behavior: reducedMotion ? "auto" : "smooth" });
  });

  /* ---------------------------------------------------------------- */
  /* Mobile navigation                                                */
  /* ---------------------------------------------------------------- */
  var menuToggle = document.getElementById("menu-toggle");
  var mobileNav = document.getElementById("mobile-nav");

  menuToggle.addEventListener("click", function () {
    var open = mobileNav.classList.toggle("is-open");
    menuToggle.classList.toggle("is-open", open);
    menuToggle.setAttribute("aria-expanded", open ? "true" : "false");
    mobileNav.setAttribute("aria-hidden", open ? "false" : "true");
  });

  mobileNav.querySelectorAll("a").forEach(function (link) {
    link.addEventListener("click", function () {
      mobileNav.classList.remove("is-open");
      menuToggle.classList.remove("is-open");
      menuToggle.setAttribute("aria-expanded", "false");
      mobileNav.setAttribute("aria-hidden", "true");
    });
  });

  function closeMobileNav() {
    mobileNav.classList.remove("is-open");
    menuToggle.classList.remove("is-open");
    menuToggle.setAttribute("aria-expanded", "false");
    mobileNav.setAttribute("aria-hidden", "true");
  }

  window.matchMedia("(min-width: 1101px)").addEventListener("change", closeMobileNav);

  document.addEventListener("click", function (event) {
    if (!mobileNav.classList.contains("is-open")) return;
    if (mobileNav.contains(event.target) || menuToggle.contains(event.target)) return;
    closeMobileNav();
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") closeMobileNav();
  });

  /* ---------------------------------------------------------------- */
  /* Active navigation highlight                                      */
  /* ---------------------------------------------------------------- */
  var sectionIds = ["overview", "workflow", "screenshots", "features", "download", "docs"];
  var navLinks = Array.prototype.slice.call(document.querySelectorAll(".site-nav a"));

  var sectionObserver = new IntersectionObserver(
    function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var id = entry.target.id;
        navLinks.forEach(function (link) {
          link.classList.toggle("is-active", link.getAttribute("href") === "#" + id);
        });
      });
    },
    { rootMargin: "-45% 0px -50% 0px", threshold: 0 }
  );

  sectionIds.forEach(function (id) {
    var section = document.getElementById(id);
    if (section) sectionObserver.observe(section);
  });

})();
