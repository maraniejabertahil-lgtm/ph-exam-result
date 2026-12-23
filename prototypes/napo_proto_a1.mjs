// Standalone NAPOLCOM Prototype A1 for GitHub Actions (Crawlee v4 + Playwright Firefox + xvfb).
// Zero repo deps, zero CSC files touched. Delete this file and .github/workflows/napo-proto-a1.yml to unplug.
import fs from 'node:fs';
import path from 'node:path';
import { PlaywrightCrawler, ProxyConfiguration, playwrightBrowserPool, handleCloudflareChallengeHook } from 'crawlee';
import { firefox } from 'playwright';

const OUT_DIR = process.env.OUT_DIR || '/tmp/napo-proto-a1-out';
const REPO_ROOT = process.env.REPO_ROOT || process.cwd();
const ENABLED = String(process.env.ENABLED || 'true').toLowerCase() !== 'false';
const MODE = String(process.env.PROTO_MODE || 'recon').trim().toLowerCase();
const TARGET_URL = String(process.env.TARGET_URL || 'https://www.napolcom.gov.ph/').trim();
const EXAM_CYCLE = String(process.env.EXAM_CYCLE || '').trim();
const CATEGORIES = String(process.env.CATEGORIES || '')
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);
const FOLLOW_LINKS = String(process.env.FOLLOW_LINKS || 'false').toLowerCase() === 'true';
const MAX_PAGES = Math.max(1, Math.min(30, Number(process.env.MAX_PAGES || 5)));
const SAVE_SCREENSHOT = String(process.env.SAVE_SCREENSHOT || 'true').toLowerCase() === 'true';
const PROXY_URL = String(process.env.PROXY_URL || '').trim();
const CHALLENGE_WAIT_MS = Math.max(5000, Number(process.env.CHALLENGE_WAIT_MS || 25000));
const DELAY_MS = Math.max(500, Number(process.env.DELAY_MS || 1500));
const MAX_RETRIES = Math.max(0, Math.min(4, Number(process.env.MAX_RETRIES || 2)));

const ALLOWED_HOST_RE = /^https:\/\/(?:www\.)?napolcom\.gov\.ph(?:\/|$)/i;
const EXAMINEE_NO_RE = /\b(\d{2}-\d{2}-\d{5,8})\b/;
const EXAM_CATEGORIES = [
    { label: 'PNP Entrance', re: /\b(?:pnp\s+entrance|pnpe|entrance\s+exam(?:ination)?)\b/i },
    { label: 'Police Officer 1st Class', re: /\b(?:po\s*1(?:st)?|police\s+officer\s+1st\s+class|1st\s+class)\b/i },
    { label: 'Police Officer 2nd Class', re: /\b(?:po\s*2(?:nd)?|police\s+officer\s+2nd\s+class|2nd\s+class)\b/i },
    { label: 'Police Officer 3rd Class', re: /\b(?:po\s*3(?:rd)?|police\s+officer\s+3rd\s+class|3rd\s+class)\b/i },
    { label: 'Police Officer 4th Class', re: /\b(?:po\s*4(?:th)?|police\s+officer\s+4th\s+class|4th\s+class)\b/i },
    { label: 'PESE', re: /\b(?:pese|police\s+executive\s+service\s+eligibility)\b/i },
    { label: 'Special Examination', re: /\bspecial\s+exam(?:ination)?\b/i },
];
const MONTHS = {
    january: 'January', february: 'February', march: 'March', april: 'April',
    may: 'May', june: 'June', july: 'July', august: 'August',
    september: 'September', october: 'October', november: 'November', december: 'December',
};
const MONTH_RE_PART = Object.values(MONTHS).join('|');

fs.mkdirSync(OUT_DIR, { recursive: true });
const writeJson = (name, data) =>
    fs.writeFileSync(path.join(OUT_DIR, name), JSON.stringify(data, null, 2));

