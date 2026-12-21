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
.t-file{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0}
.t-file input[type=file]{display:none}
.t-range{width:100%;accent-color:#0a7cff;margin:4px 0 2px}
.t-chk{display:inline-flex;align-items:center;gap:7px;font-size:13.5px;color:var(--text);cursor:pointer;margin-top:8px}
.t-hits{list-style:none;margin:6px 0 0;padding:0;max-height:190px;overflow-y:auto;border:1px solid var(--line);border-radius:10px;background:var(--bg)}
.t-hits[hidden]{display:none}
.t-hits li button{width:100%;text-align:left;padding:9px 11px;border:0;border-bottom:1px solid var(--line);background:transparent;color:var(--text);font:500 13.5px inherit;cursor:pointer;display:flex;justify-content:space-between;gap:8px}
.t-hits li:last-child button{border-bottom:0}
.t-hits li button:hover{background:rgba(10,124,255,.1);color:#0a7cff}
.t-auto-ok{margin:8px 0 0;padding:8px 11px;border-radius:10px;background:rgba(10,124,255,.09);color:var(--text);font-size:13.5px;line-height:1.45}
.t-adv{margin-top:10px;font-size:13.5px;color:var(--mu)}
.t-adv summary{cursor:pointer;font-weight:600;color:#0a7cff;padding:4px 0}
.t-canvas-wrap{max-width:420px;margin:16px auto 0;border:1px solid var(--line);border-radius:14px;overflow:hidden;background:#1f2937}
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
    <div class="t-tabs" role="tablist" aria-label="Share card style">
      <button type="button" class="t-tab is-on" id="sc-tab-roll" role="tab" aria-selected="true" aria-controls="sc-pane-roll">Photo + Roll Strip (MyDay / FB)</button>
      <button type="button" class="t-tab" id="sc-tab-card" role="tab" aria-selected="false" aria-controls="sc-pane-card">Classic "I Passed!" Card</button>
    </div>

    <div id="sc-pane-roll" class="t-pane" role="tabpanel" aria-labelledby="sc-tab-roll">
      <div class="t-cols">
        <div>
          <label class="t-lbl" for="rl-sel">1. Select Examination</label>
          <select id="rl-sel" class="t-sel"><option value="">Loading exams…</option></select>
        </div>
        <div>
          <label class="t-lbl" for="rl-find">2. Find Your Name (auto-fills everything)</label>
          <input id="rl-find" class="t-inp" type="search" placeholder="Type surname (min 2 letters)…" autocomplete="off">
        </div>
      </div>
      <ul id="rl-hits" class="t-hits" hidden></ul>
      <div id="rl-picked" class="t-auto-ok" hidden></div>

      <div class="t-file" style="margin-top:12px">
        <label class="t-btn t-btn--pri" for="rl-photo">3. Upload Your Photo</label>
        <input id="rl-photo" type="file" accept="image/*">
        <button type="button" class="t-btn" id="rl-clear" hidden>Remove Photo</button>
        <span class="mu" id="rl-pname" style="font-size:13px">Stays on your device — never uploaded.</span>
      </div>

      <div class="t-cols">
        <div>
          <label class="t-lbl" for="rl-size">Image Size</label>
          <select id="rl-size" class="t-sel">
            <option value="story">FB MyDay / IG Story (1080 &times; 1920)</option>
            <option value="feed">FB / IG Portrait Post (1080 &times; 1350)</option>
            <option value="sq">Square Post (1080 &times; 1080)</option>
          </select>
        </div>
        <div>
          <label class="t-lbl" for="rl-strip-y">Strip Position</label>
          <input id="rl-strip-y" class="t-range" type="range" min="48" max="82" value="66">
        </div>
      </div>
      <div class="t-cols" id="rl-adj" hidden>
        <div>
          <label class="t-lbl" for="rl-zoom">Photo Zoom</label>
          <input id="rl-zoom" class="t-range" type="range" min="100" max="220" value="100">
        </div>
        <div>
          <label class="t-lbl" for="rl-py">Move Photo Up / Down</label>
          <input id="rl-py" class="t-range" type="range" min="0" max="100" value="30">
        </div>
      </div>

      <details class="t-adv">
        <summary>Adjust text manually (optional — auto-filled above)</summary>
        <div class="t-cols">
          <div>
            <label class="t-lbl" for="rl-exam">Examination Title</label>
            <input id="rl-exam" class="t-inp" type="text" maxlength="64" value="PROFESSIONAL EXAM" placeholder="e.g., PHYSICAL THERAPISTS">
          </div>
          <div>
            <label class="t-lbl" for="rl-page">Page No. (optional)</label>
            <input id="rl-page" class="t-inp" type="text" maxlength="24" value="" placeholder="Leave blank if none">
          </div>
        </div>
        <div class="t-cols">
          <div>
            <label class="t-lbl" for="rl-held">Held On</label>
            <input id="rl-held" class="t-inp" type="text" maxlength="44" value="" placeholder="Auto-filled from exam">
          </div>
          <div>
            <label class="t-lbl" for="rl-rel">Released On (optional)</label>
            <input id="rl-rel" class="t-inp" type="text" maxlength="44" value="" placeholder="Auto-filled when available">
          </div>
        </div>
        <div class="t-cols">
          <div>
            <label class="t-lbl" for="rl-seq">Seq. No.</label>
            <input id="rl-seq" class="t-inp" type="text" maxlength="12" value="" placeholder="Auto-filled when selected">
          </div>
          <div>
            <label class="t-lbl" for="rl-name">Full Name</label>
            <input id="rl-name" class="t-inp" type="text" maxlength="56" value="YOUR NAME HERE" placeholder="LASTNAME, FIRSTNAME MIDDLENAME">
          </div>
        </div>
      </details>

      <label class="t-chk"><input type="checkbox" id="rl-wm" checked> Include small site credit in corner</label>
      <p class="mu" style="font-size:13px;margin:8px 0 0"><strong>Privacy &amp; disclaimer:</strong> Your photo stays 100% on your device and is never uploaded. This is an unofficial celebration template, not an official government document. On iPhone/iPad, tap <em>Save to Photos / Share</em> and choose <em>Save Image</em> to save directly to your Photos gallery.</p>
      <div class="t-canvas-wrap"><canvas id="rl-cv" width="1080" height="1920" aria-label="Roll of passers photo card preview"></canvas></div>
      <div class="t-btns" style="justify-content:center">
        <button type="button" class="t-btn t-btn--pri" id="rl-share" hidden>Save to Photos / Share</button>
        <button type="button" class="t-btn" id="rl-dl">Download PNG</button>
      </div>
    </div>

    <div id="sc-pane-card" class="t-pane" role="tabpanel" aria-labelledby="sc-tab-card" hidden>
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
          <input id="sc-exam" class="t-inp" type="text" maxlength="56" value="Registered Professional" placeholder="e.g., Physical Therapist, Nurse">
        </div>
        <div>
          <label class="t-lbl" for="sc-date">Exam Month &amp; Year</label>
          <input id="sc-date" class="t-inp" type="text" maxlength="32" value="December 2026" placeholder="e.g., December 2026">
        </div>
      </div>
      <p class="mu" style="font-size:13px;margin:10px 0 0"><strong>Privacy notice:</strong> Never type your PRC license number, NOA number, or birthdate into shareable images. On iPhone/iPad, tap <em>Save to Photos / Share</em> and choose <em>Save Image</em>.</p>
      <div class="t-canvas-wrap"><canvas id="sc-cv" width="1080" height="1080" aria-label="I Passed share card preview"></canvas></div>
      <div class="t-btns" style="justify-content:center">
        <button type="button" class="t-btn t-btn--pri" id="sc-share" hidden>Save to Photos / Share</button>
        <button type="button" class="t-btn" id="sc-dl">Download PNG (1080 &times; 1080)</button>
      </div>
    </div>
  </section>

  <section class="card t-info">
    <h2>Automatic MyDay &amp; Facebook Card Maker</h2>
    <p>Pick your examination, select your name from the official passer list, and upload your photo — your exam title, date, Seq. No., and full name fill in automatically. Everything runs privately inside your browser.</p>
    <ul>
      <li><strong>Android phones:</strong> Tap <em>Download PNG</em> (saves to Downloads, which appears inside Gallery) or <em>Save to Photos / Share</em> to post straight to FB/IG.</li>
      <li><strong>iPhone &amp; iPad:</strong> Tap <em>Save to Photos / Share</em> &rarr; choose <em>Save Image</em> to send it directly to your Photos app (Safari blocks silent direct saves to Photos from any website).</li>
    </ul>
    <p>After celebrating, review our <a href="/guides/post-exam-timeline-release-to-first-job/">Release Day to First Job Timeline</a> for oath-taking and registration steps.</p>
  </section>
</div>
<script>
(function(){
  var tRoll=document.getElementById("sc-tab-roll"), tCard=document.getElementById("sc-tab-card");
  var pRoll=document.getElementById("sc-pane-roll"), pCard=document.getElementById("sc-pane-card");
  function setTab(which){
    var r=(which==="roll");
    tRoll.classList.toggle("is-on",r); tCard.classList.toggle("is-on",!r);
    tRoll.setAttribute("aria-selected",r?"true":"false");
    tCard.setAttribute("aria-selected",r?"false":"true");
    pRoll.hidden=!r; pCard.hidden=r;
  }
  tRoll.addEventListener("click",function(){ setTab("roll"); });
  tCard.addEventListener("click",function(){ setTab("card"); });

  function enableShareBtn(btn,canvas,fname){
    if(!btn || !canvas.toBlob || !navigator.share) return;
    try{
      canvas.toBlob(function(b){
        if(!b) return;
        try{
          var f=new File([b],fname,{type:"image/png"});
          if(navigator.canShare && navigator.canShare({files:[f]})) btn.hidden=false;
        }catch(e){}
      },"image/png");
    }catch(e){}
  }
  function shareCanvas(canvas,fname,title){
    if(!canvas.toBlob || !navigator.share) return;
    canvas.toBlob(function(b){
      if(!b) return;
      try{
        var f=new File([b],fname,{type:"image/png"});
        navigator.share({files:[f],title:title}).catch(function(){});
      }catch(e){}
    },"image/png");
  }

  // --- Tab 1: Auto-filled Photo + Roll Strip Overlay ---
  var rSel=document.getElementById("rl-sel"), rFind=document.getElementById("rl-find"), rHits=document.getElementById("rl-hits"), rPicked=document.getElementById("rl-picked");
  var rCv=document.getElementById("rl-cv"), rCtx=rCv.getContext("2d");
  var rPhoto=document.getElementById("rl-photo"), rClear=document.getElementById("rl-clear"), rPname=document.getElementById("rl-pname");
  var rAdj=document.getElementById("rl-adj"), rSize=document.getElementById("rl-size"), rStripY=document.getElementById("rl-strip-y");
  var rZoom=document.getElementById("rl-zoom"), rPy=document.getElementById("rl-py");
  var rExam=document.getElementById("rl-exam"), rPage=document.getElementById("rl-page");
  var rHeld=document.getElementById("rl-held"), rRel=document.getElementById("rl-rel");
  var rSeq=document.getElementById("rl-seq"), rName=document.getElementById("rl-name");
  var rWm=document.getElementById("rl-wm"), rShare=document.getElementById("rl-share");
  var userImg=null, exams=[], examCache={}, curExam=null, curOrg="PRC";
  var SIZES={story:[1080,1920], feed:[1080,1350], sq:[1080,1080]};
  var MONO='"Courier New",Courier,ui-monospace,SFMono-Regular,Menlo,monospace';

  function fitText(ctx,text,maxW,startPx,minPx,weight){
    var sz=startPx;
    while(sz>minPx){
      ctx.font=(weight||"400")+" "+sz+"px "+MONO;
      if(ctx.measureText(text).width<=maxW) break;
      sz-=1;
    }
    return sz;
  }
  function drawStudioBg(ctx,W,H){
    var g=ctx.createLinearGradient(0,0,0,H);
    g.addColorStop(0,"#2f3744"); g.addColorStop(0.5,"#1f252e"); g.addColorStop(1,"#11151b");
    ctx.fillStyle=g; ctx.fillRect(0,0,W,H);
    var rg=ctx.createRadialGradient(W*0.5,H*0.33,40,W*0.5,H*0.33,W*0.7);
    rg.addColorStop(0,"rgba(180,195,215,0.22)"); rg.addColorStop(1,"rgba(180,195,215,0)");
    ctx.fillStyle=rg; ctx.fillRect(0,0,W,H);
    ctx.save();
    ctx.fillStyle="rgba(255,255,255,0.08)";
    var cx=W/2, cy=H*0.32;
    ctx.beginPath(); ctx.arc(cx,cy,W*0.11,0,Math.PI*2); ctx.fill();
    ctx.beginPath(); ctx.ellipse(cx,cy+W*0.30,W*0.26,W*0.22,0,Math.PI,0,false); ctx.fill();
    ctx.fillStyle="rgba(255,255,255,0.52)";
    ctx.textAlign="center";
    ctx.font="600 30px system-ui,-apple-system,sans-serif";
    ctx.fillText("Tap Upload Your Photo above",cx,H*0.54);
    ctx.restore();
  }
  function drawCoverPhoto(ctx,img,W,H,zoomPct,pyPct){
    var iw=img.naturalWidth||img.width, ih=img.naturalHeight||img.height;
    if(!iw||!ih) return;
    var baseScale=Math.max(W/iw,H/ih);
    var scale=baseScale*(zoomPct/100);
    var dw=iw*scale, dh=ih*scale;
    var dx=(W-dw)/2;
    var maxShift=Math.max(0,dh-H);
    var dy=-maxShift*(pyPct/100);
    ctx.drawImage(img,dx,dy,dw,dh);
  }
  function drawRoll(){
    var dims=SIZES[rSize.value]||SIZES.story;
    var W=dims[0], H=dims[1];
    if(rCv.width!==W||rCv.height!==H){ rCv.width=W; rCv.height=H; }
    rCtx.clearRect(0,0,W,H);
    if(userImg){
      drawCoverPhoto(rCtx,userImg,W,H,parseFloat(rZoom.value)||100,parseFloat(rPy.value)||30);
    } else {
      drawStudioBg(rCtx,W,H);
    }

    var marginX=Math.round(W*0.075);
    var boxW=W-marginX*2;
    var padX=Math.round(boxW*0.036);
    var topBoxH=222, gapH=32, botBoxH=66;
    var totalH=topBoxH+gapH+botBoxH;
    var maxY=H-totalH-56;
    var topY=Math.min(maxY,Math.max(40,Math.round(H*(parseFloat(rStripY.value)||66)/100)));

    rCtx.save();
    rCtx.shadowColor="rgba(0,0,0,0.28)";
    rCtx.shadowBlur=24;
    rCtx.shadowOffsetY=6;
    rCtx.fillStyle="#ffffff";
    rCtx.fillRect(marginX,topY,boxW,topBoxH);
    rCtx.fillRect(marginX,topY+topBoxH+gapH,boxW,botBoxH);
    rCtx.restore();

    rCtx.fillStyle="#111111";
    rCtx.textAlign="left";
    rCtx.textBaseline="alphabetic";
    var pageTxt=(rPage.value||"").trim();
    var leftMaxW=pageTxt?boxW*0.72:(boxW-padX*2);
    var org=String(curOrg||"PRC").toUpperCase();
    var h1=(org==="PRC")?"Roll of Successful Examinees in the":("List of Successful Examinees ("+org+")");
    var examRaw=(rExam.value||"PROFESSIONALS").trim().toUpperCase();
    var examTxt=(org==="PRC")?("LICENSURE EXAMINATION FOR "+examRaw):examRaw;
    var tx=marginX+padX;
    var yL=topY+48;

    rCtx.font="400 "+fitText(rCtx,h1,leftMaxW,22,14,"400")+"px "+MONO;
    rCtx.fillText(h1,tx,yL);
    yL+=30;
    rCtx.font="400 "+fitText(rCtx,examTxt,leftMaxW,22,14,"400")+"px "+MONO;
    rCtx.fillText(examTxt,tx,yL);
    var hRaw=(rHeld.value||"").trim();
    if(hRaw){
      yL+=30;
      var heldTxt="Held on "+hRaw.toUpperCase();
      rCtx.font="400 "+fitText(rCtx,heldTxt,leftMaxW,22,14,"400")+"px "+MONO;
      rCtx.fillText(heldTxt,tx,yL);
    }
    var relRaw=(rRel.value||"").trim();
    if(relRaw){
      yL+=30;
      var relTxt="Released on "+relRaw.toUpperCase();
      rCtx.font="400 "+fitText(rCtx,relTxt,leftMaxW,22,14,"400")+"px "+MONO;
      rCtx.fillText(relTxt,tx,yL);
    }

    if(pageTxt){
      rCtx.textAlign="right";
      var pLine="Page: "+pageTxt;
      var pSz=fitText(rCtx,pLine,boxW*0.26,21,14,"400");
      rCtx.font="400 "+pSz+"px "+MONO;
      rCtx.fillText(pLine,marginX+boxW-padX,topY+98);
      rCtx.textAlign="left";
    }

    var seqTxt=(rSeq.value||"").trim();
    rCtx.font="400 21px "+MONO;
    if(seqTxt){
      rCtx.fillText("Seq. No.",tx+12,topY+196);
      rCtx.fillText("N a m e",tx+boxW*0.26,topY+196);
    } else {
      rCtx.fillText("N a m e",tx,topY+196);
    }

    var by=topY+topBoxH+gapH+46;
    var nameTxt=(rName.value||"YOUR NAME HERE").trim().toUpperCase();
    if(seqTxt){
      var sSz=fitText(rCtx,seqTxt,boxW*0.20,36,22,"400");
      rCtx.font="400 "+sSz+"px "+MONO;
      rCtx.fillText(seqTxt,tx+12,by);
    }
    var nameX=seqTxt?(tx+boxW*0.26):tx;
    var nameMaxW=boxW-padX*2-(seqTxt?boxW*0.26:0);
    var nSz=fitText(rCtx,nameTxt,nameMaxW,36,18,"400");
    rCtx.font="400 "+nSz+"px "+MONO;
    rCtx.fillText(nameTxt,nameX,by);

    if(rWm.checked){
      var host=(location.hostname||"phexamresult.com").replace(/^www\\./,"");
      rCtx.save();
      rCtx.textAlign="center";
      rCtx.font="500 21px system-ui,-apple-system,sans-serif";
      rCtx.fillStyle="rgba(255,255,255,0.82)";
      rCtx.shadowColor="rgba(0,0,0,0.65)";
      rCtx.shadowBlur=6;
      rCtx.fillText("Celebration template · "+host,W/2,H-22);
      rCtx.restore();
    }
    enableShareBtn(rShare,rCv,"i-passed-roll-"+rSize.value+".png");
  }

  function applyExamMeta(meta){
    if(!meta) return;
    curOrg=meta.source_org||"PRC";
    rExam.value=String(meta.exam||"").toUpperCase();
    rHeld.value=meta.held_on||(meta.month&&meta.year?(meta.month+" "+meta.year):"");
    rRel.value=meta.published_on||"";
    rPage.value="";
    var scEx=document.getElementById("sc-exam"), scDt=document.getElementById("sc-date");
    if(scEx && meta.exam) scEx.value=meta.exam;
    if(scDt && meta.month && meta.year) scDt.value=meta.month+" "+meta.year;
    drawRoll();
    if(typeof draw==="function") draw();
  }
  function applyPasser(row){
    if(!row) return;
    rSeq.value=String(row[0]==null?"":row[0]);
    rName.value=String(row[1]||"").toUpperCase();
    var scNm=document.getElementById("sc-name");
    if(scNm) scNm.value=String(row[1]||"");
    rPicked.hidden=false;
    rPicked.textContent="Selected: #"+rSeq.value+" — "+rName.value+". Now upload your photo below!";
    rHits.hidden=true;
    drawRoll();
    if(typeof draw==="function") draw();
  }
  async function loadExam(slug){
    if(!slug) return null;
    if(!examCache[slug]){
      try{ examCache[slug]=await (await fetch("/data/"+encodeURIComponent(slug)+".json")).json(); }
      catch(e){ return null; }
    }
    curExam=examCache[slug];
    if(curExam && curExam.meta) applyExamMeta(curExam.meta);
    return curExam;
  }
  function renderHits(){
    var q=(rFind.value||"").trim().toUpperCase();
    rHits.replaceChildren();
    if(!curExam || !Array.isArray(curExam.passers) || q.length<2){ rHits.hidden=true; return; }
    var hits=curExam.passers.filter(function(p){
      return String(p[1]||"").toUpperCase().indexOf(q)>=0;
    }).slice(0,25);
    if(!hits.length){ rHits.hidden=true; return; }
    hits.forEach(function(row){
      var li=document.createElement("li");
      var btn=document.createElement("button");
      btn.type="button";
      var spN=document.createElement("span"); spN.textContent=String(row[1]||"");
      var spS=document.createElement("span"); spS.className="mu"; spS.textContent="#"+String(row[0]==null?"":row[0]);
      btn.append(spN,spS);
      btn.addEventListener("click",function(){ rFind.value=String(row[1]||""); applyPasser(row); });
      li.appendChild(btn);
      rHits.appendChild(li);
    });
    rHits.hidden=false;
  }

  rSel.addEventListener("change",function(){
    rSeq.value=""; rPicked.hidden=true; rFind.value=""; rHits.hidden=true;
    loadExam(rSel.value).then(function(){ renderHits(); });
  });
  rFind.addEventListener("input",renderHits);
  rPhoto.addEventListener("change",function(){
    var f=rPhoto.files && rPhoto.files[0];
    if(!f) return;
    var reader=new FileReader();
    reader.onload=function(ev){
      var img=new Image();
      img.onload=function(){
        userImg=img; rClear.hidden=false; rAdj.hidden=false;
        rPname.textContent=f.name+" (local only)";
        drawRoll();
      };
      img.src=ev.target.result;
    };
    reader.readAsDataURL(f);
  });
  rClear.addEventListener("click",function(){
    userImg=null; rPhoto.value=""; rClear.hidden=true; rAdj.hidden=true;
    rPname.textContent="Stays on your device — never uploaded.";
    drawRoll();
  });
  [rSize,rStripY,rZoom,rPy,rExam,rPage,rHeld,rRel,rSeq,rName,rWm].forEach(function(el){
    el.addEventListener("input",drawRoll);
    el.addEventListener("change",drawRoll);
  });
  rShare.addEventListener("click",function(){
    shareCanvas(rCv,"i-passed-roll-"+rSize.value+".png","I Passed! Photo Card");
  });
  document.getElementById("rl-dl").addEventListener("click",function(){
    var a=document.createElement("a");
    a.download="i-passed-roll-"+rSize.value+".png";
    a.href=rCv.toDataURL("image/png");
    document.body.appendChild(a);
    a.click();
    a.remove();
  });

  // --- Tab 2: Classic Square "I Passed!" Card ---
  var cv=document.getElementById("sc-cv"), ctx=cv.getContext("2d");
  var nm=document.getElementById("sc-name"), ex=document.getElementById("sc-exam"), dt=document.getElementById("sc-date"), th=document.getElementById("sc-theme");
  var scShare=document.getElementById("sc-share");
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
    enableShareBtn(scShare,cv,"i-passed-card.png");
  }
  [nm,ex,dt,th].forEach(function(el){ el.addEventListener("input",draw); el.addEventListener("change",draw); });
  scShare.addEventListener("click",function(){ shareCanvas(cv,"i-passed-card.png","I Passed!"); });
  document.getElementById("sc-dl").onclick=function(){
    var a=document.createElement("a");
    a.download="i-passed-card.png";
    a.href=cv.toDataURL("image/png");
    document.body.appendChild(a);
    a.click();
    a.remove();
  };

  var params=new URLSearchParams(location.search||"");
  var qExam=params.get("exam")||"", qSeq=params.get("seq")||"";
  fetch("/data/dashboard.json").then(function(r){ return r.json(); }).then(function(d){
    exams=(d&&Array.isArray(d.exams))?d.exams:[];
    rSel.replaceChildren();
    if(!exams.length){
      var o0=document.createElement("option"); o0.value=""; o0.textContent="No live exams yet"; rSel.appendChild(o0);
      return;
    }
    exams.forEach(function(e){
      var o=document.createElement("option");
      o.value=e.slug;
      o.textContent=e.exam+" · "+e.month+" "+e.year;
      rSel.appendChild(o);
    });
    var pick=exams.some(function(e){ return e.slug===qExam; })?qExam:exams[0].slug;
    rSel.value=pick;
    loadExam(pick).then(function(exData){
      if(qSeq && exData && Array.isArray(exData.passers)){
        var hit=exData.passers.find(function(p){ return String(p[0])===String(qSeq); });
        if(hit){ rFind.value=String(hit[1]||""); applyPasser(hit); }
      }
    });
  }).catch(function(){
    rSel.replaceChildren();
    var oe=document.createElement("option"); oe.value=""; oe.textContent="Could not load exams — use manual box below"; rSel.appendChild(oe);
  });

  drawRoll();
  draw();
})();
</script>
"""
    return shell(
        head, FOOT,
        "I Passed! Auto Photo & Roll Strip Maker (MyDay / FB) – PH Exam Result",
        "Pick your exam and name to auto-fill your Roll of Successful Examinees strip, upload your own photo, and save/share for Facebook MyDay or Instagram Stories.",
        "tools/share-card/",
        "FREE TOOL",
        "I Passed! Share Card Maker",
        "Pick your exam and name — everything fills in automatically. Upload your photo and save/share privately.",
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
        '<p class="t-card__desc">Upload your photo for a FB MyDay / IG Story Roll-of-Passers overlay or make a classic 1080&times;1080 celebration card privately.</p>'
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
