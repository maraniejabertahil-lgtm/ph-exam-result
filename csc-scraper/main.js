import fs from 'node:fs';
import { Actor, log } from 'apify';
import { PlaywrightCrawler } from 'crawlee';
import { firefox } from 'playwright';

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

async function openSidebarIfCollapsed(page) {
    // Check if the sidebar text is already visible; if not, click common navbar toggle buttons.
    const visible = await page.locator('text="Pen and Paper Test"').first().isVisible().catch(() => false);
    if (visible) return;
    const toggleSelectors = [
        'button.navbar-toggler',
        '[data-toggle="collapse"]',
        '[data-bs-toggle="collapse"]',
        'header button',
        'nav button',
        '.sidebar-toggle',
        '.navbar button',
        'a.nav-link:has(i)',
        'button:has(svg)',
    ];
    for (const sel of toggleSelectors) {
        const el = page.locator(sel).first();
        if (await el.isVisible().catch(() => false)) {
            await el.click({ timeout: 4000 }).catch(() => {});
            await page.waitForTimeout(400);
            if (await page.locator('text="Pen and Paper Test"').first().isVisible().catch(() => false)) {
                return;
            }
        }
    }
}

async function navigateToCategoryPage(page, category, year, subMenu) {
    await openSidebarIfCollapsed(page);

    const catLocator = page.getByText(category, { exact: false }).first();
    if (!(await catLocator.isVisible().catch(() => false))) {
        await openSidebarIfCollapsed(page);
    }
    await catLocator.waitFor({ state: 'visible', timeout: 15000 });
    await catLocator.click();
    await page.waitForTimeout(500);

    const targetChild = subMenu || (category === 'Pen and Paper Test' || category === 'Computer Examination' ? year : '');
    if (targetChild) {
        const child = page.locator('a, li, button').filter({ hasText: new RegExp(`^\\s*>?\\s*${targetChild.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\s*$`, 'i') }).first();
        const childFallback = page.getByText(targetChild, { exact: true }).first();
        const clickable = (await child.count()) > 0 ? child : childFallback;
        await clickable.waitFor({ state: 'visible', timeout: 10000 });
        await Promise.all([
            page.waitForLoadState('domcontentloaded', { timeout: 20000 }).catch(() => {}),
            clickable.click(),
        ]);
        await page.waitForTimeout(700);
    } else {
        await page.waitForLoadState('domcontentloaded', { timeout: 15000 }).catch(() => {});
        await page.waitForTimeout(500);
    }
}

// Inspects all <select> dropdowns and locates Date / Type / Region dynamically (no brittle hardcoded IDs).
async function inspectFilterForm(page) {
    return page.evaluate(() => {
        const clean = (s) => (s || '').replace(/\s+/g, ' ').trim();
        const labelFor = (el) => {
            if (el.id) {
                const l = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
                if (l) return clean(l.innerText);
            }
            const row = el.closest('.form-group, .row, tr, td, div')?.parentElement || el.parentElement;
            const prevLabel = el.parentElement?.previousElementSibling?.innerText;
            const l2 = el.closest('.form-group, .mb-3, .row')?.querySelector('label')?.innerText;
            return clean(l2 || prevLabel || row?.innerText?.slice(0, 80) || '');
        };

        const selects = Array.from(document.querySelectorAll('select')).map((sel, idx) => ({
            index: idx,
            id: sel.id || '',
            name: sel.name || '',
            label: labelFor(sel),
            options: Array.from(sel.options).map((o) => ({
                value: o.value,
                text: clean(o.textContent),
            })),
        }));

        const forms = Array.from(document.querySelectorAll('form')).map((f, idx) => ({
            index: idx,
            id: f.id || '',
            action: f.getAttribute('action') || '',
            method: (f.getAttribute('method') || 'GET').toUpperCase(),
        }));

        const buttons = Array.from(document.querySelectorAll('button, input[type="submit"]')).map((b) => ({
            tag: b.tagName,
            type: b.type || '',
            text: clean(b.innerText || b.value || ''),
            id: b.id || '',
            name: b.name || '',
        })).filter((b) => b.text);

        const sidebarLinks = Array.from(document.querySelectorAll('a[href]')).map((a) => ({
            text: clean(a.innerText),
            href: a.getAttribute('href') || '',
        })).filter((a) => a.text && a.href && !a.href.startsWith('#')).slice(0, 80);

        const tables = Array.from(document.querySelectorAll('table')).map((t, idx) => {
            let dtInfo = null;
            try {
                const jq = window.jQuery || window.$;
                if (jq && jq.fn && jq.fn.DataTable && jq.fn.DataTable.isDataTable(t)) {
                    const dt = jq(t).DataTable();
                    const settings = dt.settings()[0];
                    dtInfo = {
                        serverSide: Boolean(settings?.oFeatures?.bServerSide),
                        ajax: settings?.ajax || null,
                        totalRecords: dt.rows().count(),
                    };
                }
            } catch {}
            return {
                index: idx,
                id: t.id || '',
                headers: Array.from(t.querySelectorAll('thead th')).map((th) => clean(th.innerText)),
                dtInfo,
            };
        });

        return { url: location.href, forms, selects, buttons, sidebarLinks, tables };
    });
}

