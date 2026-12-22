import fs from 'node:fs';
import { Actor, log } from 'apify';
import { PlaywrightCrawler } from 'crawlee';
import { firefox } from 'playwright';

const MONTHS = {
    january: 'January', february: 'February', march: 'March', april: 'April',
    may: 'May', june: 'June', july: 'July', august: 'August',
    september: 'September', october: 'October', november: 'November', december: 'December',
};
const MONTH_RE_PART = Object.values(MONTHS).join('|');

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
    const day = m[1].padStart(2, '0');
    const month = MONTHS[m[2].toLowerCase()];
    const year = m[3];
    return { examDate: `${day} ${month} ${year}`, year };
}

function detectCategoriesAndTypes(text) {
    const t = String(text || '');
    const lower = t.toLowerCase();

    // Multi-exam special exams ("Other Examination")
    const otherTypes = [];
    if (/\bfire\s+officer\s+examination\b|\bfoe\b/i.test(t)) otherTypes.push('FOE');
    if (/\bpenology\s+officer\s+examination\b|\bpoe\b/i.test(t)) otherTypes.push('POE');
    if (/\bbclte\b|basic\s+competency\s+on\s+local\s+treasury/i.test(t)) otherTypes.push('BCLTE');
    if (/\bcse[\s-]*fso\b|foreign\s+service\s+officer/i.test(t)) otherTypes.push('CSE-FSO');
    if (/\bmise\b|meat\s+inspection\s+and\s+safety/i.test(t)) otherTypes.push('MISE');
    if (otherTypes.length > 0) {
        return { category: 'Other Examination', examTypes: otherTypes };
    }

    if (/\bcsdex\b|cs\s+digital\s+exam/i.test(t)) {
        return { category: 'CS Digital Exam (CSDEx)', examTypes: [] };
    }
    if (/\bcomex\b|computer(?:-based)?\s+(?:service\s+)?examination/i.test(t)) {
        return { category: 'Computer Examination', examTypes: [] };
    }
    if (/\bnon[\s-]*cse\b/i.test(t)) {
        return { category: 'Non-CSE Exam', examTypes: [] };
    }

    // Pen and Paper Test (CSE-PPT)
    if (/\bcse[\s-]*ppt\b|pen\s+and\s+paper\s+test|career\s+service\s+examination/i.test(t)) {
        const hasProf = /\bprofessional\b/i.test(lower);
        const hasSub = /\bsub[\s-]*professional\b/i.test(lower);
        const examTypes = [];
        if (hasProf) examTypes.push('CSE Professional');
        if (hasSub) examTypes.push('CSE SubProfessional');
        if (examTypes.length === 0) {
            examTypes.push('CSE Professional', 'CSE SubProfessional');
        }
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
    for (const [re, label] of map) {
        if (re.test(t)) found.add(label);
    }
    return [...found];
}

export function classifyAdvisory({ url, title = '', heading = '', toLine = '', subjectLine = '', publishedDate = '', bodyText = '', fullDocumentUrl = '' }) {
    const clean = (s) => String(s || '').replace(/\s+/g, ' ').trim();
    const body = clean(bodyText);
    const header = clean(`${heading} ${title} ${toLine} ${subjectLine}`);
    const combined = `${header} ${body}`;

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

    // Check strong positive confirmation FIRST ("List of Passers ... have been posted")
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

    const isPasserRelease = Boolean(
        hasPasserListPhrase &&
        hasPostedVerb &&
        !isNegativeStatus &&
        !isAnnouncementDoc &&
        !hardRejectReason
    );

    // Prefer exam date from TO line or the "List of Passers ... for the <DATE>" sentence
    const passersSentenceMatch = body.match(/list\s+of\s+passers[^.]{0,220}?\b(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+20\d{2})\b/i);
    const dateInfo =
        normalizeDate(passersSentenceMatch?.[1]) ||
        normalizeDate(toLine) ||
        normalizeDate(title) ||
        normalizeDate(heading) ||
        null;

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
        advisoryTitle: clean(title || heading),
        publishedDate: clean(publishedDate),
        toLine: clean(toLine),
        subjectLine: clean(subjectLine),
        examDate: dateInfo?.examDate || '',
        year: dateInfo?.year || '',
        category,
        examTypes,
        regionsHint,
        fullDocumentUrl: clean(fullDocumentUrl),
        checkedAt: new Date().toISOString(),
        scraperInput: isPasserRelease && dateInfo?.examDate && category
            ? {
                mode: 'scrape',
                category,
                year: dateInfo.year,
                examDate: dateInfo.examDate,
                examTypes,
                regions: ['all'],
            }
            : null,
        excerpt: body.slice(0, 600),
    };
}

