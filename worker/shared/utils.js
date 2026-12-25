// Shared helpers used across all Worker modules (no agency-specific rules).

export const USER_AGENT = "PH-EXAM-RESULTS-Watcher";
export const RELEASE_SCHEDULE_CACHE_KEY = "official-release-schedule:v1";
export const UPCOMING_STATUS_KEY = "upcoming-status:v1";
export const SCHEDULE_CRON = "*/15 * * * *";
export const MANILA_OFFSET_MS = 8 * 60 * 60 * 1000;
export const DAY_MS = 86400000;
export const MONTH_NAMES = ["January","February","March","April","May","June","July","August","September","October","November","December"];

export function decodeEntities(value) {
  return String(value || "")
    .replace(/&nbsp;|&#160;/gi, " ")
    .replace(/&amp;/gi, "&")
    .replace(/&quot;/gi, '"')
    .replace(/&#39;|&apos;/gi, "'")
    .replace(/&lt;/gi, "<")
    .replace(/&gt;/gi, ">")
    .replace(/&#(\d+);/g, (_m, n) => String.fromCodePoint(Number(n)))
    .replace(/&#x([0-9a-f]+);/gi, (_m, n) => String.fromCodePoint(parseInt(n, 16)));
}

export function cleanText(value) {
  return decodeEntities(String(value || "")
    .replace(/<(script|style)\b[^>]*>[\s\S]*?<\/\1>/gi, " ")
    .replace(/<[^>]+>/g, " "))
    .replace(/\s+/g, " ")
    .trim();
}

export function localManilaDate(now) {
  const shifted = new Date(now.getTime() + MANILA_OFFSET_MS);
  const year = shifted.getUTCFullYear();
  const month = shifted.getUTCMonth() + 1;
  const day = shifted.getUTCDate();
  return {
    year,
    iso: year + "-" + String(month).padStart(2, "0") + "-" + String(day).padStart(2, "0"),
    ordinal: Date.UTC(year, month - 1, day)
  };
}

export function daysUntil(dateIso, now) {
  const parts = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dateIso);
  if (!parts) return null;
  const target = Date.UTC(Number(parts[1]), Number(parts[2]) - 1, Number(parts[3]));
  return Math.round((target - localManilaDate(now).ordinal) / 86400000);
}

export function manilaMinuteOfDay(now) {
  const shifted = new Date(now + MANILA_OFFSET_MS);
  return shifted.getUTCHours() * 60 + shifted.getUTCMinutes();
}

export const normName = s => String(s || "").toLowerCase().replace(/&/g, " and ").replace(/[^a-z0-9]+/g, " ").trim();
export const targetMs = iso => Date.parse(iso + "T00:00:00Z");
export const repoOf = v => String(v || "").replace(/^https?:\/\/(www\.)?github\.com\//i, "").replace(/\.git$/i, "").replace(/\/+$/, "");

export function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

export function safeEq(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

export function corsHeaders(env, methods = "GET, POST, OPTIONS") {
  let origin = "*";
  try { origin = new URL(env.SITE_URL).origin; } catch {}
  return {
    "content-type": "application/json; charset=utf-8",
    "access-control-allow-origin": origin,
    "access-control-allow-methods": methods,
    "access-control-allow-headers": "content-type, authorization",
    "cache-control": "no-store",
    vary: "Origin",
  };
}

export async function readJsonKey(env, key, fallback) {
  try { return JSON.parse((await env.KV.get(key)) || "null") ?? fallback; } catch { return fallback; }
}

// Event collector shared by scheduled runs (stored in KV; duplicates suppressed for 1 hour).
let EV = null;
export function startEvents() {
  const ev = [];
  EV = ev;
  return ev;
}
export function stopEvents() {
  EV = null;
}
export function note(type, msg) {
  if (EV) EV.push({ t: Date.now(), type, msg: String(msg).slice(0, 300) });
}
export async function recordEvents(env, ev) {
  if (!ev.length) return;
  let list = []; try { list = JSON.parse((await env.KV.get("events")) || "[]"); } catch {}
  const cutoff = Date.now() - 3600e3, add = [];
  for (const e of ev) if (!list.some(x => x.type === e.type && x.msg === e.msg && x.t > cutoff) && !add.some(x => x.type === e.type && x.msg === e.msg)) add.push(e);
  if (add.length) await env.KV.put("events", JSON.stringify([...add.reverse(), ...list].slice(0, 60)));   // newest first
}

export async function sendTelegramChunks(env, title, lines) {
  const chunks = [];
  let cur = [];
  for (const line of lines) {
    const joined = [...cur, line].join("\n");
    if (cur.length && (title.length + 12 + joined.length) > 3700) {
      chunks.push(cur);
      cur = [line];
    } else {
      cur.push(line);
    }
  }
  if (cur.length) chunks.push(cur);
  for (let i = 0; i < chunks.length; i += 1) {
    const head = chunks.length > 1 ? `${title} (${i + 1}/${chunks.length})` : title;
    const text = `${head}\n\n${chunks[i].join("\n")}`;
    const r = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ chat_id: env.TELEGRAM_CHAT_ID, text }),
    });
    if (!r.ok) return false;
  }
  return true;
}