function classifySelects(selects) {
    // Filter out DataTables "Show entries" select (options 10, 25, 50, 100)
    const isLengthSelect = (s) => {
        const vals = s.options.map((o) => o.text).join(',');
        return /10.*25.*50.*100/.test(vals);
    };
    const candidates = selects.filter((s) => !isLengthSelect(s));

    const matchBy = (re) => candidates.find((s) => re.test(`${s.label} ${s.name} ${s.id}`));
    let dateSel = matchBy(/date\s*of\s*exam|exam\s*date|\bdate\b/i);
    let typeSel = matchBy(/type\s*of\s*exam|exam\s*type|\btype\b/i);
    let regionSel = matchBy(/\bregion\b/i);

    // Fallback by option values if labels were wrapped oddly
    if (!regionSel) {
        regionSel = candidates.find((s) => s.options.some((o) => /^region\s*1$/i.test(o.text) || /^ncr$/i.test(o.text)));
    }
    if (!dateSel) {
        dateSel = candidates.find((s) => s.options.some((o) => /^\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+20\d{2}$/i.test(o.text)));
    }
    if (!typeSel) {
        typeSel = candidates.find((s) => s !== regionSel && s !== dateSel);
    }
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
            const hasTable = document.querySelectorAll('table tbody tr').length > 0;
            const isEmpty = /no\s+data\s+available|no\s+matching\s+records|0\s+entries/i.test(body);
            return { headers, hasTable, isEmpty };
        }).catch(() => ({ headers: [], hasTable: false, isEmpty: false }));

        for (const h of snap.headers) {
            const parts = h.split('•').map((p) => normText(p));
            if (parts.length >= 3) {
                const typeOk = parts[0].toLowerCase() === targetType || parts[0].toLowerCase().includes(targetType);
                const dateOk = normDateKey(parts[1]) === targetDateKey;
                const regOk = parts[2].toLowerCase() === targetRegion;
                if (typeOk && dateOk && regOk && (snap.hasTable || snap.isEmpty)) {
                    return { matched: true, subtitle: h, isEmpty: snap.isEmpty };
                }
            }
        }
        await page.waitForTimeout(350);
    }
    return { matched: false, subtitle: '', isEmpty: false };
}

