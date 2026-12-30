// PRC — Watcher: Results (monitors PRC result articles, analyzes links/counts, serves /status & /manual/read-article).
import {
  MANILA_OFFSET_MS,
  cleanText,
  corsHeaders,
  decodeEntities,
  manilaMinuteOfDay,
  note,
  recordEvents,
  repoOf,
  safeEq,
  sleep,
  startEvents,
  stopEvents,
} from "../../../../shared/utils.js";
import { reportReleased } from "../schedule/prc-schedule-watcher.js";

// =====================================================================================================
//  LINK KEYWORDS  <<<  EDIT HERE  >>>
//  These are the exact words PRC prints on its official links, copied from the real PRC article.
//  The Worker finds each link by these words and tells GitHub which link is which:
//      names       = "List of Successful Examinees"       -> needed by pipeline 1 AND pipeline 2
//      schools     = "Performance of Schools"             -> needed by pipeline 2
//      topnotchers = "Successful Examinees who garnered the top 10 highest places"  -> needed by pipeline 2
//  How the matching works:
//    - capital letters and extra spaces do not matter
//    - the link only has to CONTAIN the words (so "List of Successful Examinees for Manila" still counts as names)
//    - if one link matches more than one keyword, the longer (more specific) keyword wins
//  If PRC ever changes a label: keep the old words and ADD the new ones inside the same [ ], in quotes,
//  separated by commas. Example:  names: ["List of Successful Examinees", "List of Passers"],
// =====================================================================================================
const LINK_KEYWORDS = {
  names: [
    "List of Successful Examinees",
    "Roll of Successful Examinees",
    "List of Passers",
    "Roll of Passers",
    "Successful Examinees",
  ],
  schools: ["Performance of Schools", "Schools Performance"],
  topnotchers: [
    "Successful Examinees who garnered the top 10 highest places",
    "Examinees who garnered the top 10 highest places",
    "Top 10 Highest Places",
    "Top 10 Passers",
    "Top 10 Examinees",
    "Highest Places",
    "Topnotchers",
    "Top 10",
  ],
};

const MON = "january|february|march|april|may|june|july|august|september|october|november|december";
const MM = `(?:${MON})(?:-(?:and|to)-(?:${MON}))*`;
const RESULT = new RegExp(`^${MM}-20\\d\\d-.*(licen[sc]ure|examination).*(result|released)`);
const SCHED = new RegExp(`^${MM}-20\\d\\d-.*(licen[sc]ure|examination).*(schedule|room-assignment)`);
const ABOUT_EXAM = /licen[sc]ure|board[\s-]exam|examination/i;
const ABOUT_NEWS = /result|releas|postpon|delay|defer|resched|schedule|room[\s-]assignment|advisory|announc|passers/i;
const DELAY = /postpon|defer(?:red)?|delay|resched|moved to|pushed back|suspend|moved from/i;
const DATE = `(?:${MON})\\s+\\d{1,2}(?:\\s*(?:-|–|—|to|and|&)\\s*\\d{1,2})?,?\\s+20\\d\\d`;
const DATE_RE = new RegExp(DATE, "i");
const POSTED_RE = new RegExp(`(?:posted|published|date)\\s*[:\\-]?\\s*(${DATE}(?:[, ]+\\d{1,2}:\\d\\d\\s*(?:am|pm)?)?)`, "i");
const WITHIN_RE = /within\s+(?:the\s+)?(?:next\s+)?(\d{1,2}|one|two|three|four|five|six|seven|ten)\s+(?:\(\d+\)\s+)?(working|business|calendar)?\s*days?/i;
const LIST_RE = /(?:list|roll)\s+of\s+successful|passers|successful\s+examinees/i;
const MONTHS = MON.split("|");
const RECHECK_EVERY = 5, FRESH_DAYS = 14, MAX_NEW = 5, MAX_RECHECK = 3;   // keeps us far below the 50 subrequest / 10 ms CPU free limits

const pad = n => String(n).padStart(2, "0");
const toISO = raw => {                          // "December 5-7, 2026" -> "2026-12-05" (first day)
  const m = raw && raw.match(new RegExp(`(${MON})\\s+(\\d{1,2})`, "i")), y = raw && raw.match(/20\d\d/);
  return m && y ? `${y[0]}-${pad(MONTHS.indexOf(m[1].toLowerCase()) + 1)}-${pad(+m[2])}` : null;
};
const sum = s => [...s].reduce((a, c) => a + c.charCodeAt(0), 0);
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
async function sha(s) { return hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s))).slice(0, 16); }

// ---- Link keywords: which official link is this? ----
const squash = s => decodeEntities(String(s || "")).replace(/\s+/g, " ").trim().toLowerCase();

