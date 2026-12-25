// Standalone Prototype A for CSC (100% independent — NO Apify platform, NO Facebook post, NO live deploy).
// Replicates the open-source Crawlee + Playwright Firefox + xvfb + fingerprinting stack directly in GitHub Actions.
// Delete .github/workflows/csc-proto-a.yml and agencies/csc/scraper/prototype-scraper/csc_proto_a.mjs anytime to unplug completely.
//
// Modes:
//   check_advisory  Opens one www.csc.gov.ph advisory page, reads body, confirms if List of Passers is posted.
//   recon           Opens exam.csc.gov.ph, dumps form selects/tables/DataTables/XHR info + optional screenshot.
//   scrape          Scrapes Full Names by category + year/subMenu + examDate + examTypes + regions (blank Surname).

import fs from 'node:fs';
import path from 'node:path';
import { PlaywrightCrawler, ProxyConfiguration, playwrightBrowserPool, handleCloudflareChallengeHook } from 'crawlee';
import { firefox } from 'playwright';

const OUT_DIR = process.env.OUT_DIR || './out';
const MODE = (process.env.PROTO_MODE || 'recon').trim();
const ADVISORY_URL = (process.env.ADVISORY_URL || '').trim();
const PORTAL_URL = (process.env.PORTAL_URL || 'https://exam.csc.gov.ph/').trim();
const CATEGORY = (process.env.CATEGORY || 'Pen and Paper Test').trim();
const YEAR = (process.env.YEAR || '2026').trim();
const SUB_MENU = (process.env.SUB_MENU || '').trim();
const EXAM_DATE = (process.env.EXAM_DATE || '').trim();
const EXAM_TYPES = (process.env.EXAM_TYPES || '').split(',').map((s) => s.trim()).filter(Boolean);
const REGIONS = (process.env.REGIONS || 'Region 1').split(',').map((s) => s.trim()).filter(Boolean);
const SAVE_SCREENSHOT = (process.env.SAVE_SCREENSHOT || 'true').toLowerCase() === 'true';
const PROXY_URL = (process.env.PROXY_URL || '').trim();
const DELAY_MS = Math.max(100, Number(process.env.DELAY_MS || '600'));
const MAX_RETRIES = Math.max(0, Math.min(5, Number(process.env.MAX_RETRIES || '2')));

fs.mkdirSync(OUT_DIR, { recursive: true });

const writeJson = (name, data) => {
    fs.writeFileSync(path.join(OUT_DIR, name), JSON.stringify(data, null, 2) + '\n', 'utf8');
};

const MONTHS = {
    january: 'January', february: 'February', march: 'March', april: 'April',
    may: 'May', june: 'June', july: 'July', august: 'August',
    september: 'September', october: 'October', november: 'November', december: 'December',
};
const MONTH_RE_PART = Object.values(MONTHS).join('|');
const normText = (s) => String(s || '').replace(/\s+/g, ' ').trim();
const normDateKey = (s) => {
    const m = normText(s).match(/^(\d{1,2})\s+([A-Za-z]+)\s+(20\d{2})$/);
    if (!m) return normText(s).toLowerCase();
    return `${m[1].padStart(2, '0')} ${m[2].toLowerCase()} ${m[3]}`;
};

function isCloudflareBlock(status, title = '', body = '') {
    if (status === 403 || status === 429 || status === 503) return true;
    const t = `${title} ${body.slice(0, 1200)}`.toLowerCase();
    return (
        t.includes('attention required! | cloudflare') ||
        t.includes('sorry, you have been blocked') ||
        t.includes('unable to access csc.gov.ph')
    );
}

function normalizeDate(raw) {
    const m = String(raw || '').match(new RegExp(`\\b(\\d{1,2})\\s+(${MONTH_RE_PART})\\s+(20\\d{2})\\b`, 'i'));
    if (!m) return null;
    return { examDate: `${m[1].padStart(2, '0')} ${MONTHS[m[2].toLowerCase()]} ${m[3]}`, year: m[3] };
}

function detectCategoriesAndTypes(text) {
    const t = String(text || '');
    const lower = t.toLowerCase();
    const otherTypes = [];
    if (/\bfire\s+officer\s+examination\b|\bfoe\b/i.test(t)) otherTypes.push('FOE');
    if (/\bpenology\s+officer\s+examination\b|\bpoe\b/i.test(t)) otherTypes.push('POE');
    if (/\bbclte\b|basic\s+competency\s+on\s+local\s+treasury/i.test(t)) otherTypes.push('BCLTE');
    if (/\bcse[\s-]*fso\b|foreign\s+service\s+officer/i.test(t)) otherTypes.push('CSE-FSO');
    if (/\bmise\b|meat\s+inspection\s+and\s+safety/i.test(t)) otherTypes.push('MISE');
    if (otherTypes.length > 0) return { category: 'Other Examination', examTypes: otherTypes };
    if (/\bcsdex\b|cs\s+digital\s+exam/i.test(t)) return { category: 'CS Digital Exam (CSDEx)', examTypes: [] };
    if (/\bcomex\b|computer(?:-based)?\s+(?:service\s+)?examination/i.test(t)) return { category: 'Computer Examination', examTypes: [] };
    if (/\bnon[\s-]*cse\b/i.test(t)) return { category: 'Non-CSE Exam', examTypes: [] };
    if (/\bcse[\s-]*ppt\b|pen\s+and\s+paper\s+test|career\s+service\s+examination/i.test(t)) {
        const examTypes = [];
        if (/\bprofessional\b/i.test(lower)) examTypes.push('CSE Professional');
        if (/\bsub[\s-]*professional\b/i.test(lower)) examTypes.push('CSE SubProfessional');
        if (examTypes.length === 0) examTypes.push('CSE Professional', 'CSE SubProfessional');
        return { category: 'Pen and Paper Test', examTypes };
    }
    return { category: '', examTypes: [] };
}

