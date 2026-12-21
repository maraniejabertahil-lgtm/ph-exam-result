"""Interactive client-side Exam Tools (/tools/).

Generates:
- /tools/ (hub page)
- /tools/rating-calculator/ (Board Exam Weighted Average Calculator)
- /tools/csc-checker/ (CSC Score & Eligibility Checker)
- /tools/share-card/ ("I Passed!" Celebration PNG Card Generator)

100% browser-side: zero external APIs, zero uploads, zero dependencies.
"""
import html
from pages import shell

E = html.escape

CSS = """
.t-intro{max-width:760px;margin:0 auto 20px;color:var(--mu);font-size:15.5px;line-height:1.68;text-align:center}
.t-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:14px;margin:10px 0 20px}
.t-card{display:flex;flex-direction:column;gap:8px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px;text-decoration:none;color:var(--text);transition:border-color .15s,transform .15s}
.t-card:hover{border-color:#0a7cff;transform:translateY(-2px)}
.t-card__tag{font-size:12px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:#0a7cff}
.t-card__title{font-size:1.08rem;font-weight:700;margin:0;color:var(--text)}
.t-card__desc{font-size:14px;line-height:1.58;color:var(--mu);margin:0;flex:1}
.t-card__go{font-size:13.5px;font-weight:700;color:#0a7cff;margin-top:4px}
.t-wrap{max-width:780px;margin:0 auto;text-align:left}
.t-back{display:inline-flex;align-items:center;gap:6px;font-size:14px;font-weight:600;color:#0a7cff;text-decoration:none;margin:2px 0 12px}
.t-back:hover{text-decoration:underline}
.t-row{display:grid;grid-template-columns:1.6fr .8fr .8fr auto;gap:8px;align-items:center;margin-bottom:8px}
.t-row-hd{font-size:12.5px;font-weight:700;color:var(--mu);margin-bottom:6px}
.t-inp,.t-sel{width:100%;padding:10px 11px;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--text);font:inherit;font-size:14.5px}
.t-lbl{display:block;font-size:13.5px;font-weight:600;margin:10px 0 4px;color:var(--text)}
.t-cols{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.t-btns{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}
.t-btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;padding:10px 16px;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--text);font:600 14.5px inherit;cursor:pointer;min-height:42px}
.t-btn:hover{border-color:#0a7cff;color:#0a7cff}
.t-btn--pri{background:#0a7cff;border-color:#0a7cff;color:#fff}
.t-btn--pri:hover{background:#0066d6;border-color:#0066d6;color:#fff}
.t-btn--del{padding:8px 11px;min-height:40px;color:#b42318}
.t-res{margin-top:16px;padding:16px;border-radius:12px;border:1px solid var(--line);background:var(--bg)}
.t-res__big{font-size:2rem;font-weight:700;line-height:1.15;margin:4px 0}
.t-badge{display:inline-block;padding:4px 10px;border-radius:8px;font-size:13px;font-weight:700;margin-top:4px}
.t-badge--pass{background:#e6f6ec;color:#116b36}
.t-badge--warn{background:#fff4e5;color:#9a4d00}
.t-badge--fail{background:#fdecea;color:#a4261c}
@media(prefers-color-scheme:dark){
  .t-badge--pass{background:#153624;color:#6ce097}
  .t-badge--warn{background:#3b2a10;color:#ffc470}
  .t-badge--fail{background:#3c1917;color:#ff948a}
}
.t-info{margin-top:18px;font-size:14.5px;line-height:1.68;color:var(--text)}
.t-info h2{font-size:1.14rem;margin:16px 0 6px;color:var(--text)}
.t-info h2:first-child{margin-top:0}
.t-info p,.t-info li{margin:0 0 8px}
.t-info ul{padding-left:20px;margin:0 0 10px}
.t-info a{color:#0a7cff;font-weight:600;text-decoration:none}
.t-info a:hover{text-decoration:underline}
.t-canvas-wrap{max-width:440px;margin:16px auto 0;border:1px solid var(--line);border-radius:14px;overflow:hidden;background:#0a7cff}
.t-canvas-wrap canvas{width:100%;height:auto;display:block}
@media(max-width:600px){
  .t-row{grid-template-columns:1fr 1fr auto;gap:6px;padding:10px;border:1px solid var(--line);border-radius:10px;background:var(--bg)}
  .t-row-hd{display:none}
  .t-row input:first-child{grid-column:1 / -1}
  .t-cols{grid-template-columns:1fr}
}
"""


