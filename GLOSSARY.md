# 术语表

本项目领域概念的唯一权威定义。只收术语，不写实现细节。

- **功能徽章**：以图标传达「功能」语义（文档、在线演示、安装、测试等）的 shields.io 静态徽章。区别于**品牌徽章**。
- **品牌徽章**：logo 为平台或产品品牌标识的徽章，通常使用 simple-icons 的具名 logo。
- **图标源**：提供图标资产的上游图标库。当前为 Material Design Icons（MDI）。
- **预设**：功能语义到「图标 + 默认颜色 + 默认文案」的绑定，是缺省值的唯一来源。
- **速查表**：按预设分组渲染、可直接复制使用的徽章目录（`catalog.md`）。
- **Builder**：在浏览器内组装徽章 URL 的单文件页面（`builder.html`），离线可用。
- **data URI logo**：以 base64 编码内嵌于 shields.io `logo` 参数的自定义图标。
- **fill 注入**：在 SVG 根元素写入 `fill` 为 logo 着色的手段。`logoColor` 参数对自定义 logo 无效，故只能如此着色。
- **fill 对比目标**：logo 叠放于左侧 label 背景之上，fill 应与 `labelColor`（默认 `#555`）形成对比，而非右侧 message 的颜色。
