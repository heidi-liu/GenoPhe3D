/* ==========================================================================
   GenoPhe3D — landing page behaviour

   The hero "plate" steps slowly through the six application screens, the
   gallery below lets a reader browse them deliberately, and the counting
   figures in the hero animate once. Page chrome — header, drawer, reveal,
   back-to-top — lives in chrome.js and is shared with the doc pages.
   ========================================================================== */

(function () {
  "use strict";

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)")
    .matches;

  function currentLang() {
    return document.documentElement.getAttribute("data-lang") || "en";
  }

  /* ---------------------------------------------------------------- */
  /* The six interface screens, in both languages                     */
  /* ---------------------------------------------------------------- */

  var SHOTS = [
    {
      src: "../Shots/en/projects.webp",
      en: {
        short: "Project management",
        title: "Project management",
        desc: "Create or open a project. All four steps read and write inside a single project folder, so their inputs and outputs are filled in automatically."
      },
      zh: {
        short: "项目管理",
        title: "项目管理",
        desc: "创建或打开项目。四个步骤的输入与输出都写进同一个项目文件夹，创建之后自动填好。"
      }
    },
    {
      src: "../Shots/en/settings.webp",
      en: {
        short: "Settings & environment",
        title: "Settings & environment",
        desc: "Switch the interface language, inspect built-in data, check every runtime dependency, and reset advanced parameters to their validated defaults."
      },
      zh: {
        short: "设置与环境",
        title: "设置与环境",
        desc: "在一个对话框里切换界面语言、查看内置数据、检查运行环境，并把高级参数恢复为已验证的默认值。"
      }
    },
    {
      src: "../Shots/en/segmentation-results.webp",
      en: {
        short: "Image segmentation",
        title: "Image segmentation",
        desc: "Two YOLO models segment the sole, margins, and epipodium and separate surface patterns into dark and light. The page reports area metrics, region masks, and representative colour patches."
      },
      zh: {
        short: "图像分割",
        title: "图像分割",
        desc: "两个 YOLO 模型分割足底、边缘与上足区域，并把表面斑纹分成深色与浅色。页面给出面积指标、区域掩膜与代表颜色块。"
      }
    },
    {
      src: "../Shots/en/calibration-results.webp",
      en: {
        short: "Colour calibration",
        title: "Colour calibration",
        desc: "Measured sole Lab values are combined with a standard colour card to correct lighting, white balance, and camera drift, producing the final CIE L*a*b* phenotype."
      },
      zh: {
        short: "颜色校正",
        title: "颜色校正",
        desc: "把实测足底 Lab 与标准色卡结合，校正光照、白平衡与相机漂移，得到最终的 CIE L*a*b* 表型。"
      }
    },
    {
      src: "../Shots/en/prediction-results.webp",
      en: {
        short: "Phenotype prediction",
        title: "Phenotype prediction",
        desc: "A Multi-ResNet ensemble predicts candidate colour phenotypes and, when observed values are supplied, reports accuracy as Pearson r, p-value, MAE, and RMSE."
      },
      zh: {
        short: "表型预测",
        title: "表型预测",
        desc: "Multi-ResNet 集成模型预测候选样本的颜色表型；如果提供了实测表型，还会给出 Pearson r、p 值、MAE 与 RMSE。"
      }
    },
    {
      src: "../Shots/en/interpretation-shap.webp",
      en: {
        short: "Model interpretation",
        title: "Model interpretation",
        desc: "Kernel SHAP contributions rank the SNPs driving each trait, visualised as a contribution heatmap, a top-SNP bar chart, and a GWAS Manhattan plot with important loci highlighted."
      },
      zh: {
        short: "模型解释",
        title: "模型解释",
        desc: "Kernel SHAP 贡献度对驱动各性状的 SNP 排序，并用贡献热图、重要 SNP 柱状图和标注重要位点的 GWAS 曼哈顿图呈现。"
      }
    }
  ];

  function pad2(n) {
    return (n < 10 ? "0" : "") + n;
  }

  /* ---------------------------------------------------------------- */
  /* Hero plate: a slow reel of the six screens                       */
  /* ---------------------------------------------------------------- */

  var plateImg = document.getElementById("plate-img");
  var plateNo = document.getElementById("plate-no");
  var plateTitle = document.getElementById("plate-title");
  var plateFile = document.getElementById("plate-file");
  var plateIndex = 0;
  var reelTimer = null;
  var reelVisible = true;

  function renderPlate() {
    var shot = SHOTS[plateIndex];
    var copy = shot[currentLang()];

    if (plateNo) {
      plateNo.textContent = "Plate " + pad2(plateIndex + 1);
    }
    if (plateTitle) {
      plateTitle.textContent = copy.short;
    }
    if (plateFile) {
      plateFile.textContent = shot.src;
    }
    if (plateImg) {
      plateImg.classList.add("is-swapping");
      window.setTimeout(function () {
        plateImg.src = shot.src;
        plateImg.alt = copy.title;
        plateImg.classList.remove("is-swapping");
      }, 220);
    }
  }

  function startReel() {
    if (reduceMotion || reelTimer) {
      return;
    }
    reelTimer = window.setInterval(function () {
      plateIndex = (plateIndex + 1) % SHOTS.length;
      renderPlate();
    }, 5200);
  }

  function stopReel() {
    window.clearInterval(reelTimer);
    reelTimer = null;
  }

  if (plateImg) {
    /* The reel only earns its keep while the hero is actually on screen
       and the reader is not holding a screen to look at it. */
    if ("IntersectionObserver" in window) {
      var plateWatcher = new IntersectionObserver(
        function (entries) {
          reelVisible = entries[0].isIntersecting;
          if (reelVisible) {
            startReel();
          } else {
            stopReel();
          }
        },
        { threshold: 0.15 }
      );
      plateWatcher.observe(plateImg);
    } else {
      startReel();
    }

    plateImg.addEventListener("mouseenter", stopReel);
    plateImg.addEventListener("mouseleave", function () {
      if (reelVisible) {
        startReel();
      }
    });

    document.addEventListener("visibilitychange", function () {
      if (document.hidden) {
        stopReel();
      } else if (reelVisible) {
        startReel();
      }
    });

    renderPlate();
  }

  /* Preload the screens so the reel and the gallery never show a gap. */
  SHOTS.forEach(function (shot) {
    var image = new Image();
    image.src = shot.src;
  });

  /* ---------------------------------------------------------------- */
  /* Screenshot gallery                                               */
  /* ---------------------------------------------------------------- */

  var tabs = Array.prototype.slice.call(document.querySelectorAll(".shot-tab"));
  var shotImg = document.getElementById("shot-img");
  var shotTitle = document.getElementById("shot-title");
  var shotDesc = document.getElementById("shot-desc");
  var shotCount = document.getElementById("shot-count");
  var shotPrev = document.getElementById("shot-prev");
  var shotNext = document.getElementById("shot-next");
  var current = 0;
  var swapTimer = null;

  function paintGallery(withImage) {
    var shot = SHOTS[current];
    var copy = shot[currentLang()];

    tabs.forEach(function (tab, i) {
      var active = i === current;
      tab.setAttribute("aria-selected", active ? "true" : "false");
      tab.setAttribute("tabindex", active ? "0" : "-1");
    });

    if (shotTitle) {
      shotTitle.textContent = copy.title;
    }
    if (shotDesc) {
      shotDesc.textContent = copy.desc;
    }
    if (shotCount) {
      shotCount.textContent = pad2(current + 1) + " / " + pad2(SHOTS.length);
    }

    if (!shotImg || !withImage) {
      return;
    }

    shotImg.classList.add("is-swapping");
    window.clearTimeout(swapTimer);
    swapTimer = window.setTimeout(function () {
      shotImg.src = shot.src;
      shotImg.alt = copy.title;
      shotImg.classList.remove("is-swapping");
    }, 220);
  }

  function goTo(index) {
    current = (index + SHOTS.length) % SHOTS.length;
    paintGallery(true);
  }

  if (tabs.length && shotImg) {
    tabs.forEach(function (tab, i) {
      tab.addEventListener("click", function () {
        goTo(i);
      });
      tab.addEventListener("keydown", function (event) {
        var delta =
          event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
        if (!delta) {
          return;
        }
        event.preventDefault();
        var next = (i + delta + tabs.length) % tabs.length;
        goTo(next);
        tabs[next].focus();
      });
    });

    if (shotPrev) {
      shotPrev.addEventListener("click", function () {
        goTo(current - 1);
      });
    }
    if (shotNext) {
      shotNext.addEventListener("click", function () {
        goTo(current + 1);
      });
    }

    /* Swipe, so the gallery is usable on a phone without hunting for arrows. */
    var touchStartX = null;
    var swiped = false;
    var frame = shotImg.parentElement;

    frame.addEventListener(
      "touchstart",
      function (event) {
        touchStartX = event.changedTouches[0].clientX;
        swiped = false;
      },
      { passive: true }
    );

    frame.addEventListener(
      "touchend",
      function (event) {
        if (touchStartX === null) {
          return;
        }
        var delta = event.changedTouches[0].clientX - touchStartX;
        touchStartX = null;
        if (Math.abs(delta) > 44) {
          swiped = true;
          goTo(current + (delta < 0 ? 1 : -1));
        }
      },
      { passive: true }
    );

    shotImg.addEventListener("click", function () {
      if (swiped) {
        swiped = false;
        return;
      }
      openLightbox(current);
    });

    /* Arrow keys drive the gallery only while it is on screen, and never
       while the lightbox has its own use for them. */
    document.addEventListener("keydown", function (event) {
      if (lightbox && lightbox.classList.contains("is-open")) {
        return;
      }
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") {
        return;
      }
      var section = document.getElementById("screenshots");
      if (!section) {
        return;
      }
      var box = section.getBoundingClientRect();
      if (box.top >= window.innerHeight || box.bottom <= 0) {
        return;
      }
      goTo(current + (event.key === "ArrowRight" ? 1 : -1));
    });

    paintGallery(false);
  }

  /* ---------------------------------------------------------------- */
  /* Lightbox                                                         */
  /* ---------------------------------------------------------------- */

  var lightbox = document.getElementById("lightbox");
  var lightboxImg = document.getElementById("lightbox-img");
  var lightboxCap = document.getElementById("lightbox-cap");
  var lightboxIndex = 0;
  var lastFocus = null;

  function paintLightbox() {
    var shot = SHOTS[lightboxIndex];
    var copy = shot[currentLang()];
    if (lightboxImg) {
      lightboxImg.src = shot.src;
      lightboxImg.alt = copy.title;
    }
    if (lightboxCap) {
      lightboxCap.textContent =
        pad2(lightboxIndex + 1) +
        " / " +
        pad2(SHOTS.length) +
        "  ·  " +
        copy.title;
    }
  }

  function openLightbox(index) {
    if (!lightbox) {
      return;
    }
    lightboxIndex = index;
    lastFocus = document.activeElement;
    paintLightbox();
    lightbox.classList.add("is-open");
    lightbox.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
    var close = lightbox.querySelector(".lightbox__close");
    if (close) {
      close.focus();
    }
  }

  function closeLightbox() {
    if (!lightbox) {
      return;
    }
    lightbox.classList.remove("is-open");
    lightbox.setAttribute("aria-hidden", "true");
    document.body.style.overflow = "";
    if (lastFocus && lastFocus.focus) {
      lastFocus.focus();
    }
  }

  function stepLightbox(delta) {
    lightboxIndex = (lightboxIndex + delta + SHOTS.length) % SHOTS.length;
    paintLightbox();
  }

  if (lightbox) {
    lightbox.addEventListener("click", function (event) {
      if (event.target === lightbox || event.target.closest(".lightbox__close")) {
        closeLightbox();
        return;
      }
      if (event.target.closest(".lightbox__arrow--prev")) {
        stepLightbox(-1);
        return;
      }
      if (event.target.closest(".lightbox__arrow--next")) {
        stepLightbox(1);
      }
    });

    document.addEventListener("keydown", function (event) {
      if (!lightbox.classList.contains("is-open")) {
        return;
      }
      if (event.key === "Escape") {
        closeLightbox();
      } else if (event.key === "ArrowLeft") {
        stepLightbox(-1);
      } else if (event.key === "ArrowRight") {
        stepLightbox(1);
      }
    });
  }

  /* ---------------------------------------------------------------- */
  /* Language changes repaint everything this script owns             */
  /* ---------------------------------------------------------------- */

  document.addEventListener("genophe3d:lang", function () {
    if (plateNo) {
      renderPlate();
    }
    if (tabs.length && shotImg) {
      paintGallery(false);
    }
    if (lightbox && lightbox.classList.contains("is-open")) {
      paintLightbox();
    }
  });

  /* ---------------------------------------------------------------- */
  /* Counting figures                                                 */
  /* ---------------------------------------------------------------- */

  function countUp(el) {
    var target = Number(el.getAttribute("data-count"));
    if (!target || isNaN(target)) {
      return;
    }
    if (reduceMotion) {
      el.textContent = String(target);
      return;
    }

    var duration = 1300;
    var started = null;

    function frame(now) {
      if (started === null) {
        started = now;
      }
      var t = Math.min(1, (now - started) / duration);
      /* Cubic ease-out: quick off the mark, gentle landing. */
      el.textContent = String(Math.round((1 - Math.pow(1 - t, 3)) * target));
      if (t < 1) {
        window.requestAnimationFrame(frame);
      }
    }

    window.requestAnimationFrame(frame);
  }

  var counters = document.querySelectorAll("[data-count]");

  if ("IntersectionObserver" in window && counters.length) {
    var counter = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            countUp(entry.target);
            counter.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.6 }
    );
    Array.prototype.forEach.call(counters, function (el) {
      counter.observe(el);
    });
  } else {
    Array.prototype.forEach.call(counters, countUp);
  }

  /* ---------------------------------------------------------------- */
  /* Pipeline rail — fills as the reader moves through the four steps  */
  /* ---------------------------------------------------------------- */

  var pipeline = document.querySelector(".pipeline");

  if (pipeline) {
    var steps = Array.prototype.slice.call(pipeline.querySelectorAll(".step"));

    function paintRail(progress) {
      pipeline.style.setProperty("--rail", progress.toFixed(3));
      steps.forEach(function (step, i) {
        step.classList.toggle(
          "is-reached",
          progress >= (i + 0.35) / steps.length
        );
      });
    }

    if (reduceMotion) {
      /* No scrolling effect: show the finished rail and light every node. */
      paintRail(1);
    } else {
      var railTicking = false;

      var updateRail = function () {
        railTicking = false;
        var box = pipeline.getBoundingClientRect();
        var from = window.innerHeight * 0.82;
        var to = window.innerHeight * 0.2;
        var progress = (from - box.top) / (from - to);
        paintRail(Math.max(0, Math.min(1, progress)));
      };

      window.addEventListener(
        "scroll",
        function () {
          if (!railTicking) {
            railTicking = true;
            window.requestAnimationFrame(updateRail);
          }
        },
        { passive: true }
      );
      window.addEventListener("resize", updateRail);
      updateRail();
    }
  }

  /* ---------------------------------------------------------------- */
  /* Headline — words rise into place, each a beat behind the last     */
  /* ---------------------------------------------------------------- */

  var headline = document.querySelector(".hero h1");

  if (headline && !reduceMotion) {
    /* Chinese sets no spaces, so a whole clause would arrive as one block.
       Splitting CJK runs into individual characters keeps the stagger
       legible in both languages. */
    var CJK = /[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]/;

    var splitWords = function (root, collected) {
      Array.prototype.slice.call(root.childNodes).forEach(function (node) {
        if (node.nodeType === 3) {
          var fragment = document.createDocumentFragment();
          node.textContent.split(/(\s+)/).forEach(function (part) {
            if (!part) {
              return;
            }
            if (/^\s+$/.test(part)) {
              fragment.appendChild(document.createTextNode(part));
              return;
            }
            var chunks = CJK.test(part) ? part.split("") : [part];
            chunks.forEach(function (chunk) {
              var span = document.createElement("span");
              span.className = "word-rise";
              span.textContent = chunk;
              fragment.appendChild(span);
              collected.push(span);
            });
          });
          root.replaceChild(fragment, node);
        } else if (node.nodeType === 1) {
          splitWords(node, collected);
        }
      });
      return collected;
    };

    var riseHeadline = function () {
      headline.classList.remove("is-in");
      var words = splitWords(headline, []);
      words.forEach(function (word, i) {
        word.style.transitionDelay = 60 + i * 62 + "ms";
      });
      /* Force the unstyled state to be committed before revealing, so the
         stagger actually runs. */
      void headline.offsetWidth;
      headline.classList.add("is-in");
    };

    riseHeadline();
    document.addEventListener("genophe3d:lang", riseHeadline);
  }

  /* ---------------------------------------------------------------- */
  /* FAQ — animate <details> open and close                            */
  /* ---------------------------------------------------------------- */

  Array.prototype.forEach.call(
    document.querySelectorAll(".faq__item"),
    function (item) {
      var summary = item.querySelector(".faq__q");
      var answer = item.querySelector(".faq__a");

      if (!summary || !answer) {
        return;
      }

      var settling = null;

      function settle() {
        answer.style.height = "";
        answer.style.opacity = "";
        settling = null;
      }

      summary.addEventListener("click", function (event) {
        if (reduceMotion) {
          /* Let the browser handle it; CSS has no transition to run. */
          return;
        }

        event.preventDefault();
        window.clearTimeout(settling);

        if (item.open) {
          answer.style.height = answer.offsetHeight + "px";
          void answer.offsetWidth;
          answer.style.height = "0px";
          answer.style.opacity = "0";
          settling = window.setTimeout(function () {
            item.open = false;
            settle();
          }, 440);
        } else {
          item.open = true;
          answer.style.height = "0px";
          answer.style.opacity = "0";
          answer.style.height = answer.scrollHeight + "px";
          answer.style.opacity = "1";
          settling = window.setTimeout(settle, 440);
        }
      });
    }
  );
})();