// Returns { kind, keyword } for the best-matching keyword in LINK_KEYWORDS, or null if the link is none of the three.
function matchLink(text) {
  const t = squash(text);
  const isExtra = /\b(?:top\s*10|highest\s+places?|topnotchers?|performance\s+of\s+schools|schools\s+performance)\b/i.test(t);
  let best = null;
  for (const [kind, words] of Object.entries(LINK_KEYWORDS)) {
    if (kind === "names" && isExtra) continue;
    for (const w of words) {
      const k = squash(w);
      if (k && t.includes(k) && (!best || k.length > best.keyword.length)) best = { kind, keyword: k };
    }
  }
  return best;
}

// What is left of a "names" link's words after the keyword, e.g. "List of Successful Examinees for Manila" -> "Manila".
// Several lists in one article are told apart by this label. A plain "List of Successful Examinees" gives "".
function labelOf(text, keyword) {
  const clean = decodeEntities(text).replace(/\s+/g, " ").trim();
  const at = clean.toLowerCase().indexOf(keyword);
  if (at < 0) return "";
  const trim = s => s.replace(/^[\s\-:,]+|[\s\-:,]+$/g, "");
  let rest = clean.slice(at + keyword.length).replace(/^\s*(?:examinees?|passers?|candidates?)\b/i, "");
  rest = trim(rest).replace(/^(?:for|of|in)\s+/i, "");
  rest = rest.replace(/^the\s+/i, "");
  rest = rest.replace(/\s+(?:computer[- ]based\s+)?licen[sc]ure\s+examinations?(?:\s+for\s+.*)?$/i, "");
  rest = rest.replace(/\s+examinations?$/i, "");
  return trim(rest);
}

