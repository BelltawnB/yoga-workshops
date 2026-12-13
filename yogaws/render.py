"""Write the GitHub Pages output: an HTML page, JSON data and a subscribable .ics calendar."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from html import escape
from pathlib import Path

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root{--bg:#faf8f5;--card:#fff;--ink:#222;--mute:#6b6760;--line:#e6e1da;--acc:#5b7a5a;--new:#c0562b}
@media (prefers-color-scheme:dark){:root{--bg:#161513;--card:#1f1e1b;--ink:#eee;--mute:#a39e95;--line:#34322e;--acc:#8fb08d;--new:#e3825a}}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 system-ui,-apple-system,Segoe UI,sans-serif;background:var(--bg);color:var(--ink)}
header{padding:20px 16px 8px;max-width:880px;margin:auto}h1{font-size:22px;margin:0 0 4px}
.meta{color:var(--mute);font-size:13px}.meta a{color:var(--acc)}
.controls{position:sticky;top:0;background:var(--bg);padding:10px 16px;max-width:880px;margin:auto;display:flex;gap:8px;flex-wrap:wrap;border-bottom:1px solid var(--line);z-index:2}
input,select{font:inherit;padding:7px 10px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink)}
input{flex:1;min-width:160px}label{display:flex;align-items:center;gap:5px;font-size:13px;color:var(--mute)}
main{max-width:880px;margin:auto;padding:8px 16px 40px}
h2{font-size:14px;text-transform:uppercase;letter-spacing:.06em;color:var(--mute);margin:22px 0 8px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin:8px 0}
.top{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}.date{font-weight:600;min-width:92px}
.title{font-weight:600}.title a{color:inherit}.sub{color:var(--mute);font-size:13px;margin-top:3px}
.sum{margin-top:5px}.tag{display:inline-block;font-size:11px;padding:1px 7px;border-radius:99px;border:1px solid var(--line);color:var(--mute);margin-right:4px}
.new{background:var(--new);color:#fff;border-color:var(--new)}.verify{border-style:dashed}
details{margin-top:30px;color:var(--mute);font-size:13px}details li{margin:2px 0}.empty{color:var(--mute);padding:30px 0;text-align:center}
</style></head><body>
<header><h1>__TITLE__</h1>
<div class="meta">Updated __UPDATED__ · <span id="count"></span> ·
<a href="events.ics">Subscribe as calendar</a> · <a href="workshops.json">JSON</a></div></header>
<div class="controls">
<input id="q" type="search" placeholder="Search title, teacher, studio…">
<select id="cat"><option value="">All types</option></select>
<select id="town"><option value="">All towns</option></select>
<label><input id="onlynew" type="checkbox" style="min-width:0"> New only</label>
</div>
<main id="list"></main>
<main>__PROBLEMS__</main>
<script>
const EVENTS=__DATA__;
const $=s=>document.querySelector(s);
const esc=s=>(s||"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fill=(sel,vals)=>[...new Set(vals.filter(Boolean))].sort().forEach(v=>sel.insertAdjacentHTML("beforeend",`<option>${esc(v)}</option>`));
fill($("#cat"),EVENTS.map(e=>e.category));fill($("#town"),EVENTS.map(e=>e.town));
const fmt=d=>new Date(d+"T12:00:00").toLocaleDateString(undefined,{weekday:"short",month:"short",day:"numeric"});
const month=d=>new Date(d+"T12:00:00").toLocaleDateString(undefined,{month:"long",year:"numeric"});
function draw(){
 const q=$("#q").value.toLowerCase(),c=$("#cat").value,t=$("#town").value,n=$("#onlynew").checked;
 const rows=EVENTS.filter(e=>(!c||e.category===c)&&(!t||e.town===t)&&(!n||e.is_new)&&
   (!q||[e.title,e.teacher,e.venue,e.summary,e.town].join(" ").toLowerCase().includes(q)));
 $("#count").textContent=rows.length+" events";
 let html="",cur="";
 for(const e of rows){const m=month(e.start_date);if(m!==cur){html+=`<h2>${m}</h2>`;cur=m}
  const range=e.end_date&&e.end_date!==e.start_date?fmt(e.start_date)+" – "+fmt(e.end_date):fmt(e.start_date);
  const title=e.url?`<a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.title)}</a>`:esc(e.title);
  html+=`<div class="card"><div class="top"><span class="date">${range}</span><span class="title">${title}</span></div>
  <div class="sub">${[e.time,e.venue,e.town,e.teacher,e.price].filter(Boolean).map(esc).join(" · ")}</div>
  ${e.summary?`<div class="sum">${esc(e.summary)}</div>`:""}
  <div style="margin-top:6px">${e.is_new?'<span class="tag new">NEW</span>':""}<span class="tag">${esc(e.category)}</span>${e.source==="web search"?'<span class="tag verify">found via web search — verify</span>':""}${e.source==="instagram"?'<span class="tag">instagram</span>':""}</div></div>`;}
 $("#list").innerHTML=html||'<div class="empty">No events match.</div>';}
["#q","#cat","#town","#onlynew"].forEach(s=>$(s).addEventListener("input",draw));draw();
</script></body></html>"""