async function extractPassersFromTable(page) {
    // Parse official total count Z from DataTables info: "Showing 1 to 10 of 2,364 entries"
    const parseTotalInfo = () => page.evaluate(() => {
        const infoEl = document.querySelector('.dataTables_info, [id$="_info"], div[role="status"]');
        const txt = (infoEl?.textContent || '').replace(/\s+/g, ' ').trim();
        const m = txt.match(/of\s+([\d,]+)\s+entr/i);
        const expectedTotal = m ? Number(m[1].replace(/,/g, '')) : null;
        const isEmpty = /no\s+data\s+available|no\s+matching\s+records|showing\s+0\s+to\s+0\s+of\s+0/i.test(
            `${txt} ${(document.querySelector('table tbody')?.innerText || '')}`
        );
        return { infoText: txt, expectedTotal, isEmpty };
    });

    const info = await parseTotalInfo();
    if (info.isEmpty || info.expectedTotal === 0) {
        return { names: [], expectedTotal: 0, method: 'empty_table', infoText: info.infoText };
    }

    // Tier 1: Fast path — read ALL rows directly from client-side DataTables memory (zero pagination clicks!)
    const fastData = await page.evaluate(() => {
        try {
            const jq = window.jQuery || window.$;
            if (!jq || !jq.fn || !jq.fn.DataTable) return null;
            const tables = Array.from(document.querySelectorAll('table')).filter((t) => jq.fn.DataTable.isDataTable(t));
            if (tables.length === 0) return null;
            // Pick the passers table (largest row count or has "Full Name" header)
            let best = null;
            for (const t of tables) {
                const hdr = (t.querySelector('thead')?.innerText || '').toLowerCase();
                if (!hdr.includes('full name') && !hdr.includes('name')) continue;
                const dt = jq(t).DataTable();
                const settings = dt.settings()[0];
                const isServerSide = Boolean(settings?.oFeatures?.bServerSide);
                const rows = dt.rows({ search: 'none' }).data().toArray();
                const names = rows.map((r) => {
                    const cell = Array.isArray(r) ? r[0] : (r?.full_name || r?.fullname || r?.name || r?.['Full Name'] || '');
                    const div = document.createElement('div');
                    div.innerHTML = String(cell ?? '');
                    return (div.textContent || '').replace(/\s+/g, ' ').trim();
                }).filter(Boolean);
                best = { isServerSide, names, count: names.length };
            }
            return best;
        } catch {
            return null;
        }
    });

    if (
        fastData &&
        !fastData.isServerSide &&
        fastData.count > 0 &&
        (info.expectedTotal === null || fastData.count === info.expectedTotal)
    ) {
        return {
            names: fastData.names,
            expectedTotal: info.expectedTotal ?? fastData.count,
            method: 'datatables_memory',
            infoText: info.infoText,
        };
    }

    // Tier 2: Guaranteed UI fallback — switch "Show entries" to 100 and click Next until disabled.
    const lengthSel = page.locator('select[name$="_length"], .dataTables_length select').first();
    if (await lengthSel.isVisible().catch(() => false)) {
        const has100 = await lengthSel.locator('option[value="100"], option:has-text("100")').count();
        if (has100 > 0) {
            await lengthSel.selectOption('100').catch(() => {});
            await page.waitForTimeout(500);
        }
    }

    const collected = [];
    const seenPageSigs = new Set();
    const maxPages = Math.min(500, Math.max(5, Math.ceil((info.expectedTotal || 5000) / 100) + 5));

    for (let p = 0; p < maxPages; p++) {
        const pageRows = await page.evaluate(() => {
            const table = Array.from(document.querySelectorAll('table')).find((t) =>
                (t.querySelector('thead')?.innerText || '').toLowerCase().includes('full name')
            ) || document.querySelector('table');
            if (!table) return [];
            return Array.from(table.querySelectorAll('tbody tr'))
                .map((tr) => (tr.querySelector('td:first-child')?.innerText || '').replace(/\s+/g, ' ').trim())
                .filter((t) => t && !/no\s+data\s+available|no\s+matching\s+records/i.test(t));
        });

        const sig = pageRows.slice(0, 3).join('|') + '#' + pageRows.length;
        if (p > 0 && seenPageSigs.has(sig)) break;
        seenPageSigs.add(sig);
        collected.push(...pageRows);

        const nextBtn = page.locator('.paginate_button.next, li.next, button.next, a[id$="_next"]').first();
        if (!(await nextBtn.isVisible().catch(() => false))) break;
        const isDisabled = await nextBtn.evaluate((el) => {
            const cls = `${el.className || ''} ${el.parentElement?.className || ''}`.toLowerCase();
            return cls.includes('disabled') || el.hasAttribute('disabled') || el.getAttribute('aria-disabled') === 'true';
        });
        if (isDisabled) break;

        const prevFirst = pageRows[0] || '';
        await nextBtn.click();
        await page.waitForFunction(
            (old) => {
                const table = Array.from(document.querySelectorAll('table')).find((t) =>
                    (t.querySelector('thead')?.innerText || '').toLowerCase().includes('full name')
                ) || document.querySelector('table');
                const cur = (table?.querySelector('tbody tr td:first-child')?.innerText || '').replace(/\s+/g, ' ').trim();
                return cur && cur !== old;
            },
            prevFirst,
            { timeout: 10000 }
        ).catch(() => {});
        await page.waitForTimeout(200);
    }

    const finalInfo = await parseTotalInfo();
    return {
        names: collected,
        expectedTotal: finalInfo.expectedTotal ?? info.expectedTotal ?? collected.length,
        method: 'show_100_pagination',
        infoText: finalInfo.infoText || info.infoText,
    };
}

