# builder.html 测试用例

## 被测对象

- **页面**：[`builder.html`](http://foldright.io/badge-press/builder.html) —— MDI 功能图标 × shields.io 静态徽章的可视化 Builder（离线单文件）
- **数据来源**：[`presets.json`](../presets.json)（3 组 33 个预设）与构建时内嵌的 `@mdi/svg` 7.4.47 SVG 数据
- **核心行为**：选择预设或自定义 label / message / color / icon 等参数 → 实时生成 shields.io 徽章 URL、预览图与 5 种输出格式（URL / Markdown / reStructuredText / AsciiDoc / HTML），并支持一键复制

## 用例设计思路

按页面数据流与风险面分为 6 类，编号前缀统一为 `B`（Builder）：

| 分类 | 用例 | 要测试的原因 / 风险 |
|---|---|---|
| 1. 加载、数据与基础 | B01、B01b、B02、B19、B20、B34、B35 | `builder.html` 是 `build` 产物，内嵌数据必须与单一数据源 `presets.json` 一致，否则预设漂移；默认状态是所有操作起点；单文件自包含与可访问名称是基本质量基线 |
| 2. 预设与自定义 | B03、B04、B05 | 预设是缺省值的唯一来源（决策 D5），需覆盖全部 33 条与「改任意三要素即切自定义」的状态机，避免选预设后残留脏值 |
| 3. 输入、转义与预览 | B06、B07、B08、B09、B10、B18 | 用户输入直接进入 shields.io path、查询参数与 SVG data URI：转义错误会导致徽章失效或标签注入；message 有无、颜色规范化、fill 注入、空态预览都属于高频边界 |
| 4. 高级参数与输出格式 | B11、B12、B13、B14、B15、B16 | 5 种输出格式需与 shields.io 官方生成器逐字对齐（决策 D3）；高级参数组合多、AsciiDoc 引号规则特殊；输出会被直接复制进文档，格式或转义错误会破坏宿主页面 |
| 5. 交互、复制与响应式 | B17、B29、B30、B31、B32、B33 | 对应真实用户路径：标签切换、账号/输入交互、高级参数展开、复制成功与失败兜底；页面需在窄屏可用 |
| 6. 网络与图标 | B21、B22、B23、B24、B25、B26、B27、B28 | 内嵌图标应完全离线可用；未收录图标依赖 jsDelivr 按需拉取，需验证防抖、缓存、404 静默降级与非法图标名过滤；徽章 URL 长度需在常见平台限制内且最长预设可渲染 |

**通用前置条件**：页面已打开并完成初始渲染；除特别说明外，每条用例从默认状态（预设「文档」、输出格式 Markdown、高级参数为默认值）开始。

## 用例清单

### 1. 加载、数据与基础

| ID | 用例 | 操作步骤 | 预期结果 |
|---|---|---|---|
| B01 | 初始加载默认状态 | 打开页面，读取所有表单控件、输出区、预览与状态文案 | 默认预设 `docs`；label=文档、color=blue、icon=file-document、message 为空、style=flat、fill=`#ffffff`、link/title 为空；active=Markdown；预览可见；输出以 `![文档](https://img.shields.io/badge/` 开头；状态文案为空 |
| B01b | 预览图加载 | 等待预览图加载完成，读取图片尺寸 | 预览图真实加载成功（`naturalWidth`/`naturalHeight` > 0） |
| B02 | 预设下拉结构与数据源一致 | 读取预设下拉的所有选项、分组，与 `presets.json` 对照 | 共 34 项（自定义 1 + 预设 33），value 唯一；3 个分组依次为「文档」8、「交互 demo」6、「其它功能」19；存在「自定义」选项 |
| B19 | 单文件自包含与 datalist | 检查颜色/图标输入框的 `list` 关联、datalist 选项、placeholder、style 选项、外部资源引用 | `#color` 关联 `colors`（11 项）；`#icon` 关联 `icons`（33 项且按名称排序）；style 共 5 项（flat、flat-square、plastic、for-the-badge、social）；fill 默认 `#ffffff`；无外部 `<script src>` 与 `<link rel=stylesheet>` |
| B20 | 内嵌数据与源文件同步 | 解析页面内嵌数据 JSON，与 `presets.json` 和图标集合对比 | 33 个预设的 name/alias/icon/color 与 `presets.json` 一致；版本号为 `7.4.47`；内嵌 SVG 键集合与预设图标集合完全一致 |
| B34 | 刷新恢复默认（无持久化） | 修改 label、color、输出格式后刷新页面 | 页面回到默认状态：预设 docs、label 文档、Markdown active、高级参数收起、预览正常加载；不保留用户输入 |
| B35 | 可访问名称 | 通过可访问性树检查表单控件、按钮与高级参数区域的名称 | 10 个表单控件、5 个格式按钮、复制按钮均有可访问名称；高级参数为可展开区域；颜色/图标输入表现为可输入的建议列表 |

### 2. 预设与自定义

| ID | 用例 | 操作步骤 | 预期结果 |
|---|---|---|---|
| B03 | 全部预设回填 | 依次切换下拉中的全部 33 个预设，读取每次状态 | 每次：label=预设 name、color/icon 与预设一致、message 为空、fill=`#ffffff`、title 为空、preset 保持对应 key、预览可见、输出包含 base64 内嵌 logo |
| B04 | 切换预设时的字段重置与保留 | 在 docs 预设上填写 message、fill、title、link、style、labelColor，再切到 demo/docs | 预设字段重置：message 为空、fill=`#ffffff`、title 为空、label/color/icon 换成新预设值；高级参数 style/labelColor/link 保留 |
| B05 | 自定义模式状态切换 | 分别只修改 label / color / icon / message / style，读取 preset 值；再手动组合自定义三要素 | 修改 label、color、icon 会切换为 `__custom__`；修改 message、style 不切换；自定义三要素可正常生成徽章 |

### 3. 输入、转义与预览

| ID | 用例 | 操作步骤 | 预期结果 |
|---|---|---|---|
| B06 | 文本转义（中文、空格、`-`/`_`、`%`、`&`） | label 填 `a-b_c 中文/100%?&`，message 填 `x_y-z 空格`，切 URL 格式 | `-` 写成 `--`、`_` 写成 `__`；中文、空格、`/`、`%`、`?`、`&` 正确 URL 编码；三段式 URL 为 `.../badge/a--b__c%20%E4%B8%AD%E6%96%87%2F100%25%3F%26-x__y--z%20%E7%A9%BA%E6%A0%BC-blue?logo=...` |
| B07 | message 两段/三段与空态组合 | 依次验证仅 label、加 message、仅 message（清空 label）、label 与 message 全空 | 仅 label：两段式 `/badge/文档-blue`；加 message：三段式 `/badge/文档-中文-blue`；仅 message：`/badge/中文-blue` 且预览可见；全空：预览隐藏并移除 `src`，Markdown 为 `![](https://img.shields.io/badge/blue?logo=...)` |
| B08 | 颜色规范化 | color 依次设 `#8A2BE2`、`blue `、空串、` #ABCDEF `、`BLUE`，检查 URL 颜色段 | 去掉 `#`、去掉首尾空白；空值回退 `blue`；大小写保留；结果依次以 `-8A2BE2`、`-blue`、`-blue`、`-ABCDEF`、`-BLUE` 结尾 |
| B09 | fill 注入 SVG | fill 依次设 `#000000`、空白、`#ff0000`、`red`，解码 logo 检查 SVG | SVG 根节点注入对应 fill；空白回退 `#ffffff`；根 `<svg>` 上仅出现一个 fill 属性 |
| B10 | fill 特殊字符安全 | fill 填 `"><script>alert(1)</script>`，解码输出中的 logo SVG | fill 值被校验或属性转义，SVG 结构合法，不产生注入标签或属性 |
| B18 | 预览与 URL 实时同步 | 修改 label/message 比较预览 `src` 与生成 URL；清空两者；再仅设置 message | 预览 `src` 与生成 URL 实时相等；两者全空时预览隐藏并移除 `src`；仅 message 时预览恢复可见且与 URL 一致 |

### 4. 高级参数与输出格式

| ID | 用例 | 操作步骤 | 预期结果 |
|---|---|---|---|
| B11 | 5 种 style 与参数顺序 | labelColor 设 `#abcdef`，依次切换 5 种 style，切 URL 格式检查查询参数 | flat 不写入 style；其余写入 `style=`；查询参数顺序为 `logo` → `style` → `labelColor`；`flat-square`、`plastic`、`for-the-badge`、`social` 编码正确 |
| B12 | labelColor 规范化 | labelColor 依次设 `#abcdef`、` light grey `、空串，检查 URL | `#` 被去掉；空格编码为 `%20`；空串时 URL 不出现 `labelColor` 参数 |
| B13 | 5 种输出格式（无 link，默认 title=label） | 保持默认 title 与空 link，依次切 URL/Markdown/rst/asciidoc/html | 逐字匹配：`![文档](URL)`、`.. image:: URL   :alt: 文档`、`image:URL[文档]`、`<img alt="文档" src="URL">`，URL 格式直接输出 URL |
| B14 | 5 种输出格式（带 link 与显式 title） | link=`https://example.com/example`、title=`Example`，切 5 种格式；另测 AsciiDoc 标题含逗号 | Markdown 为 `[![Example](URL)](link)`；rst 的 `:alt:`/`:target:` 前为 3 个空格；AsciiDoc 在存在 link 或标题含逗号时整体加双引号，为 `image:URL["Example",link="..."]` / `image:URL["Example, with comma"]`；HTML 公式为 `<a href="..."><img alt="Example" src="URL"></a>`（alt 在 src 前） |
| B15 | 仅 message 时 title 缺省回退 | label 留空、message=`仅消息`，切 Markdown/rst/asciidoc/html | title/alt 缺省使用 message「仅消息」，4 种格式均符合 |
| B16 | title/link 特殊字符转义 | title=`a"b<c&d]`、link=`https://e.com/?q="x"&y=1`，检查 HTML/Markdown；title=`back\slash "quote"` 检查 AsciiDoc | 按目标标记语言转义：HTML 属性转义 `"`/`<`/`&`；Markdown alt 文本转义 `]`；AsciiDoc 正确处理引号与反斜杠，不生成破损标记 |

### 5. 交互、复制与响应式

| ID | 用例 | 操作步骤 | 预期结果 |
|---|---|---|---|
| B17 | 输出格式标签切换 | 依次切换 5 个格式标签，检查 active 样式与输出内容 | 每次仅当前标签 active，输出同步切换，表单状态保持不变 |
| B29 | 完整交互流程与组合高级参数 | 展开/收起高级参数；修改 label/message/color/icon；真实点击 5 个格式标签；组合设置 style=for-the-badge、labelColor=`#abcdef`、fill=`#102030`、link、title，等待预览加载 | 高级参数展开收起正常且字段可见；表单输入生效，preset 变为 `__custom__`；各格式输出正确；组合配置的预览图加载成功；预设切换后高级参数保留行为符合 B04 |
| B30 | 复制成功路径 | 切 URL 格式，点击复制，读取状态与剪贴板内容；等待约 1.6s 再读状态 | 剪贴板内容与输出完全一致；状态显示「已复制」；约 1.5s 后状态自动清空 |
| B31 | 复制失败提示 | 模拟剪贴板写入被拒绝，点击复制 | 状态显示「复制失败，请手动选择复制」，随后自动清空 |
| B32 | 无 Clipboard API 兜底 | 模拟 `navigator.clipboard` 不可用，点击复制走 textarea 兜底 | 兜底复制执行并给出成功/失败状态，状态自动清空 |
| B33 | 响应式布局断点 | 将视口宽度依次设为 1080 / 781 / 780 / 600，检查 `.wrap` 网格列数与页面横向溢出 | 宽度 >780px 时双列布局；≤780px 时单列布局；各宽度均无横向溢出 |

### 6. 网络与图标

| ID | 用例 | 操作步骤 | 预期结果 |
|---|---|---|---|
| B21 | 内嵌图标不产生外部请求 | 重置为内嵌预设 docs，观察一段时间内的 jsDelivr 请求 | 不产生任何 jsDelivr 请求，内嵌图标完全离线可用 |
| B22 | 未收录合法图标按需拉取 | icon 改为未内嵌但合法的 `github`，等待防抖与拉取完成，检查请求和输出 | 约 400ms 防抖后请求 `github.svg` 并返回 200；输出含 1 处该图标的 base64 logo；fill 正确注入 |
| B23 | 图标 404 静默降级 | icon 改为不存在的 `zzz-not-real-mdi-9x`，等待请求完成 | 请求返回 404，但页面不报错、状态文案为空；输出无 `logo` 参数；预览仍显示无图标徽章 |
| B24 | 非法图标名过滤 | icon 改为 `Bad_Name`，等待超过防抖时间 | 名称不满足 `^[a-z0-9-]+$`，不触发 jsDelivr 请求，无 logo |
| B25 | 快速输入防抖 | 在防抖窗口内连续把 icon 设为 `acc` → `acco` → `account`，等待拉取完成 | 仅为最后一次 `account` 发起 1 条请求（200），不请求中间值；输出含 logo |
| B26 | 已拉取图标缓存 | 将 icon 切回此前已拉取过的 `github` | 命中页面内存缓存，不产生新请求，logo 正常 |
| B27 | 离线状态下生成内嵌图标徽章 | 断网后切换预设并修改 label/message/color/fill，切 URL 格式 | 本地仍能生成含 `logo=data:image/svg%2bxml;base64,...` 的 URL 与预览元素；说明预览位图渲染依赖 shields.io，离线时不要求图片可加载 |
| B28 | URL 长度与最长预设可渲染 | 遍历 33 个预设统计 URL 长度；切到最长的 tutorial 预设等待预览加载 | 所有预设 URL 长度 < 2000 字符（最短 install 298、最长 tutorial 1540）；最长预设预览图加载成功 |

## 范围说明

- 覆盖对象为现代桌面 Chrome 浏览器中的 `builder.html` 单页功能与主要边界。
- 不包含：跨浏览器/移动端真实设备兼容性、构建脚本 `mdi_badge.py build` 的 CDN 构建流程、真实 `file://` 双击打开权限差异、屏幕阅读器人工走查。
