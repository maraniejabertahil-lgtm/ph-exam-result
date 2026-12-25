// PRC — Post to Telegram: schedule change alerts & daily/monthly/yearly reminders.
import {
  DAY_MS,
  MONTH_NAMES,
  localManilaDate,
  manilaMinuteOfDay,
  normName,
  note,
  readJsonKey,
  repoOf,
  sendTelegramChunks,
} from "../../../../shared/utils.js";

const RELEASED_KEY = "released-schedule:v1";
const TELEGRAM_YEAR_SENT_KEY = "telegram-year-sent:v1";
const TELEGRAM_MONTH_SENT_KEY = "telegram-month-sent:v1";

function fmtShortDate(iso, withYear = false) {
  const [y, m, d] = String(iso || "").split("-").map(Number);
  const base = `${(MONTH_NAMES[m - 1] || "").slice(0, 3)} ${d}`;
  return withYear ? `${base}, ${y}` : base;
}

function examRowKey(it) {
  return `${normName(it.exam)}|${normName(it.exam_month || "")}|${it.exam_year || ""}`;
}

function examDisplayName(it) {
  const when = [it.exam_month, it.exam_year].filter(Boolean).join(" ");
  return when ? `${it.exam} (${when})` : it.exam;
}

async function maybeNotifyScheduleChanges(env, prevSnap, nextSnap) {
  if (!prevSnap || !Array.isArray(prevSnap.upcoming) || !nextSnap || !Array.isArray(nextSnap.upcoming)) return;
  const today = localManilaDate(new Date()).iso;
  const released = await readJsonKey(env, RELEASED_KEY, []);
  const done = it => released.some(r => r.exam === it.exam && r.target_release_date === it.target_release_date);

  const prevMap = new Map();
  for (const it of prevSnap.upcoming) {
    if (it.target_release_date >= today && !done(it)) prevMap.set(examRowKey(it), it);
  }
  const nextMap = new Map();
  for (const it of nextSnap.upcoming) {
    if (it.target_release_date >= today) nextMap.set(examRowKey(it), it);
  }
  const unparsedMap = new Map();
  for (const u of nextSnap.unparsed_target_dates || []) {
    unparsedMap.set(normName(u.exam), u.label || "unreadable date");
  }

  const nextYear = localManilaDate(new Date()).year + 1;
  const sentYears = await readJsonKey(env, TELEGRAM_YEAR_SENT_KEY, []);
  const bulkNewYearPending = !sentYears.includes(String(nextYear)) &&
    nextSnap.upcoming.filter(it => it.schedule_year === nextYear || String(it.target_release_date || "").startsWith(`${nextYear}-`)).length >= 20;

  const changes = [];
  const fbChanges = [];
  for (const [k, oldIt] of prevMap) {
    const newIt = nextMap.get(k);
    if (newIt) {
      if (oldIt.target_release_date !== newIt.target_release_date) {
        changes.push(`🔄 Rescheduled: ${examDisplayName(newIt)}\n   ${fmtShortDate(oldIt.target_release_date, true)} → ${fmtShortDate(newIt.target_release_date, true)}`);
        fbChanges.push({
          kind: "rescheduled", exam: newIt.exam,
          exam_month: newIt.exam_month || "", exam_year: newIt.exam_year || "",
          old_date: oldIt.target_release_date, new_date: newIt.target_release_date, new_label: ""
        });
      }
    } else {
      const unparsedLabel = unparsedMap.get(normName(oldIt.exam));
      if (unparsedLabel) {
        changes.push(`⚠️ Changed: ${examDisplayName(oldIt)}\n   ${fmtShortDate(oldIt.target_release_date, true)} → "${unparsedLabel}"`);
        fbChanges.push({
          kind: "tba", exam: oldIt.exam,
          exam_month: oldIt.exam_month || "", exam_year: oldIt.exam_year || "",
          old_date: oldIt.target_release_date, new_date: "", new_label: unparsedLabel
        });
      } else {
        changes.push(`⚠️ Removed from PRC table: ${examDisplayName(oldIt)} (was ${fmtShortDate(oldIt.target_release_date, true)})`);
        fbChanges.push({
          kind: "removed", exam: oldIt.exam,
          exam_month: oldIt.exam_month || "", exam_year: oldIt.exam_year || "",
          old_date: oldIt.target_release_date, new_date: "", new_label: "Removed / Postponed"
        });
      }
    }
  }
  for (const [k, newIt] of nextMap) {
    if (!prevMap.has(k)) {
      const isBulkYear = bulkNewYearPending && (newIt.schedule_year === nextYear || String(newIt.target_release_date || "").startsWith(`${nextYear}-`));
      if (!isBulkYear) {
        changes.push(`➕ Added: ${examDisplayName(newIt)} — ${fmtShortDate(newIt.target_release_date, true)}`);
      }
    }
  }

  if (changes.length && env.TELEGRAM_BOT_TOKEN && env.TELEGRAM_CHAT_ID) {
    await sendTelegramChunks(env, `🚨 PRC Schedule Change Detected (${changes.length})`, changes);
    note("info", `Sent Telegram reschedule notice (${changes.length} change(s)).`);
  }

  const repo = repoOf(env.GITHUB_REPO);
  if (fbChanges.length && env.GITHUB_TOKEN && /^[\w.-]+\/[\w.-]+$/.test(repo)) {
    const r = await fetch(`https://api.github.com/repos/${repo}/dispatches`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.GITHUB_TOKEN}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "ph-exam-result",
        "X-GitHub-Api-Version": "2022-11-28",
      },
      body: JSON.stringify({
        event_type: "reschedule-post",
        client_payload: { changes: fbChanges.slice(0, 20), detected_at: Date.now() },
      }),
    });
    note(r.status === 204 ? "dispatched" : "warning",
      r.status === 204 ? `Triggered reschedule-post for ${fbChanges.length} change(s)` : `reschedule-post dispatch failed (HTTP ${r.status})`);
  }
}

