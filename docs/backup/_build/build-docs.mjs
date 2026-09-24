/* ==========================================================================
   Build the styled documentation pages.

   Reads the Markdown sources that live in docs/ and writes the HTML pages
   under docs/docs/. Run it from this directory:

       npm install
       npm run build

   The generated pages are checked in, so GitHub Pages serves them as plain
   static files — Jekyll is not involved and nothing here runs at deploy time.
   ========================================================================== */

import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { marked, Renderer } from "marked";

const HERE = dirname(fileURLToPath(import.meta.url));
const DOCS = resolve(HERE, "..");
const OUT = join(DOCS, "docs");

const REPO = "https://github.com/heidi-liu/GenoPhe3D";
const FONT_URL =
  "https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,400..700&family=IBM+Plex+Mono:wght@400;500&family=Inter:wght@400;500;600&display=swap";

/* --------------------------------------------------------------------------
   The document set. Order here is the reading order used by the pager.

   `source` is relative to docs/; `repoPath` is the file's path from the
   repository root, used for the "Markdown source" link.
   -------------------------------------------------------------------------- */

const DOCUMENTS = [
  {
    slug: "install",
    out: "install.html",
    authored: true,
    source: "安装说明.txt",
    repoPath: "docs/安装说明.txt",
    nav: { en: "Install guide", zh: "安装说明" },
    title: "安装说明",
    titleZh: "安装说明",
    lede: "安装、首次打开、文件位置与卸载说明。",
    ledeZh: "安装、首次打开、文件位置与卸载说明。",
    lang: "zh"
  },
  {
    slug: "readme",
    out: "readme.html",
    source: "../README.md",
    repoPath: "README.md",
    nav: { en: "README", zh: "项目概览" },
    title: "GenoPhe3D overview",
    titleZh: "GenoPhe3D 项目概览",
    lede:
      "What the platform does, how the four steps fit together, where project data is written, and how to run it from source.",
    ledeZh:
      "平台做了什么、四个步骤如何衔接、项目数据写在哪里，以及如何从源码运行。",
    lang: "en"
  },
  {
    slug: "build",
    out: "build.html",
    source: "BUILD.md",
    repoPath: "docs/BUILD.md",
    nav: { en: "Build & packaging", zh: "构建与打包" },
    title: "构建与打包",
    titleZh: "构建与打包",
    lede: "打包原理、各平台构建脚本、CI 流程、体积控制与发布前验证清单。",
    ledeZh: "打包原理、各平台构建脚本、CI 流程、体积控制与发布前验证清单。",
    lang: "zh"
  },
  {
    slug: "pipeline",
    out: "pipeline.html",
    source: "MTRN-iPP.md",
    repoPath: "docs/MTRN-iPP.md",
    nav: { en: "Pipeline notes", zh: "MTRN-iPP 流程笔记" },
    title: "MTRN-iPP 流程笔记",
    titleZh: "MTRN-iPP 流程笔记",
    lede:
      "四个步骤的原始脚本、运行命令、参数解释、输出文件说明与解释性绘图代码。",
    ledeZh:
      "四个步骤的原始脚本、运行命令、参数解释、输出文件说明与解释性绘图代码。",
    lang: "zh"
  }
];

/* --------------------------------------------------------------------------
   Helpers
   -------------------------------------------------------------------------- */

const slugCounts = new Map();

