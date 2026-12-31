// Supreme Court Bar & Shari'ah — Watcher: Results & Notices (Standalone SC Module)
// Tiered checking cadence (Manila time):
//   - Outside 3 days of expected release (and after release): every 15 minutes
//   - 1 to 3 days before expected release:                    every 1 minute (Pass A)
//   - Expected release day itself (or waiting for PDF):       2 passes per minute (Pass A -> 30s -> Pass B)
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
};

const BAR_MATTERS_URL = "https://sc.judiciary.gov.ph/bar-matters/";
const SC_FEED_URL = "https://sc.judiciary.gov.ph/feed/";

const SEEN_KEY = "sc_bar_seen:v1";
const STATE_KEY = "sc_bar_state:v1";
const SWITCH_CACHE_KEY = "sc_bar_switch:v1";

const SLOW_INTERVAL_MS = 14.5 * 60 * 1000; // 15-minute tier
const WAIT_TIMEOUT_MS = 6 * 3600 * 1000;   // Stop 2-pass PDF wait after 6 hours
const SWITCH_TTL_MS = 15 * 60 * 1000;      // Refresh config.json agency switch every 15 min

const MONTHS = [
  "january", "february", "march", "april", "may", "june",
  "july", "august", "september", "october", "november", "december",
];
const MON_RE = MONTHS.join("|");

const SKIP_TEXT_RE = /\b(?:law\s+school\s+performance|performance\s+of\s+law\s+schools|schools?\s+performance|dissenting\s+opinion|concurring\s+opinion|access-to-information|saln_request|honor-code|liability-waiver|duties\.pdf|dress\s+code|deans|syllab(?:us|i)|curriculum)\b/i;

