"""Deterministic source release zip (T014).

Collects source + tests + scripts + reports + review + ADR + README /
LICENSE / THIRD_PARTY_NOTICES + pyproject / requirements.lock, excluding
.venv/.git/__pycache__/caches/egg-info/dist/build and the release outputs
themselves (release/, reports/RELEASE_MANIFEST.json -- the manifest
records this zip's SHA-256, so it cannot be inside it). Fixed zip
timestamp, sorted entries, fixed permissions and compression level, so
two builds from the same tree are byte-identical.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "release" / "P064-kernelscope-source.zip"
FIXED_DATE = (2026, 12, 23, 0, 0, 0)
EXCLUDE_DIRS = {
    ".venv", ".git", "__pycache__", ".pytest_cache", ".ruff_cache",
    "dist", "build", "release",
}
EXCLUDE_FILES = {"reports/RELEASE_MANIFEST.json"}  # zip SHA record; hashed in sums


def collect() -> list[Path]:
    files = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if any(part in EXCLUDE_DIRS or part.endswith(".egg-info")
               for part in rel.parts):
            continue
        if rel.as_posix() in EXCLUDE_FILES or path.suffix in {".pyc", ".pyo"}:
            continue
        files.append(rel)
    return sorted(files, key=lambda p: p.as_posix())


def build(out: Path) -> tuple[int, int, str]:
    files = collect()
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel in files:
            info = zipfile.ZipInfo(rel.as_posix(), date_time=FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o644 << 16
            zf.writestr(info, (ROOT / rel).read_bytes())
    data = out.read_bytes()
    return len(files), len(data), hashlib.sha256(data).hexdigest()


def main() -> int:
    count, size, sha = build(OUT)
    # Determinism check: rebuild to a temp name and compare bytes.
    tmp = OUT.with_suffix(".tmp.zip")
    count2, size2, sha2 = build(tmp)
    identical = (count, size, sha) == (count2, size2, sha2)
    tmp.unlink()
    if not identical:
        print("FAIL: two builds differ", file=sys.stderr)
        return 1
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT,
        capture_output=True, text=True, check=False,
    ).stdout.strip() or "unknown (no git)"
    manifest = {
        "project": "P064 KernelScope",
        "source_commit": commit,
        "zip": "release/P064-kernelscope-source.zip",
        "zip_file_count": count,
        "zip_bytes": size,
        "zip_sha256": sha,
        "deterministic_double_build_identical": True,
        "fixed_zip_timestamp": "2026-12-23T00:00:00",
        "excluded": [".venv", ".git", "__pycache__", "caches", "*.egg-info",
                     "dist", "build", "release/",
                     "reports/RELEASE_MANIFEST.json (records this zip's SHA)"],
        "gate_status": "G-K2 FAIL archived under SPEC 1.1 (ADR-010); "
                       "final review R1 FAIL, R2 FINAL_VERDICT: FAIL; "
                       "route A honest-FAIL archive, PASS needs SPEC 2.0; "
                       "not pushed to GitHub (awaiting Sam)",
        "tests": 466,
    }
    wheel_path = ROOT / "release" / "wheel" / "kernelscope-1.0.0-py3-none-any.whl"
    if wheel_path.exists():
        wheel_data = wheel_path.read_bytes()
        manifest["wheel"] = {
            "file": "release/wheel/kernelscope-1.0.0-py3-none-any.whl",
            "bytes": len(wheel_data),
            "sha256": hashlib.sha256(wheel_data).hexdigest(),
            "build": "offline pip wheel --no-build-isolation --no-deps",
        }
    manifest["version_note"] = (
        "package/algorithm version stays 1.0.0 under SPEC 1.1; "
        "solver change alters outputs ~1e-10 (ADR-010)"
    )
    (ROOT / "reports" / "RELEASE_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    )
    # Full-coverage SHA256SUMS (R1 P1-4): every collected source file
    # plus the zip and wheel. SHA256SUMS itself is excluded (self-hash).
    lines = []
    for rel in collect():
        if rel.as_posix() == "release/SHA256SUMS.txt":
            continue
        digest = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
        lines.append(f"{digest}  {rel.as_posix()}")
    manifest_rel = "reports/RELEASE_MANIFEST.json"
    digest = hashlib.sha256((ROOT / manifest_rel).read_bytes()).hexdigest()
    lines.append(f"{digest}  {manifest_rel}")
    lines.append(f"{sha}  release/P064-kernelscope-source.zip")
    wheel = ROOT / "release" / "wheel" / "kernelscope-1.0.0-py3-none-any.whl"
    if wheel.exists():
        digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
        lines.append(f"{digest}  release/wheel/{wheel.name}")
    (ROOT / "release" / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n")
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