function slugify(text) {
  const base =
    String(text)
      .replace(/`([^`]*)`/g, "$1")
      .replace(/\[([^\]]*)\]\([^)]*\)/g, "$1")
      .replace(/\*\*?|__?/g, "")
      .trim()
      .toLowerCase()
      .replace(/[^\p{L}\p{N}\s_-]/gu, "")
      .replace(/[\s_]+/g, "-")
      .replace(/-+/g, "-")
      .replace(/^-|-$/g, "") || "section";

  const seen = slugCounts.get(base) || 0;
  slugCounts.set(base, seen + 1);
  return seen === 0 ? base : `${base}-${seen}`;
}

function escapeAttr(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/* Rewrite a repository-relative link for a page that lives in docs/docs/. */
function rewriteHref(href) {
  if (!href) {
    return href;
  }
  if (/^(https?:|mailto:|tel:|data:|#)/i.test(href)) {
    return href;
  }

  const path = href.replace(/^\.\//, "");

  const pageMap = {
    "README.md": "readme.html",
    "BUILD.md": "build.html",
    "MTRN-iPP.md": "pipeline.html",
    "安装说明.txt": "install.html"
  };
  const bare = path.replace(/^docs\//, "").replace(/^\.\.\//, "");
  if (pageMap[bare]) {
    return pageMap[bare];
  }

  const shot = path.match(/^(?:\.\.\/|docs\/)?(Shots\/.*)$/);
  if (shot) {
    return "../" + shot[1];
  }

  /* Anything else is a repository file or directory: send the reader to
     GitHub, which can actually render it. */
  const kind = path.endsWith("/") ? "tree" : "blob";
  return `${REPO}/${kind}/main/${path.replace(/\/$/, "")}`;
}

/* --------------------------------------------------------------------------
   Markdown rendering
   -------------------------------------------------------------------------- */

function makeRenderer(ids, shift) {
  const renderer = new Renderer();

  const baseTable = renderer.table.bind(renderer);
  const baseCode = renderer.code.bind(renderer);
  const baseImage = renderer.image.bind(renderer);
  const baseLink = renderer.link.bind(renderer);

  /* ids were computed in one pass over the token stream, so the table of
     contents and the rendered headings cannot drift apart. */
  let headingIndex = 0;

  /* The page masthead carries the h1, so every document heading is pushed
     down by whatever it takes to make the document's own top level an h2. */
  renderer.heading = (text, level) => {
    const depth = Math.min(level + shift, 6);
    const id = ids[headingIndex++] || slugify(text);
    return `<h${depth} id="${id}">${text}</h${depth}>\n`;
  };

  renderer.table = (header, body) =>
    `<div class="table-wrap">${baseTable(header, body)}</div>`;

  /* Name the language of a fenced block so CSS can label it. */
  renderer.code = (code, infostring, escaped) => {
    const html = baseCode(code, infostring, escaped);
    const lang = ((infostring || "").match(/[^\s]*/) || [""])[0].toLowerCase();
    if (!/^[a-z0-9+#.-]{1,16}$/.test(lang)) {
      return html;
    }
    return html.replace("<pre>", `<pre data-lang="${escapeAttr(lang)}">`);
  };

  renderer.image = (href, title, text) =>
    baseImage(rewriteHref(href), title, text).replace(
      "<img ",
      '<img loading="lazy" decoding="async" referrerpolicy="no-referrer" '
    );

  renderer.link = (href, title, text) =>
    baseLink(rewriteHref(href), title, text).replace(
      /^<a href="https?:/,
      '<a target="_blank" rel="noopener" href="https:'
    );

  return renderer;
}

/* One pass over the headings: assign ids, and describe the contents rail.
   The rail mirrors the top two levels the document actually uses, which is
   not always h1/h2 — BUILD.md and README.md start at h2 once their own
   title has been lifted into the masthead. */
function surveyHeadings(markdown) {
  slugCounts.clear();

  const headingTokens = marked
    .lexer(markdown)
    .filter((token) => token.type === "heading");

  const shift = headingTokens.length
    ? Math.max(0, 2 - Math.min(...headingTokens.map((token) => token.depth)))
    : 0;

  const topDepth = 2 - shift;
  const headings = [];
  const toc = [];

  headingTokens.forEach((token) => {
    const id = slugify(token.raw || token.text);
    headings.push(id);

    if (token.depth > topDepth + 1) {
      return;
    }

    toc.push({
      level: token.depth === topDepth ? 0 : 1,
      id,
      /* The rail reads better without inline markup from the heading. */
      text: token.text.replace(/<[^>]+>/g, "")
    });
  });

  return { headings, toc, shift };
}

function tocHtml(entries) {
  if (!entries.length) {
    return "";
  }

  let html = "<ul>";
  let inSub = false;

  entries.forEach((entry) => {
    if (entry.level === 0) {
      if (inSub) {
        html += "</ul></li>";
        inSub = false;
      } else if (html !== "<ul>") {
        html += "</li>";
      }
      html += `<li><a href="#${entry.id}">${entry.text}</a>`;
    } else {
      if (!inSub) {
        html += "<ul>";
        inSub = true;
      }
      html += `<li><a href="#${entry.id}">${entry.text}</a></li>`;
    }
  });

  if (inSub) {
    html += "</ul></li>";
  } else if (html !== "<ul>") {
    html += "</li>";
  }

  return html + "</ul>";
}

function renderMarkdown(markdown) {
  const { headings, toc, shift } = surveyHeadings(markdown);
  const body = marked.parse(markdown, {
    renderer: makeRenderer(headings, shift)
  });
  return { toc: tocHtml(toc), body };
}

/* --------------------------------------------------------------------------
   Page template
   -------------------------------------------------------------------------- */

function brandMark() {
  return `<svg class="brand__mark" viewBox="0 0 32 32" aria-hidden="true">
        <path d="M9 3C9 10 23 10 23 16S9 22 9 29" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" />
        <path d="M23 3C23 10 9 10 9 16s14 6 14 13" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" opacity="0.4" />
      </svg>`;
}

function docNav(activeSlug) {
  return DOCUMENTS.map((doc) => {
    const current = doc.slug === activeSlug ? ' aria-current="page"' : "";
    return `          <a href="${doc.out}"${current} data-zh="${escapeAttr(
      doc.nav.zh
    )}">${doc.nav.en}</a>`;
  }).join("\n");
}

