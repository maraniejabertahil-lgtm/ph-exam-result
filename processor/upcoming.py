"""Upcoming Release page (/upcoming/) and the Home redirect helper.
Reads the Worker's reconciled /api/upcoming-status feed:
- Server-renders live scheduled upcoming releases into static HTML for instant display and indexing.
- Shows the countdown ring while an unreleased exam is within 4 days of its target release date.
- Stops the countdown as soon as published_at is set and shows the recently released result.
- Lists remaining scheduled upcoming releases with an Add to Calendar (.ics) button.
Same look as Home (pages.shell)."""
import html
import json
import urllib.request
from datetime import datetime, timezone
from pages import shell

E = html.escape
WATCHER_STATUS_URL = "https://ph-exam-result-watcher.maranie-jaber-tahil.workers.dev/api/upcoming-status"

WINDOW_JS = """
var MONTH_NAMES=["January","February","March","April","May","June","July","August","September","October","November","December"];
function adaptList(s){
  /* Converts the Worker's reconciled /api/upcoming-status (or raw schedule fallback) into the shape this page uses. */
  if(!s || !Array.isArray(s.upcoming)) return [];
  return s.upcoming.map(function(x){
    var d=x.release_date||x.target_release_date||"";
    var m=parseInt(d.slice(5,7),10)-1;
    return {
      exam:x.exam||"",
      month:x.month||MONTH_NAMES[m]||"",
      year:String(x.year||d.slice(0,4)||""),
      release_date:d,
      release_text:x.release_text||x.target_release_label||d,
      published_at:x.published_at||null,
      slug:x.slug||""
    };
  });
}
function windowMode(ST){
  var DAY=86400000, now=Date.now(), list=(ST&&ST.upcoming)||[], i, r, pub, x, exp;
  for(i=0;i<list.length;i++){
    x=list[i];
    if(x.published_at) continue;
    exp=Date.parse(x.release_date+"T00:00:00+08:00");
    if(!isNaN(exp) && now>=exp-4*DAY && now<=exp+3*DAY) return {m:"wait",u:x,exp:exp,start:exp-4*DAY};
  }
  for(i=0;i<list.length;i++){
    r=list[i];
    if(r.published_at){ pub=Date.parse(r.published_at); if(!isNaN(pub) && now<=pub+2*DAY) return {m:"fresh",u:r}; }
  }
  return {m:"other"};
}
"""

RING_CSS = """
[hidden]{display:none!important}
#wait{padding:8px 0 16px}
.ringwrap{position:relative;width:min(240px,70vw);margin:20px auto 8px}
.ringwrap svg{width:100%;height:auto;display:block}
.trk{fill:none;stroke:#e4edf2;stroke-width:12}
.arc{fill:none;stroke:#02344d;stroke-width:12;stroke-linecap:round;transform:rotate(-90deg);transform-origin:100px 100px;transition:stroke-dashoffset .9s linear}
.pct{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center}
.pct b{font-size:2.4rem;color:var(--text);line-height:1.1}
.prep{color:var(--mu);font-size:.95rem;margin-top:4px}
#wexam{text-align:center;margin:12px 0 0}
.calbtn{display:inline-flex;align-items:center;justify-content:center;gap:6px;margin-top:10px;padding:10px 16px;border-radius:999px;border:1px solid var(--line);background:#fff;color:var(--pri,#02344d);font:700 14px inherit;cursor:pointer;min-height:44px}
.calbtn:hover{border-color:var(--pri,#02344d);background:rgba(2,52,77,.06)}
.wcal{text-align:center;margin-top:6px}
.ic.done{background:#e7f3e8;color:#2f6f30}
.up-info{max-width:780px;margin:26px auto 0;text-align:left}
.up-info h2{font-size:1.15rem;margin:18px 0 6px;color:var(--text)}
.up-info h2:first-child{margin-top:0}
.up-info p,.up-info li{font-size:14.5px;line-height:1.68;color:var(--text)}
.up-info p{margin:0 0 10px}
.up-info ul{margin:0 0 12px;padding-left:20px}
.up-info li{margin:4px 0}
.up-info a{color:var(--pri,#02344d);text-decoration:none;font-weight:600}
.up-info a:hover{text-decoration:underline}
"""