def _rating_calculator(head, FOOT):
    inner = """
<div class="t-wrap">
  <a class="t-back" href="/tools/">&larr; All Free Tools</a>
  <section class="card">
    <div class="t-cols" style="margin-bottom:14px">
      <div>
        <label class="t-lbl" for="rc-pass">Passing General Average (%)</label>
        <input id="rc-pass" class="t-inp" type="number" min="50" max="95" step="0.5" value="75">
      </div>
      <div>
        <label class="t-lbl" for="rc-floor">Minimum Score per Subject (%)</label>
        <input id="rc-floor" class="t-inp" type="number" min="0" max="85" step="0.5" value="50">
      </div>
    </div>
    <div class="t-row t-row-hd"><span>Subject Name</span><span>Score (%)</span><span>Weight (%)</span><span></span></div>
    <div id="rc-rows"></div>
    <div class="t-btns">
      <button type="button" class="t-btn" id="rc-add">+ Add Subject</button>
      <button type="button" class="t-btn" id="rc-eq">Reset (4 Equal)</button>
      <button type="button" class="t-btn t-btn--pri" id="rc-calc">Calculate Average</button>
    </div>
    <div id="rc-out" class="t-res" aria-live="polite">
      <div class="mu" style="font-size:13.5px">Estimated General Weighted Average</div>
      <div id="rc-avg" class="t-res__big">0.00%</div>
      <div id="rc-msg" class="mu" style="font-size:14px">Enter your subject scores and weights to compute your result.</div>
    </div>
  </section>
  <section class="card t-info">
    <h2>How Philippine Board Exam Weighted Averages Work</h2>
    <p>Each PRC licensure board assigns official percentage weights to every examination subject in its <strong>Examination Program</strong>. Your general average equals the sum of each subject score multiplied by its share of 100%.</p>
    <ul>
      <li>Many boards use <strong>75.00%</strong> as the general passing average with a minimum floor (commonly <strong>50%</strong> or <strong>60%</strong>) per subject — meaning a low score in one subject can prevent passing even with a high overall average.</li>
      <li>Always check the official law and Examination Program for your specific profession on <a href="https://www.prc.gov.ph" rel="noopener" target="_blank">prc.gov.ph</a>, and remember this tool is an unofficial estimate for review planning.</li>
    </ul>
    <p>Learn more in our <a href="/guides/how-board-passing-rates-work/">How Board Exam Passing Rates Work</a> guide.</p>
  </section>
</div>
<script>
(function(){
  var rowsEl=document.getElementById("rc-rows"), passEl=document.getElementById("rc-pass"), floorEl=document.getElementById("rc-floor");
  var avgEl=document.getElementById("rc-avg"), msgEl=document.getElementById("rc-msg");
  function mkRow(name,score,wt){
    var d=document.createElement("div"); d.className="t-row";
    var i1=document.createElement("input"); i1.className="t-inp"; i1.type="text"; i1.placeholder="e.g., Major Subject"; i1.value=name||"";
    var i2=document.createElement("input"); i2.className="t-inp rc-s"; i2.type="number"; i2.min="0"; i2.max="100"; i2.step="0.01"; i2.placeholder="Score"; i2.value=score!==undefined?score:"";
    var i3=document.createElement("input"); i3.className="t-inp rc-w"; i3.type="number"; i3.min="0"; i3.max="100"; i3.step="0.1"; i3.placeholder="Weight"; i3.value=wt!==undefined?wt:"";
    var del=document.createElement("button"); del.type="button"; del.className="t-btn t-btn--del"; del.textContent="×"; del.setAttribute("aria-label","Remove subject");
    del.onclick=function(){ if(rowsEl.children.length>1){ d.remove(); calc(); } };
    [i1,i2,i3].forEach(function(el){ el.addEventListener("input",calc); });
    d.append(i1,i2,i3,del); rowsEl.appendChild(d);
  }
  function reset(){
    rowsEl.replaceChildren();
    mkRow("Subject 1",78,25); mkRow("Subject 2",74,25); mkRow("Subject 3",80,25); mkRow("Subject 4",72,25);
    calc();
  }
  function calc(){
    var pass=parseFloat(passEl.value)||75, flr=parseFloat(floorEl.value)||0;
    var sumW=0, sumWS=0, low=false, any=false;
    Array.prototype.forEach.call(rowsEl.children,function(r){
      var s=parseFloat(r.querySelector(".rc-s").value);
      var w=parseFloat(r.querySelector(".rc-w").value);
      if(!isNaN(w)&&w>0) sumW+=w;
      if(!isNaN(s)&&!isNaN(w)&&w>0){ any=true; sumWS+=s*w; if(s<flr) low=true; }
    });
    if(!any || sumW<=0){ avgEl.textContent="0.00%"; msgEl.innerHTML="Enter scores and positive weights to calculate."; return; }
    var avg=sumWS/sumW;
    avgEl.textContent=avg.toFixed(2)+"%";
    var note="";
    if(Math.abs(sumW-100)>0.01){
      note=' <span class="t-badge t-badge--warn">Weights total '+sumW.toFixed(1)+'% (adjust to 100%)</span>';
    }
    if(avg>=pass && !low){
      msgEl.innerHTML='<span class="t-badge t-badge--pass">Estimated: PASSED</span>'+note;
    } else if(avg>=pass && low){
      msgEl.innerHTML='<span class="t-badge t-badge--warn">Average met, but a subject is below '+flr+'% floor</span>'+note;
    } else {
      msgEl.innerHTML='<span class="t-badge t-badge--fail">Below '+pass+'% target (need '+(pass-avg).toFixed(2)+' pts more)</span>'+note;
    }
  }
  document.getElementById("rc-add").onclick=function(){ mkRow("New Subject","",0); };
  document.getElementById("rc-eq").onclick=reset;
  document.getElementById("rc-calc").onclick=calc;
  passEl.addEventListener("input",calc); floorEl.addEventListener("input",calc);
  reset();
})();
</script>
"""
    return shell(
        head, FOOT,
        "Board Exam Rating Calculator – PH Exam Result",
        "Free weighted average calculator for Philippine PRC licensure and board exam reviewees. Check passing average and subject floor rules instantly.",
        "tools/rating-calculator/",
        "FREE TOOL",
        "Board Exam Rating Calculator",
        "Compute your weighted general average using custom subject weights and passing thresholds.",
        inner, CSS, main_page=False,
    )


