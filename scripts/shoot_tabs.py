"""FR12: real Playwright screenshots of the five KernelScope Streamlit tabs.

Dev-only tooling; not part of the runtime. Run with the pw-venv python and
PLAYWRIGHT_BROWSERS_PATH pointing at the persistent browser dir.
"""
import pathlib
import sys
import time

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765"
OUT = pathlib.Path(
    "~/workspace/p064-establishment/P064-kernelscope/screenshots"
).expanduser()
OUT.mkdir(parents=True, exist_ok=True)

TABS = [
    ("tab1-data-check", "数据检查"),
    ("tab2-kernel-inversion", "记忆核反演"),
    ("tab3-decay-decision", "衰减判定"),
    ("tab4-reconstruction-spectrum", "长时重建与频谱"),
    ("tab5-export-report", "导出与报告"),
]


def wait_idle(page, timeout_s=60):
    """Wait until Streamlit's running indicator disappears."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        running = page.evaluate(
            """() => {
                const el = document.querySelector('[data-testid="stStatusWidget"]');
                if (!el) return false;
                return /running/i.test(el.textContent || '');
            }"""
        )
        if not running:
            return True
        page.wait_for_timeout(500)
    return False


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    print("chromium version:", browser.version)
    page = browser.new_page(viewport={"width": 1440, "height": 2000},
                            device_scale_factor=1)
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    # Wait for the tab bar to render.
    page.wait_for_selector('[data-testid="stTabs"]', timeout=60000)
    page.wait_for_timeout(3000)
    wait_idle(page)
    page.wait_for_timeout(2000)

    tab_buttons = page.locator('[data-testid="stTabs"] [role="tab"]')
    count = tab_buttons.count()
    print("tab buttons found:", count)
    labels = [tab_buttons.nth(i).inner_text().strip() for i in range(count)]
    print("labels:", labels)
    assert count == 5, f"expected 5 tabs, got {count}"

    for i, (slug, label) in enumerate(TABS):
        btn = tab_buttons.nth(i)
        btn.scroll_into_view_if_needed()
        btn.click()
        page.wait_for_timeout(1500)
        wait_idle(page)
        # Give Plotly charts time to paint.
        page.wait_for_timeout(2500)
        selected = btn.get_attribute("aria-selected")
        path = OUT / f"{slug}.png"
        page.screenshot(path=str(path), full_page=True)
        print(f"{slug}: label={label!r} aria-selected={selected} -> {path} "
              f"({path.stat().st_size} bytes)")

    browser.close()
print("done")
