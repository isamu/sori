"""houan/crosslaw.json の両側の引用が、法案本文と e-Gov の現行条文にそのとおりあるかを確かめ、houan/crosslaw_result.json に書く。

  python3 egov_fetch.py && python3 houan_crosslaw.py
"""
import datetime, json
import xml.etree.ElementTree as ET
from amendment_checks import paragraph_text, squeeze
from config import ROOT
from egov_fetch import EGOV_DIR, LAWS
from houan_count import CHAPTER
from houan_fetch import RAW_PATH
from houan_text import chapter_lines, html_to_text, split_articles
from law_refs import revision_of

CROSSLAW_PATH = ROOT / "houan" / "crosslaw.json"
RESULT_PATH = ROOT / "houan" / "crosslaw_result.json"


def title_of(alias):
    return next(title for title, a in LAWS.items() if alias in (title, a))


def verify(relation, bill_articles, laws):
    root, revision = laws[relation["law"]]
    law_text = paragraph_text(root, relation["location"]["article"], relation["location"]["paragraph"])
    return {"id": relation["id"], "bill_quote_found": squeeze(relation["bill_quote"]) in bill_articles[relation["bill_article"]],
            "law_quote_found": squeeze(relation["law_quote"]) in law_text, "absent_ok": absent_ok(relation, root),
            "revision": revision["revision_id"]}


def absent_ok(relation, root):
    """読みが「相手の条に○○はない」と言うとき、その言葉が相手の条のどこにも出てこないこと。言わないときは None。"""
    absent = relation.get("law_absent")
    if absent is None:
        return None
    text = paragraph_text(root, absent["article"], absent.get("paragraph"))
    return not any(word in text for word in absent["words"])


def crosslaw_results(relations):
    """法案本文（raw/houan）と手元の e-Gov 条文（raw/egov）で、関係ごとの確かめを計算する。"""
    text = html_to_text(RAW_PATH.read_text(encoding="utf-8"))
    bill_articles = {a["article"]: squeeze(a["text"]) for a in split_articles(chapter_lines(text, *CHAPTER))}
    laws = {}
    for alias in {r["law"] for r in relations}:
        xml_text = (EGOV_DIR / f"{title_of(alias)}.xml").read_text(encoding="utf-8")
        laws[alias] = (ET.fromstring(xml_text), revision_of(xml_text))
    return [verify(r, bill_articles, laws) for r in relations]


def main():
    results = crosslaw_results(json.loads(CROSSLAW_PATH.read_text(encoding="utf-8"))["relations"])
    RESULT_PATH.write_text(json.dumps({"checked": datetime.date.today().isoformat(), "results": results}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print([(r["id"], r["bill_quote_found"], r["law_quote_found"]) for r in results])


if __name__ == "__main__":
    main()