def _csc_checker(head, FOOT):
    inner = """
<div class="t-wrap">
  <a class="t-back" href="/tools/">&larr; All Free Tools</a>
  <section class="card">
    <label class="t-lbl" for="csc-lvl">Examination Level</label>
    <select id="csc-lvl" class="t-sel">
      <option value="pro">Career Service Professional (CSE-PPT)</option>
      <option value="sub">Career Service Subprofessional (CSE-PPT)</option>
    </select>
    <div class="t-cols" style="margin-top:6px">
      <div>
        <label class="t-lbl" for="csc-cor">Estimated Correct Answers</label>
        <input id="csc-cor" class="t-inp" type="number" min="0" max="200" step="1" value="136">
      </div>
      <div>
        <label class="t-lbl" for="csc-tot">Total Scored Items</label>
        <input id="csc-tot" class="t-inp" type="number" min="1" max="200" step="1" value="170">
      </div>
    </div>
    <p class="mu" style="font-size:13px;margin:8px 0 0">Tip: Adjust total items if your practice mock test has fewer questions (for example, 100 or 165 items).</p>
    <div id="csc-out" class="t-res" aria-live="polite">
      <div class="mu" style="font-size:13.5px">Estimated Rating</div>
      <div id="csc-pct" class="t-res__big">80.00%</div>
      <div id="csc-msg"></div>
    </div>
  </section>
  <section class="card t-info">
    <h2>Understanding CSC Passing Requirements</h2>
    <p>For both the <strong>Career Service Professional</strong> and <strong>Subprofessional</strong> examinations, the Civil Service Commission (CSC) generally requires a passing rating of <strong>80.00%</strong> or higher.</p>
    <ul>
      <li><strong>Estimate only:</strong> Official CSC ratings are computed by the Commission's own scoring system and are not always a simple raw percentage.</li>
      <li><strong>Verify officially:</strong> After results are announced, check your official individual rating directly through <strong>OCSERGS</strong> linked at <a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a> using your Examinee Number.</li>
    </ul>
    <p>Read our <a href="/guides/csc-exam-guide/">CSC Exam Guide</a> for testing rules, gate cutoffs, and OCSERGS tips, or view updates on the <a href="/results/csc/">CSC Results Hub</a>.</p>
  </section>
</div>
<script>
(function(){
  var lvl=document.getElementById("csc-lvl"), cor=document.getElementById("csc-cor"), tot=document.getElementById("csc-tot");
  var pct=document.getElementById("csc-pct"), msg=document.getElementById("csc-msg");
  function upd(){
    var c=parseFloat(cor.value), t=parseFloat(tot.value);
    if(isNaN(c)||isNaN(t)||t<=0){ pct.textContent="0.00%"; msg.textContent="Enter valid item numbers."; return; }
    if(c>t) c=t;
    if(c<0) c=0;
    var p=(c/t)*100;
    pct.textContent=p.toFixed(2)+"%";
    var name=lvl.value==="pro"?"Professional":"Subprofessional";
    if(p>=80){
      msg.innerHTML='<span class="t-badge t-badge--pass">Meets 80.00% target ('+name+')</span> <span class="mu">Keep practicing to build a comfortable margin.</span>';
    } else {
      var need=Math.ceil(0.8*t-c);
      msg.innerHTML='<span class="t-badge t-badge--fail">Below 80.00% target ('+name+')</span> <span class="mu">About '+need+' more correct item(s) needed at this test length.</span>';
    }
  }
  lvl.addEventListener("change",function(){
    if(lvl.value==="sub" && tot.value==="170"){ tot.value="165"; cor.value="132"; }
    else if(lvl.value==="pro" && tot.value==="165"){ tot.value="170"; cor.value="136"; }
    upd();
  });
  cor.addEventListener("input",upd); tot.addEventListener("input",upd);
  upd();
})();
</script>
"""
    return shell(
        head, FOOT,
        "CSC Score Checker (Professional & Subprofessional) – PH Exam Result",
        "Free practice score checker to compare your mock test results against the 80.00% Civil Service Commission passing mark.",
        "tools/csc-checker/",
        "FREE TOOL",
        "CSC Score Checker",
        "Check your practice mock exam score against the standard 80.00% CSC passing target.",
        inner, CSS, main_page=False,
    )


