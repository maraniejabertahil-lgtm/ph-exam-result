"""Alphabetical exam list pages (/december-2026-physical-therapists/, /a/, /2/, ...).
Includes real cropped official PDF screenshot modal (from scans/<slug>/crop_index.json),
interactive surname search, official document viewer, and rich editorial release briefing.
Alphabetical and paginated slices (/a/, /2/) use noindex, follow to keep canonical crawl quality clean."""
import html
import json
from pathlib import Path
from pages import SUBNAV_CSS, exam_subnav
import editorial

E = html.escape
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
PER_PAGE = 200

CSS = """
.ex{max-width:900px;margin:0 auto}
.ex h1{font-size:1.38rem;margin:6px 0 4px;line-height:1.28}
.ex .src{font-size:13px;color:var(--mu);margin:0 0 8px}
.ex .tip{font-size:13px;color:var(--g2);margin:0 0 12px;font-weight:500}
.ex .bar{display:flex;align-items:center;gap:8px;margin:4px 0 8px}
.ex .letters{flex:1;min-width:0;display:flex;flex-wrap:nowrap;overflow-x:auto;gap:5px;padding:4px 2px 8px;scrollbar-width:thin}
.ex .letters a,.ex .letters span{flex:0 0 auto;min-width:30px;height:30px;display:inline-flex;align-items:center;justify-content:center;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--g2);font:600 13px system-ui;text-decoration:none}
.ex .letters a.on{background:var(--g);border-color:var(--g);color:#fff}
.ex .letters span.off{color:var(--line);border-color:var(--line)}
.ex .sbtn{flex:0 0 auto;width:40px;height:40px;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--g);display:flex;align-items:center;justify-content:center;cursor:pointer}
.ex .sbtn[aria-expanded="true"]{background:var(--g);color:#fff;border-color:var(--g)}
.ex .sbtn svg{width:20px;height:20px;fill:currentColor}
.ex .sbox{margin:8px 0}
.ex .sbox[hidden]{display:none}
.ex .sbox input{width:100%;min-height:46px;padding:10px 12px;border:1px solid var(--line);border-radius:12px;background:#fff;color:var(--text);font:inherit;font-size:16px}
.ex .mu{color:var(--mu);font-size:14px}
.ex table{width:100%;border-collapse:collapse}
.ex th,.ex td{padding:9px 6px;border-bottom:1px solid var(--line);text-align:left;font-size:15px;color:var(--text);vertical-align:middle}
.ex th{color:var(--mu);font-weight:600;white-space:nowrap}
.ex th:first-child,.ex td:first-child{width:92px;white-space:nowrap;color:var(--mu)}
.ex th.dlcol,.ex td.dlcol{width:64px;text-align:right;white-space:nowrap;padding-right:4px}
.ex .dlbtn{display:inline-flex;align-items:center;justify-content:center;width:36px;height:32px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--g2);cursor:pointer;padding:0;transition:background-color .15s,border-color .15s,color .15s}
.ex .dlbtn:hover{border-color:var(--pri,#02344d);color:var(--pri,#02344d);background:rgba(2,52,77,.08)}
.ex .dlbtn:active{transform:scale(.95)}
.ex .dlbtn svg{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.ex-stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:12px 0 14px}
.ex-stat{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:11px 12px}
.ex-stat b{display:block;font-size:1.12rem;color:var(--text);line-height:1.2}
.ex-stat span{display:block;font-size:12px;color:var(--mu);margin-top:2px}
.ex-brief{background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:22px;padding:18px 20px;margin:14px 0 16px;line-height:1.68;box-shadow:var(--shadow-sm)}
.ex-brief h2{font-size:1.08rem;margin:0 0 8px;color:var(--text)}
.ex-brief h3{font-size:.98rem;margin:14px 0 6px;color:var(--text)}
.ex-brief p,.ex-brief li{font-size:14.5px;color:var(--mu);margin:0 0 8px}
.ex-brief p:last-child,.ex-brief ul:last-child{margin-bottom:0}
.ex-brief ul{margin:0 0 10px;padding-left:20px}
.ex-brief a{color:var(--pri,#02344d);font-weight:600}
.ex-subnote{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 14px;margin:10px 0 12px;font-size:13.5px;color:var(--mu);line-height:1.55}
.ex-subnote a{color:var(--pri,#02344d);font-weight:600}
.cmod{position:fixed;inset:0;z-index:999;background:rgba(0,0,0,.62);display:flex;align-items:center;justify-content:center;padding:16px}
.cmod[hidden]{display:none}
.cmod__box{width:100%;max-width:580px;background:var(--card);color:var(--text);border:1px solid var(--line);border-radius:16px;padding:18px;box-shadow:0 18px 48px rgba(0,0,0,.35)}
.cmod__hd{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:10px}
.cmod__hd h2{margin:0;font-size:1.08rem}
.cmod__x{width:34px;height:34px;border-radius:8px;border:1px solid var(--line);background:var(--bg);color:var(--text);font-size:20px;line-height:1;cursor:pointer}
.cmod__prev{border:1px solid var(--line);border-radius:10px;padding:10px;background-color:#d8dde3;background-image:linear-gradient(45deg,#c2c9d1 25%,transparent 25%),linear-gradient(-45deg,#c2c9d1 25%,transparent 25%),linear-gradient(45deg,transparent 75%,#c2c9d1 75%),linear-gradient(-45deg,transparent 75%,#c2c9d1 75%);background-size:16px 16px;background-position:0 0,0 8px,8px -8px,-8px 0;min-height:92px;display:flex;align-items:center;justify-content:center}
.cmod__prev[hidden]{display:none}
.cmod__prev img{display:block;width:100%;height:auto}
.cmod__msg{font-size:13.5px;color:var(--mu);margin:8px 0 10px;line-height:1.5;padding:12px;border:1px dashed var(--line);border-radius:10px;background:var(--bg)}
.cmod__msg[hidden]{display:none}
.cmod__meta{font-size:12.5px;color:var(--g2);font-weight:600;margin:8px 0 4px}
.cmod__meta[hidden]{display:none}
.cmod__tip{font-size:12.5px;color:var(--mu);margin:4px 0 12px;line-height:1.45}
.cmod__tip[hidden]{display:none}
.cmod__btns{display:flex;flex-wrap:wrap;gap:8px}
.cmod__btn{flex:1;min-width:130px;display:inline-flex;align-items:center;justify-content:center;padding:10px 14px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--text);font:600 14px system-ui,-apple-system,sans-serif;text-decoration:none;cursor:pointer;min-height:44px;text-align:center}
.cmod__btn--pri{background:linear-gradient(135deg,#091936,#02344d);border-color:#091936;color:#fff}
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
.official .pg.ph .ph-spin{width:32px;height:32px;border-radius:50%;border:3px solid #d7e1ec;border-top-color:var(--pri,#02344d);animation:phSpin .9s linear infinite}
.official .pg.ph strong{font-size:15px;color:#1f2d3d}
@keyframes phSpin{to{transform:rotate(360deg)}}
@keyframes phShimmer{0%{background-position:200% 0}100%{background-position:-200% 0}}
@media (prefers-reduced-motion:reduce){.official .pg.ph,.official .pg.ph .ph-spin{animation:none}}
@media (max-width:600px){.official .viewer{height:calc((100vw - 32px - 16px) * var(--page-ratio) + 16px)}.ex th:first-child,.ex td:first-child{width:64px}.ex th.dlcol,.ex td.dlcol{width:50px}.ex-stats{grid-template-columns:1fr}}
.exam-briefing{margin:24px 0 18px;padding:20px 22px;background:#fff;border:1px solid #d9e2ec;border-radius:10px}
.exam-briefing h2{font-size:1.18rem;margin:20px 0 8px;color:var(--text,#102a43)}
.exam-briefing h3{font-size:1rem;margin:14px 0 6px;color:var(--text,#102a43)}
.exam-briefing p,.exam-briefing li{font-size:14.5px;line-height:1.62;color:var(--mu,#334e68);margin:0 0 8px}
.exam-briefing ul,.exam-briefing ol{margin:0 0 12px;padding-left:20px}
.exam-briefing a{color:var(--pri,#02344d);font-weight:600}
.ed-byline{font-size:13px!important;color:#526477!important;border-bottom:1px solid #e6ecf2;padding-bottom:10px;margin-bottom:14px!important}
.ed-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:12px 0 16px}
.ed-stat{background:#f7f9fc;border:1px solid #d9e2ec;border-radius:8px;padding:10px 12px;display:flex;flex-direction:column;gap:3px}
.ed-stat__label{font-size:11.5px;text-transform:uppercase;letter-spacing:.03em;color:#526477}
.ed-stat__val{font-size:1.05rem;color:#102a43}
.ed-table-wrap{overflow-x:auto;margin:10px 0 14px}
.ed-table{width:100%;border-collapse:collapse;font-size:14px}
.ed-table th,.ed-table td{padding:8px 10px;border:1px solid #d9e2ec;text-align:left;vertical-align:top}
.ed-table th{background:#f0f4f8;color:#102a43;font-weight:700}
.ed-table tr.is-current td{background:#eef6fb;font-weight:600}
.ed-faq{border:1px solid #d9e2ec;border-radius:8px;padding:10px 12px;margin:0 0 8px;background:#fafcff}
.ed-faq summary{cursor:pointer;font-weight:600;color:#102a43;font-size:14.5px}
.ed-faq p{margin:8px 0 0}
.ed-note{margin-top:16px!important;padding-top:10px;border-top:1px solid #e6ecf2;font-size:13px!important;color:#526477!important}
@media (max-width:600px){.ed-stats{grid-template-columns:repeat(2,minmax(0,1fr))}.exam-briefing{padding:16px 14px}}
"""

