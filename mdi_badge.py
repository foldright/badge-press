#!/usr/bin/env python3
"""使用 Material Design Icons (MDI) 生成带功能图标的 shields.io 徽章。

用法:
    python3 mdi_badge.py gen --preset 文档
    python3 mdi_badge.py gen --preset docs --message "中文" --link https://example.com
    python3 mdi_badge.py gen --label "在线演示" --color green --icon play-circle
    python3 mdi_badge.py build
"""

import argparse
import base64
import datetime
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

MDI_CDN = "https://cdn.jsdelivr.net/npm/@mdi/svg"
SHIELDS_BADGE_BASE = "https://img.shields.io/badge"
LOGO_PREFIX = "data:image/svg%2bxml;base64,"
MDI_HOME = "https://pictogrammers.com/library/mdi/"
STYLES = ("flat", "flat-square", "plastic", "for-the-badge", "social")
FORMATS = ("markdown", "url", "rst", "asciidoc", "html")
ICON_NAME_RE = re.compile(r"^[a-z0-9-]+$")
URL_LENGTH_WARN = 2000
ROOT = Path(__file__).resolve().parent
DEFAULT_PRESETS = ROOT / "presets.json"


class BadgeError(Exception):
    pass


# ---------- 徽章 URL 组装 ----------


def escape_text(text):
    """shields.io path 转义：- 写成 --，_ 写成 __，再做 URL 编码。"""
    doubled = text.replace("-", "--").replace("_", "__")
    return urllib.parse.quote(doubled, safe="")


def normalize_color(color):
    color = color.strip()
    if color.startswith("#"):
        color = color[1:]
    return color


def inject_fill(svg, fill="#ffffff"):
    """在 SVG 根元素写入 fill（MDI 默认无颜色即黑色；logoColor 对自定义 logo 无效）。"""
    match = re.search(r"<svg\b[^>]*>", svg)
    if not match:
        raise BadgeError("SVG 中未找到 <svg> 根元素")
    tag = match.group(0)
    if re.search(r"\bfill\s*=", tag):
        new_tag = re.sub(r'\bfill\s*=\s*"[^"]*"', f'fill="{fill}"', tag, count=1)
        if new_tag == tag:
            new_tag = re.sub(r"\bfill\s*=\s*'[^']*'", f'fill="{fill}"', tag, count=1)
    elif tag.endswith("/>"):
        new_tag = tag[:-2] + f' fill="{fill}"/>'
    else:
        new_tag = tag[:-1] + f' fill="{fill}">'
    return svg[: match.start()] + new_tag + svg[match.end():]


def encode_logo(svg, fill="#ffffff"):
    filled = inject_fill(svg, fill)
    b64 = base64.b64encode(filled.encode("utf-8")).decode("ascii")
    return LOGO_PREFIX + urllib.parse.quote(b64, safe="")


def build_badge_url(label=None, message=None, color="blue", logo=None,
                    style=None, label_color=None):
    if label is None and message is None:
        raise BadgeError("label 与 message 不能同时为空")
    parts = []
    if label is not None:
        parts.append(escape_text(label))
    if message is not None:
        parts.append(escape_text(message))
    parts.append(escape_text(normalize_color(color)))
    url = f"{SHIELDS_BADGE_BASE}/" + "-".join(parts)
    query = []
    if logo:
        query.append(f"logo={logo}")
    if style and style != "flat":
        query.append("style=" + urllib.parse.quote(style, safe=""))
    if label_color:
        query.append("labelColor=" + urllib.parse.quote(normalize_color(label_color), safe=""))
    if query:
        url += "?" + "&".join(query)
    return url


# ---------- 输出格式（与 shields.io 前端生成器逐字对齐） ----------


def bare_link(badge_url, link=None, title=""):
    return badge_url


def html_markup(badge_url, link=None, title=""):
    alt = f' alt="{title}"' if title else ""
    img = f'<img{alt} src="{badge_url}">'
    if link:
        return f'<a href="{link}">{img}</a>'
    return img


