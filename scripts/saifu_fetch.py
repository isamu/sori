"""党首の政治団体の収支報告書（PDF）と、OCR に使う tesseract の学習データを raw/ に取り込む。

使い方:
  python3 saifu_fetch.py          # saifu/groups_2025.csv の PDF を raw/saifu/2025/ へ（取得済みは飛ばす）
"""
import csv, hashlib, subprocess, sys
from config import ROOT
from raw_format import content_problem

YEAR = 2025
GROUPS_CSV = ROOT / "saifu" / f"groups_{YEAR}.csv"
PDF_DIR = ROOT / "raw" / "saifu" / str(YEAR)
TESSDATA_DIR = ROOT / "raw" / "ocr" / "tessdata"
MAX_DOWNLOAD_BYTES = 100 * 1024 * 1024
# 結果を再現できるよう、学習データは版を固定して中身の hash で確かめる
TESSDATA_COMMIT = "ced78752cc61322fb554c280d13360b35b8684e4"
TESSDATA = {
    "jpn.traineddata": "6f416b902d129d8cc28e99c33244034b1cf52549e8560f6320b06d317852159a",
    "eng.traineddata": "daa0c97d651c19fba3b25e81317cd697e9908c8208090c94c3905381c23fc047",
}


def groups():
    with open(GROUPS_CSV, encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["url"]]


def pdf_path(row):
    return PDF_DIR / f"{row['group']}.pdf"


def download(path, url, problem_of):
    """確認を通らないファイルは最終の名前で置かない。"""
    if path.exists() and problem_of(path.read_bytes()) is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    r = subprocess.run(["curl", "-sSfL", "-m", "300", "--max-filesize", str(MAX_DOWNLOAD_BYTES), "-o", str(part), url],
                       capture_output=True, text=True)
    problem = r.stderr.strip() if r.returncode != 0 else problem_of(part.read_bytes())
    if problem:
        part.unlink(missing_ok=True)
        sys.exit(f"取得に失敗: {url} → {path}: {problem}")
    part.replace(path)
    print("取得", path.relative_to(ROOT))


def tessdata_problem(name):
    expected = TESSDATA[name]

    def problem_of(data):
        if not data:
            return "空のファイル"
        actual = hashlib.sha256(data).hexdigest()
        return None if actual == expected else f"sha256 が違う: {actual}"
    return problem_of


def main():
    for name in TESSDATA:
        url = f"https://github.com/tesseract-ocr/tessdata/raw/{TESSDATA_COMMIT}/{name}"
        download(TESSDATA_DIR / name, url, tessdata_problem(name))
    for row in groups():
        download(pdf_path(row), row["url"], lambda data: content_problem(".pdf", data))


if __name__ == "__main__":
    main()
