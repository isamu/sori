"""収支報告書（画像の PDF）を、画像を読める言語モデル（Codex CLI）に読ませる。

モデルの答えは毎回同じとは限らないので、モデル名・日時・答えをそのまま saifu/ に残し、PDF のページと突き合わせられるようにする。

使い方:
  python3 saifu_llm.py pages             # 総括表のページを探して saifu/pages_<年>.csv へ（決まっている団体は飛ばす）
  python3 saifu_llm.py read              # 総括表を読んで saifu/llm_<年>.json へ（読んだページは飛ばす）
  python3 saifu_llm.py read 新時代政策研究会   # 1 団体だけ読み直す（pages も同じ）
"""
import csv, json, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from config import ROOT
from saifu_fetch import YEAR, groups, pdf_path

PAGES_CSV = ROOT / "saifu" / f"pages_{YEAR}.csv"
LLM_JSON = ROOT / "saifu" / f"llm_{YEAR}.json"
PAGE_FIELDS = ["group", "kind", "page", "pdf_pages", "model", "read_at"]
KINDS = ("その2", "その13")
MODEL = "gpt-6.3-astra"
READ_DPI = 200
THUMB_DPI = 45
THUMB_TOP_SHARE = 0.4
PAGES_PER_SHEET = 24
SHEET_COLUMNS = 6
TIMEOUT_S = 900
WORKERS = 4

FIND_PROMPT = (
    "This contact sheet shows the top part of consecutive pages of a Japanese political fund report (政治資金収支報告書). "
    "Each thumbnail is labelled with its page number. Find the page whose title is (その2) 「収支の総括表」 "
    "(income/spending summary: 収入総額, 前年からの繰越額, 支出総額, 翌年への繰越額) and the page whose title is (その13) "
    "「支出項目別金額の内訳 (1) 支出の総括表」 (spending summary by category: 人件費, 光熱水費, 備品・消耗品費, 事務所費, ...). "
    "Answer with the page numbers from the labels, or null if that page is not on this sheet. "
    "Do not confuse them with 「資産等の総括表」 or the 経常経費/政治活動費 detail pages."
)
READ_PROMPT = (
    "This image is one page of a Japanese political fund report (政治資金収支報告書). "
    "Transcribe the page title and every row of the table that has an amount column, top to bottom. "
    "Amounts are written either one digit per box or as plain numbers. "
    "Give the row label exactly as printed and the amount as an integer (null if the row has no amount). "
    "If a number is struck through and a new number is written next to it, give the new number and set corrected=true. "
    "Do not compute or correct anything; copy what is printed. Put anything you could not read clearly in notes."
)
FIND_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["その2", "その13"],
    "properties": {"その2": {"type": ["integer", "null"]}, "その13": {"type": ["integer", "null"]}},
}
READ_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["page_title", "rows", "corrected", "notes"],
    "properties": {
        "page_title": {"type": "string"},
        "rows": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["label", "value"],
            "properties": {"label": {"type": "string"}, "value": {"type": ["integer", "null"]}}}},
        "corrected": {"type": "boolean"},
        "notes": {"type": "string"},
    },
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run(cmd):
    done = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=TIMEOUT_S)
    if done.returncode != 0:
        raise RuntimeError(f"{' '.join(map(str, cmd))[:200]}: {done.stderr.strip()[-500:]}")
    return done.stdout


def ask(image, prompt, schema, work):
    schema_file, answer = Path(work) / "schema.json", Path(work) / "answer.json"
    schema_file.write_text(json.dumps(schema, ensure_ascii=False), encoding="utf-8")
    answer.unlink(missing_ok=True)
    run(["codex", "exec", "--sandbox", "read-only", "--skip-git-repo-check", "-m", MODEL,
         "-i", image, "--output-schema", schema_file, "-o", answer, prompt])
    return json.loads(answer.read_text(encoding="utf-8"))


def page_count(pdf):
    info = run(["pdfinfo", pdf])
    return int(next(line.split()[1] for line in info.splitlines() if line.startswith("Pages:")))


def render_png(pdf, page, out, dpi):
    run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-gray", "-png", "-singlefile", pdf, out])
    return Path(f"{out}.png")