async function maybeSendScheduleTelegrams(env, snap) {
  if (!env.TELEGRAM_BOT_TOKEN || !env.TELEGRAM_CHAT_ID) return;
  if (!snap || !Array.isArray(snap.upcoming) || !snap.upcoming.length) return;
  const now = new Date();
  const manila = localManilaDate(now);
  const [y, m] = manila.iso.split("-").map(Number);

  // 1. Send full next-year schedule once when next year has a full schedule (>= 20 rows).
  const nextYear = y + 1;
  const sentYears = await readJsonKey(env, TELEGRAM_YEAR_SENT_KEY, []);
  if (!sentYears.includes(String(nextYear))) {
    const yearRows = snap.upcoming.filter(it =>
      it.schedule_year === nextYear || String(it.target_release_date || "").startsWith(`${nextYear}-`)
    );
    if (yearRows.length >= 20) {
      const lines = yearRows.map(it => `• ${fmtShortDate(it.target_release_date)} — ${it.exam}`);
      const ok = await sendTelegramChunks(env, `📅 PRC ${nextYear} Full Release Schedule (${yearRows.length} exams)`, lines);
      if (ok) await env.KV.put(TELEGRAM_YEAR_SENT_KEY, JSON.stringify([String(nextYear), ...sentYears].slice(0, 10)));
    }
  }

  // 2. Send upcoming month list 1 week (1..7 days) before the 1st of next month, at/after 8:00 AM Manila time.
  const nextM = m === 12 ? 1 : m + 1;
  const nextY = m === 12 ? y + 1 : y;
  const daysToNextMonth = (Date.UTC(nextY, nextM - 1, 1) - manila.ordinal) / DAY_MS;
  if (daysToNextMonth >= 1 && daysToNextMonth <= 7 && manilaMinuteOfDay(now.getTime()) >= 480) {
    const monthKey = `${nextY}-${String(nextM).padStart(2, "0")}`;
    const sentMonths = await readJsonKey(env, TELEGRAM_MONTH_SENT_KEY, []);
    if (!sentMonths.includes(monthKey)) {
      const monthRows = snap.upcoming.filter(it => String(it.target_release_date || "").startsWith(`${monthKey}-`));
      const monthLabel = `${MONTH_NAMES[nextM - 1]} ${nextY}`;
      const lines = monthRows.length
        ? monthRows.map(it => `• ${fmtShortDate(it.target_release_date)} — ${it.exam}`)
        : ["No PRC releases scheduled for this month."];
      const ok = await sendTelegramChunks(env, `📅 Upcoming PRC Releases: ${monthLabel} (${monthRows.length})`, lines);
      if (ok) await env.KV.put(TELEGRAM_MONTH_SENT_KEY, JSON.stringify([monthKey, ...sentMonths].slice(0, 24)));
    }
  }
}

export {
  maybeNotifyScheduleChanges,
  maybeSendScheduleTelegrams,
};
