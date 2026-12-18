# 项目开发文档

面向开发者的说明：架构、决策记录（含原因）、风险与隐性负担、跟进事项。
使用者请看 [README.md](../README.md)，术语见 [GLOSSARY.md](../GLOSSARY.md)。

## 架构

```
presets.json ──(mdi_badge.py build: 从 jsDelivr 拉取 MDI SVG)──┬─> catalog.md    速查表
                                                              └─> builder.html  离线单文件（SVG 内嵌）
mdi_badge.py gen ──> 单个徽章（CLI，按需拉取图标）
```

- `mdi_badge.py`：唯一代码文件，Python 3.9+ 纯标准库（零第三方依赖）。核心函数：
  `escape_text`（path 转义）、`inject_fill`（fill 注入）、`encode_logo`（base64 + percent-encode）、
  `build_badge_url`（URL 组装）、`render_markup`（5 种输出格式）。
- `builder.html`：原生 JS 单文件，与 Python 侧同构实现上述核心逻辑，SVG 数据在 build 时内嵌，零外部请求。
- `presets.json`：单一数据源（分组 → 预设列表）。
- `tests/test_mdi_badge.py`：`python3 -m unittest discover -s tests`。

## 决策记录

### D1. 自定义 logo 用 base64 data URI，不用 URL-encoded SVG
- **背景**：shields.io 官方文档（/docs/logos）只文档化了 base64 方式；URL-encoded SVG 未被官方说明。
- **决策**：`logo=data:image/svg%2bxml;base64,<base64 载荷>`；`+` 编码为 `%2b`（与官方示例一致）；
  base64 载荷整体 percent-encode（`quote(safe="")`），避免 `+`、`/`、`=` 在 URL 解析中出错。
- **原因**：走官方支持路径，稳定可靠。
- **后果**：URL 略长（MDI 单 path 图标编码后总长约 350-650 字符，实测远低于常见平台限制，可接受）。

### D2. 图标从 CDN 按需拉取，不 vendor 进仓库
- **背景**：vendor 可离线、可复现，但需要定期手动更新，图标会过时。
- **决策**：运行时/构建时从 `https://cdn.jsdelivr.net/npm/@mdi/svg/`（不指定版本 = 最新）拉取；
  `build` 时读取 `@mdi/svg` 的 `package.json` 实际版本号写入产物元数据（catalog 页脚、builder 页脚），保证可追溯。
- **原因**：保持简单轻量，避免图标过时问题。
- **后果**：依赖 jsDelivr 可用性（失败则 build 失败，重跑即可）；不做磁盘缓存（jsDelivr 自带边缘缓存）。
  `build` 遇到 404 图标名收集全部坏名字后中止（写产物前），防止速查表出现死链。
  拉取采用固定 4 并发线程池（结果按预设顺序还原，输出稳定），网络错误自动重试 2 次（实测本地代理下
  偶发 TLS 握手超时）；仍失败的图标汇总报错。HTTP 404 不重试。

### D3. 输出格式与 shields.io 对齐
- **决策**：支持 URL / Markdown / reStructuredText / AsciiDoc / HTML 五种；语法逐字对照 shields.io
  旧版前端源码 `frontend/lib/generate-image-markup.ts` 及其测试（`generate-image-markup.spec.ts`，来自 3.3.0 tag；
  新版站点已无此交互组件，但该生成器即「与 shields.io 对齐」的权威基准）。
- **关键细节**：rst 的 `:alt:`/`:target:` 前为 3 个空格且单行拼接（官方即如此）；AsciiDoc title 含逗号或存在
  link 属性时整体加双引号；HTML 属性顺序为 `alt` 在前 `src` 在后。
- **验证**：单元测试直接移植官方 spec 的期望输出。

### D4. 预设数据用 JSON 而非 YAML
- **背景**：设计阶段称 `presets.yaml`。实施时发现 Python 标准库没有 YAML 解析器。
- **决策**：改用 `presets.json`。
- **原因**：保持零第三方依赖（不引入 PyYAML）。预设为简单结构化数据，JSON 足够。
- **后果**：配置文件不能写注释；代价可接受。

