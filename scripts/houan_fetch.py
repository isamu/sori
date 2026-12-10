"""衆議院の議案本文（閣法 第222回 第1号）を raw/houan/ へ取る。手元だけ（raw/ は .gitignore 済み）。

  python3 houan_fetch.py
"""
import urllib.request
from config import ROOT

BILL_URL = "https://www.shugiin.go.jp/internet/itdb_gian.nsf/html/gian/honbun/houan/g22209001.htm"
RAW_PATH = ROOT / "raw" / "houan" / "g22209001.html"
TIMEOUT_S = 30


def main():
    try:
        with urllib.request.urlopen(BILL_URL, timeout=TIMEOUT_S) as res:
            page = res.read().decode("cp932")
    except OSError as err:
        raise SystemExit(f"取得に失敗: {BILL_URL}: {err}")
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    RAW_PATH.write_text(page, encoding="utf-8")
    print("wrote", RAW_PATH, len(page), "chars")


if __name__ == "__main__":
    main()
