// PRC — Watcher: Advisory (monitors PRC advisory PDFs, caches them, serves /api/advisory-pdf & /api/sync-advisories).
import {
  RELEASE_SCHEDULE_CACHE_KEY,
  UPCOMING_STATUS_KEY,
  cleanText,
  daysUntil,
  decodeEntities,
  normName,
  note,
  readJsonKey,
  repoOf,
  safeEq,
  sendTelegramChunks,
} from "../../../../shared/utils.js";

const ADVISORY_SEEN_KEY = "prc-advisory-seen:v1";
const ADVISORY_PAGES = [
  "https://www.prc.gov.ph/issuances",
  "https://www.prc.gov.ph/important-advisory",
  "https://www.prc.gov.ph/news",
];
const ADVISORY_TOPIC_RE = /\b(reschedul\w*|postpon\w*|additional\s+days?|defer\w*|suspend\w*|reset\w*|target\s+(?:date|release)|moved\s+to|new\s+schedule)\b/i;

async function maybeWatchScheduleAdvisories(env) {
  const st = await readJsonKey(env, UPCOMING_STATUS_KEY, null);
  const slotItems = Array.isArray(st?.upcoming) ? st.upcoming.filter(x => !x.published_at) : [];
  if (!slotItems.length) return;

  const rawSeen = await env.KV.get(ADVISORY_SEEN_KEY);
  const firstRun = rawSeen === null;
  let seen = [];
  try { seen = JSON.parse(rawSeen || "[]"); } catch {}
  const seenSet = new Set(Array.isArray(seen) ? seen : []);
  const freshLinks = [];

  for (const pageUrl of ADVISORY_PAGES) {
    let html = "";
    try {
      const res = await fetch(pageUrl, { headers: { "User-Agent": "Mozilla/5.0 (compatible; PHExamResultBot/1.0)" }, signal: AbortSignal.timeout(8000) });
      if (!res.ok) continue;
      html = await res.text();
    } catch { continue; }

    for (const m of html.matchAll(/<a\b[^>]*href=["']([^"'#]+)["'][^>]*>([\s\S]*?)<\/a>/gi)) {
      let fullUrl;
      try { fullUrl = new URL(decodeEntities(m[1]), pageUrl); } catch { continue; }
      if (!/(\.pdf$|\/article\/|\/sites\/default\/files\/)/i.test(fullUrl.pathname)) continue;
      if (!/prc\.gov\.ph$/i.test(fullUrl.hostname)) continue;
      const key = fullUrl.pathname;
      if (seenSet.has(key)) continue;

      let decodedPath = key;
      try { decodedPath = decodeURIComponent(key); } catch {}
      const label = cleanText(m[2]);
      const hay = normName(`${decodedPath} ${label}`);
      if (!ADVISORY_TOPIC_RE.test(hay)) continue;

      const matched = slotItems.filter(it => {
        const base = normName(String(it.exam || "").replace(/\([^)]*\)/g, " "));
        return base.length >= 4 && hay.includes(base);
      });
      if (!matched.length) continue;

      seenSet.add(key);
      seen.unshift(key);
      freshLinks.push({ url: fullUrl.href, title: label || decodedPath.split("/").pop(), exams: [...new Set(matched.map(x => x.exam))] });
    }
  }

  if (!firstRun && !freshLinks.length) return;
  await env.KV.put(ADVISORY_SEEN_KEY, JSON.stringify(seen.slice(0, 120)));
  if (firstRun) {
    note("info", `Advisory watch initialized (${freshLinks.length} existing PDF/notice recorded silently).`);
    return;
  }
  if (env.TELEGRAM_BOT_TOKEN && env.TELEGRAM_CHAT_ID) {
    const lines = freshLinks.map(a => `• ${a.title}\n  Exams: ${a.exams.join(", ")}\n  ${a.url}`);
    await sendTelegramChunks(env, `📄 PRC Schedule Advisory Detected (${freshLinks.length})`, lines);
    note("info", `Sent Telegram advisory alert (${freshLinks.length} item(s)).`);
  }
  const repo = repoOf(env.GITHUB_REPO);
  if (env.GITHUB_TOKEN && /^[\w.-]+\/[\w.-]+$/.test(repo)) {
    for (const a of freshLinks.slice(0, 3)) {
      try {
        const res = await fetch(a.url, { headers: { "User-Agent": "Mozilla/5.0 (compatible; PHExamResultBot/1.0)" }, signal: AbortSignal.timeout(10000) });
        if (res.ok) {
          const buf = await res.arrayBuffer();
          if (buf.byteLength <= 8 * 1024 * 1024) {
            const pdfId = `${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
            await env.KV.put(`advisory-pdf:${pdfId}`, buf, {
              expirationTtl: 3600,
              metadata: { contentType: res.headers.get("content-type") || "application/pdf" },
            });
            a.pdf_id = pdfId;
          }
        }
      } catch {}
    }
    try {
      const r = await fetch(`https://api.github.com/repos/${repo}/dispatches`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${env.GITHUB_TOKEN}`,
          Accept: "application/vnd.github+json",
          "User-Agent": "ph-exam-result",
          "X-GitHub-Api-Version": "2022-11-28",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ event_type: "advisory-read", client_payload: { advisories: freshLinks.slice(0, 3) } }),
      });
      note("info", r.status === 204 ? `Triggered advisory-read for ${freshLinks.length} advisory(s)` : `advisory-read dispatch failed (HTTP ${r.status})`);
    } catch (e) { note("warn", `advisory-read dispatch error: ${String(e)}`); }
  }
}

