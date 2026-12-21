"""Interactive client-side Exam Tools (/tools/).

Generates:
- /tools/ (hub page)
- /tools/rating-calculator/ (Board Exam Weighted Average Calculator)
- /tools/csc-checker/ (CSC Score Checker — OCSERGS Weights & Mock Test)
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
.t-tabs{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:14px}
.t-tab{padding:10px 12px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--text);font:600 14px inherit;cursor:pointer;min-height:44px;text-align:center}
.t-tab:hover{border-color:#0a7cff}
.t-tab.is-on{background:#0a7cff;border-color:#0a7cff;color:#fff}
.t-pane[hidden]{display:none}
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
.t-break{margin-top:8px;font-size:13.5px;color:var(--mu);line-height:1.55}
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
  .t-tabs{grid-template-columns:1fr}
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
    <div class="t-tabs" role="tablist" aria-label="CSC score calculation mode">
      <button type="button" class="t-tab is-on" id="tab-w" role="tab" aria-selected="true" aria-controls="pane-w">By Subject % (OCSERGS Formula)</button>
      <button type="button" class="t-tab" id="tab-r" role="tab" aria-selected="false" aria-controls="pane-r">Mock Test (Raw Items)</button>
    </div>

    <div id="pane-w" class="t-pane" role="tabpanel" aria-labelledby="tab-w">
      <label class="t-lbl" for="cw-lvl">Examination Level (CSE-PPT)</label>
      <select id="cw-lvl" class="t-sel">
        <option value="pro">Professional — Verbal 30%, Analytical 35%, Numerical 30%, Gen. Info 5%</option>
        <option value="sub">Subprofessional — Core 3 share 95% equally, Gen. Info 5% (estimate)</option>
      </select>
      <div class="t-cols" style="margin-top:6px">
        <div>
          <label class="t-lbl" id="cw-l1" for="cw-s1">Verbal Ability (30%)</label>
          <input id="cw-s1" class="t-inp" type="number" min="0" max="100" step="0.01" value="84">
        </div>
        <div>
          <label class="t-lbl" id="cw-l2" for="cw-s2">Analytical Ability (35%)</label>
          <input id="cw-s2" class="t-inp" type="number" min="0" max="100" step="0.01" value="82">
        </div>
      </div>
      <div class="t-cols">
        <div>
          <label class="t-lbl" id="cw-l3" for="cw-s3">Numerical Ability (30%)</label>
          <input id="cw-s3" class="t-inp" type="number" min="0" max="100" step="0.01" value="78">
        </div>
        <div>
          <label class="t-lbl" id="cw-l4" for="cw-s4">General Information (5%)</label>
          <input id="cw-s4" class="t-inp" type="number" min="0" max="100" step="0.01" value="80">
        </div>
      </div>
      <p class="mu" id="cw-note" style="font-size:13px;margin:8px 0 0">Uses the exact weights printed on official CSC <strong>OCSERGS</strong> Professional Reports of Rating: <code>Verbal × 0.30 + Analytical × 0.35 + Numerical × 0.30 + Gen. Info × 0.05</code>.</p>
      <div id="cw-out" class="t-res" aria-live="polite">
        <div class="mu" style="font-size:13.5px">Weighted General Rating</div>
        <div id="cw-pct" class="t-res__big">81.30%</div>
        <div id="cw-msg"></div>
        <div id="cw-brk" class="t-break"></div>
      </div>
    </div>

    <div id="pane-r" class="t-pane" role="tabpanel" aria-labelledby="tab-r" hidden>
      <label class="t-lbl" for="csc-lvl">Examination Level (CSE-PPT)</label>
      <select id="csc-lvl" class="t-sel">
        <option value="pro">Professional — 150 scored items (+ 20 unscored EDQ = 170 total)</option>
        <option value="sub">Subprofessional — 145 scored items (+ 20 unscored EDQ = 165 total)</option>
      </select>
      <div class="t-cols" style="margin-top:6px">
        <div>
          <label class="t-lbl" for="csc-cor">Correct Answers (Test Proper Only)</label>
          <input id="csc-cor" class="t-inp" type="number" min="0" max="200" step="1" value="120">
        </div>
        <div>
          <label class="t-lbl" for="csc-tot">Total Scored Items</label>
          <input id="csc-tot" class="t-inp" type="number" min="1" max="200" step="1" value="150">
        </div>
      </div>
      <p class="mu" style="font-size:13px;margin:8px 0 0">Do <strong>not</strong> count the 20-item Examinee Descriptive Questionnaire (EDQ) — it collects background data and is not graded. Adjust total items if your mock quiz is shorter (e.g., 50 or 100 items).</p>
      <div id="csc-out" class="t-res" aria-live="polite">
        <div class="mu" style="font-size:13.5px">Unweighted Practice Estimate (No Rounding Up)</div>
        <div id="csc-pct" class="t-res__big">80.00%</div>
        <div id="csc-msg"></div>
      </div>
    </div>
  </section>

  <section class="card t-info">
    <h2>How CSC Computes Your Official CSE-PPT Rating</h2>
    <p>To pass either the Career Service Professional or Subprofessional exam, you must earn a <strong>General Rating of at least 80.00%</strong>. Official <strong>OCSERGS</strong> Reports of Rating state that subject scores and the General Rating are <strong>final and irreversible</strong>, with no rechecking or recomputation.</p>
    <ul>
      <li><strong>Official Professional weights (printed on OCSERGS):</strong> <strong>Verbal (30%)</strong>, <strong>Analytical (35%)</strong>, <strong>Numerical (30%)</strong>, and <strong>General Information (5%)</strong>. That means Analytical carries 7&times; more weight than General Information, while Verbal, Analytical, and Numerical together make up <strong>95%</strong> of your rating.</li>
      <li><strong>Subprofessional weights note:</strong> For Subprofessional, <em>Clerical Ability</em> replaces Analytical Ability. Community guides use General Information at <strong>5%</strong> and the three core subjects sharing <strong>95%</strong> equally (~31.67% each) — always compare against the printed labels on your actual OCSERGS report.</li>
      <li><strong>Exact 2-decimal display, NO rounding up to pass:</strong> While CSC computes weighted averages to 2 decimal places (e.g., <code>79.927</code> displays as <strong>79.93</strong>), any General Rating below <strong>80.00</strong> — including <strong>79.99</strong> — is strictly recorded as <strong>FAILED</strong>.</li>
      <li><strong>No per-subject minimum floor &amp; no wrong-answer penalty:</strong> You can pass even with one weaker subtest as long as your weighted General Rating reaches 80.00. Blank and wrong items both count as zero, so answer every question.</li>
      <li><strong>150 / 145 scored items (not 170 / 165):</strong> Test booklets include a <strong>20-item EDQ</strong> (Examinee Descriptive Questionnaire) that is <strong>not scored</strong>. Your graded test proper is 150 items (Pro) or 145 items (Subpro).</li>
      <li><strong>Check your official rating:</strong> Verify your final result directly on <a href="https://erpo.csc.gov.ph/ocsergs/" rel="noopener" target="_blank">OCSERGS (erpo.csc.gov.ph/ocsergs/)</a> or check advisories at <a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a>.</li>
    </ul>
    <p>Read our <a href="/guides/csc-exam-guide/">CSC Exam Guide</a> for testing rules, 7:45 AM gate cutoffs, and OCSERGS tips, or check updates on the <a href="/results/csc/">CSC Results Hub</a>.</p>
  </section>
</div>
<script>
(function(){
  var tabW=document.getElementById("tab-w"), tabR=document.getElementById("tab-r");
  var paneW=document.getElementById("pane-w"), paneR=document.getElementById("pane-r");
  function setTab(which){
    var w=(which==="w");
    tabW.classList.toggle("is-on",w); tabR.classList.toggle("is-on",!w);
    tabW.setAttribute("aria-selected",w?"true":"false");
    tabR.setAttribute("aria-selected",w?"false":"true");
    paneW.hidden=!w; paneR.hidden=w;
  }
  tabW.addEventListener("click",function(){ setTab("w"); });
  tabR.addEventListener("click",function(){ setTab("r"); });

  var cwLvl=document.getElementById("cw-lvl"), cwNote=document.getElementById("cw-note");
  var l1=document.getElementById("cw-l1"), l2=document.getElementById("cw-l2"), l3=document.getElementById("cw-l3"), l4=document.getElementById("cw-l4");
  var s1=document.getElementById("cw-s1"), s2=document.getElementById("cw-s2"), s3=document.getElementById("cw-s3"), s4=document.getElementById("cw-s4");
  var cwPct=document.getElementById("cw-pct"), cwMsg=document.getElementById("cw-msg"), cwBrk=document.getElementById("cw-brk");
  function clamp100(v){ if(isNaN(v)) return NaN; if(v<0) return 0; if(v>100) return 100; return v; }
  function updW(){
    var v1=clamp100(parseFloat(s1.value)), v2=clamp100(parseFloat(s2.value)), v3=clamp100(parseFloat(s3.value)), v4=clamp100(parseFloat(s4.value));
    if(isNaN(v1)||isNaN(v2)||isNaN(v3)||isNaN(v4)){
      cwPct.textContent="--"; cwMsg.textContent="Enter all 4 subject percentage scores (0 to 100)."; cwBrk.textContent=""; return;
    }
    var isPro=(cwLvl.value==="pro");
    var w1=isPro?0.30:(0.95/3), w2=isPro?0.35:(0.95/3), w3=isPro?0.30:(0.95/3), w4=0.05;
    var p1=v1*w1, p2=v2*w2, p3=v3*w3, p4=v4*w4;
    var raw=p1+p2+p3+p4;
    var disp=Math.round((raw+1e-12)*100)/100;
    var pass=(raw+1e-9>=80);
    var shown=(!pass && disp>=80)?79.99:disp;
    cwPct.textContent=shown.toFixed(2)+"%";
    var lvlName=isPro?"Professional":"Subprofessional";
    if(pass){
      cwMsg.innerHTML='<span class="t-badge t-badge--pass">PASSED ('+lvlName+' — 80.00%+)</span> <span class="mu">Verify your final official rating on OCSERGS.</span>';
    } else {
      var gap=Math.max(0.01,80-shown);
      cwMsg.innerHTML='<span class="t-badge t-badge--fail">FAILED ('+lvlName+' — below 80.00%, no rounding up)</span> <span class="mu">Short by '+gap.toFixed(2)+' pt(s).</span>';
    }
    var n2=isPro?"Analytical":"Numerical", n3=isPro?"Numerical":"Clerical";
    cwBrk.textContent="Breakdown: Verbal "+p1.toFixed(3)+" + "+n2+" "+p2.toFixed(3)+" + "+n3+" "+p3.toFixed(3)+" + Gen. Info "+p4.toFixed(3)+" = "+raw.toFixed(3)+"% (displayed as "+shown.toFixed(2)+"%).";
  }
  cwLvl.addEventListener("change",function(){
    if(cwLvl.value==="pro"){
      l1.textContent="Verbal Ability (30%)";
      l2.textContent="Analytical Ability (35%)";
      l3.textContent="Numerical Ability (30%)";
      l4.textContent="General Information (5%)";
      cwNote.innerHTML='Uses the exact weights printed on official CSC <strong>OCSERGS</strong> Professional Reports of Rating: <code>Verbal × 0.30 + Analytical × 0.35 + Numerical × 0.30 + Gen. Info × 0.05</code>.';
    } else {
      l1.textContent="Verbal Ability (~31.67%)";
      l2.textContent="Numerical Ability (~31.67%)";
      l3.textContent="Clerical Ability (~31.67%)";
      l4.textContent="General Information (5%)";
      cwNote.innerHTML='Estimate only: <code>((Verbal + Numerical + Clerical) / 3 × 0.95) + (Gen. Info × 0.05)</code>. Check the printed percentages on your official Subprofessional OCSERGS report.';
    }
    updW();
  });
  [s1,s2,s3,s4].forEach(function(el){ el.addEventListener("input",updW); });
  updW();

  var lvl=document.getElementById("csc-lvl"), cor=document.getElementById("csc-cor"), tot=document.getElementById("csc-tot");
  var pct=document.getElementById("csc-pct"), msg=document.getElementById("csc-msg");
  function trunc2(n){ return (Math.floor(n*100+1e-9)/100).toFixed(2); }
  function updR(){
    var c=parseFloat(cor.value), t=parseFloat(tot.value);
    if(isNaN(c)||isNaN(t)||t<=0){ pct.textContent="0.00%"; msg.textContent="Enter valid item numbers."; return; }
    if(c>t) c=t;
    if(c<0) c=0;
    var raw=(c/t)*100;
    pct.textContent=trunc2(raw)+"%";
    var name=lvl.value==="pro"?"Professional":"Subprofessional";
    if(raw+1e-9>=80){
      msg.innerHTML='<span class="t-badge t-badge--pass">Meets 80.00% practice target ('+name+')</span> <span class="mu">Aim for 85%+ in mocks since official scoring is weighted.</span>';
    } else {
      var need=Math.ceil(0.8*t-c-1e-9);
      msg.innerHTML='<span class="t-badge t-badge--fail">Below 80.00% target ('+name+', no rounding up)</span> <span class="mu">About '+need+' more correct item(s) needed at this length.</span>';
    }
  }
  lvl.addEventListener("change",function(){
    if(lvl.value==="sub"){ tot.value="145"; cor.value="116"; }
    else { tot.value="150"; cor.value="120"; }
    updR();
  });
  cor.addEventListener("input",updR); tot.addEventListener("input",updR);
  updR();
})();
</script>
"""
    return shell(
        head, FOOT,
        "CSC Score Checker (OCSERGS Weights & Mock Test) – PH Exam Result",
        "Compute your CSE-PPT Professional rating using official OCSERGS weights (Verbal 30%, Analytical 35%, Numerical 30%, Gen. Info 5%) or check mock test scores out of 150/145 items.",
        "tools/csc-checker/",
        "FREE TOOL",
        "CSC Score Checker",
        "Check your weighted rating using official OCSERGS percentages or score a raw mock test (150/145 scored items).",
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
        '<p class="t-card__desc">Compute your rating using official OCSERGS weights (Verbal 30%, Analytical 35%, Numerical 30%, Gen. Info 5%) or score a mock test (150/145 items).</p>'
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