function detectRegionsHint(text) {
    const found = new Set();
    const t = String(text || '');
    const map = [
        [/\bkoronadal\b/i, 'Region 12'],
        [/\bregion\s*(?:1|i)\b(?!\d|[ivx])/i, 'Region 1'],
        [/\bregion\s*(?:2|ii)\b(?!\d|[ivx])/i, 'Region 2'],
        [/\bregion\s*(?:3|iii)\b(?!\d|[ivx])/i, 'Region 3'],
        [/\bregion\s*(?:4|iv)\b(?!\d|[ivx])/i, 'Region 4'],
        [/\bregion\s*(?:5|v)\b(?!\d|[ivx])/i, 'Region 5'],
        [/\bregion\s*(?:6|vi)\b(?!\d|[ivx])/i, 'Region 6'],
        [/\bregion\s*(?:7|vii)\b(?!\d|[ivx])/i, 'Region 7'],
        [/\bregion\s*(?:8|viii)\b(?!\d|[ivx])/i, 'Region 8'],
        [/\bregion\s*(?:9|ix)\b(?!\d|[ivx])/i, 'Region 9'],
        [/\bregion\s*(?:10|x)\b(?!\d|[ivx])/i, 'Region 10'],
        [/\bregion\s*(?:11|xi)\b(?!\d|[ivx])/i, 'Region 11'],
        [/\bregion\s*(?:12|xii)\b(?!\d|[ivx])/i, 'Region 12'],
        [/\bncr\b/i, 'NCR'],
        [/\bcaraga\b/i, 'CARAGA'],
        [/\bcar\b(?!aga|eer)/i, 'CAR'],
        [/\bbarmm\b|\barmm\b/i, 'BARMM'],
    ];
    for (const [re, label] of map) if (re.test(t)) found.add(label);
    return [...found];
}

export function classifyAdvisory({ url, title = '', heading = '', toLine = '', subjectLine = '', publishedDate = '', bodyText = '', fullDocumentUrl = '' }) {
    const body = normText(bodyText);
    const header = normText(`${heading} ${title} ${toLine} ${subjectLine}`);
    const rejectPatterns = [
        [/\bannounces?\s+the\s+conduct\s+of\b/i, 'exam_schedule_announcement'],
        [/\bschool\s+assignments?\b/i, 'school_assignment'],
        [/\bmodes?\s+of\s+filing\b/i, 'application_filing_notice'],
        [/\bslci\s+advisory\b/i, 'slci_advisory'],
        [/\breset\s+of\s+the\s+suspended\b/i, 'exam_reset_schedule'],
        [/\badditional\s+testing\s+centers?\b/i, 'testing_center_notice'],
        [/\bcalendar\s+of\s+civil\s+service\b/i, 'exam_calendar'],
        [/\bonline\s+generation\s+of\s+test\s+results?\b/i, 'ocsergs_rating_notice'],
    ];
    const hasPasserListPhrase = /\blist\s+of\s+passers\b/i.test(body);
    const hasPostedVerb = /\b(?:have|has)\s+(?:been|already\s+been|now\s+been)\s+posted\b|\bis\s+now\s+(?:posted|available)\b|\bposted\s+on\s+the\s+csc\s+website\b/i.test(body);
    const isNegativeStatus = /\b(?:postponed|deferred|delayed|rescheduled|not\s+yet\s+(?:posted|released)|will\s+be\s+posted|target\s+release)\b/i.test(body);
    const isAnnouncementDoc = /\bEXAMINATION\s+ANNOUNCEMENT\b/i.test(header) || (/\bANNOUNCEMENT\b/.test(body.slice(0, 400)) && !hasPasserListPhrase);

    let hardRejectReason = '';
    for (const [re, reason] of rejectPatterns) {
        if (re.test(`${title} ${heading} ${subjectLine}`) || (reason === 'exam_schedule_announcement' && re.test(body))) {
            hardRejectReason = reason;
            break;
        }
    }

    const isPasserRelease = Boolean(hasPasserListPhrase && hasPostedVerb && !isNegativeStatus && !isAnnouncementDoc && !hardRejectReason);
    const passersSentenceMatch = body.match(/list\s+of\s+passers[^.]{0,220}?\b(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+20\d{2})\b/i);
    const dateInfo = normalizeDate(passersSentenceMatch?.[1]) || normalizeDate(toLine) || normalizeDate(title) || normalizeDate(heading) || null;
    const { category, examTypes } = detectCategoriesAndTypes(`${toLine} ${passersSentenceMatch?.[0] || ''} ${title} ${heading}`);
    const regionsHint = detectRegionsHint(`${toLine} ${title} ${heading}`);

    let reason = 'confirmed_passer_list_posted';
    if (!isPasserRelease) {
        if (hardRejectReason) reason = hardRejectReason;
        else if (isAnnouncementDoc) reason = 'announcement_not_passer_release';
        else if (isNegativeStatus) reason = 'release_delayed_or_not_yet_posted';
        else if (!hasPasserListPhrase) reason = 'no_list_of_passers_phrase';
        else if (!hasPostedVerb) reason = 'no_posted_confirmation_phrase';
        else reason = 'unclassified_non_release';
    }

    return {
        isPasserRelease,
        action: isPasserRelease ? 'scrape' : 'sleep',
        reason,
        advisoryUrl: url,
        advisoryTitle: normText(title || heading),
        publishedDate: normText(publishedDate),
        toLine: normText(toLine),
        subjectLine: normText(subjectLine),
        examDate: dateInfo?.examDate || '',
        year: dateInfo?.year || '',
        category,
        examTypes,
        regionsHint,
        fullDocumentUrl: normText(fullDocumentUrl),
        checkedAt: new Date().toISOString(),
        excerpt: body.slice(0, 600),
    };
}

async function dumpSidebarLinks(page) {
    return page.evaluate(() => {
        const clean = (s) => (s || '').replace(/\s+/g, ' ').trim();
        const items = [];
        const links = document.querySelectorAll('.pcoded-navbar a, nav a, .sidebar a, a:has(.pcoded-mtext)');
        for (const a of links) {
            const label = clean(a.querySelector('.pcoded-mtext')?.textContent || a.textContent);
            const rawHref = a.getAttribute('href') || '';
            const href = a.href || '';
            const parentText = clean(a.closest('.pcoded-hasmenu')?.querySelector(':scope > a')?.textContent || a.closest('ul.pcoded-submenu')?.previousElementSibling?.textContent || '');
            if (label && label.length < 80) items.push({ parent: parentText, label, rawHref, href });
        }
        return items.slice(0, 80);
    }).catch(() => []);
}

