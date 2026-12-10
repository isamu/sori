"""e-Gov 法令 API（v2）から法律の全文 XML を raw/egov/ へ取る。手元だけ（raw/ は .gitignore 済み）。

  python3 egov_fetch.py            # LAWS の全部（取得済みは飛ばす）
"""
import json, time, urllib.parse, urllib.request
from config import ROOT

API = "https://laws.e-gov.go.jp/api/2"
EGOV_DIR = ROOT / "raw" / "egov"
TIMEOUT_S = 120
PAUSE_S = 2

# 法案が名指しする法律と、名指ししないが同じ事柄を決めている法律。略称は法案の中の呼び方。
LAWS = {
    "所得税法": "所得税法",
    "地方税法": "地方税法",
    "地方自治法": "地方自治法",
    "公的給付の支給等の迅速かつ確実な実施のための預貯金口座の登録等に関する法律": "口座登録法",
    "行政手続における特定の個人を識別するための番号の利用等に関する法律": "番号法",
    "民法": "民法",
    "国税徴収法": "国税徴収法",
    "個人情報の保護に関する法律": "個人情報保護法",
    "刑法": "刑法",
    "行政不服審査法": "行政不服審査法",
    "住民基本台帳法": "住民基本台帳法",
    "地方財政法": "地方財政法",
    "戸籍法": "戸籍法",
}


def get_json(url):
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT_S) as res:
            return json.load(res)
    except OSError as err:
        raise SystemExit(f"取得に失敗: {url}: {err}")


def law_id_of(title):
    url = f"{API}/laws?law_title={urllib.parse.quote(title)}&law_type=Act&limit=50"
    exact = [law for law in get_json(url)["laws"] if law["revision_info"]["law_title"] == title]
    if len(exact) != 1:
        raise SystemExit(f"題名が一つに決まらない: {title}（{len(exact)} 件）")
    return exact[0]["law_info"]["law_id"]


def fetch(title):
    path = EGOV_DIR / f"{title}.xml"
    if path.exists():
        return
    url = f"{API}/law_data/{law_id_of(title)}?response_format=xml&law_full_text_format=xml"
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT_S) as res:
            path.write_bytes(res.read())
    except OSError as err:
        raise SystemExit(f"取得に失敗: {url}: {err}")
    print("wrote", path, path.stat().st_size, "bytes")
    time.sleep(PAUSE_S)


def main():
    EGOV_DIR.mkdir(parents=True, exist_ok=True)
    for title in LAWS:
        fetch(title)


if __name__ == "__main__":
    main()