SEARCH_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 2a8 8 0 0 1 6.3 12.9l5.4 5.4-1.4 1.4-5.4-5.4A8 8 0 1 1 10 2zm0 2a6 6 0 1 0 0 12 6 6 0 0 0 0-12z"/></svg>'
DL_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 20h14"/></svg>'

SEARCH_JS = """
(function(){
  var sb=document.getElementById("sb"),box=document.getElementById("sbox"),q=document.getElementById("q"),
      tb=document.getElementById("tb"),c=document.getElementById("c"),orig=tb.innerHTML,all=null;
  var HAS_CROP=!!(typeof CARD_META==="object"&&CARD_META&&CARD_META.has_crop);
  var mod=document.getElementById("cmod"),modPrev=document.getElementById("cmprev"),modImg=document.getElementById("cmimg"),modX=document.getElementById("cmx");
  var modMsg=document.getElementById("cmmsg"),modMeta=document.getElementById("cmmeta"),modTip=document.getElementById("cmtip");
  var modShare=document.getElementById("cmshare"),modDl=document.getElementById("cmdl"),modPhoto=document.getElementById("cmphoto"),modJump=document.getElementById("cmjump");
  var curBlob=null,curFname="official-passer-crop.png",curUrl="",cropLoaded=false,cropIdx=null,imgCache={};

  function esc(v){return String(v==null?"":v).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");}
  function dlCell(seq,name){
    return '<td class="dlcol"><button type="button" class="dlbtn" data-seq="'+esc(seq)+'" data-name="'+esc(name)+'" title="Crop official screenshot" aria-label="Crop official screenshot for '+esc(name)+'">' + DL_ICON + '</button></td>';
  }
  async function getCropIndex(){
    if(cropLoaded) return cropIdx;
    cropLoaded=true;
    var m=(typeof CARD_META==="object"&&CARD_META)?CARD_META:{};
    if(!m.slug) return null;
    try{
      var r=await fetch("/scans/"+encodeURIComponent(m.slug)+"/crop_index.json");
      if(r.ok) cropIdx=await r.json();
    }catch(e){ cropIdx=null; }
    return cropIdx;
  }
  function loadScanImg(url){
    if(imgCache[url]) return Promise.resolve(imgCache[url]);
    return new Promise(function(resolve,reject){
      var im=new Image();
      im.onload=function(){ imgCache[url]=im; resolve(im); };
      im.onerror=function(){ reject(new Error("img")); };
      im.src=url;
    });
  }
  function cropOfficialStrip(im,hdrRect,rowRect,nameStr){
    var W=im.naturalWidth, H=im.naturalHeight;
    var hx=Math.round(hdrRect[0]*W), hy=Math.round(hdrRect[1]*H), hw=Math.round((hdrRect[2]-hdrRect[0])*W), hh=Math.round((hdrRect[3]-hdrRect[1])*H);
    var rx=Math.round(rowRect[1]*W), ry=Math.round(rowRect[2]*H), rw=Math.round((rowRect[3]-rowRect[1])*W), rh=Math.round((rowRect[4]-rowRect[2])*H);
    var outW=Math.max(hw,rw), gap=Math.round(outW*0.028);
    var cv=document.createElement("canvas");
    cv.width=outW; cv.height=hh+gap+rh;
    var ctx=cv.getContext("2d");
    ctx.clearRect(0,0,cv.width,cv.height);
    ctx.drawImage(im,hx,hy,hw,hh,0,0,hw,hh);
    ctx.drawImage(im,rx,ry,rw,rh,0,hh+gap,rw,rh);
    var slug=String(nameStr||"").toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"")||"passer";
    return {cv:cv,fname:slug+"-official-crop.png"};
  }
  function resetModal(){
    curBlob=null; curUrl="";
    modPrev.hidden=true; modMeta.hidden=true; modTip.hidden=true;
    modMsg.hidden=false; modMsg.textContent="Loading real official page screenshot…";
    modShare.hidden=true; modDl.hidden=true; modPhoto.hidden=true; modJump.hidden=true;
  }
  async function openCard(seq,name){
    var m=(typeof CARD_META==="object"&&CARD_META)?CARD_META:{};
    resetModal();
    mod.hidden=false;
    var idx=await getCropIndex();
    var seqKey=String(seq==null?"":seq).trim();
    var rowRect=(idx && idx.rows && idx.rows[seqKey])?idx.rows[seqKey]:null;
    if(!idx || !rowRect){
      modMsg.textContent="Real cropped screenshot from the official "+String(m.org||"PRC")+" PDF isn't indexed for this release yet. No fake card is generated — view the official pages below.";
      if(m.has_scans){ modJump.hidden=false; modJump.href="/"+encodeURIComponent(m.slug)+"/#official-frame"; }
      return;
    }
    var pageNum=rowRect[0];
    var pageUrl=(idx.pages && idx.pages[pageNum-1])?idx.pages[pageNum-1]:"";
    var hdrRect=(idx.hdrs && (idx.hdrs[String(pageNum)] || idx.hdrs["1"]))? (idx.hdrs[String(pageNum)] || idx.hdrs["1"]) : null;
    if(!pageUrl || !hdrRect){
      modMsg.textContent="Official page image for page "+pageNum+" is not available yet.";
      if(m.has_scans){ modJump.hidden=false; modJump.href="/"+encodeURIComponent(m.slug)+"/#official-frame"; }
      return;
    }
    try{
      var im=await loadScanImg(pageUrl);
      var out=cropOfficialStrip(im,hdrRect,rowRect,name);
      curFname=out.fname;
      curUrl=out.cv.toDataURL("image/png");
      modImg.src=curUrl;
      modMsg.hidden=true;
      modPrev.hidden=false;
      modMeta.hidden=false;
      modMeta.textContent="Cropped directly from official "+String(m.org||"PRC")+" PDF — Page "+pageNum+" of "+idx.total+" (watermark intact)";
      modTip.hidden=false;
      modDl.hidden=false;
      modPhoto.hidden=false;
      modPhoto.href="/tools/share-card/?exam="+encodeURIComponent(m.slug||"")+"&seq="+encodeURIComponent(seqKey);
      if(out.cv.toBlob){
        out.cv.toBlob(function(blob){
          if(!blob) return;
          curBlob=blob;
          try{
            var f=new File([blob],curFname,{type:"image/png"});
            if(navigator.canShare && navigator.canShare({files:[f]})) modShare.hidden=false;
          }catch(e){}
        },"image/png");
      }
    }catch(e){
      modMsg.textContent="Could not load official page "+pageNum+". Please try again.";
    }
  }
  function closeCard(){ if(mod) mod.hidden=true; }
  if(mod && modX){
    modX.addEventListener("click",closeCard);
    mod.addEventListener("click",function(ev){ if(ev.target===mod) closeCard(); });
    modDl.addEventListener("click",function(){
      if(!curUrl) return;
      var a=document.createElement("a");
      a.download=curFname;
      a.href=curUrl;
      document.body.appendChild(a); a.click(); a.remove();
    });
    modShare.addEventListener("click",function(){
      if(!curBlob || !navigator.share) return;
      try{
        var f=new File([curBlob],curFname,{type:"image/png"});
        navigator.share({files:[f],title:"Official List of Passers Screenshot"}).catch(function(){});
      }catch(e){}
    });
    tb.addEventListener("click",function(ev){
      var btn=ev.target.closest?ev.target.closest(".dlbtn"):null;
      if(!btn) return;
      openCard(btn.getAttribute("data-seq")||"",btn.getAttribute("data-name")||"");
    });
  }
  if(!sb)return;
  sb.addEventListener("click",function(){var o=box.hidden;box.hidden=!o;sb.setAttribute("aria-expanded",String(o));
    if(o){q.focus();}else{q.value="";tb.innerHTML=orig;c.textContent="";}});
  q.addEventListener("input",async function(){
    var s=q.value.trim().toUpperCase();
    if(!s){tb.innerHTML=orig;c.textContent="";return;}
    if(!all){all=(await (await fetch(DATA_URL)).json()).passers;}
    var r=all.filter(function(x){return x[1].split(",")[0].trim().toUpperCase().indexOf(s)===0;}).slice(0,300);
    c.textContent=r.length+" match(es) across the whole list";
    tb.innerHTML=r.map(function(x){return "<tr><td>"+esc(x[0])+"</td><td>"+esc(x[1])+"</td>"+(COLS===4?"<td>"+esc(x[2])+"</td><td>"+esc(x[3])+"</td>":"")+(HAS_CROP?dlCell(x[0],x[1]):"")+"</tr>";}).join("");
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
            f'title="Crop official screenshot" '
            f'aria-label="Crop official screenshot for {n}">{DL_SVG}</button></td>')


def letter_of(name):
    k = name.split(",")[0].strip()[:1].upper()
    if k == "Ñ":
        k = "N"
    return k if k in LETTERS else "#"


def page_count(vrows):
    return max(1, (len(vrows) + PER_PAGE - 1) // PER_PAGE)


def page_path(slug, letter=None, n=1):
    base = f"/{slug}/" + (f"{letter.lower()}/" if letter else "")
    return base if n == 1 else f"{base}{n}/"


def letter_row(slug, rows, active=None):
    have = {letter_of(r[1]) for r in rows}
    out = [f'<a href="/{slug}/"' + (' class="on"' if active is None else "") + '>All</a>']
    for L in LETTERS:
        if L in have:
            out.append(f'<a href="/{slug}/{L.lower()}/"' + (' class="on"' if L == active else "") + f'>{L}</a>')
        else:
            out.append(f'<span class="off" aria-hidden="true">{L}</span>')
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


def name_table(part, has_loc=False, has_crop=False):
    if has_loc:
        return "".join(
            f"<tr><td>{r[0]}</td><td>{E(r[1])}</td><td>{E(r[2] if len(r) > 2 else '')}</td><td>{E(r[3] if len(r) > 3 else '')}</td>{_dl_btn(r[0], r[1]) if has_crop else ''}</tr>"
            for r in part)
    return "".join(f"<tr><td>{r[0]}</td><td>{E(r[1])}</td>{_dl_btn(r[0], r[1]) if has_crop else ''}</tr>" for r in part)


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
        return (f'<section class="official" id="official-frame" aria-label="Official {org_lbl} archive notice">'
                f'<p class="mu">Official page image scans are archived after the image retention window to keep this site fast. '
                f'All searchable text names remain available above.</p></section>')
    else:
        return ""
    return (f'<section class="official" id="official-frame" aria-label="Official {org_lbl} pages">'
            f'<div class="viewer">{pages}</div>'
            f'<p class="mu">Screenshots of the official {org_lbl} roll. Source: Official {org_lbl} announcement.</p>'
            "</section>")


def _agency_label(org):
    return {
        "PRC": "Professional Regulation Commission (PRC)",
        "CSC": "Civil Service Commission (CSC)",
        "SC-BAR": "Supreme Court of the Philippines (Office of the Bar Confidant)",
        "DOST": "DOST – Science Education Institute (DOST-SEI)",
        "PNPA": "Philippine National Police Academy (PNPA)",
    }.get(org, f"{org} Official Portal")


def _agency_verify_link(org):
    if org == "CSC":
        return '<a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph (OCSERGS)</a>'
    if org == "SC-BAR":
        return '<a href="https://sc.judiciary.gov.ph/" rel="noopener" target="_blank">sc.judiciary.gov.ph</a>'
    if org == "DOST":
        return '<a href="https://sei.dost.gov.ph/" rel="noopener" target="_blank">sei.dost.gov.ph</a>'
    if org == "PNPA":
        return '<a href="https://www.pnpa.edu.ph/" rel="noopener" target="_blank">pnpa.edu.ph</a>'
    return '<a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph (PRC LERIS)</a>'


def _exam_facts_html(m):
    """Render Official Exam Details from watcher-extracted meta fields (empty on older exams)."""
    items = []
    centers = [str(c).strip() for c in (m.get("testing_centers") or []) if str(c).strip()]
    if centers:
        items.append(f'<li><strong>Testing Centers:</strong> {E(", ".join(centers))}</li>')
    exam_dates = str(m.get("exam_dates") or "").strip()
    if exam_dates:
        items.append(f'<li><strong>Exam Dates:</strong> {E(exam_dates)}</li>')
    bm = m.get("board_members")
    if isinstance(bm, dict):
        parts = []
        chair = str(bm.get("chair") or "").strip()
        members = [str(x).strip() for x in (bm.get("members") or []) if str(x).strip()]
        if chair:
            parts.append(f"{E(chair)} (Chair)")
        if members:
            parts.append(E(", ".join(members)) + (" (Members)" if len(members) > 1 else " (Member)"))
        raw = str(bm.get("raw") or "").strip()
        board_txt = "; ".join(parts) if parts else E(raw)
        if board_txt:
            items.append(f'<li><strong>Board of Examiners:</strong> {board_txt}</li>')
    reg_txt = str(m.get("registration_start_text") or m.get("registration_start") or "").strip()
    if reg_txt:
        items.append(f'<li><strong>Online Registration Opens:</strong> {E(reg_txt)}</li>')
    pdf_url = str(m.get("program_pdf_url") or "").strip()
    if pdf_url.startswith(("https://", "http://")):
        items.append(f'<li><strong>Official Exam Program:</strong> <a href="{E(pdf_url)}" rel="nofollow noopener" target="_blank">Download PRC Program (PDF)</a></li>')
    if not items:
        return ""
    return '<h3>Official Exam Details</h3><ul>' + "".join(items) + '</ul>'


def _main_briefing(m, rows, has_crop=False, all_exams=None):
    slug = m["slug"]
    exam = m["exam"]
    month = m["month"]
    year = m["year"]
    org = m.get("source_org") or "PRC"
    agency_full = _agency_label(org)
    verify_link = _agency_verify_link(org)
    passed = m.get("passed") or len(rows)
    examinees = m.get("examinees")
    has_rate = bool(passed and examinees)
    rate_str = f"{(passed / examinees * 100):.2f}%" if has_rate else "Verified Roster"

    stat_cards = (
        '<div class="ex-stats" aria-label="Examination statistics">'
        f'<div class="ex-stat"><b>{passed:,}</b><span>Successful Examinees Listed</span></div>'
        + (f'<div class="ex-stat"><b>{examinees:,}</b><span>Total Examinees</span></div>'
           if examinees else f'<div class="ex-stat"><b>{E(month)} {E(str(year))}</b><span>Examination Period</span></div>')
        + f'<div class="ex-stat"><b>{E(rate_str)}</b><span>{"National Passing Rate" if has_rate else "Official Release Status"}</span></div>'
        + '</div>'
    )

    rel_title = m.get("title") or f"{month} {year} {exam} Examination Results"
    if has_rate:
        summary_p = (
            f'According to the official announcement issued by the {E(agency_full)}, '
            f'<strong>{passed:,}</strong> out of <strong>{examinees:,}</strong> examinees passed the '
            f'<strong>{E(month)} {E(str(year))} {E(exam)}</strong> examination, recording a national passing rate of '
            f'<strong>{rate_str}</strong>. Reference announcement: <em>{E(rel_title)}</em>.'
        )
    else:
        summary_p = (
            f'This verified alphabetical directory lists <strong>{passed:,}</strong> successful examinees for the '
            f'<strong>{E(month)} {E(str(year))} {E(exam)}</strong> announced by the {E(agency_full)}. '
            f'Reference announcement: <em>{E(rel_title)}</em>.'
        )

    sub_links = []
    if m.get("topnotchers") or m.get("topnotchers_scans"):
        sub_links.append(f'<a href="/results/{E(slug)}/topnotchers/">Topnotchers list</a>')
    if m.get("schools") or m.get("schools_scans"):
        sub_links.append(f'<a href="/results/{E(slug)}/schools/">Performance of Schools</a>')
    sub_links.append(f'<a href="/results/{E(slug)}/">Full Release Hub</a>')

    if org == "CSC":
        steps = (
            '<li><strong>Verify Individual Rating via OCSERGS:</strong> Visit ' + verify_link + ' with your Examinee Number and test date details to download your individual rating breakdown.</li>'
            '<li><strong>Claim Certificate of Eligibility (CoE):</strong> Watch your CSC Regional Office advisory on appointment slots and valid ID requirements. See our <a href="/guides/csc-exam-guide/">CSC Exam &amp; OCSERGS Guide</a>.</li>'
        )
    elif org == "SC-BAR":
        steps = (
            '<li><strong>Wait for Official Clearance &amp; Oath Notices:</strong> Monitor Supreme Court Bar Bulletins on ' + verify_link + ' for clearance deadlines and Signing of the Roll of Attorneys instructions.</li>'
            '<li><strong>Read Next Steps:</strong> Review our <a href="/guides/bar-and-shariah-exam-guide/">Bar &amp; Shari&#39;ah Exam Guide</a> for official post-release advisories.</li>'
        )
    else:
        steps = (
            f'<li><strong>Schedule PRC LERIS Initial Registration:</strong> New {E(exam)} passers should confirm when online appointment slots open at {verify_link}. Read our step-by-step <a href="/guides/prc-leris-initial-registration/">PRC LERIS Registration Guide</a>.</li>'
            '<li><strong>Confirm Oath-Taking Schedule:</strong> Prepare formal attire and check whether your board offers face-to-face or e-OATH sessions in our <a href="/guides/prc-oath-taking-guide/">PRC Oath-Taking Guide</a>.</li>'
            '<li><strong>Verify Individual Subject Grades &amp; Post-Exam Path:</strong> Individual subject ratings are accessible exclusively via PRC LERIS using your Notice of Admission (NOA). Check our <a href="/guides/how-to-read-prc-rating-sheet/">PRC Rating Sheet Guide</a> and <a href="/guides/post-exam-timeline-release-to-first-job/">Release-to-First-Job Timeline</a>.</li>'
            '<li><strong>Planning a Retake?</strong> Read <a href="/guides/licensure-first-timer-vs-repeater-strategy/">First-Timer vs. Repeater Passing Trends &amp; Retake Strategy</a> and use the <a href="/tools/rating-calculator/">Rating Calculator</a> to prioritize weak subjects.</li>'
        )

    crop_faq = (
        '<li><strong>How does the screenshot crop button work?</strong> Clicking the download icon beside a passer&#39;s name crops the authentic header and row directly from the published PDF page images, keeping official page numbers and watermarks intact.</li>'
        if has_crop else ""
    )

    extra_links = (
        '<section class="ex-brief" aria-label="Related exam sections and corrections">'
        '<h3>Related Links &amp; Quick Tools</h3>'
        '<ul>'
        f'<li><strong>Explore related sections:</strong> {" · ".join(sub_links)} or create a privacy-safe celebration card on <a href="/tools/share-card/">I Passed! Share Card Maker</a>.</li>'
        f'{crop_faq}'
        '<li><strong>Need a spelling fix or name removal?</strong> Submit the exam name, full entry, and page URL via <a href="/contact/">Contact Us</a> in line with our <a href="/disclaimer/#removal">Name Removal Policy</a>.</li>'
        '</ul>'
        '</section>'
    )
    bottom_editorial = editorial.build_exam_briefing_html(m, all_exams=all_exams) + extra_links

    top_briefing = (
        f'{stat_cards}'
        '<section class="ex-brief" aria-label="Examination release overview">'
        f'<h2>{E(month)} {E(str(year))} {E(exam)} Overview</h2>'
        f'<p>{summary_p}</p>'
        + _exam_facts_html(m)
        + '<p>Use the letter buttons (A–Z) or the search icon below to locate a surname fast. Always cross-check individual examination grades and registration instructions directly on '
        f'{verify_link} and follow our <a href="/guides/how-to-spot-fake-exam-result-links/">Fake Link Safety Guide</a> to avoid phishing sites.</p>'
        '</section>'
    )
    return top_briefing, bottom_editorial


def page_html(head, FOOT, m, rows, letter, vrows, n, frame="", has_crop=False, force_noindex=False, all_exams=None):
    """One page. letter=None means all names; vrows are the names shown on this view."""
    slug, exam = m["slug"], m["exam"]
    org = m.get("source_org") or "PRC"
    is_csc = org == "CSC"
    is_subpage = (letter is not None or n > 1)
    total = page_count(vrows)
    part = vrows[(n - 1) * PER_PAGE: n * PER_PAGE]
    has_loc = any(len(r) >= 4 for r in rows)
    has_topn = bool(m.get("topnotchers") or m.get("topnotchers_scans"))
    has_schools = bool(m.get("schools") or m.get("schools_scans"))
    title = f'{exam} Results: {m["month"]} {m["year"]} List of Passers'
    if letter:
        title += f" · Names starting with {letter}"
    if n > 1:
        title += f" (page {n})"
    card_meta = {
        "slug": slug,
        "org": org,
        "exam": exam,
        "has_scans": bool(m.get("scans")),
        "has_crop": bool(has_crop),
    }
    card_meta_js = json.dumps(card_meta).replace("</", "<\\/")
    dl_icon_js = json.dumps(DL_SVG).replace("</", "<\\/")
    search_btn = ('<button class="sbtn" id="sb" type="button" aria-expanded="false" aria-label="Search names">'
                  + SEARCH_SVG + "</button>")
    search_box = ('<section class="sbox" id="sbox" hidden>'
                  '<input id="q" type="search" aria-label="Search passer surname" placeholder="Type a passer\'s surname…" autocomplete="off">'
                  '<p class="mu" id="c"></p></section>')
    modal_html = (
        '<div id="cmod" class="cmod" hidden role="dialog" aria-modal="true" aria-labelledby="cmt">'
        '<div class="cmod__box">'
        '<div class="cmod__hd"><h2 id="cmt">Official Cropped Screenshot</h2>'
        '<button type="button" class="cmod__x" id="cmx" aria-label="Close">&times;</button></div>'
        '<div class="cmod__msg" id="cmmsg">Loading real official page screenshot…</div>'
        '<div class="cmod__prev" id="cmprev" hidden><img id="cmimg" alt="Cropped official Roll of Successful Examinees screenshot"></div>'
        '<p class="cmod__meta" id="cmmeta" hidden></p>'
        '<p class="cmod__tip" id="cmtip" hidden><strong>Tip for iPhone/iPad:</strong> Tap <em>Save to Photos / Share</em> &rarr; <em>Save Image</em>, or press &amp; hold the image above &rarr; <em>Save to Photos</em>. Background outside the cropped strips is transparent.</p>'
        '<div class="cmod__btns">'
        '<button type="button" class="cmod__btn cmod__btn--pri" id="cmshare" hidden>Save to Photos / Share</button>'
        '<button type="button" class="cmod__btn" id="cmdl" hidden>Download PNG</button>'
        '<a class="cmod__btn" id="cmphoto" href="/tools/share-card/" hidden>Add My Photo (MyDay / FB)</a>'
        '<a class="cmod__btn" id="cmjump" href="#official-frame" hidden>Jump to Official Pages</a>'
        '</div></div></div>'
    ) if has_crop else ""
    if not is_subpage:
        top_briefing, bottom_editorial = _main_briefing(m, rows, has_crop=has_crop, all_exams=all_exams)
    else:
        top_briefing = (
            f'<div class="ex-subnote">Showing filtered roster slice ({len(vrows):,} matching name(s), page {n} of {total}). '
            f'View the <a href="/{E(slug)}/">complete {E(exam)} list &amp; overview</a> or check <a href="/results/{E(slug)}/">Release Summary</a>.</div>'
        )
        bottom_editorial = ""

    tip_html = (
        '<p class="tip">Tip: Tap the download icon beside any name to crop the real official screenshot (with watermark &amp; page #).</p>'
        if has_crop else ""
    )

    body = (
        f'<style>{CSS}{SUBNAV_CSS}</style>'
        '<div class="ex">'
        + (f'{exam_subnav(slug, "passers", has_topn=has_topn, has_schools=has_schools)}' if not is_csc else "")
        + f'<h1>{E(title)}</h1>'
        + f'<p class="src">Source: <a href="{E(m["source"])}" rel="nofollow noopener" target="_blank">Official {E(org)} announcement</a></p>'
        + top_briefing
        + tip_html
        + f'<div class="bar">{letter_row(slug, rows, letter)}{search_btn}</div>'
        + f'{search_box}'
        + '<section style="overflow-x:auto"><table><thead><tr><th>Seq. No.</th><th>Name</th>'
        + ("<th>Region</th><th>Testing Center</th>" if has_loc else "")
        + ('<th class="dlcol">Card</th>' if has_crop else "")
        + '</tr></thead>'
        + f'<tbody id="tb">{name_table(part, has_loc, has_crop)}</tbody></table></section>'
        + f'{pager(slug, letter, n, total)}'
        + f'{frame}'
        + bottom_editorial
        + modal_html
        + f'<script>var DATA_URL="/data/{slug}.json",COLS={4 if has_loc else 2},CARD_META={card_meta_js},DL_ICON={dl_icon_js};{SEARCH_JS}</script>'
        '</div>'
    )
    path = page_path(slug, letter, n).strip("/") + "/"
    return head(
        title,
        f'Official list of passers, passing statistics, and verification guide for {exam} ({m["month"]} {m["year"]}).',
        path,
        noindex=(is_subpage or force_noindex),
    ) + body + FOOT


def write_list_pages(write, head, FOOT, m, rows, scans=None, force_noindex=False, all_exams=None):
    """Writes every page of one list (all names, then each letter that has names).
    Returns the site paths, for the sitemap."""
    has_crop = (Path(__file__).resolve().parent.parent / "scans" / m["slug"] / "crop_index.json").exists()
    urls = []
    views = [(None, rows)] + [(L, [r for r in rows if letter_of(r[1]) == L]) for L in LETTERS]
    for letter, vrows in views:
        if letter and not vrows:
            continue
        for n in range(1, page_count(vrows) + 1):
            frame = official_frame(scans, m.get("source_org") or "PRC", archived=bool(m.get("scans_archived"))) if (letter is None and n == 1) else ""
            p = page_path(m["slug"], letter, n)
            write(p.lstrip("/") + "index.html", page_html(head, FOOT, m, rows, letter, vrows, n, frame, has_crop=has_crop, force_noindex=force_noindex, all_exams=all_exams))
            urls.append(p)
    return urls