function topbar(activeSlug) {
  return `<header class="topbar" id="topbar">
  <div class="topbar__inner">
    <a class="brand" href="../index.html">
      ${brandMark()}
      <span>
        <span class="brand__name">GenoPhe3D</span>
        <span class="brand__sub" data-zh="MTRN-iPP · 基因型 × 表型">MTRN-iPP · Genotype × Phenotype</span>
      </span>
    </a>

    <nav class="topbar__nav" aria-label="Sections" data-zh-aria="页面导航">
      <a href="../index.html#pipeline" data-zh="分析流程">Pipeline</a>
      <a href="../index.html#capabilities" data-zh="能力">Capabilities</a>
      <a href="../index.html#screenshots" data-zh="界面">Screenshots</a>
      <a href="../index.html#download" data-zh="下载">Download</a>
      <a href="../index.html#faq" data-zh="常见问题">FAQ</a>
      <a href="../index.html#docs" aria-current="true" data-zh="文档">Docs</a>
    </nav>

    <div class="topbar__tools">
      <div class="lang-switch" role="group" aria-label="Language" data-zh-aria="语言">
        <button type="button" data-lang-btn="en" aria-pressed="true" lang="en">EN</button>
        <button type="button" data-lang-btn="zh" aria-pressed="false" lang="zh-CN">中文</button>
      </div>

      <a class="btn btn--primary btn--sm" href="../index.html#download">
        <svg class="ico ico--sm" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M12 3v12m0 0 4-4m-4 4-4-4" />
          <path d="M5 21h14" />
        </svg>
        <span data-zh="下载">Download</span>
      </a>

      <button class="burger" id="burger" type="button" aria-expanded="false" aria-controls="drawer" aria-label="Open menu" data-zh-aria="打开菜单">
        <span></span><span></span><span></span>
      </button>
    </div>
  </div>
</header>

<div class="drawer" id="drawer" aria-hidden="true">
${docNav(activeSlug)}
  <a href="../index.html#download" data-zh="下载">Download</a>
  <a href="../index.html" data-zh="返回网站首页">Back to the site</a>
</div>`;
}

function footer() {
  return `<footer class="site-footer">
  <div class="shell">
    <div class="site-footer__grid">
      <div>
        <span class="brand">
          ${brandMark()}
          <span class="brand__name">GenoPhe3D</span>
        </span>
        <p class="site-footer__blurb" data-zh="面向 MTRN-iPP 项目的基因型 × 表型三维分析平台：从鲍鱼照片到经过校正、可解释的颜色表型。">
          A genotype × phenotype 3D analysis platform for the MTRN-iPP project:
          from abalone photographs to calibrated, explained colour phenotypes.
        </p>
      </div>

      <div>
        <h3 data-zh="文档">Documentation</h3>
        <ul>
${DOCUMENTS.map(
  (doc) =>
    `          <li><a href="${doc.out}" data-zh="${escapeAttr(
      doc.nav.zh
    )}">${doc.nav.en}</a></li>`
).join("\n")}
        </ul>
      </div>

      <div>
        <h3 data-zh="项目">Project</h3>
        <ul>
          <li><a href="../index.html" data-zh="首页">Home</a></li>
          <li><a href="../index.html#capabilities" data-zh="能力">Capabilities</a></li>
          <li><a href="../index.html#faq" data-zh="常见问题">FAQ</a></li>
          <li><a href="${REPO}" target="_blank" rel="noopener">GitHub</a></li>
        </ul>
      </div>
    </div>

    <div class="site-footer__base">
      <span>© 2026 GenoPhe3D · MTRN-iPP</span>
      <span data-zh="基因型 × 表型三维分析平台">Genotype × Phenotype 3D analysis platform</span>
    </div>
  </div>
</footer>

<button class="to-top" id="to-top" type="button" aria-label="Back to top" data-zh-aria="回到顶部">
  <svg class="ico ico--sm" viewBox="0 0 24 24" aria-hidden="true"><path d="m18 15-6-6-6 6" /></svg>
