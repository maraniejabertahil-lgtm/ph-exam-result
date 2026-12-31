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
.t-card{display:flex;flex-direction:column;gap:8px;background:#fff;border:1px solid rgba(9,25,54,.07);border-radius:22px;padding:18px;text-decoration:none;color:var(--text);box-shadow:var(--shadow-sm);transition:border-color .15s,transform .15s}
.t-card:hover{border-color:var(--pri,#02344d);transform:translateY(-2px)}
.t-card__tag{font-size:12px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--pri,#02344d)}
.t-card__title{font-size:1.08rem;font-weight:700;margin:0;color:var(--text)}
.t-card__desc{font-size:14px;line-height:1.58;color:var(--mu);margin:0;flex:1}
.t-card__go{font-size:13.5px;font-weight:700;color:var(--pri,#02344d);margin-top:4px}
.t-wrap{max-width:780px;margin:0 auto;text-align:left}
.t-back{display:inline-flex;align-items:center;gap:6px;font-size:14px;font-weight:600;color:var(--pri,#02344d);text-decoration:none;margin:2px 0 12px}
.t-back:hover{text-decoration:underline}
.t-tabs{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:14px}
.t-tab{padding:10px 14px;border-radius:4px 18px 4px 18px;border:1px solid var(--line);background:#fff;color:var(--text);font:700 14px inherit;cursor:pointer;min-height:46px;text-align:center;transition:background-color .15s,color .15s,border-color .15s}
.t-tab:hover{border-color:var(--pri,#02344d)}
.t-tab.is-on{background:linear-gradient(135deg,#091936,#02344d);border-color:#091936;color:#fff}
.t-pane[hidden]{display:none}
.t-row{display:grid;grid-template-columns:1.6fr .8fr .8fr auto;gap:8px;align-items:center;margin-bottom:8px}
.t-row-hd{font-size:12.5px;font-weight:700;color:var(--mu);margin-bottom:6px}
.t-inp,.t-sel{width:100%;min-height:46px;padding:10px 12px;border:1px solid var(--line);border-radius:12px;background:#fff;color:var(--text);font:inherit;font-size:16px}
.t-lbl{display:block;font-size:13.5px;font-weight:600;margin:10px 0 4px;color:var(--text)}
.t-cols{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.t-btns{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}
.t-btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;padding:10px 16px;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--text);font:600 14.5px inherit;cursor:pointer;min-height:42px}
.t-btn:hover{border-color:var(--pri,#02344d);color:var(--pri,#02344d)}
.t-btn--pri{background:linear-gradient(135deg,#091936,#02344d);border-color:#091936;color:#fff}
.t-btn--pri:hover{background:#091936;border-color:#091936;color:#fff}
.t-btn--del{padding:8px 11px;min-height:40px;color:#b42318}
.t-res{margin-top:16px;padding:16px;border-radius:12px;border:1px solid var(--line);background:var(--bg)}
.t-res__big{font-size:2rem;font-weight:700;line-height:1.15;margin:4px 0}
.t-break{margin-top:8px;font-size:13.5px;color:var(--mu);line-height:1.55}
.t-badge{display:inline-block;padding:4px 10px;border-radius:8px;font-size:13px;font-weight:700;margin-top:4px}
.t-badge--pass{background:#e6f6ec;color:#116b36}
.t-badge--warn{background:#fff4e5;color:#9a4d00}
.t-badge--fail{background:#fdecea;color:#a4261c}
.t-info{margin-top:18px;font-size:14.5px;line-height:1.68;color:var(--text)}
.t-info h2{font-size:1.14rem;margin:16px 0 6px;color:var(--text)}
.t-info h2:first-child{margin-top:0}
.t-info p,.t-info li{margin:0 0 8px}
.t-info ul{padding-left:20px;margin:0 0 10px}
.t-info a{color:var(--pri,#02344d);font-weight:600;text-decoration:none}
.t-info a:hover{text-decoration:underline}
.t-notice{background:linear-gradient(135deg,#091936 0%,#02344d 100%);color:#fff;border-radius:18px;padding:18px 20px;margin:0 0 14px;text-align:left;box-shadow:0 12px 28px -12px rgba(9,25,54,.28)}
.t-notice__eye{font-size:11.5px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:#d7e8f2;margin:0 0 4px}
.t-notice h2{font-size:1.25rem;margin:0 0 6px;color:#fff}
.t-notice p{font-size:14px;line-height:1.58;color:rgba(255,255,255,.92);margin:0 0 12px}
.t-notice__btns{display:flex;flex-wrap:wrap;gap:8px}
.t-notice__btns a{display:inline-flex;align-items:center;padding:8px 14px;border-radius:999px;font-size:13.5px;font-weight:700;text-decoration:none;background:#fff;color:#091936}
.t-notice__btns a.ghost{background:transparent;color:#fff;border:1.5px solid rgba(255,255,255,.55)}
.t-file{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0}
.t-file input[type=file]{display:none}
.t-range{width:100%;accent-color:var(--pri,#02344d);margin:4px 0 2px}
.t-chk{display:inline-flex;align-items:center;gap:7px;font-size:13.5px;color:var(--text);cursor:pointer;margin-top:8px}
.t-hits{list-style:none;margin:6px 0 0;padding:0;max-height:190px;overflow-y:auto;border:1px solid var(--line);border-radius:10px;background:var(--bg)}
.t-hits[hidden]{display:none}
.t-hits li button{width:100%;text-align:left;padding:9px 11px;border:0;border-bottom:1px solid var(--line);background:transparent;color:var(--text);font:500 13.5px inherit;cursor:pointer;display:flex;justify-content:space-between;gap:8px}
.t-hits li:last-child button{border-bottom:0}
.t-hits li button:hover{background:rgba(2,52,77,.09);color:var(--pri,#02344d)}
.t-auto-ok{margin:8px 0 0;padding:8px 11px;border-radius:10px;background:rgba(2,52,77,.08);color:var(--text);font-size:13.5px;line-height:1.45}
.t-lock{padding:24px 16px;border:1px dashed var(--line);border-radius:12px;text-align:center;color:var(--mu);background:var(--bg);font-size:14px;line-height:1.5;margin-top:12px}
.t-lock[hidden]{display:none}
.t-btn:disabled{opacity:.45;cursor:not-allowed}
.t-canvas-wrap{max-width:420px;margin:16px auto 0;border:1px solid var(--line);border-radius:14px;overflow:hidden;background:#1f2937}
.t-canvas-wrap canvas,.t-canvas-wrap img{width:100%;height:auto;display:block}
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
    <p>Each Professional Regulation Commission (PRC) board assigns official percentage weights to every examination subject inside its official <strong>Examination Program</strong> and Syllabi. Your final general average is computed as the sum of each subject score multiplied by its percentage share of 100%.</p>
    <ul>
      <li><strong>General Average &amp; Subject Floors:</strong> Most PRC boards require at least a <strong>75.00%</strong> general weighted average alongside a minimum subject rating floor (commonly <strong>50%</strong> or <strong>60%</strong> depending on the profession&#39;s regulatory law). Falling below the minimum floor in a heavily weighted or restricted subject can cause non-passing or conditional status even if your overall average clears 75%.</li>
      <li><strong>Equal vs. Unequal Weights:</strong> Some examinations split subjects evenly (such as 25% &times; 4 subjects or 20% &times; 5 subjects for Nursing), whereas technical boards—such as Civil Engineering, Mechanical Engineering, Electronics Engineering, and Accountancy—assign higher percentages (30% to 40%) to core professional modules.</li>
      <li><strong>Verify Official Programs:</strong> Check the official Examination Program for your board on <a href="https://www.prc.gov.ph" rel="noopener" target="_blank">prc.gov.ph</a> before entering custom weights, and remember this calculator provides an unofficial study estimate only.</li>
    </ul>
    <h2>Using Your Pre-Board Results to Prioritize Review</h2>
    <p>When adjusting your weekly study schedule during review season, apply the biggest time blocks to high-weight subjects where your practice score currently trails by the largest margin. Raising a 40%-weight module by 5 percentage points adds 2.00 full points to your final board rating—twice the impact of a 20%-weight subject.</p>
    <p>Related reading: <a href="/guides/how-board-passing-rates-work/">How Board Exam Passing Rates Work</a>, <a href="/guides/how-to-read-prc-rating-sheet/">How to Read Your PRC Rating Sheet</a>, and <a href="/guides/licensure-first-timer-vs-repeater-strategy/">First-Timer vs. Repeater Strategy</a>.</p>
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


def _share_card(head, FOOT, status=None, has_exams=False):
    notice_html = ""
    if not has_exams:
        from upcoming import next_upcoming
        nx_list = next_upcoming(status, limit=1)
        if nx_list:
            nx = nx_list[0]
            nx_date = nx.get("release_text") or nx.get("release_date") or ""
            nx_msg = (
                f'Next expected PRC release: <strong>{E(nx.get("exam", ""))}</strong> &mdash; '
                f'expected <strong>{E(nx_date)}</strong>. '
            )
        else:
            nx_msg = "Check the upcoming schedule for the next target release date. "
        notice_html = (
            '<div id="sc-empty-notice" class="t-notice">'
            '<p class="t-notice__eye">Waiting for Next Official Release</p>'
            '<h2>Share Cards Unlock Automatically on Release Day</h2>'
            f'<p>{nx_msg}Because manual typing is disabled to prevent fake cards, this tool '
            'activates as soon as an official List of Passers is published.</p>'
            '<div class="t-notice__btns">'
            '<a href="/upcoming/">View Upcoming Releases &rarr;</a>'
            '<a class="ghost" href="/tools/csc-checker/">Try CSC Score Checker</a>'
            '</div></div>'
        )
    else:
        notice_html = '<div id="sc-empty-notice" class="t-notice" hidden></div>'
    inner = '\n<div class="t-wrap">\n  <a class="t-back" href="/tools/">&larr; All Free Tools</a>\n  ' + notice_html + """
  <section class="card">
    <div class="t-cols">
      <div>
        <label class="t-lbl" for="rl-sel">1. Select Examination</label>
        <select id="rl-sel" class="t-sel"><option value="">Loading official exams…</option></select>
      </div>
      <div>
        <label class="t-lbl" for="rl-find">2. Search Official Passer Name</label>
        <input id="rl-find" class="t-inp" type="search" placeholder="Type surname (min 2 letters)…" autocomplete="off">
      </div>
    </div>
    <ul id="rl-hits" class="t-hits" hidden></ul>
    <div id="rl-picked" class="t-auto-ok" hidden></div>
    <p class="mu" style="font-size:13px;margin:8px 0 12px">Cards only use names verified on the official list above — manual name, date, and Seq. No. typing is disabled.</p>

    <div class="t-tabs" role="tablist" aria-label="Share card style">
      <button type="button" class="t-tab is-on" id="sc-tab-card" role="tab" aria-selected="true" aria-controls="sc-pane-card">Classic "I Passed!" Card</button>
      <button type="button" class="t-tab" id="sc-tab-roll" role="tab" aria-selected="false" aria-controls="sc-pane-roll">Photo + Official Strip (MyDay / FB)</button>
    </div>

    <div id="sc-pane-roll" class="t-pane" role="tabpanel" aria-labelledby="sc-tab-roll" hidden>
      <div class="t-file">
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
      <div id="rl-lock" class="t-lock">Select your examination and tap your official name above to crop the real official screenshot (with watermark &amp; page #) onto your photo.</div>
      <div id="rl-prev" hidden>
        <div class="t-canvas-wrap">
          <canvas id="rl-cv" width="1080" height="1920" hidden aria-hidden="true"></canvas>
          <img id="rl-img" alt="Photo with cropped official List of Passers screenshot">
        </div>
        <p id="rl-meta" class="mu" style="font-size:12.5px;text-align:center;margin:6px 0 2px;font-weight:600"></p>
        <p class="mu" style="font-size:12.5px;text-align:center;margin:2px 0 0">iPhone/iPad: tap <strong>Save to Photos / Share</strong> &rarr; <em>Save Image</em>, or press &amp; hold the picture above &rarr; <em>Save to Photos</em>.</p>
      </div>
      <div class="t-btns" style="justify-content:center">
        <button type="button" class="t-btn t-btn--pri" id="rl-share" hidden disabled>Save to Photos / Share</button>
        <button type="button" class="t-btn" id="rl-dl" disabled>Download PNG</button>
        <button type="button" class="t-btn" id="rl-go-card" hidden>Use Classic Card Instead</button>
      </div>
    </div>

    <div id="sc-pane-card" class="t-pane" role="tabpanel" aria-labelledby="sc-tab-card">
      <div class="t-cols">
        <div>
          <label class="t-lbl" for="sc-theme">Color Theme</label>
          <select id="sc-theme" class="t-sel">
            <option value="blue">Classic Blue</option>
            <option value="green">Emerald Green</option>
            <option value="gold">Royal Navy &amp; Gold</option>
            <option value="dark">Midnight Slate</option>
          </select>
        </div>
        <div style="display:flex;align-items:flex-end">
          <p class="mu" style="font-size:13px;margin:0 0 8px">Uses the verified official name and exam selected in Steps 1 &amp; 2 above.</p>
        </div>
      </div>
      <div id="sc-lock" class="t-lock">Select your examination and tap your official name above to generate your verified celebration card.</div>
      <div id="sc-prev" hidden>
        <div class="t-canvas-wrap">
          <canvas id="sc-cv" width="1080" height="1080" hidden aria-hidden="true"></canvas>
          <img id="sc-img" alt="I Passed share card preview">
        </div>
        <p class="mu" style="font-size:12.5px;text-align:center;margin:6px 0 0">iPhone/iPad: tap <strong>Save to Photos / Share</strong> &rarr; <em>Save Image</em>, or press &amp; hold the picture above &rarr; <em>Save to Photos</em>.</p>
      </div>
      <div class="t-btns" style="justify-content:center">
        <button type="button" class="t-btn t-btn--pri" id="sc-share" hidden disabled>Save to Photos / Share</button>
        <button type="button" class="t-btn" id="sc-dl" disabled>Download PNG (1080 &times; 1080)</button>
      </div>
    </div>
  </section>

  <section class="card t-info">
    <h2>Real Official Screenshots &amp; Anti-Fake Protection</h2>
    <p>On the Photo + Official Strip tab, this tool captures your verified entry directly from the official release document when indexed (preserving the official seal and page reference) — no fake text is redrawn. Manual name, Seq. No., and date inputs are disabled everywhere on this page.</p>
    <ul>
      <li><strong>Android phones:</strong> Tap <em>Download PNG</em> (saves to Downloads, which appears inside Gallery) or <em>Save to Photos / Share</em> to post straight to FB/IG.</li>
      <li><strong>iPhone &amp; iPad:</strong> Tap <em>Save to Photos / Share</em> &rarr; choose <em>Save Image</em>, or press &amp; hold the preview image &rarr; <em>Save to Photos</em>.</li>
    </ul>
    <p>Your photo stays 100% private inside your browser and is never uploaded. This is an unofficial celebration template, not an official government document or license — employers should always verify directly with the issuing agency. See our <a href="/guides/post-exam-timeline-release-to-first-job/">Release Day to First Job Timeline</a> for next steps.</p>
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

  var blobCache={};
  function syncPreview(key,canvas,imgEl,btn,fname){
    if(imgEl){
      try{ imgEl.src=canvas.toDataURL("image/png"); }catch(e){}
    }
    blobCache[key]=null;
    if(btn){ btn.hidden=true; btn.disabled=true; }
    if(!canvas.toBlob || !navigator.share) return;
    try{
      canvas.toBlob(function(b){
        if(!b) return;
        blobCache[key]={blob:b,fname:fname};
        if(btn){
          try{
            var f=new File([b],fname,{type:"image/png"});
            if(navigator.canShare && navigator.canShare({files:[f]})){
              btn.hidden=false; btn.disabled=false;
            }
          }catch(e){}
        }
      },"image/png");
    }catch(e){}
  }
  function shareCached(key,title){
    var item=blobCache[key];
    if(!item || !navigator.share) return;
    try{
      var f=new File([item.blob],item.fname,{type:"image/png"});
      navigator.share({files:[f],title:title}).catch(function(){});
    }catch(e){}
  }

  var rSel=document.getElementById("rl-sel"), rFind=document.getElementById("rl-find"), rHits=document.getElementById("rl-hits"), rPicked=document.getElementById("rl-picked");
  var rCv=document.getElementById("rl-cv"), rCtx=rCv.getContext("2d"), rImg=document.getElementById("rl-img");
  var rLock=document.getElementById("rl-lock"), rPrev=document.getElementById("rl-prev"), rMeta=document.getElementById("rl-meta");
  var rPhoto=document.getElementById("rl-photo"), rClear=document.getElementById("rl-clear"), rPname=document.getElementById("rl-pname");
  var rAdj=document.getElementById("rl-adj"), rSize=document.getElementById("rl-size"), rStripY=document.getElementById("rl-strip-y");
  var rZoom=document.getElementById("rl-zoom"), rPy=document.getElementById("rl-py");
  var rShare=document.getElementById("rl-share"), rDl=document.getElementById("rl-dl"), rGoCard=document.getElementById("rl-go-card");

  var cv=document.getElementById("sc-cv"), ctx=cv.getContext("2d"), scImg=document.getElementById("sc-img");
  var scLock=document.getElementById("sc-lock"), scPrev=document.getElementById("sc-prev");
  var th=document.getElementById("sc-theme"), scShare=document.getElementById("sc-share"), scDl=document.getElementById("sc-dl");

  var userImg=null, exams=[], examCache={}, cropCache={}, imgCache={}, curExam=null, curSlug="", verified=null, curCrop=null;
  var SIZES={story:[1080,1920], feed:[1080,1350], sq:[1080,1080]};
  var THEMES={
    blue:{a:"#0a5cd6",b:"#0f2c6b",acc:"#ffd166",txt:"#ffffff",sub:"#dbe9ff"},
    green:{a:"#15803d",b:"#064e3b",acc:"#fde047",txt:"#ffffff",sub:"#dcfce7"},
    gold:{a:"#1e293b",b:"#0f172a",acc:"#f5b73b",txt:"#ffffff",sub:"#e2e8f0"},
    dark:{a:"#27272a",b:"#09090b",acc:"#60a5fa",txt:"#ffffff",sub:"#d4d4d8"}
  };

  function wrapText(c,text,maxW,maxLines){
    var words=String(text||"").trim().split(/\\s+/), lines=[], cur="";
    for(var i=0;i<words.length;i++){
      var test=cur?cur+" "+words[i]:words[i];
      if(c.measureText(test).width>maxW && cur){ lines.push(cur); cur=words[i]; if(lines.length>=maxLines-1) break; }
      else cur=test;
    }
    if(cur) lines.push(cur);
    return lines;
  }
  function drawStudioBg(c,W,H){
    var g=c.createLinearGradient(0,0,W,H);
    g.addColorStop(0,"#121927"); g.addColorStop(0.55,"#0f172a"); g.addColorStop(1,"#090d16");
    c.fillStyle=g; c.fillRect(0,0,W,H);
    c.save();
    c.globalAlpha=0.14;
    c.fillStyle="#3b82f6"; c.beginPath(); c.arc(W*0.82,H*0.18,W*0.42,0,Math.PI*2); c.fill();
    c.fillStyle="#22c55e"; c.beginPath(); c.arc(W*0.15,H*0.84,W*0.35,0,Math.PI*2); c.fill();
    c.restore();
    c.save();
    c.textAlign="center"; c.fillStyle="rgba(255,255,255,0.45)";
    c.font="600 28px system-ui,-apple-system,sans-serif";
    c.fillText("Upload your own photo above",W/2,H*0.30);
    c.font="400 21px system-ui,-apple-system,sans-serif";
    c.fillText("Stays private on your device",W/2,H*0.335);
    c.restore();
  }
  function drawCoverPhoto(c,img,W,H,zoomPct,pyPct){
    var z=Math.max(1,zoomPct/100);
    var scale=Math.max(W/img.width,H/img.height)*z;
    var dw=img.width*scale, dh=img.height*scale;
    c.drawImage(img,(W-dw)/2,(H-dh)*(pyPct/100),dw,dh);
  }
  function safeFile(name,suffix){
    var s=String(name||"").toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"")||"passer";
    return s+suffix;
  }
  function lockRoll(msg,showAlt){
    rPrev.hidden=true; rLock.hidden=false; rLock.textContent=msg;
    rDl.disabled=true; rShare.hidden=true; rShare.disabled=true;
    rGoCard.hidden=!showAlt; blobCache.roll=null;
  }
  function lockCard(msg){
    scPrev.hidden=true; scLock.hidden=false; scLock.textContent=msg;
    scDl.disabled=true; scShare.hidden=true; scShare.disabled=true;
    blobCache.card=null;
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
  async function loadCropIndex(slug){
    if(!slug) return null;
    if(slug in cropCache) return cropCache[slug];
    try{
      var r=await fetch("/scans/"+encodeURIComponent(slug)+"/crop_index.json");
      cropCache[slug]=r.ok?(await r.json()):null;
    }catch(e){ cropCache[slug]=null; }
    return cropCache[slug];
  }
  function drawRoll(){
    if(!verified){
      lockRoll("Select your examination and tap your official name above to crop the real official screenshot (with watermark & page #) onto your photo.",false);
      return;
    }
    if(!curCrop){
      lockRoll("The official "+verified.org+" document excerpt isn't available for this release yet. No fake strip is generated — you can use the Classic 'I Passed!' Card tab with your verified name instead.",true);
      return;
    }
    var dim=SIZES[rSize.value]||SIZES.story, W=dim[0], H=dim[1];
    if(rCv.width!==W || rCv.height!==H){ rCv.width=W; rCv.height=H; }
    rCtx.clearRect(0,0,W,H);
    if(userImg){
      drawCoverPhoto(rCtx,userImg,W,H,parseFloat(rZoom.value)||100,parseFloat(rPy.value)||30);
    } else {
      drawStudioBg(rCtx,W,H);
    }
    var im=curCrop.im, hdr=curCrop.hdr, row=curCrop.row;
    var IW=im.naturalWidth, IH=im.naturalHeight;
    var hx=Math.round(hdr[0]*IW), hy=Math.round(hdr[1]*IH), hw=Math.round((hdr[2]-hdr[0])*IW), hh=Math.round((hdr[3]-hdr[1])*IH);
    var rx=Math.round(row[1]*IW), ry=Math.round(row[2]*IH), rw=Math.round((row[3]-row[1])*IW), rh=Math.round((row[4]-row[2])*IH);
    var targetW=Math.round(W*0.88);
    var hDrawH=Math.round(targetW*(hh/hw));
    var rDrawH=Math.round(targetW*(rh/rw));
    var gapH=Math.round(targetW*0.026);
    var totalH=hDrawH+gapH+rDrawH;
    var maxY=Math.max(40,H-totalH-62);
    var topY=Math.min(maxY,Math.max(40,Math.round(H*(parseFloat(rStripY.value)||66)/100)));
    var dx=Math.round((W-targetW)/2);
    rCtx.save();
    rCtx.shadowColor="rgba(0,0,0,0.34)"; rCtx.shadowBlur=24; rCtx.shadowOffsetY=6;
    // Draw the exact real official PDF header strip and passer row strip (watermark & Page # intact)
    rCtx.drawImage(im,hx,hy,hw,hh,dx,topY,targetW,hDrawH);
    rCtx.drawImage(im,rx,ry,rw,rh,dx,topY+hDrawH+gapH,targetW,rDrawH);
    rCtx.restore();

    var host=(location.hostname||"phexamresult.com").replace(/^www\\./,"");
    rCtx.save();
    rCtx.textAlign="center";
    rCtx.font="500 20px system-ui,-apple-system,sans-serif";
    rCtx.fillStyle="rgba(255,255,255,0.88)";
    rCtx.shadowColor="rgba(0,0,0,0.7)"; rCtx.shadowBlur=6;
    rCtx.fillText("Real cropped "+verified.org+" PDF · Page "+curCrop.page+" of "+curCrop.total+" · "+host,W/2,H-24);
    rCtx.restore();

    rLock.hidden=true; rPrev.hidden=false; rDl.disabled=false; rGoCard.hidden=true;
    rMeta.textContent="Real cropped screenshot · Official "+verified.org+" PDF, Page "+curCrop.page+" of "+curCrop.total+" (watermark intact)";
    syncPreview("roll",rCv,rImg,rShare,safeFile(verified.name,"-official-photo-"+rSize.value+".png"));
  }
  function drawCard(){
    if(!verified){
      lockCard("Select your examination and tap your official name above to generate your verified celebration card.");
      return;
    }
    var c=THEMES[th.value]||THEMES.blue, W=1080, H=1080;
    var g=ctx.createLinearGradient(0,0,W,H); g.addColorStop(0,c.a); g.addColorStop(1,c.b);
    ctx.fillStyle=g; ctx.fillRect(0,0,W,H);
    ctx.strokeStyle="rgba(255,255,255,0.22)"; ctx.lineWidth=6; ctx.strokeRect(48,48,W-96,H-96);
    ctx.fillStyle=c.acc; ctx.fillRect(W/2-70,138,140,8);
    ctx.textAlign="center";
    ctx.fillStyle=c.acc; ctx.font="700 32px system-ui,-apple-system,sans-serif";
    ctx.fillText("OFFICIAL LIST · "+verified.org,W/2,215);
    ctx.fillStyle=c.txt; ctx.font="800 132px system-ui,-apple-system,sans-serif";
    ctx.fillText("I PASSED!",W/2,385);
    ctx.fillStyle=c.sub; ctx.font="600 40px system-ui,-apple-system,sans-serif";
    ctx.fillText(verified.name,W/2,486);
    ctx.fillStyle=c.txt; ctx.font="700 58px system-ui,-apple-system,sans-serif";
    var lines=wrapText(ctx,verified.exam,840,3), y=585;
    lines.forEach(function(ln,idx){ ctx.fillText(ln,W/2,y+idx*72); });
    ctx.fillStyle=c.acc; ctx.font="600 36px system-ui,-apple-system,sans-serif";
    ctx.fillText(verified.monthYear,W/2,y+lines.length*72+28);
    var host=(location.hostname||"phexamresult.com").replace(/^www\\./,"");
    ctx.fillStyle=c.sub; ctx.font="500 22px system-ui,-apple-system,sans-serif";
    ctx.fillText("Celebration template · Verify with official "+verified.org+" list · "+host,W/2,970);

    scLock.hidden=true; scPrev.hidden=false; scDl.disabled=false;
    syncPreview("card",cv,scImg,scShare,safeFile(verified.name,"-i-passed-card.png"));
  }
  async function applyPasser(row){
    if(!row || !curExam || !curExam.meta) return;
    var m=curExam.meta;
    verified={
      slug:curSlug,
      org:String(m.source_org||"PRC").toUpperCase(),
      exam:String(m.exam||"").trim(),
      monthYear:(m.month&&m.year)?(m.month+" "+m.year):"",
      seq:String(row[0]==null?"":row[0]).trim(),
      name:String(row[1]||"").trim().toUpperCase()
    };
    curCrop=null;
    rPicked.hidden=false;
    rPicked.textContent="Verified: #"+verified.seq+" — "+verified.name+" ("+verified.exam+").";
    rHits.hidden=true;
    drawCard();
    lockRoll("Checking real official "+verified.org+" PDF page image…",false);
    var idx=await loadCropIndex(curSlug);
    var rowRect=(idx && idx.rows && idx.rows[verified.seq])?idx.rows[verified.seq]:null;
    if(idx && rowRect){
      var pageNum=rowRect[0];
      var pageUrl=(idx.pages && idx.pages[pageNum-1])?idx.pages[pageNum-1]:"";
      var hdrRect=(idx.hdrs && (idx.hdrs[String(pageNum)] || idx.hdrs["1"]))?(idx.hdrs[String(pageNum)] || idx.hdrs["1"]):null;
      if(pageUrl && hdrRect){
        try{
          var im=await loadScanImg(pageUrl);
          curCrop={im:im,hdr:hdrRect,row:rowRect,page:pageNum,total:idx.total};
        }catch(e){ curCrop=null; }
      }
    }
    drawRoll();
  }
  async function loadExam(slug){
    if(!slug) return null;
    curSlug=slug;
    if(!examCache[slug]){
      try{ examCache[slug]=await (await fetch("/data/"+encodeURIComponent(slug)+".json")).json(); }
      catch(e){ return null; }
    }
    curExam=examCache[slug];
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

  rGoCard.addEventListener("click",function(){ setTab("card"); });
  rSel.addEventListener("change",function(){
    verified=null; curCrop=null; rPicked.hidden=true; rFind.value=""; rHits.hidden=true;
    drawRoll(); drawCard();
    loadExam(rSel.value).then(function(){ renderHits(); });
  });
  rFind.addEventListener("input",function(){
    verified=null; curCrop=null; rPicked.hidden=true;
    drawRoll(); drawCard();
    renderHits();
  });
  rPhoto.addEventListener("change",function(){
    var f=rPhoto.files && rPhoto.files[0];
    if(!f) return;
    var reader=new FileReader();
    reader.onload=function(ev){
      var img=new Image();
      img.onload=function(){
        userImg=img; rClear.hidden=false; rAdj.hidden=false;
        rPname.textContent=f.name+" (local only)";
        if(verified && curCrop) drawRoll();
      };
      img.src=ev.target.result;
    };
    reader.readAsDataURL(f);
  });
  rClear.addEventListener("click",function(){
    userImg=null; rPhoto.value=""; rClear.hidden=true; rAdj.hidden=true;
    rPname.textContent="Stays on your device — never uploaded.";
    if(verified && curCrop) drawRoll();
  });
  [rSize,rStripY,rZoom,rPy].forEach(function(el){
    el.addEventListener("input",function(){ if(verified && curCrop) drawRoll(); });
    el.addEventListener("change",function(){ if(verified && curCrop) drawRoll(); });
  });
  th.addEventListener("change",function(){ if(verified) drawCard(); });

  rShare.addEventListener("click",function(){ if(verified && curCrop) shareCached("roll","Official List of Passers Photo Card"); });
  rDl.addEventListener("click",function(){
    if(!verified || !curCrop) return;
    var a=document.createElement("a");
    a.download=safeFile(verified.name,"-official-photo-"+rSize.value+".png");
    a.href=rCv.toDataURL("image/png");
    document.body.appendChild(a); a.click(); a.remove();
  });
  scShare.addEventListener("click",function(){ if(verified) shareCached("card","I Passed!"); });
  scDl.addEventListener("click",function(){
    if(!verified) return;
    var a=document.createElement("a");
    a.download=safeFile(verified.name,"-i-passed-card.png");
    a.href=cv.toDataURL("image/png");
    document.body.appendChild(a); a.click(); a.remove();
  });

  var params=new URLSearchParams(location.search||"");
  var qExam=params.get("exam")||"", qSeq=params.get("seq")||"";
  fetch("/data/dashboard.json").then(function(r){ return r.json(); }).then(function(d){
    exams=(d&&Array.isArray(d.exams))?d.exams:[];
    rSel.replaceChildren();
    var en=document.getElementById("sc-empty-notice");
    if(!exams.length){
      var o0=document.createElement("option"); o0.value=""; o0.textContent="Waiting for next official release"; rSel.appendChild(o0);
      rFind.disabled=true;
      if(en) en.hidden=false;
      return;
    }
    if(en) en.hidden=true;
    rFind.disabled=false;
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
    var oe=document.createElement("option"); oe.value=""; oe.textContent="Could not load official exams — try refreshing"; rSel.appendChild(oe);
  });

  drawRoll(); drawCard();
})();
</script>
"""
    return shell(
        head, FOOT,
        "I Passed! Share Card Maker (Verified List) – PH Exam Result",
        "Create a privacy-safe I Passed! celebration card from the official List of Passers, or overlay an indexed official PDF strip on your photo for Facebook MyDay or Instagram Stories.",
        "tools/share-card/",
        "FREE TOOL",
        "I Passed! Share Card Maker",
        "Verified official passer names — no manual name typing. Everything runs 100% privately on your device.",
        inner, CSS, main_page=False,
    )


def tools_pages(head, FOOT, status=None, has_exams=False):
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
        '<p class="t-card__desc">Create a classic 1080&times;1080 celebration card or upload your photo for an indexed Roll-of-Passers overlay privately.</p>'
        '<span class="t-card__go">Create card &rarr;</span></a>'
        '</div>'
        '<section class="card t-info" style="max-width:780px;margin:8px auto 0;text-align:left">'
        '<h2>Built for Review Planning &amp; Authentic Release Sharing</h2>'
        '<p>Every tool on this page runs completely inside your web browser. Scores you test in the Board Exam Rating Calculator '
        'and CSC Score Checker never leave your device, and personal photos uploaded into the I Passed! Share Card Maker are '
        'composited locally with authentic official Roll of Passers screenshots rather than transmitted to any external server.</p>'
        '<ul>'
        '<li><strong>Weighted Rating Estimates:</strong> Model unequal board subject weights and minimum subject floors before final pre-board week using the <a href="/tools/rating-calculator/">Board Exam Rating Calculator</a>.</li>'
        '<li><strong>CSC OCSERGS &amp; Mock Scoring:</strong> Check weighted Career Service ratings (30% Verbal, 35% Analytical, 30% Numerical, 5% General Information) or score practice exams out of 150 / 145 scored items via the <a href="/tools/csc-checker/">CSC Score Checker</a>.</li>'
        '<li><strong>Zero Fake Celebrations:</strong> Every card pulls strictly from the verified official passer list — with official-roll overlays available whenever PDF page crops are indexed — through the <a href="/tools/share-card/">I Passed! Share Card Maker</a>.</li>'
        '</ul>'
        '<h2>Important Verification Reminder</h2>'
        '<p>These tools are designed solely for review planning, practice checks, and personal sharing. Official scores, '
        'eligibility rulings, and licensure ratings are issued exclusively by Philippine government agencies such as '
        '<a href="https://online.prc.gov.ph" rel="noopener" target="_blank">online.prc.gov.ph</a> and '
        '<a href="https://www.csc.gov.ph" rel="noopener" target="_blank">csc.gov.ph</a>. '
        'Explore our <a href="/guides/">20 Exam Guides</a>, <a href="/study-tips/">Study Tips</a>, and <a href="/books/">Academic Book Search</a> for complete preparation resources.</p>'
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
        "tools/share-card/index.html": _share_card(head, FOOT, status=status, has_exams=has_exams),
    }