def _ics_escape(s: str) -> str:
    return (s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def write_ics(path: Path, name: str, events: list[dict]):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//yoga-workshops//EN",
             f"X-WR-CALNAME:{_ics_escape(name)}", "CALSCALE:GREGORIAN"]
    for e in events:
        start = e["start_date"].replace("-", "")
        end_d = datetime.strptime(e.get("end_date") or e["start_date"], "%Y-%m-%d")
        end = (end_d.toordinal() + 1)
        end = datetime.fromordinal(end).strftime("%Y%m%d")
        desc = " | ".join(x for x in [e.get("time"), e.get("teacher"), e.get("price"),
                                       e.get("summary"), e.get("url")] if x)
        lines += ["BEGIN:VEVENT", f"UID:{e['id']}@yoga-workshops", f"DTSTAMP:{stamp}",
                  f"DTSTART;VALUE=DATE:{start}", f"DTEND;VALUE=DATE:{end}",
                  f"SUMMARY:{_ics_escape(e['title'])}",
                  f"LOCATION:{_ics_escape(', '.join(x for x in [e.get('venue'), e.get('town')] if x))}",
                  f"DESCRIPTION:{_ics_escape(desc)}"]
        if e.get("url"):
            lines.append(f"URL:{e['url']}")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    path.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")


def write_region(out_dir: Path, name: str, events: list[dict], problems: list[str]):
    out_dir.mkdir(parents=True, exist_ok=True)
    updated = datetime.now().strftime("%b %d, %Y")
    prob_html = ""
    if problems:
        prob_html = ("<details><summary>Sources with problems ({})</summary><ul>{}</ul></details>"
                     .format(len(problems), "".join(f"<li>{escape(p)}</li>" for p in problems)))
    html = (PAGE.replace("__TITLE__", escape(name))
                .replace("__UPDATED__", updated)
                .replace("__PROBLEMS__", prob_html)
                .replace("__DATA__", json.dumps(events, ensure_ascii=False).replace("</", "<\\/")))
    (out_dir / "index.html").write_text(html, encoding="utf-8")
    (out_dir / "workshops.json").write_text(json.dumps(events, indent=1, ensure_ascii=False),
                                            encoding="utf-8")
    write_ics(out_dir / "events.ics", name, events)


def write_home(docs: Path, regions: list[dict]):
    items = "".join(f'<li><a href="{r["slug"]}/">{escape(r["name"])}</a></li>' for r in regions)
    (docs / "index.html").write_text(
        f'<!DOCTYPE html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>Yoga workshops</title><body style="font:16px system-ui;max-width:600px;margin:40px auto;padding:0 16px">'
        f'<h1>Yoga workshops</h1><ul>{items}</ul></body>', encoding="utf-8")
    (docs / ".nojekyll").write_text("")