const PASSERS_CTX_RE = /\b(?:list\s+of\s+successful\s+examinees|roll\s+of\s+successful\s+examinees|complete\s+list\s+of\s+passers|list\s+of\s+passers|roll\s+of\s+passers|list\s+of\s+bar\s+passers|shari['’]?ah.*passers)\b/i;
const TOPNOTCHERS_CTX_RE = /\b(?:top\s*(?:20|twenty|10|ten)\b|topnotchers?|highest\s+places?|ranked\s+first)\b/i;
const BAR_NEWS_RE = /\b(?:bar\s+exam(?:ination)?s?|bar\s+20\d\d|shari['’]?ah\s+(?:special\s+)?bar|successful\s+examinees?|bar\s+results?|passers?|topnotchers?|oath[\s-]*taking|bar\s+bulletin|notice\s+on\s+release)\b/i;
const RELEASED_SIGNAL_RE = /\b(?:results?\s+(?:are|is)\s+(?:now\s+)?out|passers\s+announced|list\s+of\s+successful\s+examinees|roll\s+of\s+successful|pass(?:ed)?\s+the\s+20\d\d)\b/i;
const EXPECTED_RELEASE_RE = new RegExp(
  `(?:release(?:d)?|scheduled\\s+(?:for\\s+)?release|target\\s+release|results?\\s+(?:will|shall)\\s+be\\s+released)\\s+(?:on|by)?\\s*(${MON_RE})\\s+(\\d{1,2})(?:\\s*,\\s*|\\s+)(20\\d\\d)`,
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

// Keep ?p= and ?id= query parameters because SC WordPress URLs use /?p=158743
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

async function fetchSc(url) {
  const r = await fetch(url, { headers: SC_HEADERS });
  if (!r.ok) throw new Error(`HTTP ${r.status} for ${url}`);
  return await r.text();
}

// Extract anchors together with preceding heading/context text (handles generic "CLICK HERE" buttons).
function extractContextLinks(html, baseUrl) {
  const links = [];
  const seen = new Set();
  const anchorRe = /<a\b[^>]*href=["']([^"']+)["'][^>]*>([\s\S]*?)<\/a>/gi;
  let m;
  while ((m = anchorRe.exec(html)) !== null) {
    const rawHref = decodeEntities(m[1] || "").trim();
    if (!rawHref || rawHref.startsWith("#") || rawHref.startsWith("mailto:") || rawHref.startsWith("javascript:")) {
      continue;
    }
    let abs;
    try {
      abs = new URL(rawHref, baseUrl).href;
    } catch {
      continue;
    }
    const anchorText = cleanText(m[2] || "");
    const beforeSlice = html.slice(Math.max(0, m.index - 650), m.index);
    const beforeText = cleanText(beforeSlice).slice(-280);
    const combined = `${beforeText} ${anchorText}`.trim();

    if (SKIP_TEXT_RE.test(anchorText) || SKIP_TEXT_RE.test(beforeText.slice(-140))) {
      continue;
    }

    const norm = normUrl(abs);
    if (seen.has(norm)) continue;
    seen.add(norm);
    links.push({
      href: abs,
      norm,
      anchorText,
      beforeText,
      combined,
      isPdf: /\.pdf(?:\?|$)/i.test(abs) || /drive\.google\.com\/file/i.test(abs),
    });
  }
  return links;
}

function discoverMicrosites(barMattersHtml, currentYear) {
  const barPages = new Set();
  const shariahPages = new Set();
  const re = /href=["']([^"']*\/(?:bar-20\d\d|20\d\d-shariah-bar)\/?)["']/gi;
  let m;
  while ((m = re.exec(barMattersHtml)) !== null) {
    try {
      const abs = normUrl(new URL(decodeEntities(m[1]), BAR_MATTERS_URL).href);
      const yr = detectYear(abs);
      if (yr < currentYear - 1 || yr > currentYear + 1) continue;
      if (/shariah-bar/i.test(abs)) shariahPages.add(abs);
      else barPages.add(abs);
    } catch {
      // ignore invalid href
    }
  }
  const pickLatest = (set, fallback) => {
    const arr = [...set].sort((a, b) => detectYear(b) - detectYear(a));
    return arr[0] || fallback;
  };
  return {
    barUrl: pickLatest(barPages, `https://sc.judiciary.gov.ph/bar-${currentYear}/`),
    shariahUrl: pickLatest(shariahPages, `https://sc.judiciary.gov.ph/${currentYear}-shariah-bar/`),
  };
}

function parseScPageDetails(html, pageUrl) {
  const titleMatch = html.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
  const rawTitle = cleanText(titleMatch ? titleMatch[1] : "").replace(/\s*[-–|]\s*Supreme Court.*$/i, "").trim();
  const bodyText = cleanText(html);
  const links = extractContextLinks(html, pageUrl);

  let passersUrl = null;
  let topnotchersUrl = null;
  const notices = [];

  for (const l of links) {
    if (!isAllowedDocUrl(l.href)) continue;

    if (l.isPdf) {
      if (SKIP_TEXT_RE.test(l.combined)) continue;
      if (TOPNOTCHERS_CTX_RE.test(l.combined)) {
        if (!topnotchersUrl) topnotchersUrl = l.href;
        continue;
      }
      if (PASSERS_CTX_RE.test(l.combined) || (/click here/i.test(l.anchorText) && /successful|passers/i.test(l.beforeText))) {
        if (!passersUrl) passersUrl = l.href;
        continue;
      }
    }

    if (isAllowedScUrl(l.href) && BAR_NEWS_RE.test(l.combined)) {
      if (!SKIP_TEXT_RE.test(l.combined)) {
        notices.push({
          title: l.anchorText && !/^click here$/i.test(l.anchorText) ? l.anchorText : l.beforeText.slice(-140),
          url: l.href,
          norm: l.norm,
          context: l.combined,
        });
      }
    }
  }

  let expectedDate = null;
  const expMatch = bodyText.match(EXPECTED_RELEASE_RE);
  if (expMatch) {
    expectedDate = toIsoDate(expMatch[1], expMatch[2], expMatch[3]);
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
    year: detectYear(rawTitle + " " + pageUrl, pageUrl),
    passersUrl,
    topnotchersUrl,
    expectedDate,
    passed,
    total,
    mentionsReleased: RELEASED_SIGNAL_RE.test(rawTitle + " " + bodyText.slice(0, 2000)),
    notices,
  };
}

function parseScRss(xmlText) {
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
    if (SKIP_TEXT_RE.test(title) || !BAR_NEWS_RE.test(`${title} ${desc}`)) continue;
    items.push({ title, url: link, norm: normUrl(link), desc });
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
//   "pass_a" = 1 to 3 days before expected release (1 pass per minute) OR 15-min window elapsed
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

  // Tier 3: Release day itself (or waiting on PDF after a "results are out" notice) -> 2 passes
  if (hasWaiting || nearestDays === 0) {
    if (hasWaiting || minute >= 360) {
      return { tier: "both", reason: hasWaiting ? "waiting-for-pdf" : "release-day-2pass" };
    }
    return { tier: "pass_a", reason: "release-day-early-morning" };
  }

  // Tier 2: Inside 3 days before expected release -> 1 minute (Pass A)
  if (nearestDays !== null && nearestDays >= 1 && nearestDays <= 3) {
    return { tier: "pass_a", reason: `inside-3-days (d-${nearestDays})` };
  }

  // Tier 1: Outside 3 days / after release -> every 15 minutes
  const lastSlow = Number(state.last_15m_run || 0);
  if (nowMs - lastSlow >= SLOW_INTERVAL_MS) {
    return { tier: "pass_a", reason: "15m-baseline", recordSlowTick: true };
  }

  return { tier: "off", reason: "15m-cooldown" };
}

async function runPass(env, state, seen, isPassB, localEvents) {
  const nowMs = Date.now();
  const currentYear = localManilaDate(new Date(nowMs)).year;
  let seenDirty = false;
  let stateDirty = false;

  const isFirstBoot = Object.keys(seen).length === 0;
  const pagesToInspect = [];

  let micro = {
    barUrl: `https://sc.judiciary.gov.ph/bar-${currentYear}/`,
    shariahUrl: `https://sc.judiciary.gov.ph/${currentYear}-shariah-bar/`,
  };
  try {
    const bmHtml = await fetchSc(BAR_MATTERS_URL);
    micro = discoverMicrosites(bmHtml, currentYear);
    pagesToInspect.push({ label: "SC Bar Matters", url: BAR_MATTERS_URL, html: bmHtml });
  } catch (e) {
    localEvents.push({ t: nowMs, type: "warn", msg: `SC bar-matters fetch failed: ${String(e).slice(0, 120)}` });
  }

  const barWaiting = Boolean(state.waiting?.bar);
  const shariahWaiting = Boolean(state.waiting?.shariah);
  const barToday = state.expected_dates?.bar?.date && daysUntil(state.expected_dates.bar.date, new Date(nowMs)) === 0;
  const shariahToday = state.expected_dates?.shariah?.date && daysUntil(state.expected_dates.shariah.date, new Date(nowMs)) === 0;

  if (!isPassB || barToday || barWaiting) {
    try {
      const html = await fetchSc(micro.barUrl);
      pagesToInspect.push({ label: "SC Bar Hub", url: micro.barUrl, html });
    } catch (e) {
      localEvents.push({ t: nowMs, type: "warn", msg: `SC Bar hub fetch failed: ${String(e).slice(0, 120)}` });
    }
  }

  if (!isPassB || shariahToday || shariahWaiting) {
    try {
      const html = await fetchSc(micro.shariahUrl);
      pagesToInspect.push({ label: "SC Shari'ah Hub", url: micro.shariahUrl, html });
    } catch (e) {
      localEvents.push({ t: nowMs, type: "warn", msg: `SC Shari'ah hub fetch failed: ${String(e).slice(0, 120)}` });
    }
  }

  const discoveredNotices = [];
  for (const page of pagesToInspect) {
    const info = parseScPageDetails(page.html, page.url);
    const cycleKey = `${info.examType}-${info.year}`;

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
          seen[k] = { title: `${page.label} Passers List`, first_seen: nowMs };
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
          const okTg = await sendTelegramChunks(env, "⚖️ SC OFFICIAL PASSERS PDF DETECTED (COMMANDO)", [
            `Exam: ${info.examType === "shariah" ? "Shari'ah Special Bar" : "Philippine Bar"} ${info.year}`,
            `Passers PDF: ${info.passersUrl}`,
            ...(info.topnotchersUrl ? [`Topnotchers PDF: ${info.topnotchersUrl}`] : []),
            `Commando triggered: ${okDispatched ? "yes" : "FAILED"}`,
          ]);
          if (okDispatched && okTg) {
            seen[k] = { title: `${page.label} Passers List`, first_seen: nowMs };
            if (info.topnotchersUrl) {
              seen[normUrl(info.topnotchersUrl)] = { title: `${page.label} Topnotchers`, first_seen: nowMs };
            }
            state.released_cycles[cycleKey] = true;
            delete state.waiting[info.examType];
            state.last_dispatched[cycleKey] = {
              exam_type: info.examType,
              year: info.year,
              list_url: info.passersUrl,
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
          seen[tk] = { title: `${page.label} Topnotchers`, first_seen: nowMs };
          seenDirty = true;
        } else if (state.released_cycles?.[cycleKey]) {
          const okDispatched = await dispatchGitHub(env, "sc-bar-topnotchers", {
            exam_type: info.examType,
            year: info.year,
            topnotchers_url: info.topnotchersUrl,
            article_url: page.url,
            detected_at: nowMs,
          });
          const okTg = await sendTelegramChunks(env, "🏆 SC TOPNOTCHERS PDF DETECTED", [
            `Exam: ${info.examType === "shariah" ? "Shari'ah Special Bar" : "Philippine Bar"} ${info.year}`,
            `Topnotchers PDF: ${info.topnotchersUrl}`,
            `Pipeline triggered: ${okDispatched ? "yes" : "FAILED"}`,
          ]);
          if (okDispatched && okTg) {
            seen[tk] = { title: `${page.label} Topnotchers`, first_seen: nowMs };
            seenDirty = true;
          }
        }
      }
    }

    for (const n of info.notices) discoveredNotices.push(n);
  }

  if (!isPassB) {
    try {
      const rssXml = await fetchSc(SC_FEED_URL);
      for (const it of parseScRss(rssXml)) {
        discoveredNotices.push({
          title: it.title,
          url: it.url,
          norm: it.norm,
          context: `${it.title} ${it.desc}`,
        });
      }
    } catch (e) {
      localEvents.push({ t: nowMs, type: "warn", msg: `SC RSS fetch failed: ${String(e).slice(0, 120)}` });
    }
  }

  let checkedNotices = 0;
  for (const n of discoveredNotices) {
    if (seen[n.norm]) continue;
    if (isFirstBoot) {
      seen[n.norm] = { title: n.title.slice(0, 140), first_seen: nowMs };
      seenDirty = true;
      continue;
    }
    if (checkedNotices >= 2) break;
    checkedNotices += 1;

    try {
      const noticeHtml = await fetchSc(n.url);
      const det = parseScPageDetails(noticeHtml, n.url);
      const cycleKey = `${det.examType}-${det.year}`;

      if (det.expectedDate && !state.released_cycles?.[cycleKey]) {
        state.expected_dates[det.examType] = {
          date: det.expectedDate,
          year: det.year,
          source: n.url,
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
          article_url: n.url,
          press_release_url: n.url,
          passed: det.passed,
          total: det.total,
          title: det.title,
          detected_at: nowMs,
        });
        const okTg = await sendTelegramChunks(env, "⚖️ SC RESULTS DETECTED (COMMANDO)", [
          det.title,
          `Source: ${n.url}`,
          `Passers PDF: ${det.passersUrl}`,
          ...(det.topnotchersUrl ? [`Topnotchers PDF: ${det.topnotchersUrl}`] : []),
          ...(det.passed ? [`Stats: ${det.passed}${det.total ? ` / ${det.total}` : ""}`] : []),
          `Commando triggered: ${okDispatched ? "yes" : "FAILED"}`,
        ]);
        if (okDispatched && okTg) {
          seen[n.norm] = { title: det.title.slice(0, 140), first_seen: nowMs };
          seen[normUrl(det.passersUrl)] = { title: `${det.title} Passers PDF`, first_seen: nowMs };
          if (det.topnotchersUrl) {
            seen[normUrl(det.topnotchersUrl)] = { title: `${det.title} Topnotchers PDF`, first_seen: nowMs };
          }
          state.released_cycles[cycleKey] = true;
          delete state.waiting[det.examType];
          seenDirty = true;
          stateDirty = true;
        }
      } else {
        if (det.mentionsReleased && !state.released_cycles?.[cycleKey] && !state.waiting?.[det.examType]) {
          state.waiting[det.examType] = { since: nowMs, notice_url: n.url, year: det.year };
          stateDirty = true;
        }
        const okTg = await sendTelegramChunks(env, "📢 SC BAR / SHARI'AH NOTICE", [
          det.title,
          `Source: ${n.url}`,
          ...(det.expectedDate ? [`Target Release Date: ${det.expectedDate}`] : []),
          ...(det.passed ? [`Stats: ${det.passed}${det.total ? ` / ${det.total}` : ""}`] : []),
          ...(det.topnotchersUrl ? [`Topnotchers PDF: ${det.topnotchersUrl}`] : []),
          ...(det.mentionsReleased && !det.passersUrl
            ? ["Note: Release wording detected without PDF yet — switched to 2-pass PDF watch."]
            : []),
        ]);
        if (okTg) {
          seen[n.norm] = { title: det.title.slice(0, 140), first_seen: nowMs };
          seenDirty = true;
        }
      }
    } catch (e) {
      localEvents.push({ t: nowMs, type: "warn", msg: `SC notice read failed (${n.url}): ${String(e).slice(0, 120)}` });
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

  const seen = await readJsonKv(env, SEEN_KEY, {});
  const localEvents = [];

  if (plan.recordSlowTick) {
    state.last_15m_run = nowMs;
  }

  const resA = await runPass(env, state, seen, false, localEvents);

  if (resA.seenDirty) {
    const trimmed = Object.fromEntries(
      Object.entries(seen).sort((a, b) => (b[1].first_seen || 0) - (a[1].first_seen || 0)).slice(0, 250)
    );
    await env.KV.put(SEEN_KEY, JSON.stringify(trimmed));
  }
  if (plan.recordSlowTick || resA.stateDirty) {
    await env.KV.put(STATE_KEY, JSON.stringify(state));
  }
  if (localEvents.length) {
    try { await recordEvents(env, localEvents); } catch { /* ignore */ }
  }

  if (plan.tier !== "both") return;

  await sleep(30_000);
  const eventsB = [];
  const resB = await runPass(env, state, seen, true, eventsB);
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
    const html = await fetchSc(parsed.href);
    const details = parseScPageDetails(html, parsed.href);
    return reply({ ok: true, details });
  } catch (e) {
    return reply({ ok: false, error: String(e).slice(0, 200) }, 502);
  }
}

export { manualReadScBar, maybeWatchScBar };