def markdown(badge_url, link=None, title=""):
    without_link = f"![{title or ''}]({badge_url})"
    if link:
        return f"[{without_link}]({link})"
    return without_link


def re_structured_text(badge_url, link=None, title=""):
    result = f".. image:: {badge_url}"
    if title:
        result += f"   :alt: {title}"
    if link:
        result += f"   :target: {link}"
    return result


def _quote_asciidoc_attr(attr):
    if attr is None:
        return "None"
    return '"' + attr.replace('"', '\\"') + '"'


def render_asciidoc_attributes(positional, named):
    needs_quoting = any(a and "," in a for a in positional) or bool(named)
    if needs_quoting:
        positional = [_quote_asciidoc_attr(a) for a in positional]
        named = {k: _quote_asciidoc_attr(v) for k, v in named.items()}
    items = list(positional) + [f"{k}={v}" for k, v in named.items()]
    if items:
        return "[" + ",".join(items) + "]"
    return "[]"


def ascii_doc(badge_url, link=None, title=""):
    positional = [title] if title else []
    named = {"link": link} if link else {}
    attrs = render_asciidoc_attributes(positional, named)
    return f"image:{badge_url}{attrs}"


MARKUP_RENDERERS = {
    "markdown": markdown,
    "url": bare_link,
    "rst": re_structured_text,
    "asciidoc": ascii_doc,
    "html": html_markup,
}


def render_markup(badge_url, link=None, title="", fmt="markdown"):
    renderer = MARKUP_RENDERERS.get(fmt)
    if renderer is None:
        raise BadgeError(f"未知输出格式: {fmt}（可选: {', '.join(FORMATS)}）")
    return renderer(badge_url, link, title)


def warn_if_long(url):
    if len(url) > URL_LENGTH_WARN:
        print(f"提示: 徽章 URL 长度 {len(url)} 超过 {URL_LENGTH_WARN} 字符，建议选用更简单的图标", file=sys.stderr)


# ---------- CDN 拉取 ----------


