// PRC — Scheduled post triggers (expected, late, and today release posts).
import {
  MANILA_OFFSET_MS,
  UPCOMING_STATUS_KEY,
  daysUntil,
  manilaMinuteOfDay,
  normName,
  note,
  readJsonKey,
  repoOf,
} from "../../../../shared/utils.js";

const EXPECTED_DISPATCHED_KEY = "expected-dispatched:v1";
const EXPECTED_POST_DAYS = 3;

async function maybeDispatchExpectedPost(env) {
  const repo = repoOf(env.GITHUB_REPO);
  if (!env.GITHUB_TOKEN || !/^[\w.-]+\/[\w.-]+$/.test(repo)) return;
  const now = Date.now();
  const m = manilaMinuteOfDay(now);
  if (m < 360 || m >= 1320) return; // 6:00 AM - 10:00 PM Manila time (matches expected_post.py)
  const st = await readJsonKey(env, UPCOMING_STATUS_KEY, null);
  const items = Array.isArray(st?.upcoming) ? st.upcoming : [];
  const nowDate = new Date(now);
  const due = items.filter(it => {
    if (!it || it.published_at || !it.release_date) return false;
    const d = daysUntil(it.release_date, nowDate);
    return d !== null && d >= 0 && d <= EXPECTED_POST_DAYS;
  });
  if (!due.length) return;
  const sent = await readJsonKey(env, EXPECTED_DISPATCHED_KEY, []);
  const sentSet = new Set(Array.isArray(sent) ? sent : []);
  const fresh = due.filter(it => !sentSet.has(`${normName(it.exam)}|${it.release_date}`));
  if (!fresh.length) return;
  const r = await fetch(`https://api.github.com/repos/${repo}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      Accept: "application/vnd.github+json",
      "User-Agent": "ph-exam-result",
      "X-GitHub-Api-Version": "2022-11-28",
    },
    body: JSON.stringify({
      event_type: "expected-post",
      client_payload: { count: fresh.length, exams: fresh.map(x => x.exam), triggered_at: now },
    }),
  });
  if (r.status === 204) {
    const nextSent = [...fresh.map(it => `${normName(it.exam)}|${it.release_date}`), ...(Array.isArray(sent) ? sent : [])].slice(0, 40);
    await env.KV.put(EXPECTED_DISPATCHED_KEY, JSON.stringify(nextSent));
    note("dispatched", `Triggered expected-post for: ${fresh.map(x => x.exam).join(", ")}`);
  } else {
    note("warning", `expected-post dispatch failed (HTTP ${r.status})`);
  }
}

const LATE_POST_DISPATCHED_KEY = "late-post-dispatched:v1";

async function maybeDispatchLatePost(env) {
  const repo = repoOf(env.GITHUB_REPO);
  if (!env.GITHUB_TOKEN || !/^[\w.-]+\/[\w.-]+$/.test(repo)) return;
  const shifted = new Date(Date.now() + MANILA_OFFSET_MS);
  const hour = shifted.getUTCHours();
  const minute = shifted.getUTCMinutes();
  const dayHour = shifted.getUTCDay() === 6 ? 9 : 12; // Saturday 09:00, Sun-Fri 12:00 Manila
  if ((hour !== dayHour && hour !== 20) || minute > 2) return;
  const slotKey = `${shifted.toISOString().slice(0, 10)}|${hour}`;
  if (await env.KV.get(LATE_POST_DISPATCHED_KEY) === slotKey) return;
  const r = await fetch(`https://api.github.com/repos/${repo}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      Accept: "application/vnd.github+json",
      "User-Agent": "ph-exam-result",
      "X-GitHub-Api-Version": "2022-11-28",
    },
    body: JSON.stringify({ event_type: "late-post", client_payload: { slot_hour: hour } }),
  });
  if (r.status === 204) {
    await env.KV.put(LATE_POST_DISPATCHED_KEY, slotKey);
  } else {
    console.log("late-post dispatch failed:", r.status);
  }
}

const TODAY_POST_DISPATCHED_KEY = "today-post-dispatched:v1";

async function maybeDispatchTodayPost(env) {
  const repo = repoOf(env.GITHUB_REPO);
  if (!env.GITHUB_TOKEN || !/^[\w.-]+\/[\w.-]+$/.test(repo)) return;
  const shifted = new Date(Date.now() + MANILA_OFFSET_MS);
  const hour = shifted.getUTCHours();
  const minute = shifted.getUTCMinutes();
  if ((hour !== 8 && hour !== 18) || minute > 2) return; // 08:00 AM and 06:00 PM Manila
  const slotKey = `${shifted.toISOString().slice(0, 10)}|${hour}`;
  if (await env.KV.get(TODAY_POST_DISPATCHED_KEY) === slotKey) return;
  const r = await fetch(`https://api.github.com/repos/${repo}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      Accept: "application/vnd.github+json",
      "User-Agent": "ph-exam-result",
      "X-GitHub-Api-Version": "2022-11-28",
    },
    body: JSON.stringify({ event_type: "today-post", client_payload: { slot_hour: hour } }),
  });
  if (r.status === 204) {
    await env.KV.put(TODAY_POST_DISPATCHED_KEY, slotKey);
  } else {
    console.log("today-post dispatch failed:", r.status);
  }
}

export {
  maybeDispatchExpectedPost,
  maybeDispatchLatePost,
  maybeDispatchTodayPost,
};
