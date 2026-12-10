"""raw/houan/ の法案本文から、第3章の委任と評価語を条ごとに数えて houan/counts.json に書く。

  python3 houan_count.py
"""
import json
from config import ROOT
from houan_fetch import BILL_URL, RAW_PATH
from houan_text import chapter_lines, count_terms, html_to_text, split_articles, totals

COUNTS_PATH = ROOT / "houan" / "counts.json"
CHAPTER = ("第三章　就業者負担軽減支援金の支給", "第四章　検討等")


def main():
    text = html_to_text(RAW_PATH.read_text(encoding="utf-8"))
    rows = count_terms(split_articles(chapter_lines(text, *CHAPTER)))
    counts = {"source": BILL_URL, "chapter": CHAPTER[0], "articles": rows,
              "delegations": totals(rows, "delegations"), "evaluative": totals(rows, "evaluative"), "priority": totals(rows, "priority")}
    COUNTS_PATH.parent.mkdir(exist_ok=True)
    COUNTS_PATH.write_text(json.dumps(counts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("wrote", COUNTS_PATH, counts["delegations"], counts["evaluative"], counts["priority"])


if __name__ == "__main__":
    main()
