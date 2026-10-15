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
      src: "Shots/01-Projects.png"
    },
    {
      title: { en: "Settings & environment", zh: "设置与环境" },
      desc: {
        en: "Switch language, inspect built-in data, check the runtime environment, and reset advanced parameters from one dialog.",
        zh: "在同一个对话框中切换语言、查看内置数据、检查运行环境并重置高级参数。"
      },
      src: "Shots/02-Setting.png"
    },
    {
      title: { en: "Image segmentation", zh: "图像分割" },
      desc: {
        en: "YOLO segmentation of sole, margins, and epipodium, with area metrics, region masks, and representative colour patches.",
        zh: "用 YOLO 分割足底、唇边与上足，并给出面积指标、区域掩膜与代表性颜色块。"
      },
      src: "Shots/03-Segment.png"
    },
    {
      title: { en: "Colour calibration", zh: "颜色校正" },
      desc: {
        en: "Camera colours are corrected into final CIE L*a*b* phenotypes using measured sole Lab values and a colour card.",
        zh: "利用足底实测 Lab 与标准色卡，把相机颜色校正为最终的 CIE L*a*b* 表型。"
      },
      src: "Shots/04-LAB.png"
    },
    {
      title: { en: "Phenotype prediction", zh: "表型预测" },
      desc: {
        en: "The Multi-ResNet ensemble predicts candidate colours and reports prediction-versus-observed accuracy.",
        zh: "Multi-ResNet 集成模型预测候选群体颜色，并给出预测与观测的精度对比。"
      },
      src: "Shots/05-Pred.png"
    },
    {
      title: { en: "Model interpretation", zh: "模型解释" },
      desc: {
        en: "SHAP contributions, top SNP rankings, and a GWAS Manhattan plot explain the predictions.",
        zh: "通过 SHAP 贡献、重要位点排序与 GWAS 曼哈顿图解释预测结果。"
      },
      src: "Shots/06-Vis.png"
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
  var currentShot = 0;
  var imageTimer = null;

  function preloadShots() {
    SHOTS.forEach(function (shot) {
      var image = new Image();
      image.src = shot.src;
    });
  }

  function setShot(index) {
    currentShot = (index + SHOTS.length) % SHOTS.length;
    var shot = SHOTS[currentShot];

    shotItems.forEach(function (item, i) {
      var active = i === currentShot;
      item.classList.toggle("is-active", active);
      item.setAttribute("aria-selected", active ? "true" : "false");
    });

    shotImage.classList.add("is-changing");
    window.clearTimeout(imageTimer);
    imageTimer = window.setTimeout(function () {
      shotImage.src = shot.src;
      shotImage.alt = "GenoPhe3D " + pick(shot.title) + " screen";
      shotImage.classList.remove("is-changing");
    }, 220);

    shotTitle.textContent = pick(shot.title);
    shotDesc.textContent = pick(shot.desc);
    shotCounter.textContent = pad(currentShot + 1) + " / " + pad(SHOTS.length);
  }

  /* Re-render the caption when the visitor switches language. */
  if (shotItems.length) {
    document.addEventListener("genophe3d:lang", function () {
      setShot(currentShot);
    });
  }

  function pad(number) {
    return number < 10 ? "0" + number : String(number);
  }

  if (shotItems.length) {
    shotItems.forEach(function (item) {
      item.addEventListener("click", function () {
        setShot(Number(item.dataset.index));
      });
    });

    shotPrev.addEventListener("click", function () {
      setShot(currentShot - 1);
    });

    shotNext.addEventListener("click", function () {
      setShot(currentShot + 1);
    });

    document.addEventListener("keydown", function (event) {
      var gallery = document.getElementById("screenshots");
      var rect = gallery && gallery.getBoundingClientRect();
      var inView = rect && rect.top < window.innerHeight && rect.bottom > 0;
      if (!inView) return;
      if (event.key === "ArrowLeft") setShot(currentShot - 1);
      if (event.key === "ArrowRight") setShot(currentShot + 1);
    });
  }

  /* 3D tilt on the screenshot viewer */
  if (viewerFrame && !reducedMotion) {
    var viewer = viewerFrame.closest(".viewer");
    var tiltRaf = null;
    var tilt = { x: 0, y: 0 };

    viewer.addEventListener("mousemove", function (event) {
      var rect = viewer.getBoundingClientRect();
      var px = (event.clientX - rect.left) / rect.width - 0.5;
      var py = (event.clientY - rect.top) / rect.height - 0.5;
      tilt.x = py * -6;
      tilt.y = px * 8;
      if (!tiltRaf) {
        tiltRaf = window.requestAnimationFrame(function () {
          viewerFrame.style.transform = "perspective(1100px) rotateX(" + tilt.x.toFixed(2) + "deg) rotateY(" + tilt.y.toFixed(2) + "deg)";
          tiltRaf = null;
        });
      }
    });

    viewer.addEventListener("mouseleave", function () {
      viewerFrame.style.transform = "perspective(1100px) rotateX(0deg) rotateY(0deg)";
    });
  }

  /* Touch: tap the screenshot to open it full size, swipe to change shots */
  if (viewerFrame && shotImage) {
    var viewerSurface = viewerFrame.closest(".viewer");
    var touchStartX = null;
    var suppressShotClick = false;

    shotImage.addEventListener("click", function () {
      if (suppressShotClick) {
        suppressShotClick = false;
        return;
      }
      if (shotImage.src) window.open(shotImage.src, "_blank", "noopener");
    });

    viewerSurface.addEventListener("touchstart", function (event) {
      touchStartX = event.changedTouches[0].clientX;
    }, { passive: true });

    viewerSurface.addEventListener("touchend", function (event) {
      if (touchStartX === null) return;
      var deltaX = event.changedTouches[0].clientX - touchStartX;
      touchStartX = null;
      if (Math.abs(deltaX) > 44) {
        suppressShotClick = true;
        setShot(currentShot + (deltaX < 0 ? 1 : -1));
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
      var heroHeight = hero.clientHeight || 1;
      var heroProgress = Math.min(1, scrollTop / heroHeight);
      heroContent.style.transform = "translate3d(0," + (scrollTop * 0.2).toFixed(1) + "px,0)";
      heroContent.style.opacity = String(Math.max(0, 1 - heroProgress * 1.25));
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

  document.addEventListener("click", function (event) {
    if (!mobileNav.classList.contains("is-open")) return;
    if (mobileNav.contains(event.target) || menuToggle.contains(event.target)) return;
    closeMobileNav();
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") closeMobileNav();
  });

  /* ---------------------------------------------------------------- */
  /* Reveal on scroll                                                 */
  /* ---------------------------------------------------------------- */
  var revealObserver = new IntersectionObserver(
    function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          revealObserver.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.12, rootMargin: "0px 0px -8% 0px" }
  );

  document.querySelectorAll(".reveal").forEach(function (node) {
    revealObserver.observe(node);
  });

  /* ---------------------------------------------------------------- */
  /* Animated counters                                                */
  /* ---------------------------------------------------------------- */
  function animateCount(el) {
    var target = Number(el.dataset.count);
    var duration = 1400;
    var startTime = null;

    function step(now) {
      if (!startTime) startTime = now;
      var progress = Math.min(1, (now - startTime) / duration);
      var eased = 1 - Math.pow(1 - progress, 3);
      el.textContent = String(Math.round(eased * target));
      if (progress < 1) window.requestAnimationFrame(step);
    }

    if (reducedMotion) {
      el.textContent = String(target);
    } else {
      window.requestAnimationFrame(step);
    }
  }

  var counterObserver = new IntersectionObserver(
    function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          animateCount(entry.target);
          counterObserver.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.5 }
  );

  document.querySelectorAll("[data-count]").forEach(function (node) {
    counterObserver.observe(node);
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

  preloadShots();
})();
