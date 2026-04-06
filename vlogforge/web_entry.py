"""Launch the Streamlit UI via `vlogforge-web` console script."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> None:
    app = Path(__file__).resolve().parent / "web_app.py"
    try:
        subprocess.run(
            [sys.executable, "-m", "streamlit", "run", str(app)],
            check=True,
        )
    except FileNotFoundError:
        raise SystemExit("未找到 streamlit，请执行: pip install 'vlogforge[ui]'")
    except subprocess.CalledProcessError as e:
        raise SystemExit(e.returncode) from e


if __name__ == "__main__":
    main()