const normText = (s) =>
    String(s || '')
        .replace(/&nbsp;/gi, ' ')
        .replace(/&amp;/gi, '&')
        .replace(/&quot;/gi, '"')
        .replace(/&#39;|&apos;/gi, "'")
        .replace(/&mdash;|&ndash;/gi, '—')
        .replace(/\s+/g, ' ')
        .trim();

// --- SWITCH SOCKET (matches processor/agency_switch.py) ---
function resolveAgencySwitch() {
    if (!ENABLED) return { enabled: false, reason: 'input.enabled=false' };
    const envVal = String(process.env.ENABLE_NAPOLCOM || '').trim().toLowerCase();
    if (['false', '0', 'no', 'off'].includes(envVal)) return { enabled: false, reason: `ENABLE_NAPOLCOM=${envVal}` };
    if (['true', '1', 'yes', 'on'].includes(envVal)) return { enabled: true, reason: `ENABLE_NAPOLCOM=${envVal}` };

    const cfgPath = path.join(REPO_ROOT, 'config.json');
    if (fs.existsSync(cfgPath)) {
        try {
            const cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
            if (cfg?.agencies && typeof cfg.agencies === 'object' && 'napolcom' in cfg.agencies) {
                const on = Boolean(cfg.agencies.napolcom);
                return { enabled: on, reason: `config.json:agencies.napolcom=${on}` };
            }
        } catch {
            // ignore unreadable config.json
        }
    }
    return { enabled: true, reason: 'default_on' };
}

const SOCKETS = {
    proxy: Boolean(PROXY_URL),
    fingerprints: true,
    blockAssetsAfterClear: true,
    followLinks: FOLLOW_LINKS,
    screenshot: SAVE_SCREENSHOT,
};

// --- CHALLENGE DETECTOR SOCKET ---
function inspectChallengeState(status, title = '', body = '') {
    const t = `${title} ${String(body || '').slice(0, 2500)}`.toLowerCase();
    if (
        t.includes('attention required! | cloudflare') ||
        t.includes('sorry, you have been blocked') ||
        t.includes('access denied |')
    ) {
        return { state: 'hard_block', waitable: false, reason: 'cloudflare_hard_block' };
    }
    if (
        t.includes('just a moment...') ||
        t.includes('/cdn-cgi/challenge-platform/') ||
        t.includes('cf-mitigated') ||
        t.includes('checking your browser') ||
        t.includes('enable javascript and cookies to continue')
    ) {
        return { state: 'managed_challenge', waitable: true, reason: 'cloudflare_managed_challenge' };
    }
    if (status === 403 || status === 429 || status === 503) {
        return { state: 'http_restricted', waitable: false, reason: `http_${status}` };
    }
    return { state: 'clear', waitable: false, reason: 'ok' };
}

// --- PARSER SOCKET ---
function detectExamCategory(text) {
    const t = normText(text);
    for (const c of EXAM_CATEGORIES) if (c.re.test(t)) return c.label;
    return 'PNP Entrance';
}

function detectExamCycle(text) {
    const t = normText(text);
    const m1 = t.match(new RegExp(`\\b(${MONTH_RE_PART})\\s+(\\d{1,2}),?\\s+(20\\d{2})\\b`, 'i'));
    if (m1) return `${MONTHS[m1[1].toLowerCase()]} ${Number(m1[2])}, ${m1[3]}`;
    const m2 = t.match(new RegExp(`\\b(\\d{1,2})\\s+(${MONTH_RE_PART})\\s+(20\\d{2})\\b`, 'i'));
    if (m2) return `${MONTHS[m2[2].toLowerCase()]} ${Number(m2[1])}, ${m2[3]}`;
    return '';
}

function stripHtmlToLines(html) {
    let cleaned = String(html || '')
        .replace(/<script[\s\S]*?<\/script>/gi, '\n')
        .replace(/<style[\s\S]*?<\/style>/gi, '\n')
        .replace(/<!--[\s\S]*?-->/g, '\n');

    cleaned = cleaned.replace(/<tr[^>]*>([\s\S]*?)<\/tr>/gi, (_, rowHtml) => {
        const cells = [];
        rowHtml.replace(/<t[dh][^>]*>([\s\S]*?)<\/t[dh]>/gi, (__, cellHtml) => {
            cells.push(normText(cellHtml.replace(/<[^>]+>/g, ' ')));
            return '';
        });
        return cells.length ? `\n${cells.join(' | ')}\n` : '\n';
    });

    cleaned = cleaned
        .replace(/<(?:br|\/p|\/div|\/li|\/h[1-6]|\/tr)\s*\/?>/gi, '\n')
        .replace(/<[^>]+>/g, ' ');

    return cleaned.split(/\r?\n/).map(normText).filter(Boolean);
}

function extractLinks(html, baseUrl) {
    const links = [];
    const seen = new Set();
    const re = /<a\b[^>]*href=["']([^"']+)["'][^>]*>([\s\S]*?)<\/a>/gi;
    let m;
    while ((m = re.exec(String(html || ''))) !== null) {
        const rawHref = normText(m[1]);
        if (!rawHref || /^(?:#|javascript:|mailto:|tel:)/i.test(rawHref)) continue;
        let url = rawHref;
        try { url = new URL(rawHref, baseUrl).href; } catch {}
        const text = normText(m[2].replace(/<[^>]+>/g, ' '));
        const key = `${url}|${text.toLowerCase()}`;
        if (seen.has(key)) continue;
        seen.add(key);

        const combined = `${text} ${url}`;
        const isResult = /\b(?:list\s+of\s+passers|successful\s+examinees?|exam(?:ination)?\s+results?|top\s*20|pnp\s+entrance|promotional|po\s*[1-4]|pese)\b/i.test(combined);
        const isExcluded = /\b(?:oleass|application\s+schedul|filing\s+period|room\s+assignment|notice\s+of\s+admission|memorandum\s+circular|bac\b|bid\b|career)\b/i.test(combined);
        const isPdf = /\.pdf(?:\?|$)/i.test(url);

        links.push({
            text: text || url,
            url,
            kind: isResult && !isExcluded ? (/\btop\s*20\b/i.test(combined) ? 'top20' : isPdf ? 'pdf_result' : 'passer_list') : (isExcluded ? 'advisory_non_result' : 'other'),
            isResultCandidate: isResult && !isExcluded,
            categoryHint: detectExamCategory(combined),
            isPdf,
        });
    }
    return links;
}

function cleanName(raw) {
    return normText(raw)
        .replace(/^[\s—–\-:|•·]+/, '')
        .replace(/[\s—–\-:|•·]+$/, '')
        .replace(/\s+\d{2}\.\d{1,2}\s*%?$/, '')
        .trim();
}

function parsePassers(html, baseUrl) {
    const lines = stripHtmlToLines(html);
    const title = normText((html.match(/<title[^>]*>([\s\S]*?)<\/title>/i)?.[1] || '').replace(/<[^>]+>/g, ' '));
    const heading = normText((html.match(/<h[12][^>]*>([\s\S]*?)<\/h[12]>/i)?.[1] || lines[0] || '').replace(/<[^>]+>/g, ' '));
    const cycle = EXAM_CYCLE || detectExamCycle(`${heading} ${title} ${lines.slice(0, 12).join(' ')}`);
    let activeCategory = CATEGORIES.length === 1 ? CATEGORIES[0] : detectExamCategory(`${heading} ${title} ${lines.slice(0, 8).join(' ')}`);
    let inTop20 = /\btop\s*20\b/i.test(`${heading} ${title}`);

    const top20 = [];
    const passers = [];
    const seenNos = new Set();

    for (const line of lines) {
        if (/^(?:rank|no\.?|seq\.?)\s*\|\s*(?:examinee|name)/i.test(line)) continue;
        if (/^(?:examinee\s*(?:no|number)\.?)\s*\|?\s*(?:name|full\s*name)/i.test(line)) continue;
        if (/\btop\s*20\b/i.test(line) && line.length < 120) { inTop20 = true; continue; }
        if (/\b(?:alphabetical\s+list|list\s+of\s+passers|successful\s+examinees?)\b/i.test(line) && line.length < 140) {
            inTop20 = false;
            const cat = EXAM_CATEGORIES.find((c) => c.re.test(line));
            if (cat) activeCategory = cat.label;
            continue;
        }

        const ratingMatch = line.match(/(\d{2}\.\d{1,2})\s*%/);
        const exMatch = line.match(EXAMINEE_NO_RE);

        if (ratingMatch && (inTop20 || /^\d{1,2}\s*[.|)\-—]/.test(line))) {
            const rank = Number(line.match(/^\s*(\d{1,2})\b/)?.[1] || top20.length + 1);
            const fullName = cleanName(
                line.replace(/^\s*\d{1,2}\s*[.|)\-—:]?\s*/, '').replace(EXAMINEE_NO_RE, '').replace(/(\d{2}\.\d{1,2})\s*%/, '').replace(/\|/g, ' ')
            ).toUpperCase();
            if (fullName.length >= 4 && rank >= 1 && rank <= 20) {
                top20.push({ rank, examineeNo: exMatch?.[1] || '', fullName, rating: `${ratingMatch[1]}%`, category: activeCategory });
                continue;
            }
        }

        if (exMatch) {
            const examineeNo = exMatch[1];
            const fullName = cleanName(
                line.replace(EXAMINEE_NO_RE, '').replace(/\|/g, ' ').replace(/^\s*\d{1,5}\s*[.)]\s*/, '')
            ).toUpperCase();
            if (fullName.length >= 3 && /[A-Z]{2,}/.test(fullName) && !seenNos.has(examineeNo)) {
                seenNos.add(examineeNo);
                passers.push({ seq: passers.length + 1, examineeNo, fullName, category: activeCategory, rating: ratingMatch ? `${ratingMatch[1]}%` : '' });
            }
            continue;
        }

        const pipeNum = line.match(/^\d{1,5}\s*\|\s*([A-ZÑÉÁÍÓÚÜ][A-ZÑÉÁÍÓÚÜ'\-.\s]+,\s*[A-ZÑÉÁÍÓÚÜ'\-.\s]+)(?:\s*\|\s*(\d{2}\.\d{1,2}\s*%?))?$/i);
        if (pipeNum) {
            passers.push({ seq: passers.length + 1, examineeNo: '', fullName: cleanName(pipeNum[1]).toUpperCase(), category: activeCategory, rating: pipeNum[2] ? normText(pipeNum[2]).replace(/%?$/, '%') : '' });
        }
    }

    return { title, heading, examCycle: cycle, baseUrl, top20, passers };
}

