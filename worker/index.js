// PH EXAM RESULT Cloudflare Worker — thin entry point & router.
// Agency logic is organized by Agency -> Feature -> Job under ./agencies/<agency>/,
// owner auth lives in ./owner.js, and shared utilities live in ./shared/utils.js.
// Note: DOST and PNPA currently run on GitHub Actions (not in this Worker).

import { owner } from "./owner.js";
import { SCHEDULE_CRON, UPCOMING_STATUS_KEY } from "./shared/utils.js";
import { maybeWatchCscFeed } from "./agencies/csc/watcher/results-rss/csc-rss-watcher.js";
import {
  manualReadScBar,
  maybeWatchScBar,
} from "./agencies/sc/watcher/results/sc-bar-results-watcher.js";
import {
  getAdvisoryPdfResponse,
  syncAdvisories,
} from "./agencies/prc/watcher/advisory/prc-advisory-watcher.js";
import {
  getReleaseScheduleResponse,
  reconcileSchedule,
  runSchedule,
} from "./agencies/prc/watcher/schedule/prc-schedule-watcher.js";
import {
  manualReadArticle,
  runWatcher,
  status,
} from "./agencies/prc/watcher/results/prc-results-watcher.js";
import {
  maybeDispatchLatePost,
  maybeDispatchTodayPost,
} from "./agencies/prc/post-to-telegram/release-and-post-updates/prc-post-triggers.js";

export default {
  // event.cron is the exact cron string from wrangler.toml.
  // "*/15 * * * *" -> runSchedule (PRC schedule watcher, alerts, advisories, expected post)
  // "* * * * *"    -> runWatcher  (PRC results watcher + late/today posts + CSC RSS + SC Bar)
  scheduled(event, env, ctx) {
    if (event.cron === SCHEDULE_CRON) {
      ctx.waitUntil(runSchedule(env));
    } else {
      ctx.waitUntil(Promise.all([
        runWatcher(env),
        maybeDispatchLatePost(env),
        maybeDispatchTodayPost(env),
        maybeWatchCscFeed(env),
        maybeWatchScBar(env),
      ]));
    }
  },

  async fetch(req, env) {
    const p = new URL(req.url).pathname;
    if (p === "/status") return status(req, env);
    if (p === "/manual/read-article") return manualReadArticle(req, env);
    if (p === "/manual/sc-bar-read") return manualReadScBar(req, env);
    if (p === "/health") return new Response(JSON.stringify({ last_run: JSON.parse((await env.KV.get("last_run")) || "null"), tracked: Object.keys(JSON.parse((await env.KV.get("tracked")) || "{}")).length }), { headers: { "content-type": "application/json" } });   // no secrets, just watcher status
    if (p === "/api/upcoming-status") return new Response((await env.KV.get(UPCOMING_STATUS_KEY)) || '{"upcoming":[]}', { headers: { "content-type": "application/json; charset=utf-8", "access-control-allow-origin": "*", "cache-control": "no-store" } });
    if (p === "/api/releases/upcoming") return getReleaseScheduleResponse(req, { PEAK_WEEK: env.KV });   // schedule snapshot lives in KV
    if (p === "/api/advisory-pdf") return getAdvisoryPdfResponse(req, env);
    if (p === "/api/sync-advisories") return syncAdvisories(req, env, reconcileSchedule);
    return p.startsWith("/owner") ? owner(req, env) : new Response("ok");
  },
};