def contact_sheet(pdf, pages, work):
    """ページの上の方を縮小して、ページ番号の札をつけて並べた 1 枚の画像。"""
    thumbs = []
    for page in pages:
        full = render_png(pdf, page, Path(work) / f"t{page}", THUMB_DPI)
        top = Path(work) / f"p{page}.png"
        run(["magick", full, "-gravity", "North", "-crop", f"100%x{THUMB_TOP_SHARE * 100:.0f}%+0+0", "+repage", top])
        thumbs.append(top)
    sheet = Path(work) / f"sheet{pages[0]}.png"
    run(["magick", "montage", "-label", "%t", "-pointsize", "28", *thumbs,
         "-tile", f"{SHEET_COLUMNS}x", "-geometry", "+6+6", sheet])
    return sheet


def find_pages(row):
    pdf, found = pdf_path(row), {}
    total = page_count(pdf)
    with tempfile.TemporaryDirectory() as work:
        for first in range(1, total + 1, PAGES_PER_SHEET):
            pages = list(range(first, min(first + PAGES_PER_SHEET, total + 1)))
            answer = ask(contact_sheet(pdf, pages, work), FIND_PROMPT, FIND_SCHEMA, work)
            found.update({k: v for k, v in answer.items() if v in pages and k not in found})
            if len(found) == len(KINDS):
                break
    print("探した", row["group"], found, file=sys.stderr)
    stamp = now()
    return [{"group": row["group"], "kind": k, "page": found.get(k, ""), "model": MODEL, "read_at": stamp} for k in KINDS]


def read_page(target):
    group, kind, page = target
    row = next(r for r in groups() if r["group"] == group)
    with tempfile.TemporaryDirectory() as work:
        answer = ask(render_png(pdf_path(row), page, Path(work) / "page", READ_DPI), READ_PROMPT, READ_SCHEMA, work)
    print("読んだ", group, kind, page, file=sys.stderr)
    return {"group": group, "kind": kind, "page": page, "model": MODEL, "read_at": now(), "answer": answer}


def group_order():
    return {r["group"]: i for i, r in enumerate(groups())}


def load_pages():
    if not PAGES_CSV.exists():
        return []
    with open(PAGES_CSV, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def pages_command(redo):
    kept = [r for r in load_pages() if r["group"] not in redo]
    have = {r["group"] for r in kept}
    targets = [r for r in groups() if r["group"] not in have]
    with ThreadPoolExecutor(WORKERS) as pool:
        fresh = [r for rows in pool.map(find_pages, targets) for r in rows]
    order = group_order()
    rows = sorted(kept + fresh, key=lambda r: (order[r["group"]], KINDS.index(r["kind"])))
    counts = {r["group"]: page_count(pdf_path(r)) for r in groups()}
    rows = [{**r, "pdf_pages": counts[r["group"]]} for r in rows]
    with open(PAGES_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=PAGE_FIELDS)
        w.writeheader()
        w.writerows(rows)
    print("書いた", PAGES_CSV.relative_to(ROOT), len(rows), "行")


def read_command(redo):
    done = json.loads(LLM_JSON.read_text(encoding="utf-8")) if LLM_JSON.exists() else []
    kept = [e for e in done if e["group"] not in redo]
    have = {(e["group"], e["kind"], e["page"]) for e in kept}
    wanted = [(r["group"], r["kind"], int(r["page"])) for r in load_pages() if r["page"]]
    with ThreadPoolExecutor(WORKERS) as pool:
        fresh = list(pool.map(read_page, [t for t in wanted if t not in have]))
    order = group_order()
    entries = sorted(kept + fresh, key=lambda e: (order[e["group"]], KINDS.index(e["kind"])))
    LLM_JSON.write_text(json.dumps(entries, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("書いた", LLM_JSON.relative_to(ROOT), len(entries), "ページ")


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("pages", "read"):
        sys.exit(__doc__)
    redo = set(sys.argv[2:])
    (pages_command if sys.argv[1] == "pages" else read_command)(redo)


if __name__ == "__main__":
    main()
