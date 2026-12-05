"""Playwright check of the cut-list tool: samples, run, CSV download, screenshots (light/dark)."""
import sys, os, time
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8771'
OUT = os.environ.get('CHECK_OUT', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'check_tool'))
os.makedirs(OUT, exist_ok=True)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    for theme in ['light', 'dark']:
        ctx = b.new_context(viewport={'width': 1200, 'height': 900}, accept_downloads=True)
        pg = ctx.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(f'{BASE}/tools/cut-list/?theme={theme}&v={time.time():.0f}')
        pg.click('#sampleFrame' if theme == 'dark' else '#sampleRace')
        if theme == 'light':
            # add prices so the cost path is exercised
            pg.fill('#stock tbody tr:nth-child(1) .sc', '38.50')
        pg.click('#run')
        pg.wait_for_function("document.getElementById('runMsg').textContent.startsWith('Done') || document.querySelector('#runMsg .err')", timeout=120000)
        print(theme, 'msg:', pg.inner_text('#runMsg'))
        print(' stats:', pg.inner_text('.stats').replace('\n', ' | '))
        print(' methods:\n ', pg.inner_text('#methods').replace('\n', '\n  '))
        with pg.expect_download() as dl:
            pg.click('#csvBars')
        path = os.path.join(OUT, f'bars-{theme}.csv')
        dl.value.save_as(path)
        print(' csv rows:', sum(1 for _ in open(path)) - 1)
        pg.screenshot(path=os.path.join(OUT, f'tool-{theme}.png'), full_page=True)
        pg.emulate_media(media='print')
        pg.screenshot(path=os.path.join(OUT, f'tool-print-{theme}.png'), full_page=True)
        pg.emulate_media(media='screen')
        pg.set_viewport_size({'width': 390, 'height': 800})
        pg.screenshot(path=os.path.join(OUT, f'tool-mobile-{theme}.png'), full_page=False)
        print(' console errors:', errs)
        ctx.close()
    b.close()