// Extra structured facts from the same PRC article HTML already fetched.
// Does NOT affect hash so existing tracked articles do not re-fire dispatches.
const REG_DATE = `(?:${MON})\\s+\\d{1,2}(?:\\s*(?:-|–|—|to|and|&)\\s*(?:(?:${MON})\\s+)?\\d{1,2})?,?\\s+20\\d\\d`;
function extractExamFacts(rawText, html, url) {
  const t = decodeEntities(String(rawText || "")).replace(/\u200b/g, "").replace(/\s+/g, " ").trim();
  const cleanPiece = s => String(s || "").replace(/\s+/g, " ").replace(/^[\s,;:\-]+|[\s,;:\-.]+$/g, "").trim();

  // 1. Testing centers + exam dates from the 'given/held ... in ...' exam clause
  let testing_centers = [];
  let exam_dates = null;
  const examClauseRe = new RegExp(
    `\\b(?:given|held|conducted)\\s+(?:by\\s+the\\s+(?:Professional\\s+Regulatory\\s+)?Board\\s+of\\s+[^.;]{2,180}?\\s+)?in\\s+(?:the\\s+cities\\s+(?:and\\s+provinces\\s+)?of\\s+|the\\s+testing\\s+centers\\s+(?:of|in)\\s+)?((?:N\\.\\s*C\\.\\s*R\\.|St\\.|Sta\\.|Mt\\.|[^.;]){2,280}?)(?=\\s+(?:this|last|on|in|from|during)\\s+(?:${MON})\\b|\\s+on\\s+\\d|\\.\\s|$)(\\s+[^.;]{0,240})?`,
    "i"
  );
  const examM = t.match(examClauseRe);
  const examCtx = examM ? t.slice(Math.max(0, examM.index - 160), examM.index + 80) : "";
  if (examM && /\b(?:licen[sc]ure|examinations?|board\s+of)\b/i.test(examCtx)) {
    const rawCenters = cleanPiece(examM[1]).replace(/\bN\.\s*C\.\s*R\.?/gi, "NCR");
    const seen = new Set();
    for (const part of rawCenters.split(/\s*,\s*and\s+|\s*,\s*&\s*|\s+and\s+|\s*,\s*/i)) {
      const name = cleanPiece(part);
      if (name.length < 2 || name.length > 48) continue;
      if (/\d/.test(name) || /^(?:the|a|an|which|who|for|with|and|or)\b/i.test(name)) continue;
      if (/\b(?:passed|released|examinees|working\s+days?|board|licensure|examination|philippines)\b/i.test(name)) continue;
      const key = name.toLowerCase();
      if (!seen.has(key)) { seen.add(key); testing_centers.push(name); }
    }
    const tail = cleanPiece(examM[2] || "");
    const dateRangePart = `(?:${MON})\\s+\\d{1,2}(?:(?:\\s*,\\s*(?:and\\s+)?|\\s*(?:-|–|—|to|and|&)\\s*)\\d{1,2})*,?\\s+20\\d\\d(?:\\s*\\([^)]{2,40}\\))?`;
    const edFullRe = new RegExp(`(?:on|from)\\s+(${dateRangePart}(?:\\s*(?:and|&|;|,)\\s*(?:on\\s+)?${dateRangePart})?)`, "i");
    const edMonRe = new RegExp(`(?:this|last|in|during)\\s+((?:${MON})(?:\\s*(?:-|–|—|to|and|&)\\s*(?:${MON}))?\\s+20\\d\\d(?:\\s*\\([^)]{2,40}\\))?)`, "i");
    const edM = tail.match(edFullRe) || tail.match(edMonRe);
    if (edM) exam_dates = cleanPiece(edM[1]);
  }
  if (!exam_dates) {
    const heldPart = `(?:${MON})\\s+\\d{1,2}(?:(?:\\s*,\\s*(?:and\\s+)?|\\s*(?:-|–|—|to|and|&)\\s*)\\d{1,2})*,?\\s+20\\d\\d(?:\\s*\\([^)]{2,40}\\))?`;
    const heldM = t.match(new RegExp(`\\b(?:examination|exam)s?\\s+(?:was|were)?\\s*(?:held|given|conducted)\\s+(?:on|from)\\s+(${heldPart}(?:\\s*(?:and|&|;|,)\\s*(?:on\\s+)?${heldPart})?)`, "i"));
    if (heldM) exam_dates = cleanPiece(heldM[1]);
  }

  // 2. Board members (Chairman / Chairperson / Officer-in-Charge + Members)
  let board_members = null;
  const bmRe = /(?:members?\s+of\s+the\s+(?:Professional\s+Regulatory\s+)?Board\s+of\s+[^.;]{2,140}?\s+(?:who\s+gave\s+the\s+(?:licen[sc]ure\s+)?examinations?\s+)?(?:are|is)\s+(?:composed\s+of\s+)?|Board\s+of\s+[^.;]{2,140}?\s+(?:is\s+)?(?:headed\s+by|composed\s+of)\s+)([\s\S]{8,520}?\bMembers?)\b\.?/i;
  const bmM = t.match(bmRe);
  if (bmM) {
    const raw = bmM[1].replace(/\s+/g, " ").trim().replace(/\.$/, "");
    let chair = null;
    let rest = raw;
    const chairM = raw.match(/^([^;]{4,140}?),\s*(?:Chairman|Chairperson|Chair|Officer[- ]in[- ]Charge)\b/i);
    if (chairM) {
      chair = cleanPiece(chairM[1]);
      rest = raw.slice(chairM[0].length).replace(/^[\s;,:]+/, "").replace(/^and\s+/i, "");
    }
    rest = rest.replace(/,?\s*\bMembers?$/i, "");
    const members = [];
    for (const part of rest.split(/\s*,\s*and\s+|\s+and\s+|\s*;\s*|\s*,\s*/i)) {
      const m = cleanPiece(part);
      if (!m) continue;
      if (/^(?:Jr|Sr|II|III|IV)$/i.test(m) && members.length) {
        const sfx = /^(?:Jr|Sr)$/i.test(m) ? `${m}.` : m;
        members[members.length - 1] = `${members[members.length - 1]}, ${sfx}`;
        continue;
      }
      if (/^(?:members?|vacant)$/i.test(m) || m.length < 3) continue;
      members.push(m);
    }
    board_members = { chair, members, raw };
  }

  // 3. Registration opening date
  let registration_start = null;
  let registration_start_text = null;
  const regM = t.match(new RegExp(`\\b(?:Starting|Beginning|Effective|From)\\s+(${REG_DATE})[^.]{0,160}?\\bregistration\\b`, "i"))
    || t.match(new RegExp(`\\bregistration\\b[^.]{0,140}?\\b(?:starting|beginning|will\\s+(?:start|begin|commence)|on|from)\\s+(${REG_DATE})`, "i"));
  if (regM) {
    registration_start_text = cleanPiece(regM[1]);
    registration_start = toISO(registration_start_text);
  }

  // 4. Official Exam Program PDF link
  let program_pdf_url = null;
  for (const m of String(html || "").matchAll(/<a\b[^>]*href=["']([^"'#]+)["'][^>]*>([\s\S]*?)<\/a>/gi)) {
    const label = decodeEntities(m[2].replace(/<[^>]+>/g, " ")).replace(/\s+/g, " ").trim();
    let abs;
    try { abs = new URL(m[1], url).href; } catch { continue; }
    if (!/\.pdf(?:$|\?)/i.test(abs)) continue;
    const probe = `${abs} ${label}`;
    if (!/program/i.test(probe)) continue;
    if (/privacy|oath|list\s+of\s+successful|roll\s+of\s+successful|performance\s+of\s+schools|top\s*10/i.test(probe)) continue;
    program_pdf_url = abs;
    break;
  }

  return { testing_centers, exam_dates, board_members, registration_start, registration_start_text, program_pdf_url };
}
// Pull every fact we care about out of one PRC article page.
async function analyse(html, url, slug) {
  html = html.slice(0, 600000);
  const title = ((html.match(/<title[^>]*>([\s\S]*?)<\/title>/i) || [])[1] || "").split("|")[0].replace(/\s+/g, " ").trim();
  const pub = (html.match(/(?:article:published_time|datePublished)["'][^>]*content=["']([^"']+)/i)
    || html.match(/content=["']([^"']+)["'][^>]*property=["']article:published_time/i)
    || html.match(/<time[^>]*datetime=["']([^"']+)/i) || [])[1] || null;
  const links = [];
  for (const m of html.matchAll(/<a\b[^>]*href=["']([^"'#]+)["'][^>]*>([\s\S]*?)<\/a>/gi)) {
    const text = decodeEntities(m[2].replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim());
    let abs;
    try { abs = new URL(m[1], url).href; } catch { continue; }
    // Keep only the official list links: their words match LINK_KEYWORDS above,
    // or the address is a Google Drive file. Privacy notices, forms and other PDFs are ignored.
    let hit = matchLink(text), labelSource = text;
    if (!hit && /drive\.google\.com|docs\.google\.com/i.test(abs)) {
      const prior = html.slice(Math.max(html.lastIndexOf("</a>", m.index), m.index - 220), m.index);
      const localCtx = cleanText(prior).slice(-180);
      if (!/full\s+text|privacy|oath|registration|download\s+form/i.test(`${text} ${localCtx}`)) {
        hit = matchLink(localCtx);
        if (hit) labelSource = `${localCtx} ${text}`.trim();
      }
    }
    if (!hit && !/drive\.google\.com|docs\.google\.com/i.test(abs)) continue;
    const entry = { text: text.slice(0, 120), href: abs, kind: hit ? hit.kind : null };
    if (hit) entry.label = labelOf(labelSource, hit.keyword);
    const same = links.find(l => l.href === abs);
    if (same) { if (!same.kind && hit) Object.assign(same, entry); continue; }   // same address twice: keep the one that has a kind
    if (hit || links.length < 20) links.push(entry);
  }
  const text = html.replace(/<(script|style|head|title)[\s\S]*?<\/\1>/gi, " ").replace(/<[^>]+>/g, " ").replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/\s+/g, " ");
  const posted = (text.match(POSTED_RE) || [])[1] || pub;
  const sentences = text.split(/(?<=[.!?])\s+/).filter(s => s.length < 400 && /releas|post|publish|available|announc|resched|postpon|delay/i.test(s) && (DATE_RE.test(s) || WITHIN_RE.test(s))).slice(0, 5);
  const dateHit = sentences.map(s => s.match(DATE_RE)).find(Boolean), within = sentences.map(s => s.match(WITHIN_RE)).find(Boolean);
  const delayed = DELAY.test(title) || sentences.some(s => DELAY.test(s));
  const isResult = RESULT.test(slug) || links.some(l => l.kind === "names");
  const counts = [], ranges = [];
  const addCount = (m, totalVal) => {
    if (counts.length >= 40) return;
    if (ranges.some(([a, b]) => m.index < b && m.index + m[0].length > a)) return;
    ranges.push([m.index, m.index + m[0].length]);
    counts.push({
      passed: Number(m[1].replace(/,/g, "")),
      total: totalVal ? Number(totalVal.replace(/,/g, "")) : null,
      before: text.slice(Math.max(0, m.index - 80), m.index).toLowerCase(),
      ctx: m[0],
      after: text.slice(m.index + m[0].length, m.index + m[0].length + 60).toLowerCase(),
    });
  };
  for (const m of text.matchAll(/([\d,]+)\s+((?:[A-Za-z()'\-]+\s+){0,6}?)out of\s+([\d,]+)/gi)) addCount(m, m[3]);
  for (const m of text.matchAll(/([\d,]+)\s+((?:[A-Za-z()'\-]+\s+){0,4}?)(?:examinees|passers|candidates)?\s*passed\b/gi)) {
    const around = text.slice(Math.max(0, m.index - 45), m.index + m[0].length + 45);
    if (/first\s*timers?|repeaters?/i.test(around)) continue;
    addCount(m, null);
  }
  const facts = extractExamFacts(text, html, url);
  const info = {
    title, published_at: posted, release_date: dateHit ? toISO(dateHit[0]) : null, release_date_text: dateHit ? dateHit[0] : null,
    release_within: within ? within[0] : null, status: delayed ? "delayed" : (isResult ? "released" : "scheduled"),
    note: sentences[0] || null, links, counts, ...facts,
  };
  const kind = isResult && !delayed ? "result" : "announcement";
  // fingerprint of the facts only (not of ads/menus), so a changed date, delay or new link is noticed
  const hash = await sha(JSON.stringify([title, info.release_date, info.release_within, info.status, links.map(l => l.href)]));
  return { kind, info, hash };
}

async function fire(env, repo, url, kind, info, extra = {}) {
  let out;
  try {
    const r = await fetch(`https://api.github.com/repos/${repo}/dispatches`, { method: "POST",
      headers: { Authorization: `Bearer ${env.GITHUB_TOKEN}`, Accept: "application/vnd.github+json", "User-Agent": "ph-exam-result", "X-GitHub-Api-Version": "2022-11-28" },
      body: JSON.stringify({ event_type: "prc", client_payload: { url, kind, detected_at: Date.now(), info: { ...info, ...extra } } }) });
    out = { ok: r.status === 204, status: r.status, body: r.status === 204 ? "" : (await r.text()).slice(0, 200) };
  } catch (e) { out = { ok: false, status: 0, body: String(e).slice(0, 200) }; }
  const what = `${kind} ${url.split("/").pop()} (${extra.change || "new"}${info.release_date ? ", release " + info.release_date : ""})`;
  note(out.ok ? "dispatched" : "error", out.ok ? `Sent to GitHub: ${what}` : `GitHub dispatch failed, HTTP ${out.status}: ${what}`);
  return out;
}

// How many official "list of successful examinees" (kind "names") links does this article carry right now?
const listCount = info => (info.links || []).filter(l => l.kind === "names").length;
// PRC sometimes posts a result article before it attaches the official list. GitHub can no longer read PRC,
// so the Worker waits actively every minute for 3 hours, sends a Telegram notice, then watches slowly for 3 more hours.
const WAIT_LIST_MS = 3 * 3600e3;
const SLOW_WAIT_LIST_MS = 6 * 3600e3;

// ---- Late links ----
// PRC sometimes adds "Performance of Schools" and/or the top 10 link AFTER the list of successful examinees.
// The first alert (event "prc") has already gone out, so the Worker remembers which links it has sent (rec.lk)
// and, when a new schools / top-10 link shows up, sends one extra alert (event "prc-links") to GitHub.
// That alert wakes only the add-links workflow, which captures just those pages. It never reads the names again.
const EXTRA_KINDS = ["schools", "topnotchers"];
const linkKeys = info => (info.links || []).filter(l => l.kind).map(l => l.href);
const namesLinks = info => (info.links || []).filter(l => l.kind === "names");
const extraLinks = info => (info.links || []).filter(l => EXTRA_KINDS.includes(l.kind));

async function notifyMissingList(env, repo, url, slug, info) {
  if (env.TELEGRAM_BOT_TOKEN && env.TELEGRAM_CHAT_ID) {
    try {
      const text = `⏳ ${info.title || slug}: PRC posted this result article 3 hours ago, but no official list link is attached yet. Watching slowly for 3 more hours.\n${url}`;
      const r = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ chat_id: env.TELEGRAM_CHAT_ID, text }),
      });
      if (r.ok) return { ok: true };
    } catch { /* fall back to GitHub notice dispatch */ }
  }
  return await fire(env, repo, url, "notice", info, { change: "missing-list", waited_hours: 3 });
}

async function fireLinks(env, repo, url, info) {
  const pack = kind => extraLinks(info).filter(l => l.kind === kind).map(l => ({ href: l.href, label: l.label || "", text: l.text || "" }));
  const schools_links = pack("schools"), topnotchers_links = pack("topnotchers");
  const payload = {
    url, title: info.title || "",
    schools_url: schools_links[0]?.href || "", topnotchers_url: topnotchers_links[0]?.href || "",
    schools_links, topnotchers_links, detected_at: Date.now(),
  };
  let out;
  try {
    const r = await fetch(`https://api.github.com/repos/${repo}/dispatches`, { method: "POST",
      headers: { Authorization: `Bearer ${env.GITHUB_TOKEN}`, Accept: "application/vnd.github+json", "User-Agent": "ph-exam-result", "X-GitHub-Api-Version": "2022-11-28" },
      body: JSON.stringify({ event_type: "prc-links", client_payload: payload }) });
    out = { ok: r.status === 204, status: r.status, body: r.status === 204 ? "" : (await r.text()).slice(0, 200) };
  } catch (e) { out = { ok: false, status: 0, body: String(e).slice(0, 200) }; }
  const what = `late links (${[payload.schools_url && "schools", payload.topnotchers_url && "top 10"].filter(Boolean).join(" + ")}) ${url.split("/").pop()}`;
  note(out.ok ? "dispatched" : "error", out.ok ? `Sent to GitHub: ${what}` : `GitHub dispatch failed, HTTP ${out.status}: ${what}`);
  return out;
}

async function detect(env) {
  const MAX_DISPATCH_TRIES = 5;
  const OLD_ARTICLE_MS = 7 * 864e5;   // articles published longer ago than this are recorded silently, never alerted
  const now = Date.now(), minute = Math.floor(now / 60000), errors = [], repo = repoOf(env.GITHUB_REPO);
  if (!/^[\w.-]+\/[\w.-]+$/.test(repo)) errors.push(`GITHUB_REPO must look like owner/repo (got "${env.GITHUB_REPO}")`);
  const rawT = await env.KV.get("tracked"), rawS = await env.KV.get("seen");
  const firstRun = rawT === null && rawS === null;
  const tracked = JSON.parse(rawT || "{}"); let dirty = false, fired = 0;
  for (const u of JSON.parse(rawS || "[]")) if (!tracked[u]) { tracked[u] = { slug: u.split("/").pop(), first: now, hash: null, sent: true }; dirty = true; }
  const w = (env.WATCH || "").split(",").map(s => s.trim().toLowerCase()).filter(Boolean);

  // 1) Read the PRC exam-results listing pages (reads only, no KV writes here).
  const found = [];
  const LISTING_HOSTS = ["https://prc.gov.ph", "https://www.prc.gov.ph"];
  for (const page of [0, 1]) {
    let html = null;
    for (const host of LISTING_HOSTS) {
      try {
        const res = await fetch(`${host}/articles/exam-results?page=${page}`, { headers: { "User-Agent": "Mozilla/5.0 (compatible; PHExamResultBot/1.0)" } });
        if (!res.ok) continue;
        html = await res.text();
        break;
      } catch { /* try the next host */ }
    }
    if (html === null) { errors.push(`prc.gov.ph exam-results page ${page}: unreachable`); continue; }
    for (const m of html.matchAll(/<a\b[^>]*href=["']([^"'#?]*\/article\/([a-z0-9-]+))["'][^>]*>([\s\S]*?)<\/a>/gi)) {
      const articleUrl = new URL(m[1], "https://prc.gov.ph");
      articleUrl.hostname = "prc.gov.ph"; // Normalize discovered article links to the non-www host.
      articleUrl.pathname = articleUrl.pathname.replace(/^\/index\.php(?=\/)/i, "").replace(/\/+$/, ""); // Strip /index.php/ and trailing slashes
      const url = articleUrl.href, slug = m[2], label = m[3].replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim().toLowerCase(), hay = `${slug} ${label}`;
      if (found.some(f => f.url === url)) continue;
      if (!(RESULT.test(slug) || SCHED.test(slug) || (ABOUT_EXAM.test(hay) && ABOUT_NEWS.test(hay)))) continue;
      if (w.length && !w.some(x => hay.includes(x))) continue;
      found.push({ url, slug });
    }
  }

  // 2) First run: remember what already exists, so no old alerts are sent.
  if (firstRun) {
    for (const f of found) tracked[f.url] = { slug: f.slug, first: now, hash: null, sent: true };
    note("info", `First run: remembered ${found.length} existing PRC articles (no alerts sent for old ones).`);
    await env.KV.put("tracked", JSON.stringify(tracked));
    return;
  }

  // 3) Decide which articles to open this run.
  const trackedSlugs = new Set(Object.values(tracked).map(r => r && r.slug).filter(Boolean));
  const fresh = found.filter(f => !tracked[f.url] && !trackedSlugs.has(f.slug))
    .sort((a, b) => Number(RESULT.test(b.slug)) - Number(RESULT.test(a.slug)));
  const waiting = Object.entries(tracked).filter(([, r]) => r.sent === "waiting").map(([url, r]) => ({ url, slug: r.slug }));
  const slowWaiting = Object.entries(tracked).filter(([u, r]) => r.sent === "slow_waiting" && (minute + sum(u)) % RECHECK_EVERY === 0)
    .map(([url, r]) => ({ url, slug: r.slug }));
  const retry = Object.entries(tracked).filter(([, r]) => r.sent === false).map(([url, r]) => ({ url, slug: r.slug }))
    .sort((a, b) => Number(RESULT.test(b.slug)) - Number(RESULT.test(a.slug)));
  const recheck = Object.entries(tracked).filter(([u, r]) => r.sent === true && now - r.first < FRESH_DAYS * 864e5 && (minute + sum(u)) % RECHECK_EVERY === 0)
    .map(([url, r]) => ({ url, slug: r.slug })).slice(0, MAX_RECHECK);
  const todo = [...fresh.slice(0, MAX_NEW), ...waiting.slice(0, 3), ...slowWaiting.slice(0, 3), ...retry.slice(0, 3), ...recheck].filter((t, i, a) => a.findIndex(x => x.url === t.url) === i);

  // 4) Open each article and act only on real changes.
  for (const t of todo) {
    let html;
    try {
      const res = await fetch(t.url, { headers: { "User-Agent": "Mozilla/5.0 (compatible; PHExamResultBot/1.0)" } });
      if (!res.ok) continue;
      html = await res.text();
    } catch { continue; }
    const a = await analyse(html, t.url, t.slug), rec = tracked[t.url];

    if (!rec) {
      const publishedMs = Date.parse(a.info.published_at || "");
      if (Number.isFinite(publishedMs) && now - publishedMs > OLD_ARTICLE_MS) {
        // Old article we have never seen: remember it silently.
        note("info", `Old article seen for the first time, no alert: ${t.slug}`);
        tracked[t.url] = { slug: t.slug, first: now, hash: a.hash, sent: true, kind: a.kind, release: a.info.release_date, status: a.info.status, lk: linkKeys(a.info) };
        dirty = true;
        continue;
      }
      if (a.kind === "result" && listCount(a.info) === 0) {
        // A result article whose official list is not attached yet: do NOT start a run that would fail. Wait for the list.
        note("info", `Result article found, official list not attached yet. Waiting: ${t.slug}`);
        tracked[t.url] = { slug: t.slug, first: now, hash: a.hash, sent: "waiting", attempts: 0, release: a.info.release_date, status: a.info.status, kind: a.kind };
        dirty = true;
      } else {
        // Brand-new article: send the alert once.
        note("detected", `New PRC article: ${t.slug}`);
        const r = await fire(env, repo, t.url, a.kind, a.info, { change: "new" });
        tracked[t.url] = { slug: t.slug, first: now, hash: a.hash, sent: r.ok, attempts: r.ok ? 0 : 1, release: a.info.release_date, status: a.info.status, kind: a.kind, lk: linkKeys(a.info) };
        dirty = true;
        if (r.ok) fired++;
      }

    } else if (rec.sent === "waiting" || rec.sent === "slow_waiting") {
      if (a.kind === "result" && listCount(a.info) > 0) {
        // The official list link is now on the article: send the alert (a failed send is retried by the branch below).
        note("detected", `Official list is now attached: ${t.slug}`);
        const r = await fire(env, repo, t.url, a.kind, a.info, { change: "new" });
        Object.assign(rec, { sent: r.ok ? true : false, attempts: r.ok ? 0 : 1, hash: a.hash, release: a.info.release_date, status: a.info.status, kind: a.kind, lk: linkKeys(a.info) });
        dirty = true;
        if (r.ok) fired++;
      } else if (rec.sent === "waiting" && now - rec.first > WAIT_LIST_MS) {
        rec.sent = "slow_waiting";
        note("warning", `No official list after 3 hours; moving to 3h slow watch: ${t.slug}`);
        if (!rec.noticeSent) { await notifyMissingList(env, repo, t.url, t.slug, a.info); rec.noticeSent = true; }
        dirty = true;
      } else if (rec.sent === "slow_waiting" && now - rec.first > SLOW_WAIT_LIST_MS) {
        rec.sent = "gave_up";
        note("gave_up", `No official list appeared within 6 hours (3h active + 3h slow watch): ${t.slug}`);
        dirty = true;
      }

    } else if (rec.sent === false) {
      // Earlier alert failed: retry, but stop after MAX_DISPATCH_TRIES.
      const r = await fire(env, repo, t.url, a.kind, a.info, { change: "retry" });
      const attempts = (rec.attempts || 0) + 1;
      const giveUp = !r.ok && attempts >= MAX_DISPATCH_TRIES;
      Object.assign(rec, { sent: r.ok ? true : (giveUp ? "gave_up" : false), attempts, release: a.info.release_date, status: a.info.status, kind: a.kind, lk: linkKeys(a.info) });
      if (giveUp) note("gave_up", `Stopped retrying alert for ${t.slug} after ${attempts} tries.`);
      dirty = true;
      if (r.ok) fired++;

    } else if (rec.hash === null) {
      // Old article seen for the first time: record its baseline, no alert.
      Object.assign(rec, { hash: a.hash, release: a.info.release_date, status: a.info.status, kind: a.kind, lk: linkKeys(a.info) });
      dirty = true;

    } else if (a.kind === "result" && rec.kind === "announcement") {
      // A known announcement has now become a real result: wait if the list link is not attached yet.
      if (listCount(a.info) === 0) {
        Object.assign(rec, { sent: "waiting", first: now, attempts: 0, kind: "result", hash: a.hash, release: a.info.release_date, status: a.info.status });
        note("info", `Announcement turned into result, waiting for official list: ${t.slug}`);
        dirty = true;
      } else {
        const r = await fire(env, repo, t.url, a.kind, a.info, { change: "released", previous_release_date: rec.release || null });
        if (r.ok) { Object.assign(rec, { kind: "result", hash: a.hash, release: a.info.release_date, status: a.info.status, lk: linkKeys(a.info) }); dirty = true; fired++; }
      }

    } else if (a.kind === "announcement" && (a.info.release_date !== rec.release || a.info.status !== rec.status)) {
      // The expected date or delay status really changed: send one alert.
      const change = a.info.status === "delayed" && rec.status !== "delayed" ? "delayed" : (a.info.release_date !== rec.release ? "date-changed" : "updated");
      const r = await fire(env, repo, t.url, a.kind, a.info, { change, previous_release_date: rec.release || null });
      if (r.ok) { Object.assign(rec, { kind: "announcement", release: a.info.release_date, status: a.info.status }); dirty = true; fired++; }

    } else if (a.kind === "result" && rec.kind === "result" && rec.sent === true) {
      // Late links: a result we already sent. Did PRC add/replace a names, schools or top-10 link since?
      if (!Array.isArray(rec.lk)) {
        // Record from before this feature existed: remember its links, send nothing.
        rec.lk = linkKeys(a.info);
        dirty = true;
      } else {
        const addedNames = namesLinks(a.info).filter(l => !rec.lk.includes(l.href));
        const addedExtras = extraLinks(a.info).filter(l => !rec.lk.includes(l.href));
        if (addedNames.length) {
          note("detected", `Official list link added/replaced on ${t.slug}`);
          const r = await fire(env, repo, t.url, a.kind, a.info, { change: "links-updated" });
          rec.nameLkTries = (rec.nameLkTries || 0) + 1;
          if (r.ok || rec.nameLkTries >= MAX_DISPATCH_TRIES) {
            if (!r.ok) note("gave_up", `Stopped sending updated list links for ${t.slug} after ${rec.nameLkTries} tries.`);
            rec.lk = linkKeys(a.info); delete rec.nameLkTries;
          }
          dirty = true; if (r.ok) fired++;
        } else if (addedExtras.length) {
          note("detected", `New link(s) on an article already sent (${addedExtras.map(l => l.kind).join(" + ")}): ${t.slug}`);
          const r = await fireLinks(env, repo, t.url, a.info);
          rec.lkTries = (rec.lkTries || 0) + 1;
          if (r.ok || rec.lkTries >= MAX_DISPATCH_TRIES) {
            if (!r.ok) note("gave_up", `Stopped sending late links for ${t.slug} after ${rec.lkTries} tries.`);
            rec.lk = linkKeys(a.info); delete rec.lkTries;
          }
          dirty = true; if (r.ok) fired++;
        }
      }
    }

    if (a.kind === "result") { try { await reportReleased(env, t.url, t.slug, a.info); } catch { /* ignore */ } }
  }

  // 5) Save the tracked list only when something real changed.
  if (dirty) {
    const keep = Object.entries(tracked).sort((x, y) => y[1].first - x[1].first).slice(0, 150);
    await env.KV.put("tracked", JSON.stringify(Object.fromEntries(keep)));
  }
  if (errors.length) console.log("watcher:", JSON.stringify(errors));
}

// Decides what this minute's trigger should do, in Philippines Time:
//   "both"   = Pass A, wait 30 seconds, Pass B
//   "pass_a" = Pass A only
//   "off"    = do nothing
function watchPlan(now = Date.now()) {
  const m = manilaMinuteOfDay(now);
  if (m >= 150 && m < 320) return "off";                                              // 2:30 AM to 5:20 AM: shutdown
  if (m >= 320 && m < 405) return Math.floor(now / 60000) % 2 === 0 ? "pass_a" : "off"; // 5:20 AM to 6:45 AM: every 2 min, Pass A only
  if (m >= 120 && m < 150) return "pass_a";                                           // 2:00 AM to 2:30 AM: every 1 min, Pass A only
  return "both";                                                                      // all other hours: Pass A and Pass B
}

async function runWatcher(env) {
  const plan = watchPlan();
  if (plan === "off") return;

  // Pass A
  const evA = startEvents();
  try { await detect(env); } catch (e) { console.log("detect failed A:", String(e)); }
  try { await recordEvents(env, evA); } catch (e) { console.log("event log failed A:", String(e)); }
  stopEvents();

  if (plan !== "both") return;

  // Pass B, 30 seconds later
  await sleep(30_000);
  const evB = startEvents();
  try { await detect(env); } catch (e) { console.log("detect failed B:", String(e)); }
  try { await recordEvents(env, evB); } catch (e) { console.log("event log failed B:", String(e)); }
  stopEvents();
}

// Public minimal ping (deploy-worker.yml checks for "events"); full logs require owner login at /owner/status.
async function status(req, env) {
  const headers = corsHeaders(env, "GET, OPTIONS");
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers });
  return new Response(JSON.stringify({ ok: true, updated: Date.now(), events: [] }), { headers });
}

// ---- Manual start: the GitHub button "run-from-article" sends an article link; the Worker reads PRC and returns the facts ----
async function manualReadArticle(req, env) {
  const reply = (obj, status = 200) => new Response(JSON.stringify(obj), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });
  if (req.method !== "POST") return reply({ ok: false, error: "Use POST." }, 405);
  if (!env.MANUAL_KEY) return reply({ ok: false, error: "MANUAL_KEY is not set in the Worker." }, 500);
  if (!safeEq(req.headers.get("x-manual-key") || "", env.MANUAL_KEY)) return reply({ ok: false, error: "Wrong key." }, 401);
  let url;
  try { url = new URL(String((await req.json()).url || "").trim()); } catch { return reply({ ok: false, error: "No valid link was sent." }, 400); }
  if (!/^(www\.)?prc\.gov\.ph$/i.test(url.hostname) || !/^\/article\/[a-z0-9-]+\/?$/i.test(url.pathname)) {
    return reply({ ok: false, error: "That is not a PRC article link. It must look like https://prc.gov.ph/article/..." }, 400);
  }
  url.protocol = "https:"; url.hostname = "prc.gov.ph"; url.search = ""; url.hash = "";
  const slug = url.pathname.replace(/\/+$/, "").split("/").pop();
  let html = null;
  for (const host of ["https://prc.gov.ph", "https://www.prc.gov.ph"]) {
    try {
      const res = await fetch(host + url.pathname, { headers: { "User-Agent": "Mozilla/5.0 (compatible; PHExamResultBot/1.0)" } });
      if (res.ok) { html = await res.text(); break; }
    } catch { /* try the next host */ }
  }
  if (html === null) return reply({ ok: false, error: "The Worker could not open the PRC article." }, 502);
  const a = await analyse(html, url.href, slug);
  return reply({ ok: true, kind: a.kind, url: url.href, info: a.info });
}

export {
  manualReadArticle,
  runWatcher,
  status,
};