async function getAdvisoryPdfResponse(req, env) {
  const u = new URL(req.url);
  const id = u.searchParams.get("id");
  if (id) {
    const item = await env.KV.getWithMetadata(`advisory-pdf:${id}`, { type: "arrayBuffer" });
    if (!item?.value) return new Response("Not found", { status: 404 });
    return new Response(item.value, {
      headers: { "content-type": item.metadata?.contentType || "application/pdf", "cache-control": "no-store" },
    });
  }
  const target = u.searchParams.get("url");
  if (!target) return new Response("Missing id or url", { status: 400 });
  let parsed;
  try { parsed = new URL(target); } catch { return new Response("Invalid url", { status: 400 }); }
  if (!/(^|\.)prc\.gov\.ph$/i.test(parsed.hostname)) return new Response("Forbidden host", { status: 403 });
  const res = await fetch(parsed.href, { headers: { "User-Agent": "Mozilla/5.0 (compatible; PHExamResultBot/1.0)" }, signal: AbortSignal.timeout(15000) });
  if (!res.ok) return new Response(`Upstream HTTP ${res.status}`, { status: res.status });
  return new Response(await res.arrayBuffer(), {
    headers: { "content-type": res.headers.get("content-type") || "application/pdf", "cache-control": "no-store" },
  });
}

async function syncAdvisories(req, env, reconcileFn = null) {
  if (req.method !== "POST") return new Response("Method not allowed", { status: 405 });
  if (!env.MANUAL_KEY) return new Response("MANUAL_KEY not configured", { status: 500 });
  if (!safeEq(req.headers.get("x-manual-key") || "", env.MANUAL_KEY)) {
    return new Response("Wrong key.", { status: 401 });
  }

  let overrides = null;
  try {
    overrides = await req.json();
  } catch {
    return new Response("Invalid JSON", { status: 400 });
  }
  if (!overrides || typeof overrides !== "object" || Array.isArray(overrides)) {
    return new Response("Invalid overrides payload", { status: 400 });
  }

  const snap = await readJsonKey(env, RELEASE_SCHEDULE_CACHE_KEY, null);
  if (!snap || !Array.isArray(snap.upcoming)) {
    return new Response(JSON.stringify({ ok: false, reason: "no_cached_schedule" }), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  }

  const now = Date.now();
  let updatedCount = 0;
  for (const item of snap.upcoming) {
    const ov = overrides[`${item.exam}|${item.target_release_date}`];
    if (ov && ov.date) {
      item.target_release_date = ov.date;
      item.target_release_label = ov.label || ov.date;
      item.days_until = daysUntil(ov.date, now);
      updatedCount++;
    }
  }

  snap.fetched_at = now;
  await env.KV.put(RELEASE_SCHEDULE_CACHE_KEY, JSON.stringify(snap), {
    expirationTtl: 14 * 86400,
  });
  if (typeof reconcileFn === "function") await reconcileFn(env);

  return new Response(JSON.stringify({ ok: true, updated: updatedCount }), {
    headers: { "content-type": "application/json" },
  });
}

export {
  getAdvisoryPdfResponse,
  maybeWatchScheduleAdvisories,
  syncAdvisories,
};
