"""党首ごとにいちばん多い使い道（明細のあるもの）の明細ページを、言語モデル（Codex CLI）に探させて読ませる。

支払先は会社・団体の名前だけを書き取らせる。個人の名前はそもそも書き取らせない。
明細ページの「合計」を足したものが支出の総括表の金額と合うかを、ページで確かめる。

使い方:
  python3 saifu_details.py               # saifu/details_2025.json を作る（読んだ組は飛ばす）
  python3 saifu_details.py 新時代政策研究会  # 1 団体だけ読み直す
"""
import csv, json, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from config import ROOT
from saifu_fetch import YEAR, groups, pdf_path
from saifu_llm import LLM_JSON, MODEL, PAGES_CSV, ask, now, page_count, render_png, run
from saifu_payload import FORM_NAMES, detail_targets, saifu_payload

DETAILS_JSON = ROOT / "saifu" / f"details_{YEAR}.json"
STRIP_DPI = 100
STRIP_TOP_SHARE = 0.22
STRIPS_PER_SHEET = 12
READ_DPI = 200
WORKERS = 4

FIND_PROMPT = (
    "Each strip is the top of one page of a Japanese political fund report, labelled with its page number. "
    "Detail pages (その14 / その15) show 「項目別区分」 followed by a spending category, e.g. 「4.宣伝事業費」. "
    "List every page number whose 項目別区分 is 「{category}」. Return an empty list if none."
)
FIND_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["pages"],
               "properties": {"pages": {"type": "array", "items": {"type": "integer"}}}}
READ_PROMPT = (
    "This image is a detail page (支出の内訳) of a Japanese political fund report. Give the 項目別区分 printed at the top, "
    "and for every numbered row: 支出の目的 (purpose), 金額 as an integer, 年月日 as printed, and who received the money. "
    "For the recipient set payee_kind to company (株式会社, (株), 有限会社, 合同会社 etc.), organization (political group, "
    "association, public body, other organisation) or individual (a person's name). Write payee_name ONLY for company or "
    "organization; for individual leave payee_name empty and never write the person's name anywhere. "
    "Also give この頁の小計, その他の支出 and 合計 at the bottom (null if absent). Copy what is printed; do not compute."
)
READ_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["category", "rows", "page_subtotal", "other_spending", "page_total", "notes"],
    "properties": {
        "category": {"type": "string"},
        "rows": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["purpose", "yen", "date", "payee_kind", "payee_name"],
            "properties": {"purpose": {"type": "string"}, "yen": {"type": ["integer", "null"]}, "date": {"type": "string"},
                           "payee_kind": {"type": "string", "enum": ["company", "organization", "individual"]},
                           "payee_name": {"type": "string"}}}},
        "page_subtotal": {"type": ["integer", "null"]}, "other_spending": {"type": ["integer", "null"]},
        "page_total": {"type": ["integer", "null"]}, "notes": {"type": "string"},
    },
}


def rows_of(name):
    with open(ROOT / "saifu" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def targets():
    llm = json.loads(LLM_JSON.read_text(encoding="utf-8"))
    payload = saifu_payload(rows_of(f"groups_{YEAR}.csv"), rows_of(PAGES_CSV.name), llm, rows_of(f"ocr_{YEAR}.csv"), rows_of(f"checks_{YEAR}.csv"))
    return detail_targets(payload["leaders"], payload["groups"])


def strip_sheet(pdf, pages, work):
    strips = []
    for page in pages:
        full = render_png(pdf, page, Path(work) / f"s{page}", STRIP_DPI)
        strip = Path(work) / f"strip{page}.png"
        run(["magick", full, "-gravity", "North", "-crop", f"100%x{STRIP_TOP_SHARE * 100:.0f}%+0+0", "+repage",
             "-gravity", "West", "-splice", "140x0", "-pointsize", "40", "-annotate", "+10+0", f"p{page}", strip])
        strips.append(strip)
    sheet = Path(work) / f"sheet{pages[0]}.png"
    run(["magick", *strips, "-bordercolor", "black", "-border", "2", "-append", sheet])
    return sheet


def find_detail_pages(pdf, first, category, work):
    total, found = page_count(pdf), []
    for start in range(first, total + 1, STRIPS_PER_SHEET):
        pages = list(range(start, min(start + STRIPS_PER_SHEET, total + 1)))
        answer = ask(strip_sheet(pdf, pages, work), FIND_PROMPT.format(category=category), FIND_SCHEMA, work)
        found += [p for p in answer["pages"] if p in pages]
    return sorted(set(found))


def read_target(target):
    row = next(r for r in groups() if r["group"] == target["group"])
    pdf, category = pdf_path(row), FORM_NAMES[target["category"]]
    with tempfile.TemporaryDirectory() as work:
        found = find_detail_pages(pdf, target["summary_page"] + 1, category, work)
        pages = [{"page": p, **ask(render_png(pdf, p, Path(work) / f"r{p}", READ_DPI), READ_PROMPT, READ_SCHEMA, work)} for p in found]
    print("明細", target["group"], category, found, file=sys.stderr)
    return {**target, "model": MODEL, "read_at": now(), "pages": pages}


def main():
    done = json.loads(DETAILS_JSON.read_text(encoding="utf-8")) if DETAILS_JSON.exists() else []
    redo = set(sys.argv[1:])
    wanted = targets()
    keep = {(t["group"], t["category"]) for t in wanted}
    kept = [d for d in done if d["group"] not in redo and (d["group"], d["category"]) in keep]
    have = {(d["group"], d["category"]) for d in kept}
    with ThreadPoolExecutor(WORKERS) as pool:
        fresh = list(pool.map(read_target, [t for t in wanted if (t["group"], t["category"]) not in have]))
    order = {r["group"]: i for i, r in enumerate(groups())}
    entries = sorted(kept + fresh, key=lambda d: (order[d["group"]], d["category"]))
    DETAILS_JSON.write_text(json.dumps(entries, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("書いた", DETAILS_JSON.relative_to(ROOT), len(entries), "組")


if __name__ == "__main__":
    main()
