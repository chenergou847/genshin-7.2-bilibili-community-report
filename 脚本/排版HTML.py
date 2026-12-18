#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 Markdown 报告排成 Claude 风格的独立 HTML。
只读同目录的 原神7.2_B站玩家社区观察报告.md，写同名 .html 与 index.html。
"""
from pathlib import Path
from html import escape
from urllib.parse import quote
import re

BASE = Path(__file__).resolve().parent.parent
SRC = BASE / "原神7.2_B站玩家社区观察报告.md"
DST = BASE / "原神7.2_B站玩家社区观察报告.html"
INDEX = BASE / "index.html"

RAW = SRC.read_text(encoding="utf8")
LINES = RAW.splitlines()


def inline(text: str) -> str:
    """转义并把 Markdown 行内语法转成 HTML。"""
    s = escape(text, quote=False)
    tokens = []

    def take_link(m):
        label, url = m.group(1), m.group(2)
        href = url
        cls = ""
        attrs = ""
        plain_label = label
        if url.startswith("http"):
            attrs = ' target="_blank" rel="noopener noreferrer"'
            if re.fullmatch(r"[VOMD]\d\d(?:-\d\d)?", plain_label):
                cls = ' class="cite" title="打开 B 站原帖或评论"'
            elif "bilibili.com" in url:
                cls = ' class="ext-link" title="在 B 站打开"'
        else:
            href = quote(url, safe="/%#")
            cls = ' class="file-link"'
            attrs = ' target="_blank" rel="noopener"'
        token = f"\x00LINK{len(tokens)}END\x00"
        tokens.append((token, f'<a href="{escape(href, quote=True)}"{cls}{attrs}>{label}</a>'))
        return token

    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", take_link, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    for token, html in tokens:
        s = s.replace(token, html)
    return s


def is_block_start(line: str) -> bool:
    return (
        not line.strip()
        or line.startswith("#")
        or line.startswith("|")
        or line.startswith("- ")
        or line.strip() == "---"
        or bool(re.match(r"^\d+\.\s", line))
    )


def split_row(line: str):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def parse_table(block):
    header = split_row(block[0])
    sep = split_row(block[1])
    aligns = []
    for c in sep:
        c = c.strip()
        if c.endswith(":") and c.startswith(":"):
            aligns.append("center")
        elif c.endswith(":"):
            aligns.append("right")
        else:
            aligns.append("left")
    rows = [split_row(l) for l in block[2:]]
    ncol = len(header)
    assert len(sep) == ncol and all(len(r) == ncol for r in rows)
    size_cls = " wide" if ncol >= 7 else (" ultra" if ncol >= 9 else "")
    if ncol >= 9:
        size_cls = " ultra"
    out = [f'<div class="table-shell" tabindex="0" role="region" aria-label="数据表，可横向滚动"><table class="{size_cls.strip()}">']
    out.append("<thead><tr>")
    for j, c in enumerate(header):
        style = f' style="text-align:{aligns[j]}"' if aligns[j] != "left" else ""
        out.append(f"<th{style}>{inline(c)}</th>")
    out.append("</tr></thead><tbody>")
    for r in rows:
        out.append("<tr>")
        for j, c in enumerate(r):
            style = f' style="text-align:{aligns[j]}"' if aligns[j] != "left" else ""
            if j == 0:
                out.append(f'<td class="row-head"{style}>{inline(c)}</td>')
            else:
                out.append(f"<td{style}>{inline(c)}</td>")
        out.append("</tr>")
    out.append("</tbody></table></div>")
    return "\n".join(out)


def parse_report():
    title = LINES[0][2:].strip()
    i = 1
    meta = []
    while i < len(LINES) and not LINES[i].startswith("## ") and LINES[i].strip() != "---":
        line = LINES[i].rstrip()
        if line.strip():
            m = re.match(r"^- \*\*(.+?)\*\*：(.+)$", line) or re.match(r"^\*\*(.+?)\*\*[　\s]+(.+)$", line)
            assert m, line
            meta.append((m.group(1).strip(), m.group(2).strip()))
        i += 1

    toc = []
    body = []
    sec_no = 0
    sub_no = 0

    while i < len(LINES):
        line = LINES[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("## "):
            sec_no += 1
            sub_no = 0
            text = line[3:].strip()
            sid = f"s{sec_no}"
            toc.append(("h2", sid, text))
            body.append(f'<h2 id="{sid}">{inline(text)}<a class="anchor" href="#{sid}" aria-label="本节链接">#</a></h2>')
            i += 1
            continue
        if line.strip() == "---":
            i += 1
            continue
        if line.startswith("### "):
            sub_no += 1
            text = line[4:].strip()
            sid = f"s{sec_no}-{sub_no}"
            toc.append(("h3", sid, text))
            body.append(f'<h3 id="{sid}">{inline(text)}<a class="anchor" href="#{sid}" aria-label="本节链接">#</a></h3>')
            i += 1
            continue
        if line.startswith("|"):
            block = []
            while i < len(LINES) and LINES[i].startswith("|"):
                block.append(LINES[i])
                i += 1
            assert len(block) >= 2 and re.match(r"^\|(?:\s*:?-+:?\s*\|)+$", block[1].strip()), block[1]
            body.append(parse_table(block))
            continue
        if line.startswith("- "):
            items = []
            while i < len(LINES) and (LINES[i].startswith("- ") or (items and LINES[i].strip() and not is_block_start(LINES[i]))):
                if LINES[i].startswith("- "):
                    items.append(LINES[i][2:].strip())
                else:
                    items[-1] += LINES[i].strip()
                i += 1
            body.append('<ul class="report-list">' + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>")
            continue
        if re.match(r"^\d+\.\s", line):
            items = []
            while i < len(LINES) and (re.match(r"^\d+\.\s", LINES[i]) or (items and LINES[i].strip() and not is_block_start(LINES[i]))):
                m = re.match(r"^\d+\.\s+(.*)$", LINES[i])
                if m:
                    items.append(m.group(1).strip())
                else:
                    items[-1] += LINES[i].strip()
                i += 1
            body.append('<ol class="report-list report-ol">' + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ol>")
            continue
        # 段落：每行独立成段（新报告无跨行硬换行）
        raw = line.strip()
        cls = ' class="lead-para"' if raw.startswith("**") else ""
        body.append(f"<p{cls}>{inline(raw)}</p>")
        i += 1

    return title, meta, toc, "\n".join(body)


def hero_title(title: str) -> str:
    m = re.match(r"^(《原神》7\.2 版本)\s+(.+)$", title)
    if m:
        return f'<span class="title-kicker">{escape(m.group(1))}</span><span class="title-main">{escape(m.group(2))}</span>'
    return escape(title)


TITLE, META, TOC, BODY = parse_report()
assert sum(1 for t, _, _ in TOC if t == "h3") == 28
assert sum(1 for t, _, _ in TOC if t == "h2") == 11
assert TITLE == "《原神》7.2 版本 B 站玩家社区观察报告"
assert "<strong>" in BODY and "**" not in BODY
assert "<code>" in BODY

META_HTML = "".join(
    f'<div class="meta-item"><dt>{escape(k)}</dt><dd>{inline(v)}</dd></div>' for k, v in META
)
TOC_HTML = "".join(
    f'<a class="toc-{lvl}" href="#{sid}" data-target="{sid}">{escape(text)}</a>' for lvl, sid, text in TOC
)
KPI_HTML = """
<div class="kpi-grid" aria-label="核心样本数字">
  <div class="kpi"><span class="kpi-num">5,703</span><span class="kpi-label">样本一级评论</span><span class="kpi-note">5,038 个匿名账号</span></div>
  <div class="kpi"><span class="kpi-num">119</span><span class="kpi-label">投稿样本</span><span class="kpi-note">122 条来源记录</span></div>
  <div class="kpi"><span class="kpi-num">15</span><span class="kpi-label">官号物料</span><span class="kpi-note">10 视频 · 5 图文</span></div>
  <div class="kpi"><span class="kpi-num">5,809</span><span class="kpi-label">明细行</span><span class="kpi-note">4,924 条有明细评论</span></div>
