// Supreme Court Bar & Shari'ah — Watcher: Results & Notices (Standalone SC Module)
// Primary sources: https://sc.judiciary.gov.ph/bar-YYYY/ and /YYYY-shariah-bar/
//   (also checks YYYY-1 while its cycle has not been marked released yet, e.g., Bar 2026 released Jan 2027).
// Fallback sources: https://sc.judiciary.gov.ph/bar-matters/ and /feed/
//   (only fetched if a primary microsite fails or has not surfaced a passers link yet).
// Smart root-word classifier mirrors agencies/sc/sc_keywords.json (synced into KV every 15 min with baked-in defaults).
// Tiered checking cadence (Manila time / PHT):
//   - Outside 3 days of expected release (and after release): every 15 minutes
//   - 1 to 3 days before expected release (and release day 00:00-05:59 PHT): every 1 minute (Pass A)
//   - Expected release day 06:00-23:59 PHT (or waiting for PDF): 2 passes per minute (Pass A -> 30s -> Pass B)
// Law School Performance is intentionally ignored (Passers List + Topnotchers only).

import {
  cleanText,
  daysUntil,
  decodeEntities,
  localManilaDate,
  manilaMinuteOfDay,
  recordEvents,
  repoOf,
  safeEq,
  sendTelegramChunks,
  sleep,
} from "../../../../shared/utils.js";

const BROWSER_UA =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";

const SC_HEADERS = {
  "User-Agent": BROWSER_UA,
  "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
  "Accept-Language": "en-US,en;q=0.9",
  "Referer": "https://sc.judiciary.gov.ph/",
};

const BAR_MATTERS_URL = "https://sc.judiciary.gov.ph/bar-matters/";
const SC_FEED_URL = "https://sc.judiciary.gov.ph/feed/";

const SEEN_KEY = "sc_bar_seen:v1";
const STATE_KEY = "sc_bar_state:v1";
const SWITCH_CACHE_KEY = "sc_bar_switch:v1";
const RULES_CACHE_KEY = "sc_bar_rules:v1";

const SLOW_INTERVAL_MS = 14.5 * 60 * 1000; // 15-minute tier
const WAIT_TIMEOUT_MS = 6 * 3600 * 1000;   // Stop 2-pass PDF wait after 6 hours
const SWITCH_TTL_MS = 15 * 60 * 1000;      // Refresh config.json & sc_keywords.json every 15 min

// Baked-in mirror of agencies/sc/sc_keywords.json (also refreshed from GitHub main every 15 min).
const DEFAULT_SC_RULES = {
  generic_buttons: [
    "click here",
    "download",
    "view",
    "open",
    "here",
    "link",
    "download pdf file here",
  ],
  skip_assets_ext: ["png", "jpg", "jpeg", "gif", "webp", "svg", "css", "js"],
  skip_urls: [
    "youtu.be",
    "youtube.com",
    "x.com",
    "twitter.com",
    "facebook.com",
    "/press-releases",
    "/videos",
    "access-to-information",
    "saln_request",
    "foi",
    "privacy",
  ],
  skip_decoy_patterns: [
    "applicant\\w*",
    "may take",
    "message",
    "mensahe",
    "refund\\w*",
    "venue\\w*",
    "testing center\\w*",
    "local testing",
    "annex [a-z]\\b",
    "honesty",
    "checklist",
    "deferred doc\\w*",
    "dress code",
    "event guide",
    "guests",
    "law school",
    "performance of law",
    "school\\w* performance",
    "sample assessment",
    "syllabus",
    "syllabi",
    "honor code",
    "liability waiver",
    "duties",
    "application\\w*",
  ],
  topnotchers_patterns: [
    "top\\s*(?:\\d+|ten|twenty|pass\\w*|notch\\w*)",
    "topnotch\\w*",
    "highest\\s+place\\w*",
    "rank\\w*\\s+(?:first|1st)",
  ],
  passers: {
    list_roots: ["list", "roll"],
    pass_roots: ["pass\\w*", "success\\w*"],
    exam_roots: ["examinee\\w*", "taker\\w*"],
    block_roots: [
      "notice",
      "release\\w*",
      "postpon\\w*",
      "guideline\\w*",
      "livestream\\w*",
      "oath",
      "clearance",
      "further notice",
      "revised",
      "procedure\\w*",
      "advisor\\w*",
    ],
  },
  notice_release: {
    release_root: "release\\w*",
    release_pair_roots: [
      "result\\w*",
      "date\\w*",
      "guideline\\w*",
      "notice",
      "clearance",
      "oath",
      "livestream\\w*",
      "revis\\w*",
      "new",
      "sched\\w*",
    ],
    standalone_roots: ["postpon\\w*", "further notice", "livestream\\w*"],
    notice_result_pair: ["notice", "result\\w*"],
  },
  results_hub: {
    result_root: "result\\w*",
    exam_roots: ["bar", "shari\\w*", "ssbe"],
  },
};

const MONTHS = [
  "january", "february", "march", "april", "may", "june",
  "july", "august", "september", "october", "november", "december",
];
const MON_RE = MONTHS.join("|");