// --- MAIN RUN ---
const sw = resolveAgencySwitch();
if (!sw.enabled) {
    writeJson('output.json', { proto: 'A1', status: 'unplugged', reason: sw.reason, checkedAt: new Date().toISOString() });
    console.log(`[napo-a1] SWITCH OFF (${sw.reason}). Exiting cleanly.`);
    process.exit(0);
}

if (!ALLOWED_HOST_RE.test(TARGET_URL)) {
    writeJson('output.json', { proto: 'A1', mode: MODE, status: 'invalid_target_url', targetUrl: TARGET_URL });
    console.error(`[napo-a1] Refused non-napolcom URL: ${TARGET_URL}`);
    process.exit(1);
}

console.log(`[napo-a1] START mode=${MODE} switch=${sw.reason} sockets=${JSON.stringify(SOCKETS)}`);

async function hasClearanceCookie(page) {
    const cookies = await page.context().cookies().catch(() => []);
    return cookies.some((c) => c.name === 'cf_clearance');
}

async function waitForChallengeClear(page, initStatus) {
    const deadline = Date.now() + CHALLENGE_WAIT_MS;
    let status = initStatus;
    while (Date.now() < deadline) {
        const title = await page.title().catch(() => '');
        const html = await page.content().catch(() => '');
        const check = inspectChallengeState(status, title, html);
        if (check.state === 'clear') {
            return { ...check, title, html, cleared: true, hasCfClearance: await hasClearanceCookie(page) };
        }
        if (!check.waitable) {
            return { ...check, title, html, cleared: false, hasCfClearance: await hasClearanceCookie(page) };
        }
        await page.waitForTimeout(1500);
        status = 200;
    }
    return {
        state: 'managed_challenge_timeout',
        reason: 'challenge_did_not_clear_in_time',
        title: await page.title().catch(() => ''),
        html: await page.content().catch(() => ''),
        cleared: false,
        hasCfClearance: await hasClearanceCookie(page),
    };
}

