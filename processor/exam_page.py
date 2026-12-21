"""List page design: A-Z row with search; all names 200 per page with a pager;
one-tap transparent Roll strip PNG preview/save/share beside each name + jump to photo maker;
official-page frame below the names on the first all-names page only.
Follows the site's light/dark mode."""
import html
import json
from pages import SUBNAV_CSS, exam_subnav

E = html.escape
PER_PAGE = 200
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

CSS = """
.ex{max-width:900px;margin:0 auto;color:var(--text)}
.ex h1{font-size:1.4rem;margin:8px 0 6px}
.ex .src{color:var(--mu);font-size:14px;margin:0 0 12px}
.ex .src a{color:var(--g2);font-weight:600}
.ex .tip{color:var(--mu);font-size:13px;margin:6px 0 8px}
.ex .bar{display:flex;align-items:center;gap:8px}
.ex .letters{flex:1;min-width:0;display:flex;gap:5px;overflow-x:auto;padding:4px 2px 8px;scrollbar-width:thin}
.ex .letters a,.ex .letters span{flex:0 0 auto;min-width:30px;height:30px;display:inline-flex;align-items:center;justify-content:center;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--g2);font:600 13px system-ui;text-decoration:none}
.ex .letters a.on{background:var(--g);border-color:var(--g);color:#fff}
.ex .letters span.off{color:var(--line);border-color:var(--line)}
.ex .sbtn{flex:0 0 auto;width:40px;height:40px;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--g);display:flex;align-items:center;justify-content:center;cursor:pointer}
.ex .sbtn[aria-expanded="true"]{background:var(--g);color:#fff;border-color:var(--g)}
.ex .sbtn svg{width:20px;height:20px;fill:currentColor}
.ex .sbox{margin:8px 0}
.ex .sbox[hidden]{display:none}
.ex .sbox input{width:100%;padding:10px;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--text);font:inherit}
.ex .mu{color:var(--mu);font-size:14px}
.ex table{width:100%;border-collapse:collapse}
.ex th,.ex td{padding:9px 6px;border-bottom:1px solid var(--line);text-align:left;font-size:15px;color:var(--text);vertical-align:middle}
.ex th{color:var(--mu);font-weight:600;white-space:nowrap}
.ex th:first-child,.ex td:first-child{width:92px;white-space:nowrap;color:var(--mu)}
.ex th.dlcol,.ex td.dlcol{width:64px;text-align:right;white-space:nowrap;padding-right:4px}
.ex .dlbtn{display:inline-flex;align-items:center;justify-content:center;width:36px;height:32px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--g2);cursor:pointer;padding:0;transition:background-color .15s,border-color .15s,color .15s}
.ex .dlbtn:hover{border-color:#0a7cff;color:#0a7cff;background:rgba(10,124,255,.08)}
.ex .dlbtn:active{transform:scale(.95)}
.ex .dlbtn svg{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.cmod{position:fixed;inset:0;z-index:999;background:rgba(0,0,0,.62);display:flex;align-items:center;justify-content:center;padding:16px}
.cmod[hidden]{display:none}
.cmod__box{width:100%;max-width:560px;background:var(--card);color:var(--text);border:1px solid var(--line);border-radius:16px;padding:18px;box-shadow:0 18px 48px rgba(0,0,0,.35)}
.cmod__hd{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:10px}
.cmod__hd h2{margin:0;font-size:1.08rem}
.cmod__x{width:34px;height:34px;border-radius:8px;border:1px solid var(--line);background:var(--bg);color:var(--text);font-size:20px;line-height:1;cursor:pointer}
.cmod__prev{border:1px solid var(--line);border-radius:10px;padding:10px;background-color:#d8dde3;background-image:linear-gradient(45deg,#c2c9d1 25%,transparent 25%),linear-gradient(-45deg,#c2c9d1 25%,transparent 25%),linear-gradient(45deg,transparent 75%,#c2c9d1 75%),linear-gradient(-45deg,transparent 75%,#c2c9d1 75%);background-size:16px 16px;background-position:0 0,0 8px,8px -8px,-8px 0}
.cmod__prev img{display:block;width:100%;height:auto}
.cmod__tip{font-size:12.5px;color:var(--mu);margin:8px 0 12px;line-height:1.45}
.cmod__btns{display:flex;flex-wrap:wrap;gap:8px}
.cmod__btn{flex:1;min-width:130px;display:inline-flex;align-items:center;justify-content:center;padding:10px 14px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--text);font:600 14px system-ui,-apple-system,sans-serif;text-decoration:none;cursor:pointer;min-height:44px;text-align:center}
.cmod__btn--pri{background:#0a7cff;border-color:#0a7cff;color:#fff}
.cmod__btn[hidden]{display:none}
.pagerwrap{display:flex;justify-content:flex-end;margin:10px 0 14px}
.pager{display:flex;align-items:center;gap:6px;max-width:100%;font:600 13px system-ui}
.pager .edge{flex:0 0 auto;min-width:34px;height:32px;display:inline-flex;align-items:center;justify-content:center;padding:0 8px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--g2);text-decoration:none}
.pager .edge.off{color:var(--line);background:transparent}
.pager .nums{display:flex;gap:6px;overflow-x:auto;max-width:170px;padding:2px;scrollbar-width:thin}
.pager .nums a{flex:0 0 auto;min-width:34px;height:32px;display:inline-flex;align-items:center;justify-content:center;padding:0 8px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--g2);text-decoration:none}
.pager .nums a.on{background:var(--g);border-color:var(--g);color:#fff}
.official{margin:18px 0 8px}
.official .viewer{--page-ratio:1.42;height:calc((min(100vw - 32px, 868px) - 16px) * var(--page-ratio) + 16px);overflow-y:auto;overscroll-behavior:contain;scroll-snap-type:y mandatory;scrollbar-width:none;background:#2b2b2b;border-radius:6px;padding:8px;box-sizing:border-box}
.official .viewer::-webkit-scrollbar{display:none}
.official .pg{scroll-snap-align:start;margin-bottom:8px;background:#fff}
.official .pg:last-child{margin-bottom:0}
.official .pg img{display:block;width:100%;height:auto}
.official .pg.ph{aspect-ratio:1 / var(--page-ratio);display:flex;flex-direction:column;gap:12px;align-items:center;justify-content:center;text-align:center;padding:24px;color:#4f5d6b;font:14px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;border:1px dashed #cfd6de;box-sizing:border-box;background:linear-gradient(110deg,#f7f9fb 30%,#eef2f7 50%,#f7f9fb 70%);background-size:200% 100%;animation:phShimmer 1.8s ease-in-out infinite}
.official .pg.ph .ph-spin{width:32px;height:32px;border-radius:50%;border:3px solid #d7e1ec;border-top-color:#2f6fe0;animation:phSpin .9s linear infinite}
.official .pg.ph strong{font-size:15px;color:#1f2d3d}
@keyframes phSpin{to{transform:rotate(360deg)}}
@keyframes phShimmer{0%{background-position:200% 0}100%{background-position:-200% 0}}
@media (prefers-reduced-motion:reduce){.official .pg.ph,.official .pg.ph .ph-spin{animation:none}}
@media (max-width:600px){.official .viewer{height:calc((100vw - 32px - 16px) * var(--page-ratio) + 16px)}.ex th:first-child,.ex td:first-child{width:64px}.ex th.dlcol,.ex td.dlcol{width:50px}}
"""