const RELEASED_SIGNAL_RE = /\b(?:results?\s+(?:are|is)\s+(?:now\s+)?out|passers\s+announced|list\s+of\s+successful\s+(?:bar\s+|shari['’]?ah\s+)?examinees|roll\s+of\s+successful|pass(?:ed)?\s+the\s+20\d\d)\b/i;
const EXPECTED_RELEASE_RE = new RegExp(
  `(?:release(?:d)?|scheduled\\s+(?:for\\s+)?release|target\\s+release|results?\\s+(?:will|shall)\\s+(?:publicly\\s+)?be\\s+released|officially\\s+announced)[^.]{0,90}?(?:(${MON_RE})\\s+(\\d{1,2})(?:\\s*,\\s*|\\s+)(20\\d\\d)|(\\d{1,2})\\s+(${MON_RE})(?:\\s*,\\s*|\\s+)(20\\d\\d))`,
  "i"
);
const STATS_RE = /([\d,]+)\s+(?:out\s+of\s+([\d,]+)\s+)?(?:examinees?\s+)?passed\b/i;
const STATS_PAIR_RE = /([\d,]+)\s+pass\s+20\d\d[\s\S]{0,120}?([\d,]+)\s+examinees/i;

function pad2(n) {
  return String(n).padStart(2, "0");
}

function toIsoDate(monthName, dayStr, yearStr) {
  const m = MONTHS.indexOf(String(monthName || "").toLowerCase()) + 1;
  const d = Number(dayStr);
  const y = Number(yearStr);
  if (!m || !d || d > 31 || y < 2020) return null;
  return `${y}-${pad2(m)}-${pad2(d)}`;
}

function normText(s) {
  return String(s || "")
    .toLowerCase()
    .replace(/['’`]/g, "")
    .replace(/[^a-z0-9]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function compileRules(raw) {
  const r = raw && typeof raw === "object" && raw.passers && raw.notice_release
    ? raw
    : DEFAULT_SC_RULES;
  const orWord = (arr) => new RegExp(`\\b(?:${arr.join("|")})\\b`, "i");
  const genericSet = new Set(
    (r.generic_buttons || DEFAULT_SC_RULES.generic_buttons).map((t) => normText(t))
  );
  const assetExt = new Set(
    (r.skip_assets_ext || DEFAULT_SC_RULES.skip_assets_ext).map((e) => String(e).toLowerCase().replace(/^\./, ""))
  );
  const skipUrls = (r.skip_urls || DEFAULT_SC_RULES.skip_urls).map((s) => String(s).toLowerCase());
  const p = r.passers || DEFAULT_SC_RULES.passers;
  const nr = r.notice_release || DEFAULT_SC_RULES.notice_release;
  const rh = r.results_hub || DEFAULT_SC_RULES.results_hub;
  return {
    genericSet,
    assetExt,
    skipUrls,
    decoyRe: orWord(r.skip_decoy_patterns || DEFAULT_SC_RULES.skip_decoy_patterns),
    topRe: orWord(r.topnotchers_patterns || DEFAULT_SC_RULES.topnotchers_patterns),
    passListRe: orWord(p.list_roots),
    passPassRe: orWord(p.pass_roots),
    passExamRe: orWord(p.exam_roots),
    passBlockRe: orWord([...(p.block_roots || []), "advisor\\w*"]),
    nrReleaseRe: orWord([nr.release_root]),
    nrPairRe: orWord(nr.release_pair_roots),
    nrStandaloneRe: orWord(nr.standalone_roots),
    nrNoticeRe: orWord([nr.notice_result_pair[0], "advisor\\w*"]),
    nrResultRe: orWord([nr.notice_result_pair[1]]),
    hubResultRe: orWord([rh.result_root]),
    hubExamRe: orWord(rh.exam_roots),
  };
}

// Keep ?p=, ?id=, and ?page_id= because SC WordPress URLs use /?p=158743
function normUrl(rawUrl) {
  try {
    const u = new URL(String(rawUrl || "").trim());
    u.protocol = "https:";
    u.hostname = u.hostname.toLowerCase().replace(/^www\./, "");
    u.hash = "";
    const keep = new URLSearchParams();
    for (const k of ["p", "id", "page_id"]) {
      if (u.searchParams.has(k)) keep.set(k, u.searchParams.get(k));
    }
    const qs = keep.toString();
    u.search = qs ? `?${qs}` : "";
    if (u.pathname !== "/") {
      u.pathname = u.pathname.replace(/^\/index\.php(?=\/)/i, "").replace(/\/+$/, "") || "/";
    }
    return u.href;
  } catch {
    return String(rawUrl || "").trim();
  }
}

function isAllowedScUrl(rawUrl) {
  try {
    const u = new URL(rawUrl);
    return (
      u.protocol === "https:" &&
      (u.hostname === "sc.judiciary.gov.ph" || u.hostname === "www.sc.judiciary.gov.ph")
    );
  } catch {
    return false;
  }
}

function isAllowedDocUrl(rawUrl) {
  try {
    const u = new URL(rawUrl);
    const h = u.hostname.toLowerCase();
    return (
      u.protocol === "https:" &&
      (h === "sc.judiciary.gov.ph" ||
        h === "www.sc.judiciary.gov.ph" ||
        h === "drive.google.com" ||
        h === "drive.usercontent.google.com" ||
        h === "docs.google.com")
    );
  } catch {
    return false;
  }
}

function isPdfLikeUrl(rawUrl) {
  return /\.pdf(?:\?|$)/i.test(rawUrl) || /drive\.google\.com\/file/i.test(rawUrl);
}

function hasSkippedAssetExt(rawUrl, compiled) {
  try {
    const path = new URL(rawUrl).pathname.toLowerCase();
    const dot = path.lastIndexOf(".");
    if (dot === -1) return false;
    return compiled.assetExt.has(path.slice(dot + 1));
  } catch {
    return false;
  }
}

function urlSlugText(rawUrl) {
  try {
    const u = new URL(rawUrl);
    const seg = decodeURIComponent(u.pathname || "").replace(/\.pdf$/i, "");
    return normText(seg);
  } catch {
    return normText(rawUrl);
  }
}

// Strip broken leading opening tag fragments so HTML attributes never leak into context text.
function cleanBeforeAnchor(htmlSlice) {
  let s = String(htmlSlice || "");
  s = s.replace(/<(script|style)\b[^>]*>[\s\S]*?<\/\1>/gi, " ");
  // If we cut in the middle of an opening tag before the first '>', drop that partial tag.
  const firstGt = s.indexOf(">");
  const firstLt = s.indexOf("<");
  if (firstGt !== -1 && (firstLt === -1 || firstGt < firstLt)) {
    s = s.slice(firstGt + 1);
  }
  s = cleanText(s);
  return s.slice(-140).trim();
}

function classifyLink(anchorText, beforeText, absUrl, compiled) {
  const lowUrl = String(absUrl || "").toLowerCase();
  if (hasSkippedAssetExt(lowUrl, compiled)) return null;
  if (compiled.skipUrls.some((tok) => lowUrl.includes(tok))) return null;

  const isPdf = isPdfLikeUrl(absUrl);
  const aNorm = normText(anchorText);
  const isGeneric = !aNorm || compiled.genericSet.has(aNorm);
  const slug = urlSlugText(absUrl);
  const effectiveLabel = isGeneric ? beforeText : anchorText;
  const hay = normText(`${effectiveLabel} ${slug}`);
  if (!hay) return null;

  // Skip decoys before matching any category.
  if (compiled.decoyRe.test(hay)) return null;

  // Strict priority: 1) topnotchers -> 2) passers -> 3) notice_release -> 4) results_hub
  if (compiled.topRe.test(hay)) {
    return { kind: "topnotchers", label: effectiveLabel || slug, isPdf };
  }

  const isPassersMatch =
    (compiled.passListRe.test(hay) && compiled.passPassRe.test(hay)) ||
    (compiled.passPassRe.test(hay) && compiled.passExamRe.test(hay));
  if (isPassersMatch && !compiled.passBlockRe.test(hay)) {
    return {
      kind: isPdf ? "passers_pdf" : "passers_html",
      label: effectiveLabel || slug,
      isPdf,
    };
  }

  const isNotice =
    (compiled.nrReleaseRe.test(hay) && compiled.nrPairRe.test(hay)) ||
    compiled.nrStandaloneRe.test(hay) ||
    (compiled.nrNoticeRe.test(hay) && compiled.nrResultRe.test(hay));
  if (isNotice) {
    return { kind: "notice_release", label: effectiveLabel || slug, isPdf };
  }

  if (!isPdf && compiled.hubResultRe.test(hay) && compiled.hubExamRe.test(hay)) {
    return { kind: "results_hub", label: effectiveLabel || slug, isPdf: false };
  }

  return null;
}

function detectExamType(text, url = "") {
  const s = `${text} ${url}`.toLowerCase();
  if (/shari['’]?ah|ssbe/.test(s)) return "shariah";
  return "bar";
}

function detectYear(text, url = "") {
  const m = `${text} ${url}`.match(/\b(20\d\d)\b/);
  return m ? Number(m[1]) : localManilaDate(new Date()).year;
}

async function readJsonKv(env, key, fallback) {
  try {
    const raw = await env.KV.get(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

async function isScBarEnabled(env) {
  const envVal = String(env.ENABLE_SC_BAR || "").trim().toLowerCase();
  if (["false", "0", "no", "off"].includes(envVal)) return false;
  if (["true", "1", "yes", "on"].includes(envVal)) return true;

  const now = Date.now();
  const cached = await readJsonKv(env, SWITCH_CACHE_KEY, null);
  if (cached && now - (cached.at || 0) < SWITCH_TTL_MS) {
    return cached.enabled !== false;
  }

  let enabled = true;
  const repo = repoOf(env.GITHUB_REPO);
  if (repo) {
    try {
      const r = await fetch(`https://raw.githubusercontent.com/${repo}/main/config.json`, {
        headers: { "User-Agent": "ph-exam-result-worker" },
      });
      if (r.ok) {
        const cfg = await r.json();
        if (cfg?.agencies && "sc_bar" in cfg.agencies) {
          enabled = Boolean(cfg.agencies.sc_bar);
        }
      }
    } catch {
      enabled = cached ? cached.enabled !== false : true;
    }
  }
  await env.KV.put(SWITCH_CACHE_KEY, JSON.stringify({ enabled, at: now }), {
    expirationTtl: 86400,
  });
  return enabled;
}

async function loadCompiledRules(env) {
  const now = Date.now();
  const cached = await readJsonKv(env, RULES_CACHE_KEY, null);
  if (cached && now - (cached.at || 0) < SWITCH_TTL_MS && cached.rules) {
    return compileRules(cached.rules);
  }
  let rules = DEFAULT_SC_RULES;
  const repo = repoOf(env.GITHUB_REPO);
  if (repo) {
    try {
      const r = await fetch(`https://raw.githubusercontent.com/${repo}/main/agencies/sc/sc_keywords.json`, {
        headers: { "User-Agent": "ph-exam-result-worker" },
      });
      if (r.ok) {
        const remote = await r.json();
        if (remote && remote.passers && remote.notice_release) {
          rules = remote;
        }
      }
    } catch {
      if (cached?.rules) rules = cached.rules;
    }
  }
  await env.KV.put(RULES_CACHE_KEY, JSON.stringify({ rules, at: now }), {
    expirationTtl: 86400,
  });
  return compileRules(rules);
}

// Sync notice PDF schedule dates discovered by sc_bar_watch.py (data/sc_bar_seen.json -> _meta.schedules).
async function syncSchedulesFromRepo(env, state, nowMs) {
  const repo = repoOf(env.GITHUB_REPO);
  if (!repo) return false;
  try {
    const r = await fetch(`https://raw.githubusercontent.com/${repo}/main/data/sc_bar_seen.json`, {
      headers: { "User-Agent": "ph-exam-result-worker" },
    });
    if (!r.ok) return false;
    const seenDoc = await r.json();
    const repoSchedules = seenDoc?._meta?.schedules;
    if (!repoSchedules || typeof repoSchedules !== "object") return false;
    let dirty = false;
    state.expected_dates = state.expected_dates || {};
    for (const [srcUrl, info] of Object.entries(repoSchedules)) {
      if (!info || !info.expected_release_date) continue;
      if (!["high", "medium"].includes(String(info.date_confidence || "").toLowerCase())) continue;
      const examType = detectExamType(srcUrl, srcUrl);
      const year = detectYear(srcUrl, srcUrl);
      const cycleKey = `${examType}-${year}`;
      if (state.released_cycles?.[cycleKey]) continue;
      const cur = state.expected_dates[examType];
      if (!cur || cur.date !== info.expected_release_date || cur.year !== year) {
        state.expected_dates[examType] = {
          date: info.expected_release_date,
          year,
          source: info.pdf_url || srcUrl,
          updated_at: nowMs,
        };
        dirty = true;
      }
    }
    return dirty;
  } catch {
    return false;
  }
}

async function fetchSc(url) {
  const r = await fetch(url, { headers: SC_HEADERS });
  if (!r.ok) throw new Error(`HTTP ${r.status} for ${url}`);
  return await r.text();
}

// Extract anchors together with ~3000 chars of clean preceding context (handles Elementor "CLICK HERE" buttons).
function extractClassifiedLinks(html, baseUrl, compiled) {
  const items = [];
  const seen = new Set();
  const baseNorm = normUrl(baseUrl);
  const anchorRe = /<a\b[^>]*href=["']([^"']+)["'][^>]*>([\s\S]*?)<\/a>/gi;
  let m;
  while ((m = anchorRe.exec(html)) !== null) {
    const rawHref = decodeEntities(m[1] || "").trim();
    if (
      !rawHref ||
      rawHref.startsWith("#") ||
      rawHref.startsWith("mailto:") ||
      rawHref.startsWith("javascript:") ||
      rawHref.startsWith("tel:")
    ) {
      continue;
    }
    let abs;
    try {
      abs = new URL(rawHref, baseUrl).href;
    } catch {
      continue;
    }
    if (!isAllowedDocUrl(abs)) continue;
    const norm = normUrl(abs);
    if (norm === baseNorm || seen.has(norm)) continue;

    const anchorText = cleanText(m[2] || "");
    const beforeSlice = html.slice(Math.max(0, m.index - 3000), m.index);
    const beforeText = cleanBeforeAnchor(beforeSlice);
    const cls = classifyLink(anchorText, beforeText, abs, compiled);
    if (!cls) continue;

    seen.add(norm);
    items.push({
      kind: cls.kind,
      title: String(cls.label || abs).slice(0, 140),
      href: abs,
      norm,
      isPdf: cls.isPdf,
    });
  }
  return items;
}

function buildPrimaryMicrosites(state, currentYear) {
  const targets = [];
  const addIfActive = (examType, year) => {
    const cycleKey = `${examType}-${year}`;
    // Always include currentYear; include currentYear-1 while not marked released yet.
    if (year < currentYear && state.released_cycles?.[cycleKey]) return;
    const url = examType === "shariah"
      ? `https://sc.judiciary.gov.ph/${year}-shariah-bar/`
      : `https://sc.judiciary.gov.ph/bar-${year}/`;
    const label = examType === "shariah" ? `SC Shari'ah ${year}` : `SC Bar ${year}`;
    targets.push({ examType, year, cycleKey, label, url });
  };
  addIfActive("bar", currentYear);
  addIfActive("shariah", currentYear);
  addIfActive("bar", currentYear - 1);
  addIfActive("shariah", currentYear - 1);
  return targets;
}

function parseScPageDetails(html, pageUrl, compiled = compileRules(DEFAULT_SC_RULES)) {
  const titleMatch = html.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
  const rawTitle = cleanText(titleMatch ? titleMatch[1] : "").replace(/\s*[-–|]\s*Supreme Court.*$/i, "").trim();
  const bodyText = cleanText(html);
  const items = extractClassifiedLinks(html, pageUrl, compiled);

  let passersUrl = null;
  let passersKind = null;
  let topnotchersUrl = null;
  const notices = [];
  const hubLinks = [];

  for (const it of items) {
    if (it.kind === "topnotchers") {
      if (!topnotchersUrl) topnotchersUrl = it.href;
      continue;
    }
    if (it.kind === "passers_pdf") {
      // Prefer official PDF if present; fallback to HTML passers page if no PDF link was found.
      if (!passersUrl || passersKind === "passers_html") {
        passersUrl = it.href;
        passersKind = "passers_pdf";
      }
      continue;
    }
    if (it.kind === "passers_html") {
      if (!passersUrl) {
        passersUrl = it.href;
        passersKind = "passers_html";
      }
      continue;
    }
    if (it.kind === "results_hub" && isAllowedScUrl(it.href)) {
      hubLinks.push(it);
      continue;
    }
    if (it.kind === "notice_release" && isAllowedScUrl(it.href)) {
      notices.push(it);
    }
  }

  let expectedDate = null;
  const expMatch = bodyText.match(EXPECTED_RELEASE_RE);
  if (expMatch) {
    expectedDate = expMatch[1]
      ? toIsoDate(expMatch[1], expMatch[2], expMatch[3])
      : toIsoDate(expMatch[5], expMatch[4], expMatch[6]);
  }

  let passed = null;
  let total = null;
  const st = bodyText.match(STATS_RE);
  if (st) {
    passed = Number(st[1].replace(/,/g, ""));
    if (st[2]) total = Number(st[2].replace(/,/g, ""));
  } else {
    const sp = bodyText.match(STATS_PAIR_RE);
    if (sp) {
      passed = Number(sp[1].replace(/,/g, ""));
      total = Number(sp[2].replace(/,/g, ""));
    }
  }

  return {
    title: rawTitle || pageUrl,
    url: pageUrl,
    examType: detectExamType(rawTitle + " " + bodyText.slice(0, 1200), pageUrl),
    year: detectYear(rawTitle + " " + bodyText.slice(0, 1200), pageUrl),
    passersUrl,
    passersKind,
    topnotchersUrl,
    expectedDate,
    passed,
    total,
    mentionsReleased: RELEASED_SIGNAL_RE.test(rawTitle + " " + bodyText.slice(0, 2000)),
    hubLinks,
    notices,
    items,
  };
}

function parseScRss(xmlText, compiled) {
  const items = [];
  const itemRe = /<item\b[^>]*>([\s\S]*?)<\/item>/gi;
  let m;
  while ((m = itemRe.exec(xmlText)) !== null) {
    const block = m[1];
    const tag = (name) => {
      const r = block.match(new RegExp(`<${name}[^>]*>([\\s\\S]*?)<\\/${name}>`, "i"));
      return r ? cleanText(r[1].replace(/<!\[CDATA\[|\]\]>/g, "")) : "";
    };
    const title = tag("title");
    const link = tag("link");
    const desc = tag("description");
    if (!title || !link || !isAllowedScUrl(link)) continue;
    const cls = classifyLink(title, desc, link, compiled);
    if (!cls) continue;
    items.push({
      kind: cls.kind,
      title: String(cls.label || title).slice(0, 140),
      href: link,
      norm: normUrl(link),
      isPdf: cls.isPdf,
    });
  }
  return items;
}

async function dispatchGitHub(env, eventType, payload) {
  const repo = repoOf(env.GITHUB_REPO);
  if (!repo || !env.GITHUB_TOKEN) return false;
  const r = await fetch(`https://api.github.com/repos/${repo}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      Accept: "application/vnd.github+json",
      "User-Agent": "ph-exam-result",
      "X-GitHub-Api-Version": "2022-11-28",
    },
    body: JSON.stringify({ event_type: eventType, client_payload: payload }),
  });
  return r.status === 204;
}

// Compute active polling tier:
//   "both"   = Expected release day (Manila 06:00-23:59) OR waiting for PDF attachment (Pass A + 30s + Pass B)
//   "pass_a" = 1 to 3 days before expected release (1 pass/min), release day 00:00-05:59, OR 15-min window elapsed
//   "off"    = Outside 3 days and 15-min cooldown not elapsed yet
function computeWatchPlan(state, nowMs) {
  const now = new Date(nowMs);
  const minute = manilaMinuteOfDay(nowMs);

  let nearestDays = null;
  let hasWaiting = false;

  for (const kind of ["bar", "shariah"]) {
    const exp = state.expected_dates?.[kind];
    if (exp?.date) {
      const cycleKey = `${kind}-${exp.year || detectYear(exp.date)}`;
      if (!state.released_cycles?.[cycleKey]) {
        const d = daysUntil(exp.date, now);
        if (d !== null && (nearestDays === null || Math.abs(d) < Math.abs(nearestDays))) {
          nearestDays = d;
        }
      }
    }
    const w = state.waiting?.[kind];
    if (w && nowMs - (w.since || 0) < WAIT_TIMEOUT_MS) {
      hasWaiting = true;
    }
  }

  if (hasWaiting || nearestDays === 0) {
    if (hasWaiting || minute >= 360) {
      return { tier: "both", reason: hasWaiting ? "waiting-for-pdf" : "release-day-2pass" };
    }
    return { tier: "pass_a", reason: "release-day-early-morning" };
  }

  if (nearestDays !== null && nearestDays >= 1 && nearestDays <= 3) {
    return { tier: "pass_a", reason: `inside-3-days (d-${nearestDays})` };
  }

  const lastSlow = Number(state.last_15m_run || 0);
  if (nowMs - lastSlow >= SLOW_INTERVAL_MS) {
    return { tier: "pass_a", reason: "15m-baseline", recordSlowTick: true };
  }

  return { tier: "off", reason: "15m-cooldown" };
}

async function runPass(env, state, seen, isPassB, localEvents, compiled) {
  const nowMs = Date.now();
  const currentYear = localManilaDate(new Date(nowMs)).year;
  let seenDirty = false;
  let stateDirty = false;

  const isFirstBoot = Object.keys(seen).length === 0;
  const pagesToInspect = [];

  // 1. PRIMARY SOURCES: /bar-YYYY/ and /YYYY-shariah-bar/ (plus YYYY-1 while unreleased)
  const primaries = buildPrimaryMicrosites(state, currentYear);
  let primaryFailed = false;
  let hasPasserHit = false;

  for (const target of primaries) {
    const isWaiting = Boolean(state.waiting?.[target.examType]);
    const expDate = state.expected_dates?.[target.examType]?.date;
    const isToday = expDate && daysUntil(expDate, new Date(nowMs)) === 0;
    if (isPassB && !isToday && !isWaiting) continue;

    try {
      const html = await fetchSc(target.url);
      pagesToInspect.push({ label: target.label, url: target.url, html });
    } catch (e) {
      primaryFailed = true;
      localEvents.push({ t: nowMs, type: "warn", msg: `${target.label} fetch failed: ${String(e).slice(0, 120)}` });
    }
  }

  const discoveredFollowups = [];
  // Re-check any already-seen results_hub pages where Passers arrived before Topnotchers (step 4 -> 5 gap).
  if (!isFirstBoot && !isPassB && state.pending_hubs && typeof state.pending_hubs === "object") {
    for (const [cKey, hub] of Object.entries(state.pending_hubs)) {
      if (!hub || !hub.url) continue;
      if (nowMs - (hub.since || 0) > 14 * 86400 * 1000) {
        delete state.pending_hubs[cKey];
        stateDirty = true;
        continue;
      }
      discoveredFollowups.push({
        kind: "results_hub",
        title: hub.title || "SC Results Hub",
        href: hub.url,
        norm: normUrl(hub.url),
        isPdf: false,
        fromPendingHub: true,
        cycleKey: cKey,
      });
    }
  }
  for (const page of pagesToInspect) {
    const info = parseScPageDetails(page.html, page.url, compiled);
    const cycleKey = `${info.examType}-${info.year}`;
    if (info.passersUrl) hasPasserHit = true;

    if (info.expectedDate && !state.released_cycles?.[cycleKey]) {
      const prev = state.expected_dates?.[info.examType]?.date;
      if (prev !== info.expectedDate) {
        state.expected_dates[info.examType] = {
          date: info.expectedDate,
          year: info.year,
          source: page.url,
          updated_at: nowMs,
        };
        stateDirty = true;
        if (!isFirstBoot) {
          await sendTelegramChunks(env, "📅 SC BAR EXPECTED RELEASE DATE", [
            `Exam: ${info.examType === "shariah" ? "Shari'ah Special Bar" : "Philippine Bar"} ${info.year}`,
            `Target Release Date: ${info.expectedDate}`,
            `Source: ${page.url}`,
          ]);
        }
      }
    }

    if (info.passersUrl) {
      const k = normUrl(info.passersUrl);
      if (!seen[k]) {
        if (isFirstBoot) {
          seen[k] = { title: `${page.label} Passers List`, kind: info.passersKind, first_seen: nowMs };
          seenDirty = true;
        } else {
          const okDispatched = await dispatchGitHub(env, "sc-bar-commando", {
            exam_type: info.examType,
            year: info.year,
            list_url: info.passersUrl,
            topnotchers_url: info.topnotchersUrl || "",
            article_url: page.url,
            press_release_url: "",
            passed: info.passed,
            total: info.total,
            title: info.title,
            detected_at: nowMs,
          });
          const labelKind = info.passersKind === "passers_html" ? "HTML Page" : "PDF";
          const okTg = await sendTelegramChunks(env, "⚖️ SC OFFICIAL PASSERS DETECTED (COMMANDO)", [
            `Exam: ${info.examType === "shariah" ? "Shari'ah Special Bar" : "Philippine Bar"} ${info.year}`,
            `Passers ${labelKind}: ${info.passersUrl}`,
            ...(info.topnotchersUrl ? [`Topnotchers PDF: ${info.topnotchersUrl}`] : []),
            `Commando triggered: ${okDispatched ? "yes" : "FAILED"}`,
          ]);
          if (okDispatched && okTg) {
            seen[k] = { title: `${page.label} Passers List`, kind: info.passersKind, first_seen: nowMs };
            if (info.topnotchersUrl) {
              seen[normUrl(info.topnotchersUrl)] = { title: `${page.label} Topnotchers`, kind: "topnotchers", first_seen: nowMs };
            }
            state.released_cycles[cycleKey] = true;
            delete state.waiting[info.examType];
            state.last_dispatched[cycleKey] = {
              exam_type: info.examType,
              year: info.year,
              list_url: info.passersUrl,
              list_kind: info.passersKind,
              has_topnotchers: Boolean(info.topnotchersUrl),
            };
            seenDirty = true;
            stateDirty = true;
          }
        }
      }
    }

    if (info.topnotchersUrl) {
      const tk = normUrl(info.topnotchersUrl);
      if (!seen[tk]) {
        if (isFirstBoot) {
          seen[tk] = { title: `${page.label} Topnotchers`, kind: "topnotchers", first_seen: nowMs };
          seenDirty = true;
        } else if (state.released_cycles?.[cycleKey]) {
          const okDispatched = await dispatchGitHub(env, "sc-bar-topnotchers", {
            exam_type: info.examType,
            year: info.year,
            topnotchers_url: info.topnotchersUrl,
            article_url: page.url,
            detected_at: nowMs,
          });
          const okTg = await sendTelegramChunks(env, "🏆 SC TOPNOTCHERS DETECTED", [
            `Exam: ${info.examType === "shariah" ? "Shari'ah Special Bar" : "Philippine Bar"} ${info.year}`,
            `Topnotchers: ${info.topnotchersUrl}`,
            `Pipeline triggered: ${okDispatched ? "yes" : "FAILED"}`,
          ]);
          if (okDispatched && okTg) {
            seen[tk] = { title: `${page.label} Topnotchers`, kind: "topnotchers", first_seen: nowMs };
            seenDirty = true;
          }
        }
      }
    }

    // Prioritize results hubs before notices when following inner links.
    for (const h of info.hubLinks) discoveredFollowups.push(h);
    for (const n of info.notices) discoveredFollowups.push(n);
  }

  // 2. FALLBACK SOURCES: /bar-matters/ and /feed/
  // Only used if a primary page failed OR no passers hit was found yet (on Pass B, skip unless primary failed).
  const needFallback = primaryFailed || (!isPassB && !hasPasserHit);
  if (needFallback) {
    try {
      const bmHtml = await fetchSc(BAR_MATTERS_URL);
      const bmInfo = parseScPageDetails(bmHtml, BAR_MATTERS_URL, compiled);
      for (const h of bmInfo.hubLinks) discoveredFollowups.push(h);
      for (const n of bmInfo.notices) discoveredFollowups.push(n);
    } catch (e) {
      localEvents.push({ t: nowMs, type: "warn", msg: `Fallback bar-matters failed: ${String(e).slice(0, 120)}` });
    }

    if (!isPassB) {
      try {
        const rssXml = await fetchSc(SC_FEED_URL);
        for (const it of parseScRss(rssXml, compiled)) {
          discoveredFollowups.push(it);
        }
      } catch (e) {
        localEvents.push({ t: nowMs, type: "warn", msg: `Fallback RSS failed: ${String(e).slice(0, 120)}` });
      }
    }
  }

  // Dedupe follow-ups and follow up to 2 unseen HTML results_hub / notice_release pages per pass.
  const deduped = [];
  const seenFollow = new Set();
  for (const it of discoveredFollowups) {
    if (seenFollow.has(it.norm)) continue;
    seenFollow.add(it.norm);
    deduped.push(it);
  }

  let checkedFollowups = 0;
  for (const n of deduped) {
    if (seen[n.norm] && !n.fromPendingHub) continue;
    if (isFirstBoot) {
      seen[n.norm] = { title: n.title.slice(0, 140), kind: n.kind, first_seen: nowMs };
      seenDirty = true;
      continue;
    }

    // If the link is already a direct notice PDF, alert without trying to parse HTML.
    if (n.isPdf) {
      const okTg = await sendTelegramChunks(env, `📢 SC ${n.kind.toUpperCase()} PDF`, [
        n.title,
        `Source: ${n.href}`,
      ]);
      if (okTg) {
        seen[n.norm] = { title: n.title.slice(0, 140), kind: n.kind, first_seen: nowMs };
        seenDirty = true;
      }
      continue;
    }

    if (checkedFollowups >= 2) break;
    checkedFollowups += 1;

    try {
      const noticeHtml = await fetchSc(n.href);
      const det = parseScPageDetails(noticeHtml, n.href, compiled);
      const cycleKey = `${det.examType}-${det.year}`;

      if (det.expectedDate && !state.released_cycles?.[cycleKey]) {
        state.expected_dates[det.examType] = {
          date: det.expectedDate,
          year: det.year,
          source: n.href,
          updated_at: nowMs,
        };
        stateDirty = true;
      }

      if (det.passersUrl && !seen[normUrl(det.passersUrl)]) {
        const okDispatched = await dispatchGitHub(env, "sc-bar-commando", {
          exam_type: det.examType,
          year: det.year,
          list_url: det.passersUrl,
          topnotchers_url: det.topnotchersUrl || "",
          article_url: n.href,
          press_release_url: n.href,
          passed: det.passed,
          total: det.total,
          title: det.title,
          detected_at: nowMs,
        });
        const labelKind = det.passersKind === "passers_html" ? "HTML Page" : "PDF";
        const okTg = await sendTelegramChunks(env, "⚖️ SC RESULTS DETECTED (COMMANDO)", [
          det.title,
          `Source: ${n.href}`,
          `Passers ${labelKind}: ${det.passersUrl}`,
          ...(det.topnotchersUrl ? [`Topnotchers PDF: ${det.topnotchersUrl}`] : []),
          ...(det.passed ? [`Stats: ${det.passed}${det.total ? ` / ${det.total}` : ""}`] : []),
          `Commando triggered: ${okDispatched ? "yes" : "FAILED"}`,
        ]);
        if (okDispatched && okTg) {
          seen[n.norm] = { title: det.title.slice(0, 140), kind: n.kind, first_seen: nowMs };
          seen[normUrl(det.passersUrl)] = { title: `${det.title} Passers List`, kind: det.passersKind, first_seen: nowMs };
          if (det.topnotchersUrl) {
            seen[normUrl(det.topnotchersUrl)] = { title: `${det.title} Topnotchers`, kind: "topnotchers", first_seen: nowMs };
            if (state.pending_hubs?.[cycleKey]) delete state.pending_hubs[cycleKey];
          } else if (n.kind === "results_hub") {
            state.pending_hubs = state.pending_hubs || {};
            state.pending_hubs[cycleKey] = { url: n.href, title: det.title.slice(0, 140), since: nowMs };
          }
          state.released_cycles[cycleKey] = true;
          delete state.waiting[det.examType];
          seenDirty = true;
          stateDirty = true;
        }
      } else if (n.fromPendingHub && det.topnotchersUrl && !seen[normUrl(det.topnotchersUrl)]) {
        const okDispatched = await dispatchGitHub(env, "sc-bar-topnotchers", {
          exam_type: det.examType,
          year: det.year,
          topnotchers_url: det.topnotchersUrl,
          article_url: n.href,
          detected_at: nowMs,
        });
        const okTg = await sendTelegramChunks(env, "🏆 SC TOPNOTCHERS DETECTED", [
          `Exam: ${det.examType === "shariah" ? "Shari'ah Special Bar" : "Philippine Bar"} ${det.year}`,
          `Topnotchers: ${det.topnotchersUrl}`,
          `Pipeline triggered: ${okDispatched ? "yes" : "FAILED"}`,
        ]);
        if (okDispatched && okTg) {
          seen[normUrl(det.topnotchersUrl)] = { title: `${det.title} Topnotchers`, kind: "topnotchers", first_seen: nowMs };
          if (state.pending_hubs?.[cycleKey]) delete state.pending_hubs[cycleKey];
          seenDirty = true;
          stateDirty = true;
        }
      } else if (n.fromPendingHub) {
        // Still waiting for Topnotchers on this hub; keep silent until it appears or times out.
      } else {
        if (det.mentionsReleased && !state.released_cycles?.[cycleKey] && !state.waiting?.[det.examType]) {
          state.waiting[det.examType] = { since: nowMs, notice_url: n.href, year: det.year };
          stateDirty = true;
        }
        const okTg = await sendTelegramChunks(env, "📢 SC BAR / SHARI'AH NOTICE", [
          det.title,
          `Source: ${n.href}`,
          ...(det.expectedDate ? [`Target Release Date: ${det.expectedDate}`] : []),
          ...(det.passed ? [`Stats: ${det.passed}${det.total ? ` / ${det.total}` : ""}`] : []),
          ...(det.topnotchersUrl ? [`Topnotchers PDF: ${det.topnotchersUrl}`] : []),
          ...(det.mentionsReleased && !det.passersUrl
            ? ["Note: Release wording detected without passers link yet — switched to 2-pass watch."]
            : []),
        ]);
        if (okTg) {
          seen[n.norm] = { title: det.title.slice(0, 140), kind: n.kind, first_seen: nowMs };
          seenDirty = true;
        }
      }
    } catch (e) {
      localEvents.push({ t: nowMs, type: "warn", msg: `SC follow-up read failed (${n.href}): ${String(e).slice(0, 120)}` });
    }
  }

  return { seenDirty, stateDirty };
}

async function maybeWatchScBar(env) {
  if (!(await isScBarEnabled(env))) return;

  const nowMs = Date.now();
  const state = await readJsonKv(env, STATE_KEY, {
    expected_dates: {},
    waiting: {},
    released_cycles: {},
    last_dispatched: {},
    last_15m_run: 0,
  });

  const plan = computeWatchPlan(state, nowMs);
  if (plan.tier === "off") return;

  const [seen, compiled] = await Promise.all([
    readJsonKv(env, SEEN_KEY, {}),
    loadCompiledRules(env),
  ]);
  const localEvents = [];

  let syncedSchedules = false;
  if (plan.recordSlowTick) {
    state.last_15m_run = nowMs;
    syncedSchedules = await syncSchedulesFromRepo(env, state, nowMs);
  }

  const resA = await runPass(env, state, seen, false, localEvents, compiled);

  if (resA.seenDirty) {
    const trimmed = Object.fromEntries(
      Object.entries(seen).sort((a, b) => (b[1].first_seen || 0) - (a[1].first_seen || 0)).slice(0, 250)
    );
    await env.KV.put(SEEN_KEY, JSON.stringify(trimmed));
  }
  if (plan.recordSlowTick || syncedSchedules || resA.stateDirty) {
    await env.KV.put(STATE_KEY, JSON.stringify(state));
  }
  if (localEvents.length) {
    try { await recordEvents(env, localEvents); } catch { /* ignore */ }
  }

  if (plan.tier !== "both") return;

  await sleep(30_000);
  const eventsB = [];
  const resB = await runPass(env, state, seen, true, eventsB, compiled);
  if (resB.seenDirty) {
    const trimmed = Object.fromEntries(
      Object.entries(seen).sort((a, b) => (b[1].first_seen || 0) - (a[1].first_seen || 0)).slice(0, 250)
    );
    await env.KV.put(SEEN_KEY, JSON.stringify(trimmed));
  }
  if (resB.stateDirty) {
    await env.KV.put(STATE_KEY, JSON.stringify(state));
  }
  if (eventsB.length) {
    try { await recordEvents(env, eventsB); } catch { /* ignore */ }
  }
}

async function manualReadScBar(req, env) {
  const reply = (obj, status = 200) =>
    new Response(JSON.stringify(obj), {
      status,
      headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
    });

  if (req.method !== "POST") return reply({ ok: false, error: "Use POST." }, 405);
  if (!env.MANUAL_KEY) return reply({ ok: false, error: "MANUAL_KEY is not set in the Worker." }, 500);
  if (!safeEq(req.headers.get("x-manual-key") || "", env.MANUAL_KEY)) {
    return reply({ ok: false, error: "Wrong key." }, 401);
  }

  let parsed;
  try {
    const body = await req.json();
    parsed = new URL(String(body.url || "").trim());
  } catch {
    return reply({ ok: false, error: "Invalid URL." }, 400);
  }
  if (!isAllowedScUrl(parsed.href)) {
    return reply({ ok: false, error: "Only https://sc.judiciary.gov.ph URLs are allowed." }, 400);
  }

  try {
    const [html, compiled] = await Promise.all([
      fetchSc(parsed.href),
      loadCompiledRules(env),
    ]);
    const details = parseScPageDetails(html, parsed.href, compiled);
    return reply({ ok: true, details });
  } catch (e) {
    return reply({ ok: false, error: String(e).slice(0, 200) }, 502);
  }
}

export { manualReadScBar, maybeWatchScBar };
