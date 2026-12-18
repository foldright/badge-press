# 用 MDI 功能图标生成 shields.io 徽章

在线使用：<http://foldright.io/badge-press/builder.html>

shields.io 的 `logo` 默认只支持 simple-icons（品牌 logo）。本项目用
Material Design Icons（MDI）的功能图标（文档、演示、安装、测试等），
以 base64 data URI 内嵌的方式生成 shields.io 静态徽章。

三个入口共享同一数据源 `presets.json`：

## 1. 速查表 [catalog.md](catalog.md)

按功能分组、真实渲染的 33 个常用徽章，复制其中 Markdown 即可使用。

## 2. Builder 页面 [builder.html](http://foldright.io/badge-press/builder.html)

在线使用：<http://foldright.io/badge-press/builder.html>；
或浏览器双击打开本地文件（离线可用）：选预设或自定义，实时预览，切换 5 种输出格式
（URL / Markdown / reStructuredText / AsciiDoc / HTML），一键复制。

## 3. 命令行 `mdi_badge.py`

需要 Python 3.9+，纯标准库无依赖；运行时从 jsDelivr 拉取 MDI 图标。

```bash
# 预设模式（全缺省，改哪个覆盖哪个）
python3 mdi_badge.py gen --preset 文档

# 预设 + 覆盖标题 / 链接 / 输出格式
python3 mdi_badge.py gen --preset docs --message 中文 --link https://example.com --format rst

# 自定义模式（label、color、icon 三要素必填）
python3 mdi_badge.py gen --label "在线演示" --color green --icon play-circle

# 按 presets.json 重建 catalog.md 与 builder.html
python3 mdi_badge.py build
```

### `gen` 参数与缺省

| 参数 | 说明 | 缺省 |
|---|---|---|
| `--preset` | 预设名或英文别名 | 无；传了即预设模式 |
| `--label` / `--message` / `--color` / `--icon` | 文字、颜色、图标名 | 预设模式取预设；自定义模式三要素必填 |
| `--style` | flat / flat-square / plastic / for-the-badge / social | flat（缺省不写入 URL） |
| `--label-color` | 左侧背景色 | 样式默认 |
| `--fill` | logo 颜色 | `#ffffff` |
| `--link` | 徽章点击链接 | 无 |
| `--title` | 替代文本（alt） | 取 label |
| `--format` | markdown / url / rst / asciidoc / html | markdown |

## 注意事项

- **fill 对比目标**：logo 叠在左侧 label 背景上，`fill` 应与 `labelColor`（默认 `#555`）对比。
  把 `labelColor` 改为浅色时，请同步改深色 `fill`（如 `#000000`）。
- **颜色**：支持命名色（`blue`、`green`、`orange`…）与 hex（`#8A2BE2` 或 `8A2BE2`）。
- **图标名**：以 https://pictogrammers.com/library/mdi/ 为准；`build` 会校验预设并列出失效图标名。
  自定义模式可填任意 MDI 图标名（联网拉取）。
- **新增/修改预设**：编辑 `presets.json` 后运行 `python3 mdi_badge.py build`。
- **许可**：MDI 为 Apache 2.0；MDI 中的品牌图标属商标，品牌/平台场景建议改用 simple-icons。

更多：术语见 [GLOSSARY.md](GLOSSARY.md)；架构、决策记录、风险与跟进见 [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)。