// Run standalone only when executed directly (allows unit testing classifyAdvisory).
if (import.meta.url === `file://${process.argv[1]}`) {
    await Actor.init();

    const input = (await Actor.getInput()) ?? {};
    const {
        advisoryUrl = '',
        useProxy = true,
        proxyGroups = [],
        proxyCountry = '',
        blockAssets = true,
        maxRetries = 3,
        saveScreenshot = false,
    } = input;

    if (!advisoryUrl || !/^https:\/\/(?:www\.)?csc\.gov\.ph\//i.test(advisoryUrl)) {
        const errResult = {
            isPasserRelease: false,
            action: 'sleep',
            reason: 'invalid_or_missing_csc_advisory_url',
            advisoryUrl,
            checkedAt: new Date().toISOString(),
        };
        await Actor.setValue('OUTPUT', errResult);
        await Actor.pushData(errResult);
        log.error('advisoryUrl must start with https://www.csc.gov.ph/ or https://csc.gov.ph/');
        await Actor.exit({ exitCode: 1 });
    }

    let proxyConfiguration;
    if (useProxy) {
        const proxyOpts = {};
        if (Array.isArray(proxyGroups) && proxyGroups.length > 0) {
            proxyOpts.groups = proxyGroups;
        }
        if (proxyCountry && proxyCountry.trim()) {
            proxyOpts.countryCode = proxyCountry.trim().toUpperCase();
        }
        proxyConfiguration = await Actor.createProxyConfiguration(proxyOpts);
    }

    const bakedFirefox = process.env.APIFY_DEFAULT_BROWSER_PATH;
    const launchOptions = {
        headless: false,
        ...(bakedFirefox && fs.existsSync(bakedFirefox) ? { executablePath: bakedFirefox } : {}),
    };

    let finalResult = null;

    const crawler = new PlaywrightCrawler({
        proxyConfiguration,
        useSessionPool: true,
        persistCookiesPerSession: true,
        sessionPoolOptions: { maxPoolSize: 5 },
        maxRequestRetries: maxRetries,
        maxConcurrency: 1,
        requestHandlerTimeoutSecs: 60,
        navigationTimeoutSecs: 45,
        browserPoolOptions: {
            useFingerprints: true,
            fingerprintOptions: {
                fingerprintGeneratorOptions: { browsers: ['firefox'], operatingSystems: ['linux', 'windows'] },
            },
        },
        launchContext: {
            launcher: firefox,
            launchOptions,
        },
        preNavigationHooks: [
            async ({ page }) => {
                if (blockAssets) {
                    await page.route('**/*', (route) => {
                        const type = route.request().resourceType();
                        const reqUrl = route.request().url();
                        if (['image', 'font', 'media', 'stylesheet'].includes(type)) {
                            return route.abort();
                        }
                        if (/google-analytics|googletagmanager|doubleclick|facebook\.net|cloudflareinsights/i.test(reqUrl)) {
                            return route.abort();
                        }
                        return route.continue();
                    });
                }
            },
        ],
        async requestHandler({ request, response, page, session }) {
            const status = response ? response.status() : 0;
            const title = await page.title().catch(() => '');
            const htmlPreview = await page.content().catch(() => '');

            if (isCloudflareBlock(status, title, htmlPreview)) {
                session?.retire();
                throw new Error(`Blocked by Cloudflare WAF (HTTP ${status}) on ${request.url}`);
            }

            await page.waitForLoadState('domcontentloaded', { timeout: 15000 }).catch(() => {});

            if (saveScreenshot) {
                const png = await page.screenshot({ fullPage: true }).catch(() => null);
                if (png) {
                    await Actor.setValue('ADVISORY_SCREENSHOT', png, { contentType: 'image/png' });
                }
            }

            const extracted = await page.evaluate(() => {
                const pick = (sel) => document.querySelector(sel)?.innerText?.replace(/\s+/g, ' ').trim() || '';
                const heading = pick('h1') || pick('h2') || pick('.page-header') || '';
                const mainEl = document.querySelector('article, .item-page, main, #content, .com-content-article') || document.body;
                const bodyText = (mainEl?.innerText || '').replace(/\s+/g, ' ').trim();

                let toLine = '';
                let subjectLine = '';
                for (const row of mainEl.querySelectorAll('tr')) {
                    const cells = Array.from(row.querySelectorAll('th, td')).map((c) => c.innerText.replace(/\s+/g, ' ').trim());
                    if (cells.length >= 2) {
                        const key = cells[0].replace(/[:\s]+$/g, '').toUpperCase();
                        if (key === 'TO') toLine = cells[1];
                        if (key === 'SUBJECT') subjectLine = cells[1];
                    }
                }

                const pubMatch = bodyText.match(/Published:\s*([0-9]{1,2}\s+[A-Za-z]+\s+20\d{2})/i);
                const publishedDate = pubMatch ? pubMatch[1] : '';

                let fullDocumentUrl = '';
                for (const a of mainEl.querySelectorAll('a[href]')) {
                    const txt = (a.innerText || '').toLowerCase();
                    const href = a.href || '';
                    if (txt.includes('view full document') || /\.pdf(\?|$)/i.test(href)) {
                        fullDocumentUrl = href;
                        break;
                    }
                }

                return {
                    title: document.title || '',
                    heading,
                    toLine,
                    subjectLine,
                    publishedDate,
                    bodyText,
                    fullDocumentUrl,
                };
            });

            finalResult = classifyAdvisory({ url: request.loadedUrl || request.url, ...extracted });
            await Actor.setValue('OUTPUT', finalResult);
            await Actor.pushData(finalResult);
            log.info(`Verdict: isPasserRelease=${finalResult.isPasserRelease} action=${finalResult.action} reason=${finalResult.reason} examDate=${finalResult.examDate || '-'}`);
        },
        async failedRequestHandler({ request, error }) {
            finalResult = {
                isPasserRelease: false,
                action: 'sleep',
                reason: 'fetch_failed',
                error: error?.message || String(error),
                advisoryUrl: request.url,
                checkedAt: new Date().toISOString(),
            };
            await Actor.setValue('OUTPUT', finalResult);
            await Actor.pushData(finalResult);
            log.error(`Failed after retries: ${request.url} -> ${finalResult.error}`);
        },
    });

    await crawler.run([advisoryUrl]);
    await Actor.exit();
}
