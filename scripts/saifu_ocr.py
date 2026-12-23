"""raw/saifu/<年>/ の収支報告書（画像の PDF）の総括表で、金額のマスを 1 桁ずつ OCR する（言語モデルとは別の読み手）。

使い方:
  python3 saifu_ocr.py                                 # saifu/pages_2025.csv のページを読み saifu/ocr_2025.csv へ
  python3 saifu_ocr.py 新時代政策研究会                # 1 団体だけ読み直す（ほかの団体の行はそのまま）

必要なもの: pdftoppm（poppler）、tesseract 5（学習データは saifu_fetch.py が raw/ocr/tessdata/ に置く）
"""
import csv, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from config import ROOT
from saifu_fetch import TESSDATA_DIR, YEAR, groups, pdf_path
from saifu_image import DARK, amount_grid, blocks, cells, crop, pad, read_pgm, text_bands, whiten, write_pgm
from saifu_llm import load_pages

OCR_CSV = ROOT / "saifu" / f"ocr_{YEAR}.csv"
FIELDS = ["group", "kind", "page", "block", "band", "y", "cells"]
DPI = 300
CELL_MARGIN_PX = 6
CELL_PAD_PX = 20
MIN_GLYPH_INK = 80
WORKERS = 6
UNREADABLE = "?"
BLANK = " "


def run(cmd):
    env = dict(os.environ, TESSDATA_PREFIX=str(TESSDATA_DIR))
    done = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if done.returncode != 0:
        raise RuntimeError(f"{' '.join(map(str, cmd))}: {done.stderr.strip()}")
    return done.stdout


def render(pdf, page, work, dpi):
    out = Path(work) / f"p{page}-{dpi}"
    run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-gray", "-singlefile", pdf, out])
    return out.with_suffix(".pgm")


def read_digit(cell, work):
    if sum(cell.pixels.translate(DARK)) < MIN_GLYPH_INK:
        return BLANK
    with tempfile.NamedTemporaryFile(suffix=".pgm", dir=work, delete=False) as f:
        f.write(write_pgm(pad(cell, CELL_PAD_PX)))
    text = run(["tesseract", f.name, "-", "-l", "eng", "--psm", "10", "-c", "tessedit_char_whitelist=0123456789"]).strip()
    os.unlink(f.name)
    return text if len(text) == 1 else UNREADABLE


def read_band(column, grid, band, work):
    top, bottom = max(band[0] - CELL_MARGIN_PX, 0), min(band[1] + CELL_MARGIN_PX, column.height)
    boxes = cells(grid, grid[0])
    return "".join(read_digit(crop(column, a + CELL_MARGIN_PX, b - CELL_MARGIN_PX, top, bottom), work) for a, b in boxes)


def read_page(pdf, page, work):
    """表のかたまりごとに、金額の欄の行（y と、マスごとの読み）を返す。"""
    image = read_pgm(render(pdf, page, work, DPI).read_bytes())
    out = []
    for y0, y1 in blocks(image):
        grid = amount_grid(image, y0, y1)
        if not grid:
            continue
        column = whiten(image, grid[0], grid[-1], y0, y1, grid)
        out.append([(y0 + band[0], read_band(column, grid, band, work)) for band in text_bands(column)])
    return out


def group_rows(row):
    """saifu/pages_<年>.csv のページを読む。マスのない様式（数字を印字したもの）は行が出ない。"""
    pdf = pdf_path(row)
    pages = {(r["kind"], int(r["page"])) for r in load_pages() if r["group"] == row["group"] and r["page"]}
    out = []
    with tempfile.TemporaryDirectory() as work:
        for kind, page in sorted(pages):
            for block, bands in enumerate(read_page(pdf, page, work)):
                out += [{"group": row["group"], "kind": kind, "page": page, "block": block, "band": i, "y": y, "cells": text}
                        for i, (y, text) in enumerate(bands)]
    print("読んだ", row["group"], sorted(pages), len(out), "行", file=sys.stderr)
    return out


def previous_rows(keep):
    if not OCR_CSV.exists():
        return []
    with open(OCR_CSV, encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["group"] in keep]


def main():
    only = set(sys.argv[1:])
    targets = [r for r in groups() if not only or r["group"] in only]
    with ThreadPoolExecutor(WORKERS) as pool:
        fresh = [r for rows in pool.map(group_rows, targets) for r in rows]
    kept = previous_rows({r["group"] for r in groups()} - {r["group"] for r in targets}) if only else []
    order = {r["group"]: i for i, r in enumerate(groups())}
    rows = sorted(kept + fresh, key=lambda r: (order[r["group"]], r["kind"], str(r["page"]), int(r["block"] or 0), int(r["band"] or 0)))
    with open(OCR_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print("書いた", OCR_CSV.relative_to(ROOT), len(rows), "行")


if __name__ == "__main__":
    main()
