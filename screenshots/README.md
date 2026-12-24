# KernelScope UI screenshots (FR12)

Real browser screenshots of the five Streamlit tabs, taken with Playwright
driving headless Chromium against a locally running instance of `app.py`
(default synthetic preset KS-A-01, no interaction beyond clicking each tab).

- Date: 2026-12-23 (18:20 UTC, re-shot 18:33 UTC after SPEC 1.1 wording fix)
- App: KernelScope 1.0.0, algorithm `kernelscope-algo/1.0.0`, Streamlit 1.69.0
  (repo `.venv`, Python 3.12.3)
- Playwright: 1.66.1 (dev-only venv, not a runtime dependency)
- Browser: Chromium / Chrome Headless Shell 161.0.8219.4
  (playwright chromium-headless-shell v1260)
- Viewport: 1440x2000, device scale factor 1

## Files

| File | Tab | Size (bytes) | SHA-256 |
| --- | --- | ---: | --- |
| `tab1-data-check.png` | 数据检查 | 143429 | `5ab01578085384d6f9ee3a3ac6256956f84f839e298df18f21e35fc2a4826131` |
| `tab2-kernel-inversion.png` | 记忆核反演 | 197419 | `fc94cc9a4082390da7341e86fbc0a7d59b91fdee0160a92b7ca38e465326f085` |
| `tab3-decay-decision.png` | 衰减判定 | 212473 | `ef150cf8adc08e5ed522fad07aac14dcc613eb8f81fde69625e9dbf909fa28e2` |
| `tab4-reconstruction-spectrum.png` | 长时重建与频谱 | 204349 | `17110564d3b586df3049428141b54cd41c58f4ffc6812dfdf7abe349be071cdb` |
| `tab5-export-report.png` | 导出与报告 | 160213 | `6abe85d3572beceb9a71a6c1e2bd868f536157c784450f9a169f6af3251437dd` |

All five are 1440x2000 PNGs. Non-blank check (Pillow, downscaled copy):
per-channel pixel stdev 14.2–17.1, 4,891–7,002 unique colours, 27–36%
non-white pixels; all five hashes distinct. Tab 1, tab 4 and tab 5 were
also inspected visually (correct tab highlighted, charts/buttons rendered).

## How they were taken

Playwright is dev-only tooling and is deliberately not in
`pyproject.toml` / `requirements.lock`. It was installed into a throwaway
venv outside the repo, with the browser binary in a persistent directory:

```bash
python3 -m venv ~/workspace/p064-establishment/tmp/pw-venv
~/workspace/p064-establishment/tmp/pw-venv/bin/pip install playwright pillow
export PLAYWRIGHT_BROWSERS_PATH=~/workspace/p064-establishment/tmp/pw-browsers
~/workspace/p064-establishment/tmp/pw-venv/bin/playwright install chromium

# app under test (repo venv, loopback only)
cd ~/workspace/p064-establishment/P064-kernelscope
.venv/bin/streamlit run app.py --server.address 127.0.0.1 --server.port 8765 \
    --server.headless true --browser.gatherUsageStats false

# capture: open the page, wait for [data-testid="stTabs"], click each
# [role="tab"] in order, wait for Streamlit to go idle plus a Plotly
# paint delay, then page.screenshot(full_page=True) per tab
~/workspace/p064-establishment/tmp/pw-venv/bin/python \
    ~/workspace/p064-establishment/tmp/fixr1/shoot_tabs.py http://127.0.0.1:8765
```

Note: Streamlit scrolls inside its own container, so `full_page` captures
the viewport height; a 2000 px tall viewport was used so each tab's main
content fits in one frame.
