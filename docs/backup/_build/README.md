# docs/_build — 文档页生成器 / documentation page builder

把 `docs/` 下的 Markdown 源文件转成 `docs/docs/` 下带样式的 HTML 页面。

```bash
cd docs/_build
npm install      # 安装 marked（只在 _build/node_modules 里，已被忽略）
npm run build
```

## 输入与输出

| 源文件 | 输出页面 |
| --- | --- |
| `docs/README.md`（仓库根目录的 README） | `docs/docs/readme.html` |
| `docs/BUILD.md` | `docs/docs/build.html` |
| `docs/GenoPhe3D.md` | `docs/docs/pipeline.html` |
| — | `docs/docs/install.html`（**手工编写**，不由本脚本生成） |

`install.html` 的源文本是 `docs/安装说明.txt`，内容是纯文本而不是 Markdown，
所以按安装指南的形态手工排版（平台表格、文件位置表格等）。脚本会跳过它。

## 生成时做了什么

- 去掉文档自己的第一个 `#` 标题（它被提到页面顶部的标题区）和 Typora 的 `[TOC]` 标记；
- 标题层级整体下移，让文档自己的最上层标题成为 `h2`（页面的 `h1` 留给标题区）；
- 从标题生成 `id`，并据此生成右侧目录；目录只覆盖文档实际使用的上面两级；
- 表格包一层 `.table-wrap` 以便横向滚动；代码块写上 `data-lang`，由 CSS 在角上标出语言；
- 链接改写：站内能到达的（README / BUILD / 流程笔记 / 安装说明 / 截图）留在站内，
  其余仓库文件指向 GitHub，因为 GitHub 才能渲染它们。

## 关于部署

`_build/` 以 `_` 开头，GitHub Pages 用分支部署时底层是 Jekyll，而 Jekyll 默认忽略
所有 `_` 开头的目录，所以这个目录不会出现在线上站点里。同样地，
`_build/node_modules` 也不应该提交（见同目录的 `.gitignore`）。

生成出来的页面是直接提交进仓库的，所以部署时不需要 Node，也不需要跑这个脚本。
只有源 Markdown 改动之后，才需要重新执行一次 `npm run build`。