def fetch_url(url, timeout=20, retries=2):
    last_error = None
    for _ in range(retries + 1):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "badge-press"})
            with urllib.request.urlopen(request, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError:
            raise
        except OSError as exc:
            last_error = exc
    assert last_error is not None
    raise last_error


def validate_icon_name(name):
    if not ICON_NAME_RE.match(name):
        raise BadgeError(f"非法图标名: {name!r}（仅允许小写字母、数字和连字符）")


def fetch_icon_svg(name):
    validate_icon_name(name)
    url = f"{MDI_CDN}/svg/{name}.svg"
    try:
        return fetch_url(url).decode("utf-8").strip()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise BadgeError(f"图标 {name!r} 不存在（404），请到 {MDI_HOME} 核对名称")
        raise BadgeError(f"拉取图标 {name!r} 失败: HTTP {exc.code}")
    except OSError as exc:
        reason = getattr(exc, "reason", exc)
        raise BadgeError(f"拉取图标 {name!r} 失败（网络不可用？）: {reason}")


def fetch_mdi_version():
    try:
        data = json.loads(fetch_url(f"{MDI_CDN}/package.json"))
        return data.get("version", "unknown")
    except Exception:
        return "unknown"


# ---------- 预设 ----------


def load_presets(path=None):
    path = Path(path) if path else DEFAULT_PRESETS
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise BadgeError(f"预设文件不存在: {path}")
    except json.JSONDecodeError as exc:
        raise BadgeError(f"预设文件 JSON 解析失败: {path}: {exc}")
    groups = data["groups"]
    presets = []
    for group in groups:
        for preset in group["presets"]:
            presets.append({**preset, "group": group["name"]})
    return groups, presets


def find_preset(presets, key):
    for preset in presets:
        if key in (preset["name"], preset.get("alias")):
            return preset
    names = ", ".join(f"{p['name']}({p.get('alias', '')})" for p in presets)
    raise BadgeError(f"未知预设: {key!r}。可用预设: {names}")


def preset_badge_url(preset, svg):
    return build_badge_url(
        label=preset["name"],
        color=preset["color"],
        logo=encode_logo(svg, "#ffffff"),
    )


# ---------- 产物生成 ----------


def render_catalog(groups, svgs, version, generated_at):
    lines = [
        "# 功能徽章速查表",
        "",
        "> 本文件由 `python3 mdi_badge.py build` 生成，请勿手工编辑。",
        f"> 图标源：Material Design Icons（`@mdi/svg` {version}） · 生成时间：{generated_at}",
        "> 用法见 [README.md](README.md)，可视化组装见 [builder.html](http://foldright.io/badge-press/builder.html)。",
        "",
    ]
    for group in groups:
        lines.append(f"## {group['name']}")
        lines.append("")
        for preset in group["presets"]:
            url = preset_badge_url(preset, svgs[preset["icon"]])
            snippet = markdown(url, title=preset["name"])
            lines.append(f"### {preset['name']}（{preset.get('alias', '')}）")
            lines.append("")
            lines.append(f"图标 `{preset['icon']}` · 颜色 `{preset['color']}`")
            lines.append("")
            lines.append(snippet)
            lines.append("")
            lines.append("```markdown")
            lines.append(snippet)
            lines.append("```")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


BUILDER_TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>功能徽章 Builder · MDI × shields.io</title>
<style>
:root { color-scheme: light dark; }
* { box-sizing: border-box; }
body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif; margin: 0; padding: 24px; line-height: 1.5; }
h1 { font-size: 20px; margin: 0 0 4px; }
.sub { opacity: .7; font-size: 13px; margin-bottom: 20px; }
.wrap { display: grid; grid-template-columns: minmax(280px, 380px) 1fr; gap: 24px; max-width: 1080px; }
@media (max-width: 780px) { .wrap { grid-template-columns: 1fr; } }
label { display: block; font-size: 13px; margin-bottom: 10px; }
label > span { display: block; margin-bottom: 3px; opacity: .8; }
input, select { width: 100%; padding: 6px 8px; font-size: 14px; border: 1px solid #8884; border-radius: 6px; background: transparent; color: inherit; }
details { margin: 8px 0 0; }
summary { cursor: pointer; font-size: 13px; opacity: .8; }
.preview-box { border: 1px solid #8884; border-radius: 8px; padding: 16px; margin-bottom: 16px; min-height: 64px; display: flex; align-items: center; }
.tabs { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 8px; }
.tabs button { padding: 4px 10px; font-size: 13px; border: 1px solid #8884; border-radius: 6px; background: transparent; color: inherit; cursor: pointer; }
.tabs button.active { background: #3b82f6; border-color: #3b82f6; color: #fff; }
pre { margin: 0; padding: 12px; border: 1px solid #8884; border-radius: 8px; font-size: 12px; white-space: pre-wrap; word-break: break-all; min-height: 60px; }
.row { display: flex; gap: 8px; align-items: center; margin-top: 8px; }
button.copy { padding: 5px 12px; font-size: 13px; border: 1px solid #8884; border-radius: 6px; background: transparent; color: inherit; cursor: pointer; }
button.copy:hover { background: #8882; }
.note { font-size: 12px; opacity: .65; margin-top: 6px; }
</style>
</head>
<body>
<h1>功能徽章 Builder</h1>
<div class="sub">MDI 图标 × shields.io 静态徽章 · 数据快照 @mdi/svg __VERSION__ · 生成时间 __GENERATED_AT__ · 全部编码在浏览器本地完成</div>
<div class="wrap">
  <section>
    <label><span>功能预设</span><select id="preset"></select></label>
    <label><span>左侧文字 label</span><input id="label" placeholder="文档"></label>
    <label><span>右侧文字 message（可选）</span><input id="message" placeholder="留空则两段式"></label>
    <label><span>颜色 color</span><input id="color" list="colors" placeholder="blue"></label>
    <label><span>图标 icon（MDI 名称）</span><input id="icon" list="icons" placeholder="file-document"></label>
    <details>
      <summary>高级参数</summary>
      <label><span>样式 style</span>
        <select id="style">
          <option value="flat">flat（默认）</option>
          <option value="flat-square">flat-square</option>
          <option value="plastic">plastic</option>
          <option value="for-the-badge">for-the-badge</option>
          <option value="social">social</option>
        </select>
      </label>
      <label><span>左侧背景 labelColor（留空用样式默认）</span><input id="labelColor" placeholder="#555"></label>
      <label><span>图标颜色 fill</span><input id="fill" value="#ffffff"></label>
      <label><span>点击链接 link（可选）</span><input id="link" placeholder="https://..."></label>
      <label><span>替代文本 title（alt）</span><input id="title" placeholder="留空取 label"></label>
      <div class="note">logo 叠在左侧 label 背景上：labelColor 改为浅色时请同步改深色 fill。</div>
    </details>
  </section>
  <section>
    <div class="preview-box"><img id="preview" alt="徽章预览" style="display:none"></div>
    <div class="tabs" id="tabs">
      <button data-fmt="url">URL</button>
      <button data-fmt="markdown" class="active">Markdown</button>
      <button data-fmt="rst">reStructuredText</button>
      <button data-fmt="asciidoc">AsciiDoc</button>
      <button data-fmt="html">HTML</button>
    </div>
    <pre id="out"></pre>
    <div class="row"><button class="copy" id="copy">复制</button><span class="note" id="status"></span></div>
    <div class="note">未内嵌的 MDI 图标名会尝试从 jsDelivr 拉取（需联网）；内嵌图标完全离线可用。</div>
  </section>
</div>
<datalist id="colors">
  <option value="brightgreen"></option>
  <option value="green"></option>
  <option value="yellowgreen"></option>
  <option value="yellow"></option>
  <option value="orange"></option>
  <option value="red"></option>
  <option value="blue"></option>
  <option value="lightgrey"></option>
  <option value="grey"></option>
  <option value="blueviolet"></option>
  <option value="purple"></option>
</datalist>
<datalist id="icons"></datalist>
<script type="application/json" id="data">__DATA__</script>
<script>
(function () {
  'use strict';
  var DATA = JSON.parse(document.getElementById('data').textContent);
  var svgs = Object.assign({}, DATA.svgs);
  var presets = [];
  DATA.groups.forEach(function (g) {
    g.presets.forEach(function (p) { presets.push(Object.assign({ group: g.name }, p)); });
  });

  function $(id) { return document.getElementById(id); }
  var elPreset = $('preset'), elLabel = $('label'), elMessage = $('message'), elColor = $('color'),
      elIcon = $('icon'), elStyle = $('style'), elLabelColor = $('labelColor'), elFill = $('fill'),
      elLink = $('link'), elTitle = $('title'), elPreview = $('preview'), elOut = $('out'),
      elCopy = $('copy'), elStatus = $('status'), elTabs = $('tabs');
  var currentFormat = 'markdown';
  var fetchTimer = null;

  function escapeText(s) {
    return encodeURIComponent(s.replace(/-/g, '--').replace(/_/g, '__'));
  }
  function normalizeColor(c) {
    c = (c || '').trim();
    return c.charAt(0) === '#' ? c.slice(1) : c;
  }
  function injectFill(svg, fill) {
    var m = svg.match(/<svg\b[^>]*>/);
    if (!m) return svg;
    var tag = m[0], newTag;
    if (/\bfill\s*=/.test(tag)) {
      newTag = tag.replace(/\bfill\s*=\s*"[^"]*"/, 'fill="' + fill + '"')
                   .replace(/\bfill\s*=\s*'[^']*'/, 'fill="' + fill + '"');
    } else if (tag.slice(-2) === '/>') {
      newTag = tag.slice(0, -2) + ' fill="' + fill + '"/>';
    } else {
      newTag = tag.slice(0, -1) + ' fill="' + fill + '">';
    }
    return svg.slice(0, m.index) + newTag + svg.slice(m.index + tag.length);
  }
  function base64Utf8(str) {
    var bytes = new TextEncoder().encode(str), bin = '';
    for (var i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    return btoa(bin);
  }
  function encodeLogo(svg, fill) {
    return 'data:image/svg%2bxml;base64,' + encodeURIComponent(base64Utf8(injectFill(svg, fill || '#ffffff')));
  }
  function buildBadgeUrl(st) {
    var parts = [];
    if (st.label) parts.push(escapeText(st.label));
    if (st.message) parts.push(escapeText(st.message));
    parts.push(escapeText(normalizeColor(st.color || 'blue')));
    var url = 'https://img.shields.io/badge/' + parts.join('-');
    var q = [];
    if (st.logo) q.push('logo=' + st.logo);
    if (st.style && st.style !== 'flat') q.push('style=' + encodeURIComponent(st.style));
    if (st.labelColor) q.push('labelColor=' + encodeURIComponent(normalizeColor(st.labelColor)));
    if (q.length) url += '?' + q.join('&');
    return url;
  }
  function renderMarkup(url, link, title, fmt) {
    title = title || '';
    link = link || '';
    if (fmt === 'url') return url;
    if (fmt === 'markdown') {
      var without = '![' + title + '](' + url + ')';
      return link ? '[' + without + '](' + link + ')' : without;
    }
    if (fmt === 'rst') {
      var r = '.. image:: ' + url;
      if (title) r += '   :alt: ' + title;
      if (link) r += '   :target: ' + link;
      return r;
    }
    if (fmt === 'asciidoc') {
      var positional = title ? [title] : [];
      var named = link ? { link: link } : {};
      var needsQuoting = positional.some(function (a) { return a && a.indexOf(',') >= 0; }) ||
                         Object.keys(named).length > 0;
      var q = function (a) {
        if (a === null || a === undefined) return 'None';
        return '"' + String(a).replace(/"/g, '\\"') + '"';
      };
      var pos = needsQuoting ? positional.map(q) : positional;
      var nam = {};
      Object.keys(named).forEach(function (k) { nam[k] = needsQuoting ? q(named[k]) : named[k]; });
      var items = pos.concat(Object.keys(nam).map(function (k) { return k + '=' + nam[k]; }));
      return 'image:' + url + (items.length ? '[' + items.join(',') + ']' : '[]');
    }
    if (fmt === 'html') {
      var alt = title ? ' alt="' + title + '"' : '';
      var img = '<img' + alt + ' src="' + url + '">';
      return link ? '<a href="' + link + '">' + img + '</a>' : img;
    }
    return url;
  }

  function state() {
    var label = elLabel.value.trim();
    var message = elMessage.value.trim();
    return {
      label: label,
      message: message,
      color: elColor.value.trim(),
      icon: elIcon.value.trim(),
      fill: elFill.value.trim() || '#ffffff',
      style: elStyle.value,
      labelColor: elLabelColor.value.trim(),
      link: elLink.value.trim(),
      title: elTitle.value.trim() || label || message
    };
  }

  function scheduleIconFetch(name) {
    clearTimeout(fetchTimer);
    fetchTimer = setTimeout(function () {
      fetch('https://cdn.jsdelivr.net/npm/@mdi/svg/svg/' + name + '.svg')
        .then(function (resp) { if (!resp.ok) throw new Error('HTTP ' + resp.status); return resp.text(); })
        .then(function (text) { svgs[name] = text.trim(); update(); })
        .catch(function () {});
    }, 400);
  }

  function update() {
    var st = state();
    var svg = svgs[st.icon];
    var logo = svg ? encodeLogo(svg, st.fill) : '';
    var url = buildBadgeUrl({ label: st.label, message: st.message, color: st.color, logo: logo, style: st.style, labelColor: st.labelColor });
    elOut.textContent = renderMarkup(url, st.link, st.title, currentFormat);
    if (st.label || st.message) {
      elPreview.src = url;
      elPreview.style.display = '';
    } else {
      elPreview.style.display = 'none';
      elPreview.removeAttribute('src');
    }
    if (st.icon && !svgs[st.icon] && /^[a-z0-9-]+$/.test(st.icon)) scheduleIconFetch(st.icon);
  }

  function fillFromPreset(key) {
    if (key === '__custom__') return;
    var p = presets.find(function (x) { return (x.alias || x.name) === key; });
    if (!p) return;
    elLabel.value = p.name;
    elColor.value = p.color;
    elIcon.value = p.icon;
    elMessage.value = '';
    elFill.value = '#ffffff';
    elTitle.value = '';
    update();
  }

  function markCustom() {
    if (elPreset.value !== '__custom__') elPreset.value = '__custom__';
  }

  var customOpt = document.createElement('option');
  customOpt.value = '__custom__';
  customOpt.textContent = '自定义';
  elPreset.appendChild(customOpt);
  DATA.groups.forEach(function (g) {
    var og = document.createElement('optgroup');
    og.label = g.name;
    g.presets.forEach(function (p) {
      var o = document.createElement('option');
      o.value = p.alias || p.name;
      o.textContent = p.name + '（' + (p.alias || '') + '）';
      og.appendChild(o);
    });
    elPreset.appendChild(og);
  });

  var iconsList = $('icons');
  Object.keys(svgs).sort().forEach(function (name) {
    var o = document.createElement('option');
    o.value = name;
    iconsList.appendChild(o);
  });

  elPreset.addEventListener('change', function () { fillFromPreset(elPreset.value); });
  [elLabel, elColor, elIcon].forEach(function (node) {
    node.addEventListener('input', function () { markCustom(); update(); });
  });
  [elMessage, elStyle, elLabelColor, elFill, elLink, elTitle].forEach(function (node) {
    node.addEventListener('input', update);
    node.addEventListener('change', update);
  });

  elTabs.addEventListener('click', function (ev) {
    var btn = ev.target.closest('button[data-fmt]');
    if (!btn) return;
    currentFormat = btn.getAttribute('data-fmt');
    Array.prototype.forEach.call(elTabs.querySelectorAll('button'), function (b) {
      b.classList.toggle('active', b === btn);
    });
    update();
  });

  elCopy.addEventListener('click', function () {
    var text = elOut.textContent;
    function done(ok) {
      elStatus.textContent = ok ? '已复制' : '复制失败，请手动选择复制';
      setTimeout(function () { elStatus.textContent = ''; }, 1500);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
    } else {
      var ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      try { done(document.execCommand('copy')); } catch (e) { done(false); }
      document.body.removeChild(ta);
    }
  });

  if (presets.length) {
    elPreset.value = presets[0].alias || presets[0].name;
    fillFromPreset(elPreset.value);
  } else {
    update();
  }
})();
</script>
</body>
</html>
"""


def render_builder(groups, svgs, version, generated_at):
    data = {
        "version": version,
        "groups": [
            {
                "name": g["name"],
                "presets": [
                    {
                        "name": p["name"],
                        "alias": p.get("alias", ""),
                        "icon": p["icon"],
                        "color": p["color"],
                    }
                    for p in g["presets"]
                ],
            }
            for g in groups
        ],
        "svgs": svgs,
    }
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return (
        BUILDER_TEMPLATE
        .replace("__DATA__", data_json)
        .replace("__VERSION__", version)
        .replace("__GENERATED_AT__", generated_at)
    )


# ---------- CLI ----------


def cmd_gen(args):
    if args.preset:
        _, presets = load_presets()
        preset = find_preset(presets, args.preset)
        label = args.label if args.label is not None else preset["name"]
        color = args.color if args.color is not None else preset["color"]
        icon = args.icon if args.icon is not None else preset["icon"]
    else:
        missing = [name for name, value in (("--label", args.label), ("--color", args.color), ("--icon", args.icon)) if not value]
        if missing:
            raise BadgeError("自定义模式需要 " + " ".join(missing) + "；或使用 --preset <预设名>（见 catalog.md）")
        label, color, icon = args.label, args.color, args.icon

    fill = args.fill or "#ffffff"
    svg = fetch_icon_svg(icon)
    logo = encode_logo(svg, fill)
    url = build_badge_url(
        label=label,
        message=args.message,
        color=color,
        logo=logo,
        style=args.style,
        label_color=args.label_color,
    )
    warn_if_long(url)
    title = args.title if args.title is not None else label
    print(render_markup(url, link=args.link, title=title, fmt=args.format))
    return 0


def cmd_build(args):
    presets_path = Path(args.presets)
    groups, presets = load_presets(presets_path)

    unique_icons = []
    for preset in presets:
        if preset["icon"] not in unique_icons:
            unique_icons.append(preset["icon"])

    svgs = {}
    errors = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        version_future = pool.submit(fetch_mdi_version)
        futures = {pool.submit(fetch_icon_svg, icon): icon for icon in unique_icons}
        for future in as_completed(futures):
            icon = futures[future]
            try:
                svgs[icon] = future.result()
            except BadgeError as exc:
                errors.append(str(exc))
        version = version_future.result()
    if errors:
        for message in errors:
            print(f"错误: {message}", file=sys.stderr)
        raise BadgeError(f"build 中止：{len(errors)} 个图标不可用，请修正 {presets_path.name} 后重试")
    svgs = {icon: svgs[icon] for icon in unique_icons}

    for preset in presets:
        warn_if_long(preset_badge_url(preset, svgs[preset["icon"]]))

    generated_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    catalog = render_catalog(groups, svgs, version, generated_at)
    builder = render_builder(groups, svgs, version, generated_at)
    catalog_path = out_dir / "catalog.md"
    builder_path = out_dir / "builder.html"
    catalog_path.write_text(catalog, encoding="utf-8")
    builder_path.write_text(builder, encoding="utf-8")

    print(f"已生成 {catalog_path}（{len(presets)} 条预设 / {len(groups)} 个分组）")
    print(f"已生成 {builder_path}（内嵌 {len(svgs)} 个图标，{builder_path.stat().st_size // 1024} KB）")
    print(f"图标源 @mdi/svg 版本: {version}")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="mdi_badge.py",
        description="用 Material Design Icons (MDI) 生成带功能图标的 shields.io 徽章",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("gen", help="生成单个徽章（预设模式或自定义模式）")
    gen.add_argument("--preset", help="预设名（中文名或英文别名，见 catalog.md）")
    gen.add_argument("--label", help="左侧文字（自定义模式必填；预设模式可覆盖）")
    gen.add_argument("--message", help="右侧文字（可选；不传为两段式）")
    gen.add_argument("--color", help="右侧背景色（自定义模式必填；预设模式可覆盖）")
    gen.add_argument("--icon", help="MDI 图标名（自定义模式必填；预设模式可覆盖）")
    gen.add_argument("--style", choices=STYLES, help="徽章样式（缺省 flat，缺省不写入 URL）")
    gen.add_argument("--label-color", dest="label_color", help="左侧背景色（缺省用样式默认）")
    gen.add_argument("--fill", help="logo 颜色（缺省 #ffffff）")
    gen.add_argument("--link", help="徽章点击链接（Markdown 等格式包装）")
    gen.add_argument("--title", help="替代文本 alt（缺省取 label）")
    gen.add_argument("--format", choices=FORMATS, default="markdown", help="输出格式（缺省 markdown）")
    gen.set_defaults(func=cmd_gen)

    build = sub.add_parser("build", help="按 presets.json 重建 catalog.md 与 builder.html")
    build.add_argument("--presets", default=str(DEFAULT_PRESETS), help="预设文件路径（缺省 ./presets.json）")
    build.add_argument("--out", default=str(ROOT), help="产物输出目录（缺省脚本所在目录）")
    build.set_defaults(func=cmd_build)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.func(args) or 0
    except BadgeError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