UPCOMING_JS = """
var ARC=document.getElementById("arc"), C=2*Math.PI*88;
var CLOCK='<span class="ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg></span>';
var CHECK='<span class="ic done"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M9 12l2 2 4-4"/></svg></span>';
ARC.style.strokeDasharray=C;
function ringSet(p){ ARC.style.strokeDashoffset=C*(1-p/100); document.getElementById("pct").textContent=Math.floor(p)+"%"; }
function tick(){
  if(MODE.m!=="wait") return;
  var f=Math.min(1,Math.max(0,(Date.now()-MODE.start)/(MODE.exp-MODE.start)));
  ringSet(f*99);
}
function normTxt(v){ return String(v||"").toLowerCase().replace(/&/g," and ").replace(/[^a-z0-9]+/g," ").trim(); }
function resultHref(u){
  var list=(typeof EXAMS!=="undefined"&&Array.isArray(EXAMS))?EXAMS:[];
  var rawSlug=String((u&&u.slug)||""), exam=normTxt(u&&u.exam), yr=String((u&&u.year)||"");
  for(var i=0;i<list.length;i++){
    var e=list[i];
    if(rawSlug && (rawSlug===e.slug || rawSlug.indexOf(e.slug+"-")===0)) return "/results/"+e.slug+"/";
  }
  for(var j=0;j<list.length;j++){
    var e2=list[j], lbl=normTxt(e2.label);
    if(exam && lbl.indexOf(exam)!==-1 && (!yr || lbl.indexOf(yr)!==-1)) return "/results/"+e2.slug+"/";
  }
  return "/results/";
}
function icsDate(d){ return String(d||"").replace(/-/g,"").slice(0,8); }
function nextDayStr(d){
  var dt=new Date(d+"T00:00:00Z"); if(isNaN(dt.getTime())) return icsDate(d);
  dt.setUTCDate(dt.getUTCDate()+1);
  return dt.toISOString().slice(0,10).replace(/-/g,"");
}
function escIcs(s){ var bs=String.fromCharCode(92); return String(s||"").split(bs).join(bs+bs).split(";").join(bs+";").split(",").join(bs+",").split(String.fromCharCode(13)).join(" ").split(String.fromCharCode(10)).join(" "); }
function downloadIcs(u){
  var d=String(u&&u.release_date||""); if(!/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(d)) return;
  var title=u.exam+(u.month||u.year?" ("+[u.month,u.year].filter(Boolean).join(" ")+")":"")+" Expected Release";
  var lines=[
    "BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//PH Exam Result//Upcoming//EN","BEGIN:VEVENT",
    "UID:"+icsDate(d)+"-"+String(u.exam||"exam").toLowerCase().replace(/[^a-z0-9]+/g,"-")+"@phexamresult.com",
    "DTSTAMP:"+new Date().toISOString().replace(/[-:]/g,"").slice(0,15)+"Z",
    "DTSTART;VALUE=DATE:"+icsDate(d),
    "DTEND;VALUE=DATE:"+nextDayStr(d),
    "SUMMARY:"+escIcs(title),
    "DESCRIPTION:"+escIcs("Expected release window ("+(u.release_text||d)+"). Always verify official results at https://online.prc.gov.ph"),
    "END:VEVENT","END:VCALENDAR"
  ].join(String.fromCharCode(13,10));
  var blob=new Blob([lines],{type:"text/calendar;charset=utf-8"});
  var a=document.createElement("a"); a.href=URL.createObjectURL(blob);
  a.download=String(u.exam||"exam").toLowerCase().replace(/[^a-z0-9]+/g,"-")+"-release.ics";
  a.click(); setTimeout(function(){ URL.revokeObjectURL(a.href); },1500);
}
function makeCalBtn(u){
  if(!/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(String(u&&u.release_date||""))) return null;
  var b=document.createElement("button"); b.type="button"; b.className="calbtn";
  b.textContent="+ Add to Calendar";
  b.onclick=function(ev){ ev.preventDefault(); downloadIcs(u); };
  return b;
}
function expectedList(){
  var box=document.getElementById("list");
  box.replaceChildren();
  var DAY=86400000, now=Date.now(), all=(ST.upcoming||[]);
  var fresh=all.filter(function(x){
    if(!x.published_at) return false;
    var pub=Date.parse(x.published_at);
    return !isNaN(pub) && now<=pub+2*DAY;
  });
  var items=all.filter(function(x){return !x.published_at && x.release_date;});
  if(!fresh.length && !items.length){
    box.innerHTML='<p class="sub">No scheduled upcoming release dates are currently listed. Check recent published announcements on <a href="/results/">Exam Results</a>.</p>';
    return;
  }
  fresh.forEach(function(r){
    var card=document.createElement("a"); card.className="tile";
    card.href=resultHref(r);
    card.innerHTML=CHECK;
    var h=document.createElement("h2");
    h.textContent=r.exam+(r.month||r.year?" – "+[r.month,r.year].filter(Boolean).join(" "):"");
    var s=document.createElement("p");
    s.textContent="Results released!";
    var go=document.createElement("span"); go.className="go";
    go.textContent="View results →";
    card.append(h,s,go); box.appendChild(card);
  });
  items.forEach(function(u){
    var card=document.createElement("div"); card.className="tile";
    card.innerHTML=CLOCK;
    var h=document.createElement("h2");
    h.textContent=u.exam+(u.month||u.year?" – "+[u.month,u.year].filter(Boolean).join(" "):"");
    var s=document.createElement("p");
    s.textContent="Expected release: "+(u.release_text||u.release_date);
    card.append(h,s);
    var cb=makeCalBtn(u); if(cb) card.appendChild(cb);
    box.appendChild(card);
  });
}
function show(){
  var wait=MODE.m==="wait";
  document.getElementById("wait").hidden=!wait;
  document.getElementById("list").hidden=wait;
  if(wait){
    document.getElementById("wexam").textContent=
      MODE.u.exam+" – expected release: "+(MODE.u.release_text||MODE.u.release_date);
    var wb=document.getElementById("wcal"); if(wb){ wb.replaceChildren(); var wc=makeCalBtn(MODE.u); if(wc) wb.appendChild(wc); }
  } else {
    expectedList();
  }
}
async function poll(){
  var s;
  try { s=await (await fetch(STATUS_URL,{cache:"no-store"})).json(); } catch(e){ return; }
  ST.upcoming=adaptList(s);
  var prev=MODE.m;
  MODE=windowMode(ST);
  if(prev==="wait" && MODE.m!=="wait"){ ringSet(100); setTimeout(show,1500); }
  else { show(); }
  tick();
}
show(); tick(); poll();
setInterval(tick,1000);
setInterval(poll,60000);
"""


