"""KernelScope Streamlit entry point (BOOK 6, PLAN T010).

Run locally (offline, loopback only):
    streamlit run app.py --server.address 127.0.0.1
"""

from __future__ import annotations

import pathlib
import sys

# Allow running from a source checkout without installation; an installed
# package (pip install -e .) takes precedence via the normal import path.
_SRC = pathlib.Path(__file__).resolve().parent / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from kernelscope.ui.layout import main  # noqa: E402

if __name__ == "__main__":
    main()
