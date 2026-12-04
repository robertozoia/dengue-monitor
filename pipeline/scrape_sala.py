"""Scrape current-year district data from the CDC-MINSA Shiny "Sala situacional".

The open-data CSV stops at the last closed year, so the current year comes from
https://app7.dge.gob.pe/maps2/shiny_metaxenicas_web/ (weekly, no API).

For each province of Lima and Callao we download the app's own Excel exports:
  tbl06a  cases by year and district (2021-current)
  tbl06b  cases, population, incidence and deaths by district (current year)
  tbl06c  cases by diagnosis type and clinical form by district (current year)
and, for every district with cases since 2021, the weekly confirmed/probable
series from the "Tendencia semanal" chart (read from the ECharts instance).

Everything lands in data/sala/<cutoff-date>/. A cutoff already scraped is skipped
unless --force is given. Usage: python -m pipeline.scrape_sala [--force] [--headful]
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone

import openpyxl
from playwright.async_api import Page, async_playwright
from playwright.async_api import TimeoutError as PlaywrightTimeout

from .config import SALA, SALA_URL

DEPARTMENTS = ["LIMA", "CALLAO"]
TABLES = {
    "Tabla: Casos según años": "tbl06a",
    "Tabla: Casos y defunciones": "tbl06b",
    "Tabla: Casos según diagnóstico": "tbl06c",
}
PAUSE_MS = 800  # politeness delay between interactions


async def idle(page: Page, ms: int = PAUSE_MS) -> None:
    await page.wait_for_timeout(400)
    await page.wait_for_function(
        "() => !document.documentElement.classList.contains('shiny-busy')", timeout=180_000
    )
    await page.wait_for_timeout(ms)


async def options(page: Page, sel_id: str) -> list[str]:
    return await page.evaluate(
        f"Object.keys($('#{sel_id}')[0].selectize.options).filter(k => k !== '0' && k !== '1')"
    )


async def select(page: Page, sel_id: str, value: str, next_id: str | None = None,
                 attempts: int = 4) -> None:
    """Set a selectize input. If it feeds another dropdown, wait for that one to be
    repopulated; Shiny occasionally drops an input change, so retry."""
    before = await page.evaluate(f"JSON.stringify(Object.keys($('#{next_id}')[0].selectize.options))") if next_id else None
    for attempt in range(attempts):
        if attempt:
            # Nudge: clear then re-set so Shiny sees a fresh change event.
            await page.evaluate(f"$('#{sel_id}')[0].selectize.clear(true)")
            await page.wait_for_timeout(1000)
        await page.evaluate(f"$('#{sel_id}')[0].selectize.setValue({json.dumps(value)})")
        if not next_id:
            break
        try:
            # Wait for the dependent dropdown to be *repopulated*: checking only that
            # it has options passes on the previous province's stale list.
            await page.wait_for_function(
                """([id, before]) => { const k = Object.keys($('#' + id)[0].selectize.options);
                                       return k.length >= 2 && JSON.stringify(k) !== before; }""",
                arg=[next_id, before],
                timeout=30_000,
            )
            break
        except PlaywrightTimeout:
            print(f"    retry {sel_id}={value} ({attempt + 1})")
    else:
        raise RuntimeError(f"{next_id} never populated after selecting {sel_id}={value}")
    await idle(page)


async def wait_ready(page: Page) -> None:
    """Wait for the initial render: KPI filled and first chart drawn."""
    await page.wait_for_function(
        """() => { const k = document.getElementById('ten-kpi01-kpi01');
                   const el = document.getElementById('ten-fig01-echart');
                   const i = el && window.echarts && echarts.getInstanceByDom(el);
                   return k && k.innerText.trim() && i && (i.getOption().series || []).length > 0; }""",
        timeout=180_000,
    )
    await idle(page, 3000)


async def procesar(page: Page, expected_title: str, attempts: int = 3) -> None:
    """Click Procesar and wait until the KPI header names the selected place."""
    for attempt in range(attempts):
        await page.get_by_role("button", name="Procesar").first.click()
        try:
            await page.wait_for_function(
                """exp => { const t = document.getElementById('ten-kpi01-title');
                            return t && t.innerText.split('\\n').some(l => l.trim().toUpperCase() === exp); }""",
                arg=expected_title.upper(),
                timeout=60_000,
            )
            break
        except PlaywrightTimeout:
            print(f"    retry Procesar for {expected_title} ({attempt + 1})")
    else:
        raise RuntimeError(f"Sala never showed {expected_title}")
    await idle(page, 1500)


async def cutoff_info(page: Page) -> dict:
    text = await page.inner_text("body")
    corte = re.search(r"Fecha de corte:\s*\*?\s*(\d{2})-(\d{2})-(\d{4})\s*\(SE\s*(\d+)\)", text)
    act = re.search(r"Fecha de actualizaci[oó]n:\s*(\d{2})-(\d{2})-(\d{4})", text)
    if not corte:
        raise RuntimeError("Could not read 'Fecha de corte' from the Sala page (layout changed?)")
    d, m, y, se = corte.groups()
    info = {"cutoff": f"{y}-{m}-{d}", "year": int(y), "week": int(se)}
    if act:
        d2, m2, y2 = act.groups()
        info["updated"] = f"{y2}-{m2}-{d2}"
    return info


async def download_tables(page: Page, outdir, stem: str) -> list[str]:
    await page.locator('a[data-value="Tablas"]').first.click()
    await idle(page)
    saved = []
    for tab, tbl in TABLES.items():
        await page.locator(f'a[data-value="{tab}"]').first.click()
        await idle(page)
        path = outdir / f"{stem}__{tbl}.xlsx"
        for attempt in range(3):
            try:
                async with page.expect_download(timeout=60_000) as dl:
                    await page.locator(f"#ten-{tbl}-download").click()
                await (await dl.value).save_as(path)
                break
            except Exception as e:  # Shiny sometimes cancels a download mid-render
                if attempt == 2:
                    raise
                print(f"    retry download {stem} {tbl}: {str(e)[:60]}")
                await idle(page, 3000)
        saved.append(path.name)
    await page.locator('a[data-value="Tendencias"]').first.click()
    await idle(page)
    return saved


async def weekly_series(page: Page, expected: str) -> dict:
    """Read confirmed/probable weekly series from the 'Tendencia semanal' chart."""
    await page.wait_for_function(
        """exp => { const el = document.getElementById('ten-fig02a-echart');
                    const i = el && window.echarts && echarts.getInstanceByDom(el);
                    if (!i) return false; const t = i.getOption().title || [];
                    return t.some(x => (x.subtext || '').toUpperCase().endsWith(exp)); }""",
        arg=expected.upper(),
        timeout=180_000,
    )
    return await page.evaluate(
        """() => { const o = echarts.getInstanceByDom(document.getElementById('ten-fig02a-echart')).getOption();
                   const out = {};
                   for (const s of o.series) for (const d of s.data) {
                     const [wk, v] = d.value; (out[wk] ??= {})[s.name] = parseInt(String(v).trim() || '0', 10);
                   } return out; }"""
    )


def table_districts(xlsx_path) -> tuple[list[str], list[str]]:
    """(all district labels, labels with >= 1 case 2021-current) from a tbl06a export."""
    ws = openpyxl.load_workbook(xlsx_path, read_only=True).active
    rows = list(ws.iter_rows(values_only=True))
    head = rows[0]
    totals = [i for i, h in enumerate(head) if str(h).startswith("total_")]
    body = [r for r in rows[1:] if r[0] and str(r[0]).strip() != "Total"]
    return ([str(r[0]).strip() for r in body],
            [str(r[0]).strip() for r in body if sum(int(r[i] or 0) for i in totals) > 0])


async def scrape(force: bool = False, headful: bool = False) -> str | None:
    async with async_playwright() as p:
        launch = {"headless": not headful}
        if os.environ.get("CHROME_BIN"):
            launch["executable_path"] = os.environ["CHROME_BIN"]
        browser = await p.chromium.launch(**launch)
        ctx = await browser.new_context(accept_downloads=True, viewport={"width": 1400, "height": 1000})
        page = await ctx.new_page()
        await page.goto(SALA_URL, timeout=120_000, wait_until="networkidle")
        await wait_ready(page)

        info = await cutoff_info(page)
        outdir = SALA / info["cutoff"]
        if (outdir / "manifest.json").exists() and not force:
            print(f"cutoff {info['cutoff']} (SE {info['week']}) already scraped; skipping")
            await browser.close()
            return None
        if force and outdir.exists():
            shutil.rmtree(outdir)
        outdir.mkdir(parents=True, exist_ok=True)
        print(f"scraping cutoff {info['cutoff']} (SE {info['week']}), updated {info.get('updated')}")

        manifest = {**info, "scraped_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "source": SALA_URL, "provinces": []}
        for dept in DEPARTMENTS:
            await select(page, "ten-fdepa-filter", dept, "ten-fprov-filter")
            for prov in await options(page, "ten-fprov-filter"):
                stem = f"{dept}_{prov}".replace(" ", "-")
                done = outdir / f"{stem}__province.json"
                if done.exists():  # resume an interrupted scrape
                    manifest["provinces"].append(json.loads(done.read_text(encoding="utf-8")))
                    print(f"  {dept}/{prov}: already scraped")
                    continue
                await select(page, "ten-fprov-filter", prov, "ten-fdist-filter")
                await procesar(page, f"{dept}, {prov}")
                files = await download_tables(page, outdir, stem)
                # The province's own table is the authoritative district list.
                districts, active = table_districts(outdir / f"{stem}__tbl06a.xlsx")
                opts = set(await options(page, "ten-fdist-filter"))
                missing = [d for d in districts if d not in opts]
                if missing:
                    raise RuntimeError(f"{prov}: districts in table but not in dropdown: {missing}")
                weekly: dict[str, dict] = {}
                for dist in active:
                    await select(page, "ten-fdist-filter", dist)
                    await procesar(page, f"{dept}, {prov}, {dist}")
                    weekly[dist] = await weekly_series(page, f"{dept}, {prov}, {dist}")
                await select(page, "ten-fdist-filter", "0")
                (outdir / f"{stem}__weekly.json").write_text(
                    json.dumps(weekly, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                rec = {"departamento": dept, "provincia": prov, "districts": districts, "files": files}
                done.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
                manifest["provinces"].append(rec)
                print(f"  {dept}/{prov}: {len(districts)} districts, {len(weekly)} with cases")
        (outdir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1),
                                              encoding="utf-8")
        await browser.close()
        return info["cutoff"]


if __name__ == "__main__":
    asyncio.run(scrape(force="--force" in sys.argv, headful="--headful" in sys.argv))