const proxyConfiguration = PROXY_URL ? new ProxyConfiguration({ proxyUrls: [PROXY_URL] }) : undefined;
const seenUrls = new Set();
const allTop20 = [];
const allPassers = [];
const pageReports = [];
let challengeClearedOnce = false;

const browserPool = playwrightBrowserPool({
    launchContext: { launcher: firefox },
    headless: false,
    maxOpenPagesPerBrowser: 1,
    useFingerprints: SOCKETS.fingerprints,
    fingerprintOptions: {
        fingerprintGeneratorOptions: { browsers: ['firefox'], operatingSystems: ['linux', 'windows'] },
    },
});

const crawler = new PlaywrightCrawler({
    proxyConfiguration,
    browserPool,
    saveResponseCookies: true,
    maxRequestRetries: MAX_RETRIES,
    maxConcurrency: 1,
    maxRequestsPerCrawl: MAX_PAGES,
    requestHandlerTimeoutSecs: 120,
    navigationTimeoutSecs: 45,
    preNavigationHooks: [
        async ({ page }) => {
            await page.setViewportSize({ width: 1440, height: 900 }).catch(() => {});
            if (!SOCKETS.blockAssetsAfterClear) return;
            await page.route('**/*', (route) => {
                if (!challengeClearedOnce) return route.continue();
                const reqUrl = route.request().url();
                if (/challenges\.cloudflare\.com|\/cdn-cgi\//i.test(reqUrl)) return route.continue();
                if (['image', 'font', 'media'].includes(route.request().resourceType())) return route.abort();
                if (/google-analytics|googletagmanager|doubleclick|facebook\.net/i.test(reqUrl)) return route.abort();
                return route.continue();
            });
        },
    ],
    postNavigationHooks: [
        handleCloudflareChallengeHook(),
    ],
    async requestHandler({ request, response, page, session, enqueueLinks }) {
        const initStatus = response ? response.status() : 0;
        const res = await waitForChallengeClear(page, initStatus);
        console.log(`[napo-a1] HTTP ${initStatus} | state=${res.state} | title="${res.title}" | cf_clearance=${res.hasCfClearance}`);

        if (SAVE_SCREENSHOT && pageReports.length === 0) {
            const pngName = res.cleared ? 'page.png' : 'blocked.png';
            await page.screenshot({ path: path.join(OUT_DIR, pngName), fullPage: false }).catch(() => {});
        }

        if (!res.cleared) {
            session?.retire();
            writeJson('output.json', {
                proto: 'A1',
                mode: MODE,
                status: 'access_challenged',
                state: res.state,
                reason: res.reason,
                httpStatus: initStatus,
                hasCfClearance: res.hasCfClearance,
                proxyUsed: Boolean(PROXY_URL),
                title: res.title,
                url: request.url,
                nextStep: PROXY_URL
                    ? 'Still challenged even with NAPO_PROXY_URL — inspect blocked.png or try Camoufox.'
                    : 'Set optional secret NAPO_PROXY_URL (residential PH) and re-run.',
                checkedAt: new Date().toISOString(),
            });
            throw new Error(`${res.reason} (HTTP ${initStatus})`);
        }

        challengeClearedOnce = true;
        const loadedUrl = request.loadedUrl || request.url;
        seenUrls.add(loadedUrl);
        await page.waitForTimeout(DELAY_MS);

        const links = extractLinks(res.html, loadedUrl);
        const resultLinks = links.filter((l) => l.isResultCandidate);

        if (MODE === 'recon') {
            writeJson('output.json', {
                proto: 'A1',
                mode: 'recon',
                status: 'ok',
                httpStatus: initStatus,
                hasCfClearance: res.hasCfClearance,
                proxyUsed: Boolean(PROXY_URL),
                url: loadedUrl,
                title: res.title,
                totalLinks: links.length,
                resultLinksCount: resultLinks.length,
                resultLinks: resultLinks.slice(0, 60),
                sockets: SOCKETS,
                checkedAt: new Date().toISOString(),
            });
            console.log(`[napo-a1] RECON OK: cf_clearance=${res.hasCfClearance} links=${links.length} candidates=${resultLinks.length}`);
            return;
        }

        if (MODE === 'watch') {
            writeJson('output.json', {
                proto: 'A1',
                mode: 'watch',
                status: 'ok',
                httpStatus: initStatus,
                hasCfClearance: res.hasCfClearance,
                url: loadedUrl,
                title: res.title,
                announcements: resultLinks,
                checkedAt: new Date().toISOString(),
            });
            console.log(`[napo-a1] WATCH OK: announcements=${resultLinks.length}`);
            return;
        }

        // scrape mode
        const parsed = parsePassers(res.html, loadedUrl);
        allTop20.push(...parsed.top20);
        allPassers.push(...parsed.passers);
        pageReports.push({ url: loadedUrl, title: parsed.title, passers: parsed.passers.length, top20: parsed.top20.length });
        console.log(`[napo-a1] SCRAPE ${loadedUrl} -> passers=${parsed.passers.length} top20=${parsed.top20.length}`);

        if (FOLLOW_LINKS && seenUrls.size < MAX_PAGES) {
            const want = CATEGORIES.length ? CATEGORIES.map((c) => c.toLowerCase()) : null;
            const toVisit = resultLinks
                .filter((l) => !l.isPdf && ALLOWED_HOST_RE.test(l.url) && !seenUrls.has(l.url))
                .filter((l) => !want || want.includes(l.categoryHint.toLowerCase()))
                .map((l) => l.url)
                .slice(0, Math.max(0, MAX_PAGES - seenUrls.size));
            if (toVisit.length) await enqueueLinks({ urls: toVisit });
        }
    },
    async failedRequestHandler({ request, error }) {
        if (!fs.existsSync(path.join(OUT_DIR, 'output.json'))) {
            writeJson('output.json', {
                proto: 'A1',
                mode: MODE,
                status: 'failed',
                url: request.url,
                proxyUsed: Boolean(PROXY_URL),
                error: error?.message || String(error),
                checkedAt: new Date().toISOString(),
            });
        }
        console.log(`[napo-a1] FAILED: ${error?.message || error}`);
    },
});

try {
    await crawler.run([TARGET_URL]);
} finally {
    await browserPool.destroy().catch(() => {});
}

if (MODE === 'scrape' && pageReports.length > 0) {
    const compact = allPassers.map((p, i) => [i + 1, p.fullName, p.examineeNo, p.category]);
    writeJson('passers.json', compact);
    writeJson('output.json', {
        proto: 'A1',
        mode: 'scrape',
        status: 'ok',
        pagesProcessed: pageReports.length,
        meta: {
            agency: 'napolcom',
            exam_date: EXAM_CYCLE,
            count: allPassers.length,
            passed: allPassers.length,
            top20_count: allTop20.length,
            method: 'github-proto-a1',
        },
        top20: allTop20,
        pageReports,
        completedAt: new Date().toISOString(),
    });
}