def _fetch_worker_status():
    try:
        req = urllib.request.Request(
            WATCHER_STATUS_URL,
            headers={"User-Agent": "ph-exam-result-builder/1.0"},
        )
        with urllib.request.urlopen(req, timeout=6) as r:
            data = json.loads(r.read().decode("utf-8"))
        if isinstance(data, dict) and isinstance(data.get("upcoming"), list) and data["upcoming"]:
            return data["upcoming"]
    except Exception:
        pass
    return None


def build_status(state, exams):
    """Builds /status.json at build time, preferring live Worker schedules and cleaning stale rows."""
    by_slug = {d["meta"].get("slug"): d["meta"] for d in exams}
    raw_items = _fetch_worker_status()
    if raw_items is None:
        raw_items = state.get("upcoming", [])
    items = []
    for u in raw_items:
        slug = u.get("slug", "")
        match = by_slug.get(slug)
        pub = u.get("published_at")
        if match and not pub:
            try:
                t = datetime.strptime(match["updated"], "%Y-%m-%d %H:%M UTC").replace(tzinfo=timezone.utc)
                pub = t.strftime("%Y-%m-%dT%H:%M:%SZ")
            except (KeyError, ValueError):
                pub = None
        rel_date = (u.get("release_date") or "").strip()
        yr = str(u.get("year") or "").strip()
        if yr == "0":
            yr = ""
        # Skip stale un-dated unpublished rows from legacy state.json
        if not pub and not rel_date:
            continue
        items.append({
            "exam": u.get("exam", ""),
            "month": u.get("month", ""),
            "year": yr,
            "release_date": rel_date,
            "release_text": u.get("release_text") or u.get("release_date_text") or u.get("release_within") or rel_date,
            "published_at": pub,
            "slug": slug,
        })
    return {"upcoming": items}


def next_upcoming(status, limit=3):
    """Returns up to `limit` unreleased upcoming items with valid dates, sorted soonest first."""
    if not isinstance(status, dict):
        return []
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    items = []
    for u in status.get("upcoming") or []:
        if u.get("published_at"):
            continue
        d = str(u.get("release_date") or "").strip()
        if len(d) != 10 or d < today_str:
            continue
        items.append(u)
    items.sort(key=lambda u: str(u.get("release_date") or ""))
    return items[:limit]


def _ssr_schedule_cards(status):
    clock_ic = ('<span class="ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
                'stroke-width="2" stroke-linecap="round" aria-hidden="true">'
                '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg></span>')
    items = [u for u in (status.get("upcoming") or []) if not u.get("published_at") and u.get("release_date")]
    if not items:
        return ('<p class="sub">Upcoming PRC examination target release dates load here automatically. '
                'Browse the newest published rosters anytime on <a href="/results/">Exam Results</a>.</p>')
    cards = []
    for u in items:
        period = " ".join(x for x in [u.get("month", ""), u.get("year", "")] if x)
        title = u.get("exam", "") + (f" – {period}" if period else "")
        rel_txt = u.get("release_text") or u.get("release_date") or ""
        cards.append(
            f'<div class="tile">{clock_ic}<h2>{E(title)}</h2>'
            f'<p>Expected release: {E(rel_txt)}</p></div>'
        )
    return "".join(cards)