### D5. 缺省规则：预设是缺省值的唯一来源
- **预设模式**（`--preset 文档` / builder 下拉选择）：icon / color / label 全有缺省，改哪个覆盖哪个。
- **自定义模式**（`--label X --color Y --icon Z` / builder 选「自定义」）：三要素必填。
- **原因**：color 是 shields.io 自身的必填 path 参数；label/icon 是功能徽章的语义核心。脱离预设时
  工具替用户拍默认色是坏缺省（不同功能的合适色不同）。规则统一为「模式不同」，而非「工具不同」。
- **其他缺省**：style 缺省 flat 且**不写入 URL**（URL 最短）；labelColor 缺省不传（用样式默认）；
  fill 缺省 `#ffffff`（因默认 labelColor 为深灰 `#555`）；link 缺省无（Markdown 包装 `[![...](badge)](link)`）；
  title 缺省取 label；format 缺省 markdown。

### D6. fill 对比目标是 labelColor，不是 message 颜色
- **背景**：原参考文档称「深色徽章需要白色」。
- **决策**：文档与提示统一表述为「logo 叠于左侧 label 背景之上，fill 须与 labelColor 对比」。
- **原因**：logo 渲染在左侧 label 区域，右侧 message 的颜色与 logo 对比无关。改浅色 labelColor 时需同步改 fill。

### D7. 语言与形态
- **决策**：CLI 为 Python 3.9+ 标准库单文件（`gen` / `build` 两个子命令）；builder 为原生 HTML+JS 单文件，
  无框架无构建步骤，数据内嵌使 `file://` 双击可用；不自动访问网络（仅对未收录图标名按需尝试 CDN 拉取）。
- **原因**：零依赖即「简单轻量」；覆盖复制粘贴 / 可视化 / 终端三类用户。

### D8. v1 仅支持 MDI 图标源
- **决策**：数据模型仅当前 MDI；扩展其他图标库时在预设条目上加 `source` 字段。
- **原因**：MDI 为 Apache 2.0 无署名负担、功能图标最全、单色单 path 体积最小。

## 风险与隐性负担

- **CDN 依赖**：jsDelivr 不可用时 `build` / `gen` 失败。可重跑；产物（catalog.md / builder.html）本身不依赖 CDN。
  偶发 SSL EOF 等瞬时错误重跑即可。
- **URL 长度**：实测 298–1540 字符（最长 `book-open-variant`，其 SVG 1069 字节）。
  超过 2000 字符时 `gen` / `build` 会提示（实测 2026-12-18 全部低于阈值，常见平台限制约 8KB，可接受）。
- **图标名随版本漂移**：`@mdi/svg` 新增/改名/删除图标可能导致预设失效。`build` 的 404 校验会列出坏名字，
  到 https://pictogrammers.com/library/mdi/ 核对后修正 `presets.json`。
- **shields.io「sunsetting custom logos」澄清**：2024-07 博客删除的是 shields 服务端维护的 10 个具名 logo
  （bitcoin、dependabot 等，改由 simple-icons 提供）；`logo=data:image/...` 的 data URI 自定义 logo 路径
  仍被官方文档与博客明确支持。**不要误解为该路径被废弃**。
- **图标库许可对比（扩展选型时注意）**：
  - MDI：Apache 2.0，可商用，无署名要求。
  - Lucide：ISC，宽松。
  - Octicons：MIT，宽松。
  - Font Awesome Free：图标 CC BY 4.0 —— 要求署名，对徽章使用者是隐性负担，**本项目不做**。
- **商标**：MDI 中的品牌图标（如 `github`、`docker`）属商标；品牌/平台场景建议改用 simple-icons。
- **自定义定义/兼容性**：构建产物（builder.html）是静态快照；新增预设需重新 `build`。

## 跟进事项

- [ ] 扩展 Lucide / Octicons 图标源（预设条目增加 `source` 字段，`mdi_badge.py` 按源选择 CDN）
- [x] GitHub Pages 发布 builder.html：<http://foldright.io/badge-press/builder.html>
- [ ] 定期（CI 或手动）执行 `build` 校验预设图标名未失效
- [ ] 可选：`--check` 对生成 URL 做 live 验证（HTTP 200 + `image/svg+xml`）
- [ ] 评估 builder 页直接暴露 `message` 常用组合预设
