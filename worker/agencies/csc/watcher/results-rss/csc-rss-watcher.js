// CSC (Civil Service Commission) RSS feed watcher.
// Watches an RSS feed for Google Drive "List of Passers" links and wakes csc-run.yml on GitHub.
import {
  USER_AGENT,
  cleanText,
  decodeEntities,
  repoOf,
} from "../../../../shared/utils.js";

const CSC_RSS_CHECKED_KEY = "csc-rss-checked:v1";

async function extractCscDriveId(rawItem) {
  let txt = decodeEntities(rawItem).replace(/https?:\/\/l\.facebook\.com\/l\.php\?[^"\s<]*u=([^"&\s<]+)/gi, (_m, u) => {
    try { return decodeURIComponent(u); } catch { return u; }
  });
  const driveRe = /https?:\/\/drive\.google\.com\/(?:drive\/(?:u\/\d+\/|mobile\/)?folders\/|folderview\?[^"\s<]*\bid=)([A-Za-z0-9_-]{10,})/i;
  let dm = driveRe.exec(txt);
  if (dm) return dm[1];
  const sm = /https?:\/\/(?:tinyurl\.com|bit\.ly|cutt\.ly|rebrand\.ly)\/[A-Za-z0-9_-]+/i.exec(txt);
  if (sm) {
    try {
      const r = await fetch(sm[0], { method: "HEAD", redirect: "follow", headers: { "User-Agent": USER_AGENT } });
      dm = driveRe.exec(r.url || "");
      if (dm) return dm[1];
    } catch {}
  }
  return "";
}

async function maybeWatchCscFeed(env) {
  if (!env.CSC_RSS_URL || !env.GITHUB_TOKEN) return;
  const repo = repoOf(env.GITHUB_REPO);
  if (!/^[\w.-]+\/[\w.-]+$/.test(repo)) return;
  const lastCheck = Number((await env.KV.get(CSC_RSS_CHECKED_KEY)) || "0");
  if (Date.now() - lastCheck < 3 * 60 * 1000) return;
  await env.KV.put(CSC_RSS_CHECKED_KEY, String(Date.now()));
  const res = await fetch(env.CSC_RSS_URL, { headers: { "User-Agent": USER_AGENT } });
  if (!res.ok) return;
  const xml = await res.text();
  const items = [...xml.matchAll(/<(item|entry)\b[^>]*>([\s\S]*?)<\/\1>/gi)].map(m => m[2]);
  for (const item of items.slice(0, 10)) {
    const plain = cleanText(item);
    if (!/(list of passers|passers)/i.test(plain) || !/(career service|civil service|cse|csc)/i.test(plain)) continue;
    const driveId = await extractCscDriveId(item);
    if (!driveId) continue;
    const seenKey = `csc-seen:${driveId}`;
    if (await env.KV.get(seenKey)) continue;
    const lm = /<link[^>]*>([^<]+)<\/link>|<link[^>]+href="([^"]+)"/i.exec(item);
    const sourceUrl = lm ? decodeEntities((lm[1] || lm[2] || "").trim()) : "";
    const driveUrl = `https://drive.google.com/drive/folders/${driveId}`;
    const r = await fetch(`https://api.github.com/repos/${repo}/dispatches`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.GITHUB_TOKEN}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "ph-exam-result",
        "X-GitHub-Api-Version": "2022-11-28",
      },
      body: JSON.stringify({ event_type: "csc-passers", client_payload: { drive_url: driveUrl, source_url: sourceUrl, detected_at: Date.now() } }),
    });
    if (r.status === 204) {
      await env.KV.put(seenKey, String(Date.now()), { expirationTtl: 60 * 86400 });
    }
  }
}

export { maybeWatchCscFeed };