def upcoming_page(head, FOOT, index_js, exams_json, status):
    """index_js is accepted so build.py keeps working; exams_json maps freshly released items to site pages."""
    st = json.dumps(status, ensure_ascii=False).replace("</", "<\\/")
    ring = ('<div class="ringwrap"><svg viewBox="0 0 200 200" aria-hidden="true">'
            '<circle class="trk" cx="100" cy="100" r="88"/>'
            '<circle id="arc" class="arc" cx="100" cy="100" r="88"/></svg>'
            '<div class="pct"><b id="pct">Live</b>'
            '<span class="prep">Release window</span></div></div>')
    ssr_cards = _ssr_schedule_cards(status)
    inner = ('<section id="wait" hidden>' + ring + '<p id="wexam" class="sub"></p><div id="wcal" class="wcal"></div></section>'
             + f'<section id="list" class="grid">{ssr_cards}</section>'
             '<section class="card up-info" aria-label="About upcoming exam releases">'
             '<h2>How Target Release Dates Work</h2>'
             '<p>Target release dates listed on this page are based on official examination schedules and working-day release windows published by the '
             'Professional Regulation Commission (PRC). Because checking computer-based and paper test results, deliberating disputed board questions, '
             'and approving official Commission resolutions require thorough quality review, actual release dates occasionally occur a day or two earlier '
             'or slightly later than the posted estimate.</p>'
             '<h2>What Happens on Release Day</h2>'
             '<ul>'
             '<li><strong>Automated Release-Window Tracking:</strong> Within four days of a posted target release date, the countdown window activates automatically so waiting examinees can see real-time release status.</li>'
             '<li><strong>Direct Links to Verified Rosters:</strong> As soon as an official agency announcement is posted and cross-checked, this page adds direct links to the alphabetical List of Passers, Topnotchers, and Performance of Schools.</li>'
             '<li><strong>Multi-Agency Exam Coverage:</strong> You can also track or check announcements across all five supported Philippine portals—<a href="/results/">PRC</a>, '
             '<a href="/results/csc/">CSC</a>, <a href="/results/bar/">Supreme Court Bar &amp; Shari&#39;ah</a>, <a href="/results/dost/">DOST-SEI Scholarships</a>, and <a href="/results/pnpa/">PNPA</a>.</li>'
             '</ul>'
             '<h2>How to Prepare While Waiting</h2>'
             '<p>Keep your Notice of Admission (NOA) or examinee number in a safe place so you can verify your official individual subject ratings through '
             '<a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> (PRC LERIS) or <a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a> (OCSERGS) once announcements drop. '
             'Never click unfamiliar social media links asking for login credentials or fees to view exam results. Before release day arrives, review our '
             '<a href="/guides/prc-leris-initial-registration/">PRC LERIS Registration Guide</a>, '
             '<a href="/guides/prc-oath-taking-guide/">Oath-Taking Guide</a>, '
             '<a href="/guides/how-to-spot-fake-exam-result-links/">Fake Link Safety Guide</a>, and '
             '<a href="/guides/post-exam-timeline-release-to-first-job/">Release-to-First-Job Timeline</a>.</p>'
             '</section>'
             '<script>\n'
             + f'const EXAMS = {exams_json};\n'
             + f'const ST = {st};\n'
             + f'const STATUS_URL = {json.dumps(WATCHER_STATUS_URL)};\n'
             + WINDOW_JS
             + 'let MODE = windowMode(ST);\n'
             + UPCOMING_JS
             + '</script>')
    return shell(head, FOOT, "Upcoming Release – PH Exam Result",
                 "Board exams with their expected PRC release dates, calendar reminders, and release-day verification steps.", "upcoming/",
                 "", "Upcoming Release",
                 "Scheduled Philippine board exams with expected release dates based on official PRC announcements.",
                 inner, RING_CSS,
                 main_page=True)


def home_redirect_script():
    """Kept for backwards compatibility if ever imported; not active on Home."""
    return ("<script>" + WINDOW_JS +
            "(async function(){"
            "if(location.search.indexOf('home')>-1)return;"
            "try{var s=await (await fetch(" + json.dumps(WATCHER_STATUS_URL) + ",{cache:'no-store'})).json();"
            "var m=windowMode({upcoming:adaptList(s)}).m;"
            "if(m==='wait'||m==='fresh')location.replace('/upcoming/');}catch(e){}"
            "})();</script>")