SEARCH_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 2a8 8 0 0 1 6.3 12.9l5.4 5.4-1.4 1.4-5.4-5.4A8 8 0 1 1 10 2zm0 2a6 6 0 1 0 0 12 6 6 0 0 0 0-12z"/></svg>'
DL_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 20h14"/></svg>'

SEARCH_JS = """
(function(){
  var sb=document.getElementById("sb"),box=document.getElementById("sbox"),q=document.getElementById("q"),
      tb=document.getElementById("tb"),c=document.getElementById("c"),orig=tb.innerHTML,all=null;
  var mod=document.getElementById("cmod"),modImg=document.getElementById("cmimg"),modX=document.getElementById("cmx");
  var modShare=document.getElementById("cmshare"),modDl=document.getElementById("cmdl"),modPhoto=document.getElementById("cmphoto");
  var curBlob=null,curFname="passer-roll-card.png",curUrl="";
  function esc(v){return String(v==null?"":v).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");}
  function dlCell(seq,name){
    return '<td class="dlcol"><button type="button" class="dlbtn" data-seq="'+esc(seq)+'" data-name="'+esc(name)+'" title="Get transparent card" aria-label="Get transparent card for '+esc(name)+'">' + DL_ICON + '</button></td>';
  }
  function makeCardCanvas(seq,name){
    var m=(typeof CARD_META==="object"&&CARD_META)?CARD_META:{};
    var W=1200,H=380,padX=30,boxW=W-padX*2,inX=padX+42,topY=24,topH=222,gap=32,botH=70;
    var cv=document.createElement("canvas");
    cv.width=W; cv.height=H;
    var ctx=cv.getContext("2d");
    ctx.clearRect(0,0,W,H);
    ctx.fillStyle="#ffffff";
    ctx.fillRect(padX,topY,boxW,topH);
    ctx.fillRect(padX,topY+topH+gap,boxW,botH);

    var MONO='"Courier New",Courier,ui-monospace,SFMono-Regular,Menlo,monospace';
    function fit(txt,maxW,startPx,minPx){
      var sz=startPx;
      while(sz>minPx){
        ctx.font="400 "+sz+"px "+MONO;
        if(ctx.measureText(txt).width<=maxW) break;
        sz-=1;
      }
      return sz;
    }

    ctx.fillStyle="#111111";
    ctx.textAlign="left";
    ctx.textBaseline="alphabetic";

    var maxTxtW=boxW-84;
    var org=String(m.org||"PRC").toUpperCase();
    var examRaw=String(m.exam||"").trim().toUpperCase();
    var head1=(org==="PRC")?"Roll of Successful Examinees in the":("List of Successful Examinees ("+org+")");
    var head2=(org==="PRC")?("LICENSURE EXAMINATION FOR "+examRaw):examRaw;
    var yLine=topY+56;
    ctx.font="400 "+fit(head1,maxTxtW,28,16)+"px "+MONO;
    ctx.fillText(head1,inX,yLine);
    yLine+=34;
    ctx.font="400 "+fit(head2,maxTxtW,28,16)+"px "+MONO;
    ctx.fillText(head2,inX,yLine);
    if(m.held){
      yLine+=34;
      var hLine="Held on "+String(m.held).trim().toUpperCase();
      ctx.font="400 "+fit(hLine,maxTxtW,27,16)+"px "+MONO;
      ctx.fillText(hLine,inX,yLine);
    }
    if(m.released){
      yLine+=34;
      var rLine="Released on "+String(m.released).trim().toUpperCase();
      ctx.font="400 "+fit(rLine,maxTxtW,27,16)+"px "+MONO;
      ctx.fillText(rLine,inX,yLine);
    }

    var seqStr=String(seq==null?"":seq).trim();
    var nameStr=String(name==null?"":name).trim().toUpperCase();
    var nameColX=seqStr?(inX+260):inX;

    ctx.font="400 26px "+MONO;
    if(seqStr){
      ctx.fillText("Seq. No.",inX,topY+topH-22);
      ctx.fillText("N a m e",nameColX,topY+topH-22);
    } else {
      ctx.fillText("N a m e",inX,topY+topH-22);
    }

    var botBase=topY+topH+gap+48;
    if(seqStr){
      ctx.font="400 "+fit(seqStr,220,42,24)+"px "+MONO;
      ctx.fillText(seqStr,inX,botBase);
    }
    var maxNameW=(padX+boxW-42)-nameColX;
    ctx.font="400 "+fit(nameStr,maxNameW,42,20)+"px "+MONO;
    ctx.fillText(nameStr,nameColX,botBase);

    var safeSlug=nameStr.toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"")||"passer";
    return {cv:cv, fname:safeSlug+"-roll-card.png"};
  }
  function openCard(seq,name){
    var m=(typeof CARD_META==="object"&&CARD_META)?CARD_META:{};
    var out=makeCardCanvas(seq,name);
    curFname=out.fname;
    curUrl=out.cv.toDataURL("image/png");
    modImg.src=curUrl;
    modPhoto.href="/tools/share-card/?exam="+encodeURIComponent(m.slug||"")+"&seq="+encodeURIComponent(String(seq||""));
    curBlob=null;
    modShare.hidden=true;
    if(out.cv.toBlob){
      out.cv.toBlob(function(blob){
        if(!blob) return;
        curBlob=blob;
        try{
          var f=new File([blob],curFname,{type:"image/png"});
          if(navigator.canShare && navigator.canShare({files:[f]})){
            modShare.hidden=false;
          }
        }catch(e){}
      },"image/png");
    }
    mod.hidden=false;
  }
  function closeCard(){ mod.hidden=true; }
  modX.addEventListener("click",closeCard);
  mod.addEventListener("click",function(ev){ if(ev.target===mod) closeCard(); });
  modDl.addEventListener("click",function(){
    var a=document.createElement("a");
    a.download=curFname;
    a.href=curUrl;
    document.body.appendChild(a);
    a.click();
    a.remove();
  });
  modShare.addEventListener("click",function(){
    if(!curBlob || !navigator.share) return;
    try{
      var f=new File([curBlob],curFname,{type:"image/png"});
      navigator.share({files:[f],title:"Roll of Successful Examinees Card"}).catch(function(){});
    }catch(e){}
  });
  tb.addEventListener("click",function(ev){
    var btn=ev.target.closest?ev.target.closest(".dlbtn"):null;
    if(!btn) return;
    openCard(btn.getAttribute("data-seq")||"",btn.getAttribute("data-name")||"");
  });
  if(!sb)return;
  sb.addEventListener("click",function(){var o=box.hidden;box.hidden=!o;sb.setAttribute("aria-expanded",String(o));
    if(o){q.focus();}else{q.value="";tb.innerHTML=orig;c.textContent="";}});
  q.addEventListener("input",async function(){
    var s=q.value.trim().toUpperCase();
    if(!s){tb.innerHTML=orig;c.textContent="";return;}
    if(!all){all=(await (await fetch(DATA_URL)).json()).passers;}
    var r=all.filter(function(x){return x[1].split(",")[0].trim().toUpperCase().indexOf(s)===0;}).slice(0,300);
    c.textContent=r.length+" match(es) across the whole list";
    tb.innerHTML=r.map(function(x){return "<tr><td>"+esc(x[0])+"</td><td>"+esc(x[1])+"</td>"+(COLS===4?"<td>"+esc(x[2])+"</td><td>"+esc(x[3])+"</td>":"")+dlCell(x[0],x[1])+"</tr>";}).join("");
  });
})();
(function(){
  var v=document.querySelector(".official .viewer"),im=v&&v.querySelector(".pg img");
  if(!v||!im)return;
  var fit=function(){
    if(!im.naturalWidth||!im.naturalHeight)return;
    var cs=getComputedStyle(v),pad=parseFloat(cs.paddingTop)+parseFloat(cs.paddingBottom);
    v.style.height=Math.round(im.getBoundingClientRect().height+pad)+"px";
  };
  if(im.complete)fit();else im.addEventListener("load",fit);
  window.addEventListener("resize",fit);
})();
"""