await Actor.init();

const input = (await Actor.getInput()) ?? {};
const {
    portalUrl = 'https://exam.csc.gov.ph/',
    mode = 'recon',
    category = 'Pen and Paper Test',
    year = '2026',
    subMenu = '',
    examDate = '',
    examTypes = [],
    regions = ['Region 1'],
    useProxy = true,
    proxyGroups = [],
    proxyCountry = '',
    blockAssets = true,
    delayMs = 600,
    maxRetries = 3,
    saveScreenshot = false,
} = input;

let proxyConfiguration;
if (useProxy) {
    const proxyOpts = {};
    if (Array.isArray(proxyGroups) && proxyGroups.length > 0) proxyOpts.groups = proxyGroups;
    if (proxyCountry && proxyCountry.trim()) proxyOpts.countryCode = proxyCountry.trim().toUpperCase();
    proxyConfiguration = await Actor.createProxyConfiguration(proxyOpts);
}

const bakedFirefox = process.env.APIFY_DEFAULT_BROWSER_PATH;
const launchOptions = {
    headless: false,
    ...(bakedFirefox && fs.existsSync(bakedFirefox) ? { executablePath: bakedFirefox } : {}),
};

const interceptedXhr = [];

const crawler = new PlaywrightCrawler({
    proxyConfiguration,
    useSessionPool: true,
    persistCookiesPerSession: true,
    sessionPoolOptions: { maxPoolSize: 5 },
    maxRequestRetries: maxRetries,
    maxConcurrency: 1,
    requestHandlerTimeoutSecs: 600,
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
                    if (['image', 'font', 'media', 'stylesheet'].includes(type)) return route.abort();
                    if (/google-analytics|googletagmanager|doubleclick|facebook\.net|cloudflareinsights/i.test(reqUrl)) return route.abort();
                    return route.continue();
                });
            }
            page.on('response', (res) => {
                const rt = res.request().resourceType();
                const ct = res.headers()['content-type'] || '';
                if ((rt === 'xhr' || rt === 'fetch' || ct.includes('json')) && interceptedXhr.length < 40) {
                    interceptedXhr.push({
                        method: res.request().method(),
                        url: res.url(),
                        status: res.status(),
                        contentType: ct,
                    });
                }
            });
        },
    ],
    async requestHandler({ request, response, page, session }) {
        const status = response ? response.status() : 0;
        const pageTitle = await page.title().catch(() => '');
        const htmlPreview = await page.content().catch(() => '');

        if (isCloudflareBlock(status, pageTitle, htmlPreview)) {
            session?.retire();
            throw new Error(`Blocked by Cloudflare WAF (HTTP ${status}) on ${request.url}`);
        }

        await page.waitForLoadState('domcontentloaded', { timeout: 15000 }).catch(() => {});
        await page.waitForTimeout(800);

        if (mode === 'recon') {
            log.info(`RECON mode: inspecting ${category} / ${subMenu || year || '-'}`);
            const homeMeta = await inspectFilterForm(page);
            await navigateToCategoryPage(page, category, year, subMenu).catch((e) => {
                log.warning(`Sidebar navigation warning: ${e.message}`);
            });
            const categoryMeta = await inspectFilterForm(page);
            if (saveScreenshot) {
                const png = await page.screenshot({ fullPage: true }).catch(() => null);
                if (png) await Actor.setValue('RECON_SCREENSHOT', png, { contentType: 'image/png' });
            }
            const reconOutput = {
                mode: 'recon',
                status: 'ok',
                httpStatus: status,
                title: pageTitle,
                homeMeta,
                categoryMeta,
                interceptedXhr,
                checkedAt: new Date().toISOString(),
            };
            await Actor.setValue('RECON', reconOutput);
            await Actor.setValue('OUTPUT', reconOutput);
            await Actor.pushData({
                mode: 'recon',
                status: 'ok',
                httpStatus: status,
                categoryUrl: categoryMeta.url,
                selectsFound: categoryMeta.selects.map((s) => ({ id: s.id, name: s.name, label: s.label, optionCount: s.options.length, sampleOptions: s.options.slice(0, 6).map((o) => o.text) })),
                tablesFound: categoryMeta.tables,
                xhrCount: interceptedXhr.length,
            });
            log.info('RECON complete. Check Key-Value Store key "RECON" for full details.');
            return;
        }

        // === SCRAPE MODE ===
        if (!examDate) {
            throw new Error('mode="scrape" requires examDate (e.g. "09 August 2026").');
        }

        // For "Other Examination", each subtype (FOE, POE, BCLTE, CSE-FSO, MISE) has its own sidebar page.
        const navTargets = (category === 'Other Examination' && !subMenu && Array.isArray(examTypes) && examTypes.length > 0)
            ? examTypes.map((t) => ({ sub: t, onlyTypes: [t] }))
            : [{ sub: subMenu || '', onlyTypes: Array.isArray(examTypes) ? examTypes : [] }];

        const regionSummaries = [];
        let grandTotal = 0;
        let lastMatchedDate = examDate;
        const missingDates = [];

        for (const nav of navTargets) {
            await navigateToCategoryPage(page, category, year, nav.sub);

            const formMeta = await inspectFilterForm(page);
            const { dateSel, typeSel, regionSel } = classifySelects(formMeta.selects);
            if (!dateSel || !typeSel || !regionSel) {
                throw new Error(`Could not locate all 3 filter dropdowns for ${category}/${nav.sub || year || '-'}. Found selects: ${JSON.stringify(formMeta.selects.map((s) => s.label || s.name || s.id))}`);
            }

            const dateOption = dateSel.options.find((o) => o.value && normDateKey(o.text) === normDateKey(examDate));
            if (!dateOption) {
                const avail = dateSel.options.filter((o) => o.value).map((o) => o.text);
                missingDates.push({ subMenu: nav.sub, availableDates: avail });
                log.warning(`Date "${examDate}" not yet in dropdown for ${category}/${nav.sub || year || '-'}. Available: ${avail.join(', ')}`);
                continue;
            }
            lastMatchedDate = dateOption.text;

            const availableTypes = typeSel.options.filter((o) => o.value && !/^select$/i.test(o.text));
            const availableRegions = regionSel.options.filter((o) => o.value && !/^select$/i.test(o.text));

            const targetTypes = nav.onlyTypes.length > 0
                ? availableTypes.filter((o) => nav.onlyTypes.some((want) => normText(want).toLowerCase() === normText(o.text).toLowerCase()))
                : availableTypes;

            const wantAllRegions = !Array.isArray(regions) || regions.length === 0 || regions.some((r) => String(r).toLowerCase() === 'all');
            const targetRegions = wantAllRegions
                ? availableRegions
                : availableRegions.filter((o) => regions.some((want) => normText(want).toLowerCase() === normText(o.text).toLowerCase()));

            if (targetTypes.length === 0) throw new Error(`No matching examType in dropdown for ${nav.sub || category}: ${JSON.stringify(availableTypes.map((o) => o.text))}`);
            if (targetRegions.length === 0) throw new Error(`No matching region in dropdown: ${JSON.stringify(availableRegions.map((o) => o.text))}`);

            for (const tOpt of targetTypes) {
            for (const rOpt of targetRegions) {
                log.info(`Searching: ${tOpt.text} | ${dateOption.text} | ${rOpt.text}`);

                const curMeta = await inspectFilterForm(page);
                const cur = classifySelects(curMeta.selects);
                const dCss = cssForSelect(cur.dateSel);
                const tCss = cssForSelect(cur.typeSel);
                const rCss = cssForSelect(cur.regionSel);

                // Leave Surname blank so portal returns 100% of passers.
                const surnameInput = page.locator('input[placeholder*="Surname" i], input[name*="surname" i], input[id*="surname" i]').first();
                if (await surnameInput.isVisible().catch(() => false)) {
                    await surnameInput.fill('');
                }

                await page.locator(dCss).selectOption({ value: dateOption.value });
                await page.locator(tCss).selectOption({ value: tOpt.value });
                await page.locator(rCss).selectOption({ value: rOpt.value });

                const searchBtn = page.getByRole('button', { name: /search/i }).first();
                await Promise.all([
                    page.waitForLoadState('domcontentloaded', { timeout: 25000 }).catch(() => {}),
                    searchBtn.click(),
                ]);

                const headerCheck = await waitForResultHeader(page, tOpt.text, dateOption.text, rOpt.text, 25000);
                if (!headerCheck.matched) {
                    const postTitle = await page.title().catch(() => '');
                    const postHtml = await page.content().catch(() => '');
                    if (isCloudflareBlock(0, postTitle, postHtml)) {
                        throw new Error(`Cloudflare block encountered during search (${tOpt.text} / ${rOpt.text})`);
                    }
                    regionSummaries.push({
                        examType: tOpt.text,
                        examDate: dateOption.text,
                        region: rOpt.text,
                        status: 'subtitle_mismatch',
                        expectedTotal: null,
                        collected: 0,
                        countMatch: false,
                    });
                    log.warning(`Result subtitle did not match ${tOpt.text} • ${dateOption.text} • ${rOpt.text}; skipped to avoid stale data.`);
                    continue;
                }

                const extracted = await extractPassersFromTable(page);
                const countMatch = extracted.names.length === extracted.expectedTotal;
                grandTotal += extracted.names.length;

                regionSummaries.push({
                    examType: tOpt.text,
                    examDate: dateOption.text,
                    region: rOpt.text,
                    status: 'ok',
                    subtitle: headerCheck.subtitle,
                    method: extracted.method,
                    expectedTotal: extracted.expectedTotal,
                    collected: extracted.names.length,
                    countMatch,
                });

                log.info(`  -> ${extracted.names.length}/${extracted.expectedTotal} (${extracted.method}, match=${countMatch})`);

                // Push rows in clean chunks of 500 to keep memory light
                const chunk = 500;
                for (let i = 0; i < extracted.names.length; i += chunk) {
                    const batch = extracted.names.slice(i, i + chunk).map((fullName) => ({
                        category,
                        year,
                        examDate: dateOption.text,
                        examType: tOpt.text,
                        region: rOpt.text,
                        fullName,
                    }));
                    await Actor.pushData(batch);
                }

                if (saveScreenshot && regionSummaries.length === 1) {
                    const png = await page.screenshot({ fullPage: false }).catch(() => null);
                    if (png) await Actor.setValue('SAMPLE_RESULT_SCREENSHOT', png, { contentType: 'image/png' });
                }

                if (delayMs > 0) await page.waitForTimeout(delayMs);
            }
        }
        }

        if (regionSummaries.length === 0 && missingDates.length > 0) {
            const out = {
                mode: 'scrape',
                status: 'date_not_yet_available',
                category,
                year,
                requestedExamDate: examDate,
                missingDates,
                checkedAt: new Date().toISOString(),
            };
            await Actor.setValue('SUMMARY', out);
            await Actor.setValue('OUTPUT', out);
            await Actor.pushData(out);
            return;
        }

        const summary = {
            mode: 'scrape',
            status: missingDates.length === 0 && regionSummaries.every((s) => s.countMatch) ? 'ok' : 'partial_or_mismatch',
            category,
            year,
            examDate: lastMatchedDate,
            totalPassersCollected: grandTotal,
            regionsProcessed: regionSummaries.length,
            missingDates,
            regionSummaries,
            interceptedXhr,
            completedAt: new Date().toISOString(),
        };
        await Actor.setValue('SUMMARY', summary);
        await Actor.setValue('OUTPUT', summary);
        log.info(`DONE: collected ${grandTotal} passer(s) across ${regionSummaries.length} search(es). status=${summary.status}`);
    },
    async failedRequestHandler({ request, error }) {
        const errOut = {
            mode,
            status: 'failed',
            url: request.url,
            error: error?.message || String(error),
            checkedAt: new Date().toISOString(),
        };
        await Actor.setValue('OUTPUT', errOut);
        await Actor.pushData(errOut);
        log.error(`Run failed: ${errOut.error}`);
    },
});

await crawler.run([portalUrl]);
await Actor.exit();
