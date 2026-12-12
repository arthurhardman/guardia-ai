"""Baixa o dataset Maternal Health Risk (UCI 863) para data/raw/.

Uso: python scripts/download_data.py
"""
import io
import urllib.request
import zipfile
from pathlib import Path

URL = "https://archive.ics.uci.edu/static/public/863/maternal+health+risk.zip"
DEST = Path("data/raw/maternal_health_risk.csv")


def main() -> None:
    DEST.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(URL, timeout=60) as r:
        z = zipfile.ZipFile(io.BytesIO(r.read()))
    csv = next(n for n in z.namelist() if n.endswith(".csv"))
    DEST.write_bytes(z.read(csv))
    print(f"Salvo em {DEST} ({DEST.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