def _share_card(head, FOOT):
    inner = """
<div class="t-wrap">
  <a class="t-back" href="/tools/">&larr; All Free Tools</a>
  <section class="card">
    <div class="t-cols">
      <div>
        <label class="t-lbl" for="sc-name">Your Display Name (optional)</label>
        <input id="sc-name" class="t-inp" type="text" maxlength="44" value="Juan Dela Cruz" placeholder="Your name or nickname">
      </div>
      <div>
        <label class="t-lbl" for="sc-theme">Color Theme</label>
        <select id="sc-theme" class="t-sel">
          <option value="blue">Classic Blue</option>
          <option value="green">Emerald Green</option>
          <option value="gold">Royal Navy &amp; Gold</option>
          <option value="dark">Midnight Slate</option>
        </select>
      </div>
    </div>
    <div class="t-cols">
      <div>
        <label class="t-lbl" for="sc-exam">Examination / Title</label>
        <input id="sc-exam" class="t-inp" type="text" maxlength="56" value="Registered Nurse" placeholder="e.g., Civil Engineer, LPT, CPA">
      </div>
      <div>
        <label class="t-lbl" for="sc-date">Exam Month &amp; Year</label>
        <input id="sc-date" class="t-inp" type="text" maxlength="32" value="December 2026" placeholder="e.g., November 2026">
      </div>
    </div>
    <p class="mu" style="font-size:13px;margin:10px 0 0"><strong>Privacy notice:</strong> Never type your PRC license number, NOA number, or birthdate into shareable images. This card is generated entirely inside your browser — nothing is uploaded anywhere.</p>
    <div class="t-canvas-wrap"><canvas id="sc-cv" width="1080" height="1080" aria-label="I Passed share card preview"></canvas></div>
    <div class="t-btns" style="justify-content:center">
      <button type="button" class="t-btn t-btn--pri" id="sc-dl">Download PNG (1080 &times; 1080)</button>
    </div>
  </section>
  <section class="card t-info">
    <h2>Safe Way to Celebrate Your Exam Result Online</h2>
    <p>Many new passers accidentally post full screenshots of their rating sheet, NOA, or PRC ID — exposing private numbers that scammers can misuse. Using a clean celebration card lets you share the good news proudly with family and friends while keeping personal records safe.</p>
    <p>After celebrating, review our <a href="/guides/post-exam-timeline-release-to-first-job/">Release Day to First Job Timeline</a> for oath-taking and registration steps.</p>
  </section>
</div>
<script>
(function(){
  var cv=document.getElementById("sc-cv"), ctx=cv.getContext("2d");
  var nm=document.getElementById("sc-name"), ex=document.getElementById("sc-exam"), dt=document.getElementById("sc-date"), th=document.getElementById("sc-theme");
  var THEMES={
    blue:{a:"#0a5cd6",b:"#0f2c6b",acc:"#ffd166",txt:"#ffffff",sub:"#dbe9ff"},
    green:{a:"#15803d",b:"#064e3b",acc:"#fde047",txt:"#ffffff",sub:"#dcfce7"},
    gold:{a:"#1e293b",b:"#0f172a",acc:"#f5b73b",txt:"#ffffff",sub:"#e2e8f0"},
    dark:{a:"#27272a",b:"#09090b",acc:"#60a5fa",txt:"#ffffff",sub:"#d4d4d8"}
  };
  function wrapText(text,maxW,maxLines){
    var words=String(text||"").trim().split(/\\s+/), lines=[], cur="";
    for(var i=0;i<words.length;i++){
      var test=cur?cur+" "+words[i]:words[i];
      if(ctx.measureText(test).width>maxW && cur){ lines.push(cur); cur=words[i]; if(lines.length>=maxLines-1) break; }
      else cur=test;
    }
    if(cur) lines.push(cur);
    return lines;
  }
  function draw(){
    var c=THEMES[th.value]||THEMES.blue, W=1080, H=1080;
    var g=ctx.createLinearGradient(0,0,W,H); g.addColorStop(0,c.a); g.addColorStop(1,c.b);
    ctx.fillStyle=g; ctx.fillRect(0,0,W,H);
    ctx.strokeStyle="rgba(255,255,255,0.22)"; ctx.lineWidth=6; ctx.strokeRect(48,48,W-96,H-96);
    ctx.fillStyle=c.acc; ctx.fillRect(W/2-70,138,140,8);
    ctx.textAlign="center";
    ctx.fillStyle=c.acc; ctx.font="700 34px system-ui,-apple-system,sans-serif";
    ctx.fillText("OFFICIAL MILESTONE",W/2,215);
    ctx.fillStyle=c.txt; ctx.font="800 132px system-ui,-apple-system,sans-serif";
    ctx.fillText("I PASSED!",W/2,385);
    ctx.fillStyle=c.sub; ctx.font="600 42px system-ui,-apple-system,sans-serif";
    var nameTxt=(nm.value||"").trim();
    if(nameTxt){ ctx.fillText(nameTxt,W/2,490); }
    ctx.fillStyle=c.txt; ctx.font="700 62px system-ui,-apple-system,sans-serif";
    var lines=wrapText((ex.value||"Licensure Examination").trim(),840,3);
    var y=nameTxt?595:545;
    lines.forEach(function(ln,idx){ ctx.fillText(ln,W/2,y+idx*76); });
    ctx.fillStyle=c.acc; ctx.font="600 38px system-ui,-apple-system,sans-serif";
    ctx.fillText((dt.value||"").trim(),W/2,y+lines.length*76+28);
    ctx.fillStyle=c.sub; ctx.font="500 26px system-ui,-apple-system,sans-serif";
    ctx.fillText((location.hostname||"phexamresult.com").replace(/^www\\./,""),W/2,970);
  }
  [nm,ex,dt,th].forEach(function(el){ el.addEventListener("input",draw); el.addEventListener("change",draw); });
  document.getElementById("sc-dl").onclick=function(){
    var a=document.createElement("a");
    a.download="i-passed-card.png";
    a.href=cv.toDataURL("image/png");
    a.click();
  };
  draw();
})();
</script>
"""
    return shell(
        head, FOOT,
        "I Passed! Share Card Maker – PH Exam Result",
        "Create a free, clean 1080x1080 PNG celebration card for Facebook and Messenger without exposing private license or NOA numbers.",
        "tools/share-card/",
        "FREE TOOL",
        "I Passed! Share Card Maker",
        "Generate a privacy-safe celebration image right inside your browser.",
        inner, CSS, main_page=False,
    )


