// PH EXAM RESULT Cloudflare Worker — thin entry point & router.
// All agency-specific logic lives in separate files under ./agencies/,
// owner auth lives in ./owner.js, and common utilities live in ./shared.js.
// Note: SC-Bar, DOST-SEI, and PNPA currently run on GitHub Actions (not in this Worker).

import { owner } from "./owner.js";
import { SCHEDULE_CRON, UPCOMING_STATUS_KEY } from "./shared.js";
import { maybeWatchCscFeed } from "./agencies/csc.js";
import {
  getAdvisoryPdfResponse,
  getReleaseScheduleResponse,
  runSchedule,
  syncAdvisories,
} from "./agencies/prc-schedule.js";
import {
  manualReadArticle,
  maybeDispatchLatePost,
  maybeDispatchTodayPost,
  runWatcher,
  status,
} from "./agencies/prc-watcher.js";

export default {
  // event.cron is the exact cron string from wrangler.toml.
  // "*/15 * * * *" → runSchedule (PRC release schedule tracker, every 15 min)
  // "* * * * *"    → runWatcher  (PRC results watcher + late/today posts + CSC RSS feed)
  scheduled(event, env, ctx) {
    if (event.cron === SCHEDULE_CRON) {
      ctx.waitUntil(runSchedule(env));
    } else {
      ctx.waitUntil(Promise.all([
        runWatcher(env),
        maybeDispatchLatePost(env),
        maybeDispatchTodayPost(env),
        maybeWatchCscFeed(env),
      ]));
    }
  },
  async fetch(req, env) {
    const p = new URL(req.url).pathname;
    if (p === "/status") return status(req, env);
    if (p === "/manual/read-article") return manualReadArticle(req, env);
    if (p === "/health") return new Response(JSON.stringify({ last_run: JSON.parse((await env.KV.get("last_run")) || "null"), tracked: Object.keys(JSON.parse((await env.KV.get("tracked")) || "{}")).length }), { headers: { "content-type": "application/json" } });   // no secrets, just watcher status
    if (p === "/api/upcoming-status") return new Response((await env.KV.get(UPCOMING_STATUS_KEY)) || '{"upcoming":[]}', { headers: { "content-type": "application/json; charset=utf-8", "access-control-allow-origin": "*", "cache-control": "no-store" } });
    if (p === "/api/releases/upcoming") return getReleaseScheduleResponse(req, { PEAK_WEEK: env.KV });   // schedule snapshot lives in KV
    if (p === "/api/advisory-pdf") return getAdvisoryPdfResponse(req, env);
    if (p === "/api/sync-advisories") return syncAdvisories(req, env);
    return p.startsWith("/owner") ? owner(req, env) : new Response("ok");
  },
};