</div>
"""

CSS = r"""
:root{
  --bg:#f3f0e8;
  --bg-2:#ece8dd;
  --paper:#fffdf8;
  --paper-soft:#faf7ef;
  --ink:#1f1e1c;
  --ink-2:#3c3934;
  --muted:#7b766d;
  --line:rgba(31,30,28,.11);
  --line-strong:rgba(31,30,28,.2);
  --accent:#d97757;
  --accent-deep:#b45332;
  --accent-soft:#f4e3d9;
  --accent-wash:rgba(217,119,87,.09);
  --sage:#67756a;
  --radius:22px;
  --font-display:"Copernicus","Tiempos Headline","Noto Serif SC","Songti SC","STSong","Source Han Serif SC",Georgia,serif;
  --font-sans:"Styrene A","Styrene B","Söhne","Noto Sans SC","PingFang SC","Microsoft YaHei","Helvetica Neue",Arial,sans-serif;
  --font-mono:"Berkeley Mono","SFMono-Regular","Cascadia Mono",Consolas,monospace;
  --shadow-card:0 1px 2px rgba(31,30,28,.04),0 24px 70px rgba(61,45,30,.08);
}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:92px}
body{
  margin:0;
  color:var(--ink);
  font-family:var(--font-sans);
  background:
    radial-gradient(1100px 600px at 8% -4%, rgba(217,119,87,.13), transparent 62%),
    radial-gradient(900px 720px at 102% 12%, rgba(174,155,116,.16), transparent 60%),
    linear-gradient(180deg,var(--bg) 0%,#f1ede4 55%,#efeae0 100%);
  min-height:100vh;
  -webkit-font-smoothing:antialiased;
  text-rendering:optimizeLegibility;
}
body::before{
  content:"";position:fixed;inset:0;pointer-events:none;z-index:0;opacity:.35;
  background-image:radial-gradient(rgba(31,30,28,.08) .55px, transparent .7px);
  background-size:5px 5px;
  mix-blend-mode:multiply;
}
::selection{background:#efc7b5;color:var(--ink)}
a{color:var(--accent-deep);text-decoration:none}
a:hover{color:var(--accent-deep)}
.progress{position:fixed;left:0;right:0;top:0;height:3px;z-index:120;background:transparent;pointer-events:none}
.progress span{display:block;height:100%;width:0;background:linear-gradient(90deg,var(--accent),#e29d80);border-radius:0 4px 4px 0;box-shadow:0 0 16px rgba(217,119,87,.45);transition:width .12s linear}
.sidebar{
  position:sticky;top:24px;align-self:start;height:calc(100vh - 48px);
  padding:22px 18px 18px;border:1px solid rgba(31,30,28,.09);
  border-radius:24px;background:rgba(255,252,245,.72);
  backdrop-filter:blur(18px) saturate(1.15);
  box-shadow:0 10px 36px rgba(63,48,30,.06);
  overflow:auto;z-index:60;
  scrollbar-width:thin;scrollbar-color:rgba(31,30,28,.18) transparent;
}
.side-inner{display:flex;flex-direction:column;min-height:100%}
.side-brand{display:flex;align-items:center;gap:12px;padding:2px 4px 18px;border-bottom:1px solid var(--line)}
.spark{width:34px;height:34px;color:var(--accent);flex:none;filter:drop-shadow(0 5px 10px rgba(217,119,87,.26))}
.side-brand span{display:block;font-size:11px;letter-spacing:.2em;color:var(--muted);text-transform:uppercase;margin-bottom:2px}
.side-brand strong{display:block;font-family:var(--font-display);font-size:16px;font-weight:600;letter-spacing:.01em;color:var(--ink)}
.side-label{display:flex;justify-content:space-between;align-items:baseline;margin:20px 6px 10px;font-size:12px;font-weight:650;letter-spacing:.12em;color:var(--ink)}
.side-label span{font-size:9.5px;font-weight:500;letter-spacing:.2em;color:var(--muted)}
.toc{display:flex;flex-direction:column;gap:2px;flex:1}
.toc a{position:relative;display:block;border-radius:10px;line-height:1.5;transition:background .18s,color .18s,transform .18s}
.toc-h2{padding:8px 12px;font-size:13px;font-weight:600;color:var(--ink-2);letter-spacing:.01em;margin-top:6px}
.toc-h2:first-child{margin-top:0}
.toc-h3{padding:6px 12px 6px 25px;font-size:12.3px;color:var(--muted);font-weight:450}
.toc-h3::before{content:"";position:absolute;left:13px;top:50%;width:4px;height:4px;border-radius:50%;background:rgba(31,30,28,.18);transform:translateY(-50%);transition:background .18s,transform .18s}
.toc a:hover{background:rgba(255,255,255,.7);color:var(--ink)}
.toc a.active{background:var(--accent-soft);color:var(--accent-deep)}
.toc-h2.active{font-weight:700}
.toc-h3.active::before{background:var(--accent);transform:translateY(-50%) scale(1.25)}
.side-foot{margin-top:18px;padding:14px 6px 2px;border-top:1px solid var(--line);font-size:11px;line-height:1.75;color:var(--muted);letter-spacing:.03em}
.side-close{display:none;position:absolute;right:14px;top:14px;border:1px solid var(--line);background:var(--paper);color:var(--ink);width:34px;height:34px;border-radius:50%;font-size:18px;line-height:1;cursor:pointer}
.overlay{display:none;position:fixed;inset:0;background:rgba(31,30,28,.32);backdrop-filter:blur(3px);z-index:55}
.layout{position:relative;z-index:1;max-width:1440px;margin:0 auto;display:grid;grid-template-columns:280px minmax(0,1fr);gap:44px;padding:28px 36px 96px}
.main{min-width:0}
.topbar{
  position:sticky;top:12px;z-index:50;display:flex;align-items:center;gap:16px;
  margin-bottom:22px;padding:10px 12px 10px 16px;border:1px solid rgba(31,30,28,.09);
  border-radius:16px;background:rgba(255,252,246,.78);backdrop-filter:blur(16px) saturate(1.1);
  box-shadow:0 6px 24px rgba(63,48,30,.05);
}
.topbar-title{flex:1;min-width:0;font-size:12px;color:var(--muted);letter-spacing:.04em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.topbar-actions{display:flex;gap:8px;flex:none}
.btn{
  display:inline-flex;align-items:center;gap:7px;border:1px solid var(--line);background:var(--paper);
  color:var(--ink-2);border-radius:999px;padding:8px 14px;font-family:var(--font-sans);font-size:12px;
  font-weight:600;letter-spacing:.02em;cursor:pointer;transition:transform .18s,border-color .18s,background .18s,color .18s;
}
.btn:hover{border-color:rgba(180,83,50,.35);background:#fff;color:var(--accent-deep);transform:translateY(-1px)}
.btn svg{width:14px;height:14px;flex:none}
.toc-btn{display:none}
.hero{
  position:relative;overflow:hidden;padding:48px 52px 42px;border:1px solid rgba(31,30,28,.1);
  border-radius:34px;background:
    linear-gradient(135deg,rgba(255,253,248,.98) 0%,rgba(252,246,236,.96) 58%,rgba(248,235,224,.95) 100%);
  box-shadow:var(--shadow-card);margin-bottom:28px;
}
.hero::before{content:"";position:absolute;inset:0;pointer-events:none;background:
  radial-gradient(520px 260px at 90% 5%, rgba(217,119,87,.2), transparent 68%),
  radial-gradient(420px 260px at 0% 100%, rgba(177,144,106,.12), transparent 70%)}
.hero>*{position:relative;z-index:1}
.hero-ornament{position:absolute;right:-26px;top:-30px;width:280px;height:280px;color:rgba(217,119,87,.15);z-index:0;transform:rotate(8deg);pointer-events:none}
.hero-ornament .spark{width:100%;height:100%;color:inherit;filter:none}
.hero-eyebrow{display:inline-flex;align-items:center;gap:10px;font-family:var(--font-sans);font-size:10.5px;font-weight:700;letter-spacing:.19em;color:var(--accent-deep);text-transform:uppercase;margin-bottom:22px}
.hero-eyebrow::before{content:"";width:22px;height:1.5px;background:var(--accent);border-radius:2px}
.hero-eyebrow .sep{color:rgba(31,30,28,.25)}
.hero h1{margin:0;font-family:var(--font-display);font-weight:600;letter-spacing:-.025em;line-height:1.22;color:var(--ink)}
.title-kicker{display:block;font-size:clamp(22px,2.15vw,31px);font-weight:500;letter-spacing:.02em;color:#56514a;margin-bottom:8px}
.title-main{display:block;font-size:clamp(38px,4.5vw,62px);font-weight:600;letter-spacing:-.035em}
.hero-deck{max-width:730px;margin:20px 0 0;font-size:15px;line-height:1.85;color:var(--muted);letter-spacing:.02em}
.meta-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:28px 0 0}
.meta-item{padding:15px 16px 14px;border:1px solid rgba(31,30,28,.08);border-radius:15px;background:rgba(255,253,248,.68)}
.meta-item dt{font-size:10px;font-weight:700;letter-spacing:.13em;color:var(--accent-deep);margin-bottom:7px}
.meta-item dd{margin:0;font-size:12.7px;line-height:1.72;color:var(--ink-2);font-variant-numeric:tabular-nums}
.kpi-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:0;margin-top:28px;border-top:1px solid var(--line-strong);border-bottom:1px solid var(--line);}
.kpi{padding:19px 18px 17px;border-right:1px solid var(--line);display:flex;flex-direction:column;gap:4px}
.kpi:first-child{padding-left:0}
.kpi:last-child{border-right:none;padding-right:0}
.kpi-num{font-family:var(--font-display);font-size:clamp(28px,3vw,40px);font-weight:600;line-height:1.1;letter-spacing:-.03em;color:var(--ink);font-variant-numeric:lining-nums tabular-nums}
.kpi-label{font-size:12px;font-weight:650;color:var(--ink-2);letter-spacing:.04em;margin-top:4px}
.kpi-note{font-size:11px;line-height:1.5;color:var(--muted)}
.report{
  padding:54px 58px 58px;border:1px solid rgba(31,30,28,.1);border-radius:34px;
  background:var(--paper);box-shadow:var(--shadow-card);
}
.report h2{
  position:relative;margin:70px 0 22px;padding-top:30px;border-top:1px solid var(--line-strong);
  font-family:var(--font-display);font-size:clamp(27px,2.7vw,36px);font-weight:600;line-height:1.35;
  letter-spacing:-.02em;color:var(--ink);scroll-margin-top:96px;
}
.report h2:first-child{margin-top:0;padding-top:0;border-top:none}
.report h2::before{content:"";position:absolute;top:-1px;left:0;width:52px;height:2px;background:var(--accent);border-radius:2px}
.report h2:first-child::before{display:none}
.report h3{
  margin:42px 0 14px;font-family:var(--font-display);font-size:22px;font-weight:600;line-height:1.45;
  letter-spacing:-.01em;color:var(--ink);scroll-margin-top:96px;display:flex;align-items:baseline;gap:11px;
}
.report h3::before{content:"";flex:none;width:7px;height:7px;border-radius:50%;background:var(--accent);transform:translateY(-2px);box-shadow:0 0 0 4px var(--accent-soft)}
.anchor{margin-left:8px;font-family:var(--font-sans);font-size:16px;font-weight:500;color:var(--accent);opacity:0;transition:opacity .18s;vertical-align:middle;border:none}
h2:hover .anchor,h3:hover .anchor,.anchor:focus{opacity:.65}
.report p{margin:0 0 18px;font-size:16px;line-height:1.95;color:var(--ink-2);letter-spacing:.012em;text-align:justify;text-justify:inter-ideograph;overflow-wrap:anywhere}
.report h2 + p{font-size:17px;line-height:1.95;color:#322f2b}
.report h3 + p{font-size:16px}
.report strong{font-weight:680;color:var(--ink)}
.report code,.meta-item code,.report-list code{font-family:var(--font-mono);font-size:.86em;background:rgba(31,30,28,.06);border:1px solid rgba(31,30,28,.08);padding:.04em .38em;border-radius:5px;color:#5a4a3f;letter-spacing:0;white-space:nowrap}
.report p.lead-para > strong:first-child{color:var(--accent-deep);font-weight:700}
.report a{transition:background .16s,color .16s,border-color .16s}
.report a.cite{
  color:var(--accent-deep);font-weight:600;font-size:.92em;white-space:nowrap;letter-spacing:0;
  border-bottom:1px solid rgba(180,83,50,.24);padding:0 1px;border-radius:3px;
}
.report a.cite:hover{background:var(--accent-wash);border-bottom-color:var(--accent-deep)}
.report a.ext-link,.report a.file-link{
  color:var(--accent-deep);font-weight:550;border-bottom:1px solid rgba(180,83,50,.34);border-radius:2px;
}
.report a.ext-link:hover,.report a.file-link:hover{background:var(--accent-wash);border-bottom-color:var(--accent-deep)}
.report a.file-link::after{content:" ↘";font-size:.8em;opacity:.7}
.report-list{list-style:none;margin:18px 0 28px;padding:0;display:grid;gap:10px}
.report-list li{
  position:relative;margin:0;padding:14px 18px 14px 46px;font-size:15.3px;line-height:1.86;color:var(--ink-2);
  background:linear-gradient(180deg,#fcf9f2,#fbf8f1);border:1px solid rgba(31,30,28,.08);border-radius:14px;
  letter-spacing:.01em;text-align:justify;
}
.report-list li::before{content:"";position:absolute;left:20px;top:23px;width:7px;height:7px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 4px var(--accent-soft)}
.report-ol{counter-reset:report-ol}
.report-ol li{padding:14px 18px 14px 56px}
.report-ol li::before{content:counter(report-ol);counter-increment:report-ol;left:16px;top:14px;width:26px;height:26px;border-radius:50%;background:var(--accent-soft);box-shadow:none;color:var(--accent-deep);font:700 12.5px/26px var(--font-sans);text-align:center}
.table-shell{
  position:relative;margin:20px 0 30px;border:1px solid rgba(31,30,28,.1);border-radius:16px;
  background:#fff;overflow-x:auto;box-shadow:0 8px 28px rgba(63,48,30,.045);
  scrollbar-width:thin;scrollbar-color:rgba(180,83,50,.35) transparent;
}
.table-shell::-webkit-scrollbar{height:9px}
.table-shell::-webkit-scrollbar-thumb{background:rgba(180,83,50,.28);border-radius:99px;border:2px solid #fff}
.table-shell::-webkit-scrollbar-track{background:transparent}
.table-shell:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
table{border-collapse:separate;border-spacing:0;width:100%;font-family:var(--font-sans);font-size:13px;line-height:1.65;font-variant-numeric:tabular-nums lining-nums}
table.wide{min-width:940px}
table.ultra{min-width:1180px}
thead th{
  position:relative;background:#f4eee4;color:#39342e;font-weight:700;font-size:12px;letter-spacing:.035em;
  padding:12px 14px;text-align:left;white-space:nowrap;border-bottom:1px solid var(--line-strong);
}
thead th:first-child{border-top-left-radius:15px}
thead th:last-child{border-top-right-radius:15px}
tbody td{padding:11px 14px;vertical-align:top;border-bottom:1px solid rgba(31,30,28,.07);color:var(--ink-2);letter-spacing:.005em;overflow-wrap:anywhere}
tbody tr:last-child td{border-bottom:none}
tbody tr:nth-child(even) td{background:#fcfaf6}
tbody tr:hover td{background:#fbf1ea}
tbody td.row-head{font-weight:650;color:var(--ink)}
.table-shell + p{margin-top:18px}
.report-footer{
  margin-top:54px;padding:26px 4px 4px;border-top:1px solid var(--line);display:flex;justify-content:space-between;
  align-items:center;gap:16px;flex-wrap:wrap;font-size:12px;color:var(--muted);letter-spacing:.03em;
}
.report-footer strong{font-family:var(--font-display);font-size:14px;font-weight:600;color:var(--ink-2);letter-spacing:.01em}
.back-top-fixed{
  position:fixed;right:24px;bottom:24px;z-index:70;width:44px;height:44px;border-radius:50%;
  border:1px solid rgba(31,30,28,.12);background:rgba(255,252,246,.88);backdrop-filter:blur(12px);
  color:var(--ink);box-shadow:0 10px 28px rgba(63,48,30,.12);cursor:pointer;font-size:17px;
  opacity:0;visibility:hidden;transform:translateY(10px);transition:opacity .22s,transform .22s,visibility .22s;
}
.back-top-fixed.show{opacity:1;visibility:visible;transform:none}
.back-top-fixed:hover{color:var(--accent-deep);border-color:rgba(180,83,50,.32)}
@media (max-width:1180px){
  .layout{grid-template-columns:250px minmax(0,1fr);gap:28px;padding:24px 24px 84px}
  .report{padding:44px 40px 46px}
  .hero{padding:40px 38px 36px}
  .toc-btn{display:inline-flex}
  .sidebar{position:fixed;left:16px;top:16px;bottom:16px;height:auto;width:min(318px,calc(100vw - 46px));transform:translateX(calc(-100% - 34px));transition:transform .28s cubic-bezier(.2,.75,.2,1);background:rgba(255,253,248,.96);z-index:85;box-shadow:0 26px 80px rgba(31,30,28,.22)}
  .sidebar.open{transform:none}
  .overlay.show{display:block}
  .side-close{display:block}
  .side-brand{padding-right:38px}
}
@media (max-width:860px){
  html{scroll-padding-top:78px}
  .layout{display:block;padding:14px 14px 74px}
  .topbar{top:8px;margin-bottom:14px;padding:8px 10px 8px 10px;border-radius:14px}
  .topbar-title{display:none}
  .topbar-actions{margin-left:auto}
  .btn{padding:8px 11px;font-size:11.5px}
  .hero{border-radius:24px;padding:30px 24px 26px;margin-bottom:16px}
  .hero-eyebrow{font-size:9.5px;letter-spacing:.14em;margin-bottom:17px}
  .title-main{font-size:clamp(32px,9vw,44px);letter-spacing:-.03em}
  .title-kicker{font-size:20px}
  .hero-deck{font-size:13.5px;margin-top:14px}
  .hero-ornament{width:190px;height:190px;right:-36px;top:-40px}
  .meta-grid{grid-template-columns:1fr;gap:8px;margin-top:20px}
  .meta-item{padding:12px 13px}
  .kpi-grid{grid-template-columns:1fr 1fr;margin-top:20px}
  .kpi{padding:16px 12px 14px;border-right:1px solid var(--line);border-bottom:1px solid var(--line)}
  .kpi:nth-child(2n){border-right:none;padding-right:0}
  .kpi:nth-child(2n+1){padding-left:0}
  .kpi:nth-last-child(-n+2){border-bottom:none}
  .kpi-num{font-size:30px}
  .report{padding:30px 22px 34px;border-radius:24px}
  .report h2{font-size:27px;margin-top:54px;padding-top:24px;line-height:1.4}
  .report h3{font-size:20px;margin-top:34px}
  .report p{font-size:15.4px;line-height:1.9;text-align:left}
  .report h2 + p{font-size:16px}
  .report-list li{font-size:14.7px;padding:13px 15px 13px 40px}
  .report-list li::before{left:17px;top:22px}
  .report-ol li{padding:13px 15px 13px 48px}
  .report-ol li::before{left:13px;top:13px}
  .table-shell{margin:16px -4px 24px;border-radius:14px}
  table{font-size:12.4px}
  thead th,tbody td{padding:9px 11px}
  .back-top-fixed{right:15px;bottom:15px;width:40px;height:40px}
}
@media (prefers-reduced-motion:reduce){
  html{scroll-behavior:auto}
  *{transition:none!important;animation:none!important}
}
@media print{
  @page{margin:16mm 14mm}
  body{background:#fff!important}
  body::before,.hero-ornament,.sidebar,.topbar,.progress,.back-top-fixed,.overlay,.anchor{display:none!important}
  .layout{display:block;max-width:none;padding:0}
  .hero{border-radius:18px;box-shadow:none;padding:26px 30px;background:#fff!important;border-color:#d8d2c7;margin-bottom:18px}
  .title-main{font-size:32px}.title-kicker{font-size:19px}
  .meta-grid{grid-template-columns:repeat(2,1fr)}
  .kpi-grid{grid-template-columns:repeat(4,1fr)}
  .report{border:none;box-shadow:none;padding:6px 0 0;border-radius:0}
  .report h2{break-after:avoid;page-break-after:avoid}
  .report h3{break-after:avoid;page-break-after:avoid}
  .report p{orphans:3;widows:3;font-size:10.5pt;line-height:1.75}
  .report-list li{break-inside:avoid;background:#fbf8f2!important}
  .table-shell{overflow:visible!important;box-shadow:none;break-inside:auto;border-radius:8px}
  table,table.wide,table.ultra{min-width:0!important;width:100%!important;font-size:8.4pt}
  thead{display:table-header-group}
  tr{break-inside:avoid;page-break-inside:avoid}
  thead th,tbody td{padding:5px 7px}
  .report a{color:var(--ink-2)!important;border:none!important}
  .report a.file-link::after{content:""!important}
}
"""

JS = r"""
(function(){
  const progress = document.getElementById('progressBar');
  const sidebar = document.getElementById('sidebar');
  const overlay = document.getElementById('overlay');
  const tocToggle = document.getElementById('tocToggle');
  const closeBtn = document.getElementById('sideClose');
  const printBtn = document.getElementById('printBtn');
  const toTop = document.getElementById('backTop');
  const links = Array.from(document.querySelectorAll('#toc a'));
  const targets = links.map(a => document.getElementById(a.dataset.target)).filter(Boolean);
  function setOpen(open){
    sidebar.classList.toggle('open', open);
    overlay.classList.toggle('show', open);
    document.body.style.overflow = open ? 'hidden' : '';
  }
  tocToggle.addEventListener('click', () => setOpen(!sidebar.classList.contains('open')));
  closeBtn.addEventListener('click', () => setOpen(false));
  overlay.addEventListener('click', () => setOpen(false));
  links.forEach(a => a.addEventListener('click', () => { if(window.matchMedia('(max-width:1180px)').matches) setOpen(false); }));
  document.addEventListener('keydown', e => { if(e.key === 'Escape') setOpen(false); });
  printBtn.addEventListener('click', () => window.print());
  toTop.addEventListener('click', () => window.scrollTo({top:0, behavior:'smooth'}));

  let ticking = false, lastActive = null;
  function update(){
    const doc = document.documentElement;
    const max = doc.scrollHeight - window.innerHeight;
    const y = window.scrollY || doc.scrollTop;
    progress.style.width = (max > 0 ? Math.min(100, Math.max(0, y / max * 100)) : 0) + '%';
    toTop.classList.toggle('show', y > 700);
    let active = targets[0];
    for(const el of targets){
      if(el.getBoundingClientRect().top <= 130) active = el; else break;
    }
    if(active && active.id !== lastActive){
      lastActive = active.id;
      links.forEach(a => a.classList.toggle('active', a.dataset.target === active.id));
    }
    ticking = false;
  }
  window.addEventListener('scroll', () => { if(!ticking){ ticking = true; requestAnimationFrame(update); } }, {passive:true});
  window.addEventListener('resize', update);
  update();
})();
"""

SPARK = '''<svg class="spark" viewBox="0 0 100 100" aria-hidden="true"><path fill="currentColor" d="M50 4c2.4 19.8 8.1 33.3 41.5 43.7C58.1 58.1 52.4 71.6 50 96 47.6 76.2 41.9 62.7 8.5 52.3 41.9 41.9 47.6 28.4 50 4Z"/><path fill="currentColor" opacity=".62" d="M85.8 9.2c-5.5 10.2-7.8 17.6-4.4 28.9 8.4-7.9 14.3-10.4 16.9-10.7-3.8 4.7-7.9 10.9-11.3 22.1 9.6-3.8 15.6-4.7 18.5-4.2-5.5 3.2-11.6 7.5-17.1 16.7 9.9-1.4 15.9-.8 18.7.3-7.4 1.8-13.8 4.6-21.2 12.4 11.2 1.5 17.3 4.7 19.7 7.7-8.1-.4-15.5.9-24 7.3 10.6 4.5 15.3 9.5 16.9 13.2-7.8-2.5-15.6-2.6-25.4 1.8 8.9 7.3 11.8 13.4 12.3 17.4-6.6-4.3-14.1-5.9-24.2-3.1 6.7 8.9 8.1 15.7 7.4 19.7-4.8-5.9-11-8.9-20.9-8.7 4.2 10.2 3.9 17 2.2 20.5-2.9-6.8-7.7-11.3-17.2-13.8 1.8 10.8-.1 17.1-2.8 20.1-.9-7.2-4.4-12.8-12.7-17.6-.5 10.8-3.9 16.6-7 19-1-7.2-2.3-13.4-9.2-19.9-2.9 10.1-7.8 14.8-11.5 16.1 1.7-7.4 1-14.5-4.4-21.6-5.3 9.1-10.8 12.1-14.6 12.2 3.3-6.4 4.2-13.6 1-21.7-7.7 7.8-13.6 9.5-17.4 9 4.9-5.4 7.4-12.3 6-20.8-9.4 5.3-15.6 5.2-19.3 3.7 6.3-3.9 10.2-9.7 10.8-18.9-10.4 2.6-16.3.9-19.4-1.6 7.1-2.2 12.1-6.9 14.8-15.5-10.8 0-16-2.8-18.4-5.8 7.4-.4 13.1-4 17.6-11.8-10.3-2.6-14.6-6.5-16.1-9.9 7.2 1.4 13.6-.2 19.8-6.7-9-5-12.1-9.9-12.5-13.7 6.5 2.8 13.1 2.6 21.1-1.6-6.9-7.1-7.9-12.6-6.8-16.2 5.1 4.7 11.3 5.9 20 4.1-4.1-8.9-3-14.1-.9-17.2 3 5.8 8.5 8.9 17 9.8-1.1-9.1 1.6-13.9 4.4-16.1.4 6.4 4.3 10.8 12.4 14.2 1.8-8.6 5.8-12.5 9-13.7-.6 5.8 1.4 11.1 8.1 16.3 4.4-7.6 9.3-10.1 12.8-10.1-1.3 5.3-.5 10.5 4.5 15.9 6.4-5.4 11.4-6.1 14.7-5.2-2.7 4.4-3 9.4 1 15.4Z" transform="translate(50 50) scale(.33) translate(-50 -50)"/></svg>'''

TOC_HTML_FULL = TOC_HTML
HTML = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="《原神》7.2 版本 B 站玩家社区观察报告：基于 B 站公开评论与官方物料互动数据的描述性社区观察，所有占比为样本内占比，不外推全站。">
<meta name="color-scheme" content="light">
<title>{escape(TITLE)}</title>
<style>{CSS}</style>
</head>
<body>
<div class="progress" aria-hidden="true"><span id="progressBar"></span></div>
<button class="side-close" id="sideClose" type="button" aria-label="关闭目录">×</button>
<div class="overlay" id="overlay"></div>
<div class="layout">
  <aside class="sidebar" id="sidebar" aria-label="报告目录">
    <div class="side-inner">
      <div class="side-brand">
        {SPARK}
        <div><span>Version 7.2</span><strong>社区观察报告</strong></div>
      </div>
      <div class="side-label">目录 <span>CONTENTS</span></div>
      <nav class="toc" id="toc">{TOC_HTML_FULL}</nav>
      <div class="side-foot">仅基于 B 站公开内容<br>采集日 2026.12.15 · 北京时间</div>
    </div>
  </aside>

  <main class="main">
    <div class="topbar">
      <button class="btn toc-btn" id="tocToggle" type="button" aria-controls="sidebar" aria-expanded="false">
        <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><path d="M2.5 4h11M2.5 8h11M2.5 12h7"/></svg>目录
      </button>
      <span class="topbar-title">《原神》7.2 版本 B 站玩家社区观察报告</span>
      <div class="topbar-actions">
        <button class="btn" id="printBtn" type="button">
          <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"><path d="M4.5 6V2.5h7V6M4.5 11.5h-2v-5h11v5h-2M4.5 9.5h7v4h-7z"/></svg>打印 / PDF
        </button>
      </div>
    </div>

    <header class="hero">
      <div class="hero-ornament" aria-hidden="true">{SPARK}</div>
      <div class="hero-eyebrow">Community Observation Report <span class="sep">/</span> 2026.12</div>
      <h1>{hero_title(TITLE)}</h1>
      <p class="hero-deck">版本观察期 2026.11.04 — 12.15 · 以 B 站公开的一级评论与官方物料公开互动计数，描述 7.2 版本的社区讨论、玩家评价与传播反馈。所有占比均为样本内占比，不外推 B 站全体玩家。</p>
      <dl class="meta-grid">{META_HTML}</dl>
      {KPI_HTML}
    </header>

    <article class="report" id="report">
{BODY}
      <footer class="report-footer">
        <div><strong>《原神》7.2 版本 B 站玩家社区观察报告</strong><br>描述性社区观察 · 仅基于 B 站公开内容 · 样本比例不外推全站</div>
        <div>采集日 2026.12.15 · 北京时间</div>
      </footer>
    </article>
  </main>
</div>

<button class="back-top-fixed" id="backTop" type="button" aria-label="返回顶部">↑</button>
<script>{JS}</script>
</body>
</html>
"""

DST.write_text(HTML, encoding="utf8")
INDEX.write_text(HTML, encoding="utf8")
print(f"written {DST} and {INDEX} {len(HTML)} chars, table-shells={HTML.count('table-shell')}, toc-links={HTML.count('data-target')}")