def tools_pages(head, FOOT):
    """Returns {rel_path: html} for /tools/ and all 3 client-side utilities."""
    hub_inner = (
        '<p class="t-intro">'
        'Free, browser-based utilities designed for Philippine board, Civil Service, Bar, and scholarship examinees. '
        'Every calculation and image runs directly on your device — no sign-in, no fees, and no personal data uploaded.'
        '</p>'
        '<div class="t-grid">'
        '<a class="t-card" href="/tools/rating-calculator/">'
        '<span class="t-card__tag">PRC Licensure</span>'
        '<h2 class="t-card__title">Board Exam Rating Calculator</h2>'
        '<p class="t-card__desc">Enter subject scores and official percentage weights to estimate your weighted general average and check minimum subject floors.</p>'
        '<span class="t-card__go">Open calculator &rarr;</span></a>'
        '<a class="t-card" href="/tools/csc-checker/">'
        '<span class="t-card__tag">Civil Service</span>'
        '<h2 class="t-card__title">CSC Score Checker</h2>'
        '<p class="t-card__desc">Compare your mock exam score against the standard 80.00% Civil Service Professional and Subprofessional passing mark.</p>'
        '<span class="t-card__go">Open checker &rarr;</span></a>'
        '<a class="t-card" href="/tools/share-card/">'
        '<span class="t-card__tag">Celebration</span>'
        '<h2 class="t-card__title">I Passed! Share Card Maker</h2>'
        '<p class="t-card__desc">Download a clean 1080&times;1080 PNG card to share your milestone safely — without exposing private ID or NOA numbers.</p>'
        '<span class="t-card__go">Create card &rarr;</span></a>'
        '</div>'
        '<section class="card t-info" style="max-width:780px;margin:8px auto 0;text-align:left">'
        '<h2>Important Verification Reminder</h2>'
        '<p>These tools are built for study planning, practice checks, and safe celebration sharing. Official scores, '
        'eligibility rulings, and licensure ratings are issued strictly by government agencies such as '
        '<a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> and '
        '<a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a>. '
        'Pair these tools with our <a href="/guides/">Exam Guides</a> and <a href="/study-tips/">Study Tips</a>.</p>'
        '</section>'
    )
    return {
        "tools/index.html": shell(
            head, FOOT,
            "Free Exam Tools & Calculators – PH Exam Result",
            "Free Board Exam Rating Calculator, CSC Score Checker, and I Passed! celebration share card maker for Philippine examinees.",
            "tools/",
            "STUDENT UTILITIES",
            "Free Exam Tools",
            "Simple, private browser tools built for Philippine examinees.",
            hub_inner, CSS, main_page=True,
        ),
        "tools/rating-calculator/index.html": _rating_calculator(head, FOOT),
        "tools/csc-checker/index.html": _csc_checker(head, FOOT),
        "tools/share-card/index.html": _share_card(head, FOOT),
    }
