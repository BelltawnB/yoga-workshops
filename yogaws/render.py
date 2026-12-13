"""Write the GitHub Pages output: an HTML page, JSON data and a subscribable .ics calendar."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from html import escape
from pathlib import Path

ICON = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Ccircle cx='32' cy='32' r='30' fill='%23FDF5F0' stroke='%23C67B5C' stroke-width='2.5'/%3E%3Ccircle cx='40' cy='22' r='6' fill='%23E8C4B4'/%3E%3Cpath d='M12 48L32 16L52 48Z' fill='none' stroke='%23C67B5C' stroke-width='3.5' stroke-linejoin='round'/%3E%3Cpath d='M22 48L32 32L42 48Z' fill='%237A9E87'/%3E%3C/svg%3E"

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>△ Yoga Workshops</title>
<link rel="icon" type="image/svg+xml" href="__ICON__">
<link href="https://fonts.googleapis.com/css2?family=DM+Serif+Display&family=Outfit:wght@300;400;500;600&display=swap" rel="stylesheet">
<style>
:root{--terra:#C67B5C;--terra-light:#E8C4B4;--terra-glow:#FDF5F0;--terra-deep:#B56A4A;--sage:#7A9E87;--ink:#2A2220;--ink-soft:#6B5D57;--cream:#FFF9F4;--bark:#3D2B22;--line:#EADFD6}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 Outfit,system-ui,sans-serif;background:var(--cream);color:var(--ink)}
header,main,.controls{max-width:880px;margin:auto}header{padding:22px 16px 8px}
h1{font-family:'DM Serif Display',serif;font-weight:400;color:var(--bark);font-size:30px;line-height:1.15;margin:0 0 4px}.subtitle{font-size:17px;color:var(--terra-deep);font-weight:500;margin-bottom:6px}
.meta{color:var(--ink-soft);font-size:13px}.meta a{color:var(--terra-deep)}
.legend{margin-top:10px}.pill{display:inline-block;font-size:12px;font-weight:500;padding:2px 9px;border-radius:99px;color:var(--c);background:color-mix(in srgb,var(--c) 14%,white);border:1px solid color-mix(in srgb,var(--c) 35%,white);margin:0 4px 4px 0}
button.pill{font-family:inherit;cursor:pointer}.legend.picking button.pill:not(.sel){opacity:.35}button.pill.sel{background:var(--c);color:#fff;border-color:var(--c)}button.pill.all{--c:#6B5D57}
.controls{position:sticky;top:0;z-index:2;background:var(--cream);padding:8px 16px 10px;border-bottom:1px solid var(--line);display:flex;gap:8px;flex-wrap:wrap}
.controls input,.controls select{font:inherit;padding:7px 10px;border:1px solid var(--line);border-radius:8px;background:#fff;color:var(--ink)}
#q{flex:2;min-width:150px}.controls select{flex:1;min-width:0}
.dates{display:flex;flex-basis:100%;gap:6px;align-items:center;flex-wrap:wrap}.dates label{font-size:13px;color:var(--ink-soft)}.dates input{flex:1;min-width:130px}
.chip{font:13px Outfit,sans-serif;padding:5px 11px;border-radius:99px;border:1px solid var(--line);background:var(--terra-glow);color:var(--bark);cursor:pointer}.chip.on{background:var(--sage);color:#fff;border-color:var(--sage)}
.chk{font-size:13px;color:var(--ink-soft);display:flex;align-items:center;gap:5px}
main{padding:4px 16px 40px}.month{font-family:'DM Serif Display',serif;font-size:20px;color:var(--terra-deep);margin:22px 0 6px}
.card{background:#fff;border:1px solid var(--line);border-left:5px solid var(--c);border-radius:12px;padding:12px 14px;margin:8px 0}
.top{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}.date{font-weight:600;min-width:90px;color:var(--bark)}.title{font-weight:600}.title a{color:inherit;text-decoration-color:var(--terra-light)}
.sub{color:var(--ink-soft);font-size:13px;margin-top:3px}.sum{margin-top:5px}.tags{margin-top:7px}
.new{display:inline-block;background:var(--terra);color:#fff;font-size:11px;font-weight:600;padding:2px 8px;border-radius:99px;margin-right:4px}
.verify{display:inline-block;font-size:11px;color:var(--ink-soft);border:1px dashed var(--ink-soft);padding:1px 7px;border-radius:99px}
details{margin-top:30px;color:var(--ink-soft);font-size:13px}.empty{color:var(--ink-soft);padding:30px 0;text-align:center}
</style></head><body>
<header><h1>__TITLE__</h1>
<div class="subtitle">__SUBTITLE__</div>
<div class="meta">Updated __UPDATED__ · <span id="count"></span> · <span id="cal"></span></div>
<div class="legend" id="legend"></div></header>
<div class="controls">
<input id="q" type="search" placeholder="Search title, teacher, studio…">
<select id="town"><option value="">All towns</option></select>
<label class="chk"><input id="onlynew" type="checkbox"> New only</label>
<div class="dates"><label>From</label><input type="date" id="from"><label>to</label><input type="date" id="to">
<button class="chip" data-r="7">Next 7 days</button><button class="chip" data-r="wknd">This weekend</button><button class="chip" data-r="30">Next 30 days</button><button class="chip on" data-r="0">Any date</button></div>
</div>
<main id="list"></main>
<main>__PROBLEMS__</main>
<script>
const EVENTS=__DATA__;
const TYPES={"workshop":["#C67B5C","Workshop"],"sound bath / meditation":["#8E7CA8","Sound / meditation"],"series/course":["#7A9E87","Series / course"],"teacher training":["#3F6F82","Teacher training"],"retreat":["#C49A3A","Retreat"],"community / social":["#C27788","Community"],"kirtan / music":["#8A8F4E","Kirtan / music"],"other special event":["#9A8B82","Other"]};
const col=c=>(TYPES[c]||TYPES["other special event"])[0], nm=c=>(TYPES[c]||[0,c])[1];
const $=s=>document.querySelector(s);
const esc=s=>(s||"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const sel=new Set();
const present=Object.keys(TYPES).filter(k=>EVENTS.some(e=>(TYPES[e.category]?e.category:"other special event")===k));
$("#legend").innerHTML=present.map(k=>`<button class="pill" data-k="${k}" style="--c:${TYPES[k][0]}">${TYPES[k][1]}</button>`).join("")+`<button class="pill all" hidden>Show all types</button>`;
function syncLegend(){const L=$("#legend");L.classList.toggle("picking",sel.size>0);L.querySelectorAll(".pill[data-k]").forEach(b=>b.classList.toggle("sel",sel.has(b.dataset.k)));L.querySelector(".all").hidden=!sel.size;syncCal()}
document.querySelectorAll("#legend .pill[data-k]").forEach(b=>b.onclick=()=>{const k=b.dataset.k;sel.has(k)?sel.delete(k):sel.add(k);syncLegend();draw()});
$("#legend .all").onclick=()=>{sel.clear();syncLegend();draw()};
const slug=k=>k.replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"");
function calLinks(file,label){const u=new URL(file,location.href);let g=file,a=file;if(u.protocol.startsWith("http")){a="webcal://"+u.host+u.pathname;g="https://calendar.google.com/calendar/r?cid="+encodeURIComponent(a)}
 return `${label} <a href="${g}" target="_blank" rel="noopener">Google</a> · <a href="${a}">Apple / Outlook</a>`}
function syncCal(){const ks=[...sel];$("#cal").innerHTML=!ks.length?"Add all events to your calendar: "+calLinks("events.ics",""):
 "Add to your calendar: "+ks.map(k=>calLinks("events-"+slug(k)+".ics","<b>"+TYPES[k][1]+"</b>")).join(" &nbsp;|&nbsp; ")}
syncCal();
[...new Set(EVENTS.map(e=>e.town).filter(Boolean))].sort().forEach(v=>$("#town").insertAdjacentHTML("beforeend",`<option>${esc(v)}</option>`));
const iso=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;
const fmt=d=>new Date(d+"T12:00:00").toLocaleDateString(undefined,{weekday:"short",month:"short",day:"numeric"});
const month=d=>new Date(d+"T12:00:00").toLocaleDateString(undefined,{month:"long",year:"numeric"});
function draw(){
 const q=$("#q").value.toLowerCase(),t=$("#town").value,n=$("#onlynew").checked,f=$("#from").value,to=$("#to").value;
 const rows=EVENTS.filter(e=>(!sel.size||sel.has(TYPES[e.category]?e.category:"other special event"))&&(!t||e.town===t)&&(!n||e.is_new)&&
   (!f||(e.end_date||e.start_date)>=f)&&(!to||e.start_date<=to)&&
   (!q||[e.title,e.teacher,e.venue,e.summary,e.town].join(" ").toLowerCase().includes(q)));
 $("#count").textContent=rows.length+" events";
 let html="",cur="";
 for(const e of rows){const m=month(e.start_date);if(m!==cur){html+=`<div class="month">${m}</div>`;cur=m}
  const range=e.end_date&&e.end_date!==e.start_date?fmt(e.start_date)+" – "+fmt(e.end_date):fmt(e.start_date);
  const title=e.url?`<a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.title)}</a>`:esc(e.title);
  html+=`<div class="card" style="--c:${col(e.category)}"><div class="top"><span class="date">${range}</span><span class="title">${title}</span></div>
  <div class="sub">${[e.time,e.venue,e.town,e.teacher,e.price].filter(Boolean).map(esc).join(" · ")}</div>
  ${e.summary?`<div class="sum">${esc(e.summary)}</div>`:""}
  <div class="tags">${e.is_new?'<span class="new">NEW</span>':""}<span class="pill" style="--c:${col(e.category)}">${esc(nm(e.category))}</span>${e.source==="web search"?' <span class="verify">via web search — verify</span>':""}</div></div>`;}
 $("#list").innerHTML=html||'<div class="empty">No events match.</div>';}
document.querySelectorAll(".chip").forEach(b=>b.onclick=()=>{const r=b.dataset.r,now=new Date();let f=new Date(now),t=new Date(now);
 if(r==="0"){$("#from").value="";$("#to").value=""}
 else if(r==="wknd"){const d=now.getDay();if(d!==0&&d!==6)f.setDate(now.getDate()+6-d);t=new Date(f);if(f.getDay()===6)t.setDate(f.getDate()+1);$("#from").value=iso(f);$("#to").value=iso(t)}
 else{t.setDate(now.getDate()+ +r);$("#from").value=iso(f);$("#to").value=iso(t)}
 document.querySelectorAll(".chip").forEach(x=>x.classList.toggle("on",x===b));draw()});
["#from","#to"].forEach(s=>$(s).addEventListener("input",()=>document.querySelectorAll(".chip").forEach(x=>x.classList.remove("on"))));
["#q","#town","#onlynew","#from","#to"].forEach(s=>$(s).addEventListener("input",draw));draw();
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


def write_region(out_dir: Path, name: str, events: list[dict], problems: list[str], subtitle: str = ""):
    out_dir.mkdir(parents=True, exist_ok=True)
    updated = datetime.now().strftime("%b %d, %Y")
    prob_html = ""
    if problems:
        prob_html = ("<details><summary>Sources with problems ({})</summary><ul>{}</ul></details>"
                     .format(len(problems), "".join(f"<li>{escape(p)}</li>" for p in problems)))
    html = (PAGE.replace("__TITLE__", escape(name)).replace("__SUBTITLE__", escape(subtitle)).replace("__ICON__", ICON)
                .replace("__UPDATED__", updated)
                .replace("__PROBLEMS__", prob_html)
                .replace("__DATA__", json.dumps(events, ensure_ascii=False).replace("</", "<\\/")))
    (out_dir / "index.html").write_text(html, encoding="utf-8")
    (out_dir / "workshops.json").write_text(json.dumps(events, indent=1, ensure_ascii=False),
                                            encoding="utf-8")
    write_ics(out_dir / "events.ics", name, events)
    # One feed per type, so people can subscribe to just the types they want
    known = {"workshop", "sound bath / meditation", "series/course", "teacher training", "retreat",
             "community / social", "kirtan / music", "other special event"}
    for k in known:
        sub = [e for e in events if (e.get("category") if e.get("category") in known else "other special event") == k]
        slug = re.sub(r"[^a-z0-9]+", "-", k).strip("-")
        write_ics(out_dir / f"events-{slug}.ics", f"{name}: {k}", sub)


def write_home(docs: Path, regions: list[dict]):
    items = "".join(f'<li><a href="{r["slug"]}/">{escape(r["name"])}</a></li>' for r in regions)
    (docs / "index.html").write_text(
        f'<!DOCTYPE html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>△ Yoga Workshops</title><link rel="icon" type="image/svg+xml" href="{ICON}"><body style="font:16px system-ui;max-width:600px;margin:40px auto;padding:0 16px">'
        f'<h1>Yoga workshops</h1><ul>{items}</ul></body>', encoding="utf-8")
    (docs / ".nojekyll").write_text("")
