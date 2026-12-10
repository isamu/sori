"""第3章が名指しする他の法律の条・項・号を、e-Gov の現行条文と突き合わせて houan/refs.json に書く。

  python3 egov_fetch.py && python3 houan_refs.py
"""
import json
from config import ROOT
from egov_fetch import EGOV_DIR, LAWS
from houan_count import CHAPTER
from houan_fetch import RAW_PATH
from houan_text import chapter_lines, html_to_text, split_articles
from law_refs import check_reference, find_references, location_label, main_provision, revision_of

REFS_PATH = ROOT / "houan" / "refs.json"
EGOV_LAW_URL = "https://laws.e-gov.go.jp/law/"


def law_names():
    return list(LAWS) + [alias for alias in LAWS.values()]


def title_of(name):
    return next((title for title, alias in LAWS.items() if name in (title, alias)), name)


def load_law(title, cache):
    if title not in cache:
        xml_text = (EGOV_DIR / f"{title}.xml").read_text(encoding="utf-8")
        cache[title] = (main_provision(xml_text), revision_of(xml_text))
    return cache[title]


def checked_rows(articles):
    cache, rows = {}, []
    for article in articles:
        for ref in find_references(article["text"], law_names()):
            title = title_of(ref["law"])
            main, revision = load_law(title, cache)
            result = check_reference(ref, main)
            rows.append({"bill_article": article["article"], "law": LAWS.get(title, title), "location": location_label(ref),
                         "cited": ref["cited"], **result, "url": EGOV_LAW_URL + revision["law_id"]})
    return rows, {LAWS.get(t, t): rev for t, (_, rev) in cache.items()}


def main():
    text = html_to_text(RAW_PATH.read_text(encoding="utf-8"))
    rows, revisions = checked_rows(split_articles(chapter_lines(text, *CHAPTER)))
    REFS_PATH.write_text(json.dumps({"refs": rows, "revisions": revisions}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    broken = [r for r in rows if not r["exists"]]
    print("wrote", REFS_PATH, len(rows), "refs,", len(broken), "broken")


if __name__ == "__main__":
    main()