def _dl_btn(seq, name):
    s = E(str(seq), quote=True)
    n = E(str(name), quote=True)
    return (f'<td class="dlcol"><button type="button" class="dlbtn" '
            f'data-seq="{s}" data-name="{n}" '
            f'title="Get transparent card" '
            f'aria-label="Get transparent card for {n}">{DL_SVG}</button></td>')


def letter_of(name):
    k = name.split(",")[0].strip()[:1].upper()
    if k == "Ñ":
        k = "N"
    return k if k in LETTERS else "#"


def page_path(slug, letter, n):
    """/slug/ and /slug/2/ for all names; /slug/a/ and /slug/a/2/ for one letter."""
    base = f"/{slug}/" + (f"{letter.lower()}/" if letter else "")
    return base if n == 1 else f"{base}{n}/"


def page_count(rows):
    return max(1, -(-len(rows) // PER_PAGE))


def letter_row(slug, rows, active=None):
    present = {letter_of(r[1]) for r in rows}
    out = []
    for L in LETTERS:
        if L in present:
            cls = ' class="on"' if L == active else ""
            out.append(f'<a href="{page_path(slug, L, 1)}"{cls}>{L}</a>')
        else:
            out.append(f'<span class="off">{L}</span>')
    return '<nav class="letters" aria-label="Letters">' + "".join(out) + "</nav>"


def pager(slug, letter, n, total):
    """Back and Next stay fixed at the ends. Only the page numbers scroll sideways between them.
    Hidden when there is only one page (200 names or fewer)."""
    if total <= 1:
        return ""
    back = (f'<a class="edge" href="{page_path(slug, letter, n - 1)}" aria-label="Previous page">‹ Back</a>'
            if n > 1 else '<span class="edge off" aria-hidden="true">‹ Back</span>')
    nxt = (f'<a class="edge" href="{page_path(slug, letter, n + 1)}" aria-label="Next page">Next ›</a>'
           if n < total else '<span class="edge off" aria-hidden="true">Next ›</span>')
    nums = "".join(
        f'<a href="{page_path(slug, letter, i)}"' + (' class="on"' if i == n else "") + f'>{i}</a>'
        for i in range(1, total + 1))
    return ('<div class="pagerwrap"><nav class="pager" aria-label="Name pages">'
            f'{back}<div class="nums">{nums}</div>{nxt}</nav></div>')


def name_table(part, has_loc=False):
    if has_loc:
        return "".join(
            f"<tr><td>{r[0]}</td><td>{E(r[1])}</td><td>{E(r[2] if len(r) > 2 else '')}</td><td>{E(r[3] if len(r) > 3 else '')}</td>{_dl_btn(r[0], r[1])}</tr>"
            for r in part)
    return "".join(f"<tr><td>{r[0]}</td><td>{E(r[1])}</td>{_dl_btn(r[0], r[1])}</tr>" for r in part)


def official_frame(scans, org="PRC", archived=False):
    """Frame of official page screenshots. Shown on the first all-names page only.
    Shows a calm archive note once scans age past scan_retention_days."""
    org_lbl = E(org or "PRC")
    if scans:
        pages = "".join(
            f'<div class="pg"><img src="{E(u)}" alt="Official {org_lbl} roll, page {i} of {len(scans)}" '
            f'loading="lazy" decoding="async"></div>'
            for i, u in enumerate(scans, 1))
    elif archived:
        return (f'<section class="official" aria-label="Official {org_lbl} archive notice">'
                f'<p class="mu">Official page image scans are archived after the image retention window to keep this site fast. '
                f'All searchable text names remain available above.</p></section>')
    else:
        pages = (f'<div class="pg ph" role="status" aria-live="polite">'
                 '<span class="ph-spin" aria-hidden="true"></span>'
                 f'<strong>Loading official {org_lbl} PDF pages&hellip;</strong>'
                 '<span>Page images are added automatically after each release. You can search and browse all names above right now.</span>'
                 '</div>')
    return (f'<section class="official" aria-label="Official {org_lbl} pages">'
            f'<div class="viewer">{pages}</div>'
            f'<p class="mu">Screenshots of the official {org_lbl} roll. Source: Official {org_lbl} announcement.</p>'
            "</section>")


def page_html(head, FOOT, m, rows, letter, vrows, n, frame=""):
    """One page. letter=None means all names; vrows are the names shown on this view."""
    slug, exam = m["slug"], m["exam"]
    org = m.get("source_org") or "PRC"
    is_csc = org == "CSC"
    total = page_count(vrows)
    part = vrows[(n - 1) * PER_PAGE: n * PER_PAGE]
    has_loc = any(len(r) >= 4 for r in rows)
    title = f'{exam} Results: {m["month"]} {m["year"]} List of Passers'
    if letter:
        title += f" · Names starting with {letter}"
    if n > 1:
        title += f" (page {n})"
    held_val = m.get("held_on") or f'{m["month"]} {m["year"]}'
    rel_val = m.get("published_on") or ""
    card_meta = {"slug": slug, "org": org, "exam": exam, "held": held_val, "released": rel_val}
    card_meta_js = json.dumps(card_meta).replace("</", "<\\/")
    dl_icon_js = json.dumps(DL_SVG).replace("</", "<\\/")
    search_btn = ('<button class="sbtn" id="sb" type="button" aria-expanded="false" aria-label="Search names">'
                  + SEARCH_SVG + "</button>")
    search_box = ('<section class="sbox" id="sbox" hidden>'
                  '<input id="q" type="search" placeholder="Type a passer\'s surname…" autocomplete="off">'
                  '<p class="mu" id="c"></p></section>')
    modal_html = (
        '<div id="cmod" class="cmod" hidden role="dialog" aria-modal="true" aria-labelledby="cmt">'
        '<div class="cmod__box">'
        '<div class="cmod__hd"><h2 id="cmt">Transparent Roll Card</h2>'
        '<button type="button" class="cmod__x" id="cmx" aria-label="Close">&times;</button></div>'
        '<div class="cmod__prev"><img id="cmimg" alt="Transparent Roll of Successful Examinees strip"></div>'
        '<p class="cmod__tip"><strong>Tip for iPhone/iPad:</strong> Tap <em>Save to Photos / Share</em> (then choose <em>Save Image</em>), or press &amp; hold the image above and tap <em>Save to Photos</em>. Background outside the white strips is transparent.</p>'
        '<div class="cmod__btns">'
        '<button type="button" class="cmod__btn cmod__btn--pri" id="cmshare" hidden>Save to Photos / Share</button>'
        '<button type="button" class="cmod__btn" id="cmdl">Download PNG</button>'
        '<a class="cmod__btn" id="cmphoto" href="/tools/share-card/">Add My Photo (MyDay / FB)</a>'
        '</div></div></div>'
    )
    body = (
        f'<style>{CSS}{SUBNAV_CSS}</style>'
        '<div class="ex">'
        + (f'{exam_subnav(slug, "passers")}' if not is_csc else "")
        + f'<h1>{E(title)}</h1>'
        + f'<p class="src">Source: <a href="{E(m["source"])}" rel="nofollow">Official {E(org)} announcement</a></p>'
        + '<p class="tip">Tip: Tap the download icon beside any name to save a transparent PNG strip or add your own photo for MyDay / FB.</p>'
        + f'<div class="bar">{letter_row(slug, rows, letter)}{search_btn}</div>'
        + f'{search_box}'
        + '<section style="overflow-x:auto"><table><thead><tr><th>Seq. No.</th><th>Name</th>'
        + ("<th>Region</th><th>Testing Center</th>" if has_loc else "")
        + '<th class="dlcol">Card</th>'
        + '</tr></thead>'
        + f'<tbody id="tb">{name_table(part, has_loc)}</tbody></table></section>'
        + f'{pager(slug, letter, n, total)}'
        + f'{frame}'
        + modal_html
        + f'<script>var DATA_URL="/data/{slug}.json",COLS={4 if has_loc else 2},CARD_META={card_meta_js},DL_ICON={dl_icon_js};{SEARCH_JS}</script>'
        '</div>'
    )
    path = page_path(slug, letter, n).strip("/") + "/"
    return head(title, f'Official list of passers: {exam}, {m["month"]} {m["year"]}.', path) + body + FOOT


def write_list_pages(write, head, FOOT, m, rows, scans=None):
    """Writes every page of one list (all names, then each letter that has names).
    Returns the site paths, for the sitemap."""
    urls = []
    views = [(None, rows)] + [(L, [r for r in rows if letter_of(r[1]) == L]) for L in LETTERS]
    for letter, vrows in views:
        if letter and not vrows:
            continue
        for n in range(1, page_count(vrows) + 1):
            frame = official_frame(scans, m.get("source_org") or "PRC", archived=bool(m.get("scans_archived"))) if (letter is None and n == 1) else ""
            p = page_path(m["slug"], letter, n)
            write(p.lstrip("/") + "index.html", page_html(head, FOOT, m, rows, letter, vrows, n, frame))
            urls.append(p)
    return urls