async function clickElementSmart(locator, label) {
    try {
        await locator.click({ timeout: 5000 });
        return 'click';
    } catch {
        const ok = await locator.evaluate((el) => {
            const target = el.closest('a, button, li') || el;
            target.click();
            return true;
        }).catch(() => false);
        if (!ok) throw new Error(`Failed to click ${label}`);
        return 'js_click';
    }
}

async function openSidebarIfCollapsed(page) {
    await page.setViewportSize({ width: 1440, height: 900 }).catch(() => {});
    await page.waitForTimeout(300);
    const inView = await page.evaluate(() => {
        const el = Array.from(document.querySelectorAll('.pcoded-mtext, a, span')).find((e) => (e.textContent || '').trim() === 'Pen and Paper Test');
        if (!el) return false;
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.left >= 0 && r.right <= window.innerWidth;
    }).catch(() => false);
    if (inView) return;
    for (const sel of ['#mobile-collapse', '#mobile-collapse2', '.mobile-menu', 'a.mobile-menu', 'button.navbar-toggler', '[data-toggle="collapse"]', '[data-bs-toggle="collapse"]', '.sidebar-toggle']) {
        const el = page.locator(sel).first();
        if ((await el.count()) > 0 && (await el.isVisible().catch(() => false))) {
            await clickElementSmart(el, sel).catch(() => {});
            await page.waitForTimeout(400);
            const nowInView = await page.evaluate(() => {
                const n = Array.from(document.querySelectorAll('.pcoded-mtext, a, span')).find((e) => (e.textContent || '').trim() === 'Pen and Paper Test');
                if (!n) return false;
                const r = n.getBoundingClientRect();
                return r.width > 0 && r.left >= 0 && r.right <= window.innerWidth;
            }).catch(() => false);
            if (nowInView) return;
        }
    }
}