</button>`;
}

function pager(index) {
  const prev = DOCUMENTS[index - 1];
  const next = DOCUMENTS[index + 1];
  const cell = (doc, dir) =>
    `<a class="doc-pager--${dir}" href="${doc.out}">
          <span class="doc-pager__dir">${
            dir === "prev"
              ? '<span data-zh="上一篇">Previous</span>'
              : '<span data-zh="下一篇">Next</span>'
          }</span>
          <span class="doc-pager__title">${doc.nav.en}</span>
        </a>`;

  return `<nav class="doc-pager" aria-label="Documentation pages" data-zh-aria="文档翻页">
        ${prev ? cell(prev, "prev") : "<span></span>"}
        ${next ? cell(next, "next") : "<span></span>"}
      </nav>`;
}

function page(doc, index, { toc, body }) {
  const sourceUrl = `${REPO}/blob/main/${doc.repoPath}`;
  const langChip =
    doc.lang === "zh"
      ? '<span class="tag-lang tag-lang--zh" data-zh="正文中文">正文中文</span>'
      : '<span class="tag-lang" data-zh="正文 English">Body in English</span>';

  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />

<title data-zh="${escapeAttr(doc.titleZh)} · GenoPhe3D">${doc.title} · GenoPhe3D</title>
<meta name="description" content="${escapeAttr(doc.lede)}" />
<meta name="theme-color" content="#041a20" />

<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="${FONT_URL}" rel="stylesheet" />

<link rel="stylesheet" href="../css/base.css" />
<link rel="stylesheet" href="../css/docs.css" />

<script>
  /* Match the landing page: a reader who chose Chinese should not see a
     flash of English while i18n.js loads. */
  (function () {
    var root = document.documentElement;

    /* Reveal animations start hidden, so they are only switched on when
       the script that plays them can actually run. */
    root.classList.add("js");

    try {
      var chosen = new URLSearchParams(window.location.search).get("lang")
        || window.localStorage.getItem("genophe3d-lang");
      if (chosen === "zh") {
        root.setAttribute("data-lang", "zh");
        root.classList.add("i18n-pending");
        window.setTimeout(function () {
          root.classList.remove("i18n-pending");
        }, 1500);
      }
    } catch (error) { /* storage blocked — English stands */ }
  })();
</script>

<script src="../js/i18n.js" defer></script>
<script src="../js/chrome.js" defer></script>
</head>

<body class="doc-page">
<div class="grain" aria-hidden="true"></div>
<div class="progress" id="progress" aria-hidden="true"></div>

<a class="visually-hidden" href="#doc-body" data-zh="跳到正文">Skip to content</a>

${topbar(doc.slug)}

<main>
  <section class="doc-head">
    <div class="doc-head__field" aria-hidden="true"></div>
    <div class="shell">
      <div class="doc-head__inner">
        <nav class="doc-head__crumbs" aria-label="Breadcrumb" data-zh-aria="面包屑导航">
          <a href="../index.html">GenoPhe3D</a>
          <span aria-hidden="true">/</span>
          <a href="../index.html#docs" data-zh="文档">Docs</a>
          <span aria-hidden="true">/</span>
          <span>${doc.nav.en}</span>
        </nav>

        <h1 data-zh="${escapeAttr(doc.titleZh)}">${doc.title}</h1>
        <p class="doc-head__lede" data-zh="${escapeAttr(doc.ledeZh)}">${doc.lede}</p>

        <div class="doc-head__meta">
          ${langChip}
          <a href="${sourceUrl}" target="_blank" rel="noopener" data-zh="查看 Markdown 源文件">Markdown source</a>
          <a href="../index.html#docs" data-zh="全部文档">All documentation</a>
        </div>
      </div>
    </div>
  </section>

  <div class="doc-body" id="doc-body">
    <div class="shell">
      <div class="doc-body__grid">
        <aside class="toc" aria-label="On this page" data-zh-aria="本页目录">
          <p class="toc__label" data-zh="本页目录">On this page</p>
          <div class="toc__inner">
            ${toc}
          </div>
          <a class="toc__back" href="../index.html#docs">
            <svg class="ico ico--sm" viewBox="0 0 24 24" aria-hidden="true"><path d="m15 18-6-6 6-6" /></svg>
            <span data-zh="全部文档">All documentation</span>
          </a>
        </aside>

        <div>
          <article class="prose">
${body}
          </article>

          ${pager(index)}
        </div>
      </div>
    </div>
  </div>
</main>

${footer()}

</body>
</html>
`;
}

/* --------------------------------------------------------------------------
   Run
   -------------------------------------------------------------------------- */

mkdirSync(OUT, { recursive: true });

let built = 0;

DOCUMENTS.forEach((doc, index) => {
  if (doc.authored) {
    console.log(`  skip   ${doc.out} (authored by hand)`);
    return;
  }

  const sourcePath = resolve(DOCS, doc.source);
  let markdown = readFileSync(sourcePath, "utf8");

  /* Drop the document's own leading h1 and any Typora [TOC] marker: the
     masthead is the title and the sidebar is the table of contents. */
  markdown = markdown.replace(/^\s*\[TOC\]\s*$/gim, "");
  markdown = markdown.replace(/^#\s+.*(?:\r?\n)+/, "");

  writeFileSync(join(OUT, doc.out), page(doc, index, renderMarkdown(markdown)), "utf8");
  built += 1;
  console.log(`  build  ${doc.out}`);
});

console.log(`\n${built} page(s) written to docs/docs/`);