async function navigateToCategoryPage(page, category, year, subMenu) {
    await openSidebarIfCollapsed(page);
    const targetChild = subMenu || (category === 'Pen and Paper Test' || category === 'Computer Examination' ? year : '');
    const catLower = normText(category).toLowerCase();
    const childLower = normText(targetChild).toLowerCase();

    // Fast path: jump straight to the matching same-origin sidebar <a href>
    const directHref = await page.evaluate(({ catL, chL }) => {
        const clean = (s) => (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
        const links = Array.from(document.querySelectorAll('.pcoded-navbar a, nav a, .sidebar a, a:has(.pcoded-mtext)'));
        const isRealHref = (raw) => raw && raw !== '#' && !raw.startsWith('#') && !/^javascript:/i.test(raw);
        for (const a of links) {
            const raw = (a.getAttribute('href') || '').trim();
            if (!isRealHref(raw)) continue;
            const label = clean(a.querySelector('.pcoded-mtext')?.textContent || a.textContent);
            const parent = clean(a.closest('.pcoded-hasmenu')?.querySelector(':scope > a')?.textContent || a.closest('ul.pcoded-submenu')?.previousElementSibling?.textContent || '');
            if (chL) {
                if (label === chL && (!catL || !parent || parent.includes(catL))) return a.href;
            } else if (label === catL || label.includes(catL)) {
                return a.href;
            }
        }
        return '';
    }, { catL: catLower, chL: childLower }).catch(() => '');

    if (directHref && /^https?:/i.test(directHref)) {
        console.log(`[proto-a] Direct nav -> ${directHref}`);
        await page.goto(directHref, { waitUntil: 'domcontentloaded', timeout: 30000 });
        await page.waitForTimeout(800);
        return;
    }

    // Fallback: click pcoded category + child (with JS click fallback for off-screen sidebars)
    const catAnchor = page.locator('.pcoded-navbar a, nav a, .sidebar a, a').filter({ hasText: category }).first();
    await catAnchor.waitFor({ state: 'attached', timeout: 15000 });
    const how1 = await clickElementSmart(catAnchor, category);
    console.log(`[proto-a] Category "${category}" via ${how1}`);
    await page.waitForTimeout(500);
    if (targetChild) {
        const escaped = targetChild.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        const catGroup = page.locator('.pcoded-hasmenu, li').filter({ hasText: category }).first();
        const scopedChild = catGroup.locator('a').filter({ hasText: new RegExp(`^\\s*>?\\s*${escaped}\\s*$`, 'i') }).first();
        const childAnchor = (await scopedChild.count()) > 0
            ? scopedChild
            : page.locator('.pcoded-submenu a, .pcoded-navbar a, a').filter({ hasText: new RegExp(`^\\s*>?\\s*${escaped}\\s*$`, 'i') }).first();
        await childAnchor.waitFor({ state: 'attached', timeout: 10000 });
        await Promise.all([
            page.waitForLoadState('domcontentloaded', { timeout: 25000 }).catch(() => {}),
            clickElementSmart(childAnchor, targetChild).then((how2) => console.log(`[proto-a] Child "${targetChild}" via ${how2}`)),
        ]);
        await page.waitForTimeout(800);
    }
}

async function inspectFilterForm(page) {
    return page.evaluate(() => {
        const clean = (s) => (s || '').replace(/\s+/g, ' ').trim();
        const labelFor = (el) => {
            if (el.id) {
                const l = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
                if (l) return clean(l.innerText);
            }
            const l2 = el.closest('.form-group, .mb-3, .row')?.querySelector('label')?.innerText;
            const prev = el.parentElement?.previousElementSibling?.innerText;
            return clean(l2 || prev || '');
        };
        const selects = Array.from(document.querySelectorAll('select')).map((sel, idx) => ({
            index: idx, id: sel.id || '', name: sel.name || '', label: labelFor(sel),
            options: Array.from(sel.options).map((o) => ({ value: o.value, text: clean(o.textContent) })),
        }));
        const forms = Array.from(document.querySelectorAll('form')).map((f, idx) => ({
            index: idx, id: f.id || '', action: f.getAttribute('action') || '', method: (f.getAttribute('method') || 'GET').toUpperCase(),
        }));
        const tables = Array.from(document.querySelectorAll('table')).map((t, idx) => {
            let dtInfo = null;
            try {
                const jq = window.jQuery || window.$;
                if (jq?.fn?.DataTable?.isDataTable(t)) {
                    const dt = jq(t).DataTable();
                    const s = dt.settings()[0];
                    dtInfo = { serverSide: Boolean(s?.oFeatures?.bServerSide), ajax: s?.ajax || null, totalRecords: dt.rows().count() };
                }
            } catch {}
            return { index: idx, id: t.id || '', headers: Array.from(t.querySelectorAll('thead th')).map((th) => clean(th.innerText)), dtInfo };
        });
        return { url: location.href, forms, selects, tables };
    });
}

function classifySelects(selects) {
    const candidates = selects.filter((s) => !/10.*25.*50.*100/.test(s.options.map((o) => o.text).join(',')));
    const matchBy = (re) => candidates.find((s) => re.test(`${s.label} ${s.name} ${s.id}`));
    let dateSel = matchBy(/date\s*of\s*exam|exam\s*date|\bdate\b/i);
    let typeSel = matchBy(/type\s*of\s*exam|exam\s*type|\btype\b/i);
    let regionSel = matchBy(/\bregion\b/i);
    if (!regionSel) regionSel = candidates.find((s) => s.options.some((o) => /^region\s*1$/i.test(o.text) || /^ncr$/i.test(o.text)));
    if (!dateSel) dateSel = candidates.find((s) => s.options.some((o) => /^\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+20\d{2}$/i.test(o.text)));
    if (!typeSel) typeSel = candidates.find((s) => s !== regionSel && s !== dateSel);
    return { dateSel, typeSel, regionSel };
}

function cssForSelect(sel) {
    if (!sel) return null;
    if (sel.id) return `select#${sel.id.replace(/([^\w-])/g, '\\$1')}`;
    if (sel.name) return `select[name="${sel.name.replace(/"/g, '\\"')}"]`;
    return `select >> nth=${sel.index}`;
}

async function waitForResultHeader(page, examType, examDate, region, timeoutMs = 25000) {
    const start = Date.now();
    const targetType = normText(examType).toLowerCase();
    const targetDateKey = normDateKey(examDate);
    const targetRegion = normText(region).toLowerCase();
    while (Date.now() - start < timeoutMs) {
        const snap = await page.evaluate(() => {
            const body = (document.body?.innerText || '').replace(/\s+/g, ' ');
            const headers = Array.from(document.querySelectorAll('h1,h2,h3,h4,h5,p,.card-title,.subtitle,div'))
                .filter((el) => el.children.length === 0)
                .map((el) => (el.textContent || '').replace(/\s+/g, ' ').trim())
                .filter((t) => t.includes('•') && t.length < 180);
            return { headers, hasTable: document.querySelectorAll('table tbody tr').length > 0, isEmpty: /no\s+data\s+available|no\s+matching\s+records|0\s+entries/i.test(body) };
        }).catch(() => ({ headers: [], hasTable: false, isEmpty: false }));
        for (const h of snap.headers) {
            const parts = h.split('•').map((p) => normText(p));
            if (parts.length >= 3 && (parts[0].toLowerCase() === targetType || parts[0].toLowerCase().includes(targetType)) && normDateKey(parts[1]) === targetDateKey && parts[2].toLowerCase() === targetRegion && (snap.hasTable || snap.isEmpty)) {
                return { matched: true, subtitle: h };
            }
        }
        await page.waitForTimeout(350);
    }
    return { matched: false, subtitle: '' };
}

async function waitForTableReady(page, timeoutMs = 30000) {
    const start = Date.now();
    let lastCount = -1;
    let stableTicks = 0;
    while (Date.now() - start < timeoutMs) {
        const snap = await page.evaluate(() => {
            const spinnerEls = Array.from(document.querySelectorAll('.theme-loader, .loader-bg, .pre-loader, .loader-block, .preloader, #preloader, .spinner-border'));
            const spinnerVisible = spinnerEls.some((el) => {
                const st = getComputedStyle(el);
                const r = el.getBoundingClientRect();
                return st.display !== 'none' && st.visibility !== 'hidden' && Number(st.opacity) > 0.05 && r.width > 5 && r.height > 5;
            });
            const infoTxt = Array.from(document.querySelectorAll('.dataTables_info, [id$="_info"], div[role="status"]'))
                .map((el) => (el.textContent || '').replace(/\s+/g, ' ').trim())
                .filter(Boolean)
                .join(' | ');
            const hasDtInfo = /of\s+[\d,]+\s+entr|showing\s+0\s+to\s+0|no\s+matching|no\s+data/i.test(infoTxt);
            const jq = window.jQuery || window.$;
            let isDataTable = false;
            try {
                if (jq?.fn?.DataTable) {
                    isDataTable = Array.from(document.querySelectorAll('table')).some((t) => jq.fn.DataTable.isDataTable(t));
                }
            } catch {}
            const table = Array.from(document.querySelectorAll('table')).find((t) => (t.querySelector('thead')?.innerText || '').toLowerCase().includes('full name')) || document.querySelector('table');
            const rowCount = table ? table.querySelectorAll('tbody tr').length : 0;
            const bodyTxt = table?.querySelector('tbody')?.innerText || '';
            const isEmpty = /no\s+data\s+available|no\s+matching\s+records|showing\s+0\s+to\s+0\s+of\s+0/i.test(`${infoTxt} ${bodyTxt}`);
            return { readyState: document.readyState, spinnerVisible, hasDtInfo, isDataTable, rowCount, isEmpty, infoTxt };
        }).catch(() => ({ readyState: 'loading', spinnerVisible: true, hasDtInfo: false, isDataTable: false, rowCount: 0, isEmpty: false, infoTxt: '' }));

        if (snap.readyState === 'complete' && !snap.spinnerVisible) {
            if (snap.isEmpty) return { ...snap, waitedMs: Date.now() - start, exitReason: 'empty' };
            if (snap.hasDtInfo && snap.isDataTable) return { ...snap, waitedMs: Date.now() - start, exitReason: 'datatables_ready' };
            if (snap.rowCount > 0 && snap.rowCount === lastCount) {
                stableTicks += 1;
                if (stableTicks >= 5) return { ...snap, waitedMs: Date.now() - start, exitReason: 'stable_dom' };
            } else {
                stableTicks = 0;
            }
        } else {
            stableTicks = 0;
        }
        lastCount = snap.rowCount;
        await page.waitForTimeout(500);
    }
    return { readyState: 'timeout', waitedMs: Date.now() - start, exitReason: 'timeout' };
}

async function inspectResultDiagnostics(page) {
    return await page.evaluate(() => {
        const table = Array.from(document.querySelectorAll('table')).find((t) => (t.querySelector('thead')?.innerText || '').toLowerCase().includes('full name')) || document.querySelector('table');
        const infoTxt = Array.from(document.querySelectorAll('.dataTables_info, [id$="_info"], div[role="status"]'))
            .map((el) => (el.textContent || '').replace(/\s+/g, ' ').trim())
            .filter(Boolean)
            .join(' | ');
        const headers = table ? Array.from(table.querySelectorAll('thead th, thead td')).map((th) => (th.innerText || '').replace(/\s+/g, ' ').trim()) : [];
        const rawDomRowCount = table ? table.querySelectorAll('tbody tr').length : 0;
        const jq = window.jQuery || window.$;
        let isDataTable = false;
        let isServerSide = null;
        let dtRecordsTotal = null;
        try {
            if (jq?.fn?.DataTable && table && jq.fn.DataTable.isDataTable(table)) {
                isDataTable = true;
                const st = jq(table).DataTable().settings()[0];
                isServerSide = Boolean(st?.oFeatures?.bServerSide);
                dtRecordsTotal = typeof st?.fnRecordsTotal === 'function' ? st.fnRecordsTotal() : null;
            }
        } catch {}
        const spinnerEls = Array.from(document.querySelectorAll('.theme-loader, .loader-bg, .pre-loader, .loader-block, .preloader, #preloader, .spinner-border'));
        const spinnerVisible = spinnerEls.some((el) => {
            const st = getComputedStyle(el);
            const r = el.getBoundingClientRect();
            return st.display !== 'none' && st.visibility !== 'hidden' && Number(st.opacity) > 0.05 && r.width > 5 && r.height > 5;
        });
        const paginationSummary = Array.from(document.querySelectorAll('.paginate_button, .pagination a, .pagination button, ul.pagination li, a[rel="next"]'))
            .slice(0, 14)
            .map((el) => `${el.tagName}:${(el.textContent || '').replace(/\s+/g, ' ').trim()}[${(el.className || '').toString().slice(0, 40)}]`);
        const totalHints = Array.from(document.querySelectorAll('div,p,span,small,h4,h5'))
            .filter((el) => el.children.length === 0)
            .map((el) => (el.textContent || '').replace(/\s+/g, ' ').trim())
            .filter((t) => t.length < 120 && /showing\s+\d+|\bof\s+[\d,]+\s+entr|total\s*[:\d]|\d+\s+passers/i.test(t))
            .slice(0, 6);
        return {
            readyState: document.readyState,
            spinnerVisible,
            infoText: infoTxt,
            tableHeaders: headers,
            rawDomRowCount,
            isDataTable,
            isServerSide,
            dtRecordsTotal,
            hasLengthSelect: Boolean(document.querySelector('select[name$="_length"], .dataTables_length select')),
            paginationSummary,
            totalHints,
        };
    }).catch(() => ({}));
}

async function extractPassersFromTable(page) {
    const parseTotalInfo = () => page.evaluate(() => {
        const txt = Array.from(document.querySelectorAll('.dataTables_info, [id$="_info"], div[role="status"]'))
            .map((el) => (el.textContent || '').replace(/\s+/g, ' ').trim())
            .filter(Boolean)
            .join(' | ');
        const m = txt.match(/of\s+([\d,]+)\s+entr/i);
        const expectedTotal = m ? Number(m[1].replace(/,/g, '')) : null;
        const isEmpty = /no\s+data\s+available|no\s+matching\s+records|showing\s+0\s+to\s+0\s+of\s+0/i.test(`${txt} ${document.querySelector('table tbody')?.innerText || ''}`);
        return { infoText: txt, expectedTotal, isEmpty };
    });

    const diag = await inspectResultDiagnostics(page);
    const info = await parseTotalInfo();
    if (info.isEmpty || info.expectedTotal === 0) {
        return { names: [], expectedTotal: 0, method: 'empty_table', diagnostics: diag };
    }

    // Fast path: read all rows from client-side DataTables memory
    const fast = await page.evaluate(() => {
        try {
            const jq = window.jQuery || window.$;
            if (!jq?.fn?.DataTable) return null;
            for (const t of Array.from(document.querySelectorAll('table')).filter((x) => jq.fn.DataTable.isDataTable(x))) {
                const hdr = (t.querySelector('thead')?.innerText || '').toLowerCase();
                if (!hdr.includes('full name') && !hdr.includes('name')) continue;
                const dt = jq(t).DataTable();
                const isServerSide = Boolean(dt.settings()[0]?.oFeatures?.bServerSide);
                const names = dt.rows({ search: 'none' }).data().toArray().map((r) => {
                    const cell = Array.isArray(r) ? r[0] : (r?.full_name || r?.fullname || r?.name || r?.['Full Name'] || '');
                    const div = document.createElement('div');
                    div.innerHTML = String(cell ?? '');
                    return (div.textContent || '').replace(/\s+/g, ' ').trim();
                }).filter(Boolean);
                return { isServerSide, names, count: names.length };
            }
            return null;
        } catch { return null; }
    });
    if (fast && !fast.isServerSide && fast.count > 0 && (info.expectedTotal === null || fast.count === info.expectedTotal)) {
        return { names: fast.names, expectedTotal: info.expectedTotal ?? fast.count, method: 'datatables_memory', diagnostics: diag };
    }

    // Fallback: switch Show entries to 100 and paginate
    const lengthSel = page.locator('select[name$="_length"], .dataTables_length select').first();
    if (await lengthSel.isVisible().catch(() => false)) {
        if ((await lengthSel.locator('option[value="100"], option:has-text("100")').count()) > 0) {
            const prevLen = await lengthSel.inputValue().catch(() => '');
            if (prevLen !== '100') {
                await lengthSel.selectOption('100').catch(() => {});
                await page.waitForFunction(() => {
                    const txt = (document.querySelector('.dataTables_info, [id$="_info"], div[role="status"]')?.textContent || '').replace(/\s+/g, ' ');
                    const t = Array.from(document.querySelectorAll('table')).find((x) => (x.querySelector('thead')?.innerText || '').toLowerCase().includes('full name')) || document.querySelector('table');
                    const rc = t ? t.querySelectorAll('tbody tr').length : 0;
                    return /showing\s+1\s+to\s+(?:100|\d{1,2})\s+of/i.test(txt) && rc > 10 || (rc > 0 && /of\s+\d{1,2}\s+entr/i.test(txt));
                }, null, { timeout: 15000 }).catch(() => {});
                await page.waitForTimeout(300);
            }
        }
    }
    const collected = [];
    const seen = new Set();
    let pagesVisited = 0;
    const maxPages = Math.min(600, Math.max(5, Math.ceil((info.expectedTotal || 20000) / 100) + 5));
    for (let p = 0; p < maxPages; p++) {
        const pageSnap = await page.evaluate(() => {
            const table = Array.from(document.querySelectorAll('table')).find((t) => (t.querySelector('thead')?.innerText || '').toLowerCase().includes('full name')) || document.querySelector('table');
            if (!table) return { rows: [], infoText: '' };
            const ths = Array.from(table.querySelectorAll('thead th, thead td')).map((th) => (th.innerText || '').replace(/\s+/g, ' ').trim().toLowerCase());
            let nameIdx = ths.findIndex((h) => h.includes('full name'));
            if (nameIdx < 0) nameIdx = ths.findIndex((h) => h.includes('name'));
            if (nameIdx < 0) nameIdx = 0;
            const rows = Array.from(table.querySelectorAll('tbody tr'))
                .map((tr) => {
                    const tds = tr.querySelectorAll('td');
                    const cell = tds[nameIdx] || tds[0];
                    return (cell?.innerText || '').replace(/\s+/g, ' ').trim();
                })
                .filter((t) => t && !/no\s+data\s+available|no\s+matching\s+records/i.test(t));
            const infoText = Array.from(document.querySelectorAll('.dataTables_info, [id$="_info"], div[role="status"]'))
                .map((el) => (el.textContent || '').replace(/\s+/g, ' ').trim())
                .filter(Boolean)
                .join(' | ');
            return { rows, infoText };
        });
        const rows = pageSnap.rows;
        const sig = `${pageSnap.infoText}|${rows.slice(0, 2).join('|')}#${rows.length}`;
        if (p > 0 && seen.has(sig)) break;
        seen.add(sig);
        collected.push(...rows);
        pagesVisited += 1;

        const rangeMatch = pageSnap.infoText.match(/showing\s+[\d,]+\s+to\s+([\d,]+)\s+of\s+([\d,]+)/i);
        if (rangeMatch && Number(rangeMatch[1].replace(/,/g, '')) >= Number(rangeMatch[2].replace(/,/g, ''))) break;

        const nextBtn = page.locator('a.paginate_button.next, li.paginate_button.next a, li.next a, button.next, a[id$="_next"], a[rel="next"], ul.pagination li:not(.disabled) a:has-text("Next"), .paginate_button.next, li.next').first();
        if (!(await nextBtn.isVisible().catch(() => false))) break;
        const disabled = await nextBtn.evaluate((el) => `${el.className || ''} ${el.parentElement?.className || ''}`.toLowerCase().includes('disabled') || el.hasAttribute('disabled') || el.getAttribute('aria-disabled') === 'true');
        if (disabled) break;
        const prevInfo = pageSnap.infoText;
        const prevFirst = rows[0] || '';
        await nextBtn.click();
        await page.waitForFunction(({ oldInfo, oldFirst }) => {
            const curInfo = Array.from(document.querySelectorAll('.dataTables_info, [id$="_info"], div[role="status"]'))
                .map((el) => (el.textContent || '').replace(/\s+/g, ' ').trim())
                .filter(Boolean)
                .join(' | ');
            if (oldInfo && curInfo && curInfo !== oldInfo) return true;
            const t = Array.from(document.querySelectorAll('table')).find((x) => (x.querySelector('thead')?.innerText || '').toLowerCase().includes('full name')) || document.querySelector('table');
            const curFirst = (t?.querySelector('tbody tr td:first-child')?.innerText || '').replace(/\s+/g, ' ').trim();
            return curFirst && curFirst !== oldFirst;
        }, { oldInfo: prevInfo, oldFirst: prevFirst }, { timeout: 15000 }).catch(() => {});
        await page.waitForTimeout(250);
    }
    const finalInfo = await parseTotalInfo();
    const expectedTotal = finalInfo.expectedTotal ?? info.expectedTotal ?? null;
    return {
        names: collected,
        expectedTotal,
        method: 'show_100_pagination',
        diagnostics: { ...diag, pagesVisited, finalInfoText: finalInfo.infoText },
    };
}

if (import.meta.url === `file://${process.argv[1]}`) {
    const startUrl = MODE === 'check_advisory' ? ADVISORY_URL : PORTAL_URL;
    if (!startUrl) {
        writeJson('output.json', { mode: MODE, status: 'error', error: 'Missing target URL' });
        process.exit(1);
    }

    const proxyConfiguration = PROXY_URL ? new ProxyConfiguration({ proxyUrls: [PROXY_URL] }) : undefined;
    console.log(`[proto-a] mode=${MODE} url=${startUrl} proxy=${PROXY_URL ? 'enabled' : 'direct (GitHub IP)'}`);

    const interceptedXhr = [];
    const browserPool = playwrightBrowserPool({
        launchContext: { launcher: firefox },
        headless: false,
        maxOpenPagesPerBrowser: 1,
        useFingerprints: true,
        fingerprintOptions: { fingerprintGeneratorOptions: { browsers: ['firefox'], operatingSystems: ['linux', 'windows'] } },
    });
    const crawler = new PlaywrightCrawler({
        proxyConfiguration,
        browserPool,
        saveResponseCookies: true,
        maxRequestRetries: MAX_RETRIES,
        maxConcurrency: 1,
        requestHandlerTimeoutSecs: 900,
        navigationTimeoutSecs: 45,
        preNavigationHooks: [
            async ({ page }) => {
                await page.setViewportSize({ width: 1440, height: 900 }).catch(() => {});
                await page.route('**/*', (route) => {
                    const type = route.request().resourceType();
                    if (type === 'media') return route.abort();
                    if (/google-analytics|googletagmanager|doubleclick|facebook\.net|cloudflareinsights/i.test(route.request().url())) return route.abort();
                    return route.continue();
                });
                page.on('response', (res) => {
                    const rt = res.request().resourceType();
                    const ct = res.headers()['content-type'] || '';
                    if ((rt === 'xhr' || rt === 'fetch' || ct.includes('json')) && interceptedXhr.length < 40) {
                        interceptedXhr.push({ method: res.request().method(), url: res.url(), status: res.status(), contentType: ct });
                    }
                });
            },
        ],
        postNavigationHooks: [
            handleCloudflareChallengeHook(),
            async ({ response, page }) => {
                const st = response ? response.status() : 0;
                const ttl = await page.title().catch(() => '');
                const html = await page.content().catch(() => '');
                if (SAVE_SCREENSHOT && isCloudflareBlock(st, ttl, html)) {
                    await page.screenshot({ path: path.join(OUT_DIR, 'blocked.png'), fullPage: true }).catch(() => {});
                }
            },
        ],
        async requestHandler({ request, response, page, session }) {
            const status = response ? response.status() : 0;
            const pageTitle = await page.title().catch(() => '');
            const htmlPreview = await page.content().catch(() => '');
            console.log(`[proto-a] HTTP ${status} | title="${pageTitle}"`);

            if (isCloudflareBlock(status, pageTitle, htmlPreview)) {
                if (SAVE_SCREENSHOT) await page.screenshot({ path: path.join(OUT_DIR, 'blocked.png'), fullPage: true }).catch(() => {});
                session?.retire();
                throw new Error(`Blocked by Cloudflare WAF (HTTP ${status}) on ${request.url}`);
            }

            await page.waitForLoadState('domcontentloaded', { timeout: 15000 }).catch(() => {});
            await page.waitForTimeout(800);

            if (MODE === 'check_advisory') {
                if (SAVE_SCREENSHOT) await page.screenshot({ path: path.join(OUT_DIR, 'advisory.png'), fullPage: true }).catch(() => {});
                const extracted = await page.evaluate(() => {
                    const pick = (sel) => document.querySelector(sel)?.innerText?.replace(/\s+/g, ' ').trim() || '';
                    const mainEl = document.querySelector('article, .item-page, main, #content, .com-content-article') || document.body;
                    let toLine = '', subjectLine = '';
                    for (const row of mainEl.querySelectorAll('tr')) {
                        const cells = Array.from(row.querySelectorAll('th, td')).map((c) => c.innerText.replace(/\s+/g, ' ').trim());
                        if (cells.length >= 2) {
                            const key = cells[0].replace(/[:\s]+$/g, '').toUpperCase();
                            if (key === 'TO') toLine = cells[1];
                            if (key === 'SUBJECT') subjectLine = cells[1];
                        }
                    }
                    const bodyText = (mainEl?.innerText || '').replace(/\s+/g, ' ').trim();
                    const pubMatch = bodyText.match(/Published:\s*([0-9]{1,2}\s+[A-Za-z]+\s+20\d{2})/i);
                    let fullDocumentUrl = '';
                    for (const a of mainEl.querySelectorAll('a[href]')) {
                        if ((a.innerText || '').toLowerCase().includes('view full document') || /\.pdf(\?|$)/i.test(a.href || '')) {
                            fullDocumentUrl = a.href; break;
                        }
                    }
                    return { title: document.title || '', heading: pick('h1') || pick('h2'), toLine, subjectLine, publishedDate: pubMatch?.[1] || '', bodyText, fullDocumentUrl };
                });
                const verdict = classifyAdvisory({ url: request.loadedUrl || request.url, ...extracted });
                writeJson('output.json', verdict);
                console.log(`[proto-a] VERDICT: isPasserRelease=${verdict.isPasserRelease} action=${verdict.action} reason=${verdict.reason} examDate=${verdict.examDate || '-'}`);
                return;
            }

            if (MODE === 'recon') {
                const sidebarLinks = await dumpSidebarLinks(page);
                const homeRowPreview = await page.evaluate(() => {
                    return Array.from(document.querySelectorAll('#my-cons tbody tr, table tbody tr')).slice(0, 5).map((tr) =>
                        Array.from(tr.querySelectorAll('td')).map((td) => (td.innerText || '').replace(/\s+/g, ' ').trim())
                    );
                }).catch(() => []);
                const navError = await navigateToCategoryPage(page, CATEGORY, YEAR, SUB_MENU).then(() => '').catch((e) => {
                    console.log('[proto-a] nav warning:', e.message);
                    return e.message;
                });
                const categoryMeta = await inspectFilterForm(page);
                if (SAVE_SCREENSHOT) await page.screenshot({ path: path.join(OUT_DIR, 'recon.png'), fullPage: true }).catch(() => {});
                writeJson('output.json', {
                    mode: 'recon', status: navError ? 'nav_warning' : 'ok', httpStatus: status, title: pageTitle,
                    navError, landedUrl: categoryMeta.url,
                    categoryMeta,
                    homeRowPreview,
                    sidebarLinks,
                    interceptedXhr,
                    checkedAt: new Date().toISOString(),
                });
                console.log(`[proto-a] RECON DONE: url=${categoryMeta.url} selects=${categoryMeta.selects.length} tables=${categoryMeta.tables.length} links=${sidebarLinks.length} xhr=${interceptedXhr.length}`);
                return;
            }

            // === SCRAPE MODE ===
            if (!EXAM_DATE) throw new Error('EXAM_DATE is required for mode=scrape');
            const navTargets = (CATEGORY === 'Other Examination' && !SUB_MENU && EXAM_TYPES.length > 0)
                ? EXAM_TYPES.map((t) => ({ sub: t, onlyTypes: [t] }))
                : [{ sub: SUB_MENU, onlyTypes: EXAM_TYPES }];

            const allRows = [];
            const regionSummaries = [];
            const missingDates = [];
            let lastMatchedDate = EXAM_DATE;

            for (const nav of navTargets) {
                await navigateToCategoryPage(page, CATEGORY, YEAR, nav.sub);
                const meta = await inspectFilterForm(page);
                const { dateSel, typeSel, regionSel } = classifySelects(meta.selects);
                if (!dateSel || !typeSel || !regionSel) throw new Error(`Could not locate Date/Type/Region dropdowns for ${CATEGORY}/${nav.sub || YEAR}`);
                const dateOpt = dateSel.options.find((o) => o.value && normDateKey(o.text) === normDateKey(EXAM_DATE));
                if (!dateOpt) {
                    missingDates.push({ subMenu: nav.sub, availableDates: dateSel.options.filter((o) => o.value).map((o) => o.text) });
                    continue;
                }
                lastMatchedDate = dateOpt.text;
                const availTypes = typeSel.options.filter((o) => o.value && !/^select$/i.test(o.text));
                const availRegs = regionSel.options.filter((o) => o.value && !/^select$/i.test(o.text));
                const targetTypes = nav.onlyTypes.length > 0
                    ? availTypes.filter((o) => nav.onlyTypes.some((w) => normText(w).toLowerCase() === normText(o.text).toLowerCase()))
                    : availTypes;
                const wantAll = REGIONS.length === 0 || REGIONS.some((r) => r.toLowerCase() === 'all');
                const targetRegs = wantAll
                    ? availRegs
                    : availRegs.filter((o) => REGIONS.some((w) => normText(w).toLowerCase() === normText(o.text).toLowerCase()));

                for (const tOpt of targetTypes) {
                    for (const rOpt of targetRegs) {
                        console.log(`[proto-a] Searching: ${tOpt.text} | ${dateOpt.text} | ${rOpt.text}`);
                        const cur = classifySelects((await inspectFilterForm(page)).selects);
                        const surnameInput = page.locator('input[placeholder*="Surname" i], input[name*="surname" i], input[id*="surname" i]').first();
                        if (await surnameInput.isVisible().catch(() => false)) await surnameInput.fill('');
                        await page.locator(cssForSelect(cur.dateSel)).selectOption({ value: dateOpt.value });
                        await page.locator(cssForSelect(cur.typeSel)).selectOption({ value: tOpt.value });
                        await page.locator(cssForSelect(cur.regionSel)).selectOption({ value: rOpt.value });
                        const [postRes] = await Promise.all([
                            page.waitForResponse((r) => (r.request().method() === 'POST' || r.url().includes('list_passers')) && !/google|analytics|cloudflare|beacon/i.test(r.url()), { timeout: 30000 }).catch(() => null),
                            page.getByRole('button', { name: /search/i }).first().click(),
                        ]);
                        await page.waitForLoadState('load', { timeout: 45000 }).catch(() => {});
                        await page.waitForTimeout(800);
                        const hdr = await waitForResultHeader(page, tOpt.text, dateOpt.text, rOpt.text, 35000);
                        if (!hdr.matched) {
                            if (SAVE_SCREENSHOT && regionSummaries.length === 0) await page.screenshot({ path: path.join(OUT_DIR, 'sample_result.png'), fullPage: false }).catch(() => {});
                            regionSummaries.push({ examType: tOpt.text, examDate: dateOpt.text, region: rOpt.text, status: 'subtitle_mismatch', expectedTotal: null, collected: 0, countMatch: false });
                            continue;
                        }
                        const readySnap = await waitForTableReady(page, 45000);
                        console.log(`[proto-a]   post=${postRes ? postRes.status() : 'none'} tableReady=${readySnap.exitReason} (${readySnap.waitedMs}ms)`);
                        const res = await extractPassersFromTable(page);
                        const countMatch = res.expectedTotal !== null && res.names.length === res.expectedTotal;
                        const statusText = countMatch ? 'ok' : (res.expectedTotal === null ? 'total_unknown' : 'count_mismatch');
                        const firstRow = res.names[0] || '';
                        const lastRow = res.names[res.names.length - 1] || '';
                        const summaryItem = {
                            examType: tOpt.text, examDate: dateOpt.text, region: rOpt.text,
                            status: statusText, method: res.method,
                            expectedTotal: res.expectedTotal, collected: res.names.length, countMatch,
                            firstRow, lastRow,
                            readyExit: readySnap.exitReason, readyMs: readySnap.waitedMs,
                        };
                        if (!countMatch || targetRegs.length <= 2) summaryItem.diagnostics = res.diagnostics;
                        regionSummaries.push(summaryItem);
                        for (const fullName of res.names) allRows.push({ category: CATEGORY, year: YEAR, examDate: dateOpt.text, examType: tOpt.text, region: rOpt.text, fullName });
                        console.log(`[proto-a]   -> ${res.names.length}/${res.expectedTotal ?? 'UNKNOWN'} (${res.method}, status=${statusText}, first="${firstRow}", last="${lastRow}")`);
                        if (SAVE_SCREENSHOT && regionSummaries.length === 1) await page.screenshot({ path: path.join(OUT_DIR, 'sample_result.png'), fullPage: false }).catch(() => {});
                        if (DELAY_MS > 0) await page.waitForTimeout(DELAY_MS);
                    }
                }
            }

            if (allRows.length > 0) writeJson('passers.json', allRows);
            writeJson('output.json', {
                mode: 'scrape',
                status: regionSummaries.length > 0 && missingDates.length === 0 && regionSummaries.every((s) => s.countMatch) ? 'ok' : (regionSummaries.length === 0 && missingDates.length > 0 ? 'date_not_yet_available' : 'partial_or_mismatch'),
                category: CATEGORY, year: YEAR, examDate: lastMatchedDate,
                totalPassersCollected: allRows.length,
                regionsProcessed: regionSummaries.length,
                missingDates, regionSummaries, interceptedXhr,
                completedAt: new Date().toISOString(),
            });
        },
        async failedRequestHandler({ request, error }) {
            writeJson('output.json', {
                mode: MODE,
                status: 'blocked_or_failed',
                url: request.url,
                proxyUsed: Boolean(PROXY_URL),
                error: error?.message || String(error),
                checkedAt: new Date().toISOString(),
            });
            console.log(`[proto-a] FAILED: ${error?.message || error}`);
        },
    });

    try {
        await crawler.run([startUrl]);
    } finally {
        await browserPool.destroy().catch(() => {});
    }
}
