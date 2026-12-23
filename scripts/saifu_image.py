"""収支報告書の画像（グレースケールの PGM）から、金額のマスの位置を探す純粋関数。

手書き用の様式では金額は 1 マス 1 桁、マスの区切りは点線の縦線（数字を印字した様式にはマスがない）。
"""
from dataclasses import dataclass

DARK_BELOW = 128
DARK = bytes(1 if v < DARK_BELOW else 0 for v in range(256))
WHITE = 255
DASHED_MIN_SHARE = 0.1
LINE_GAP_PX = 4
# 300dpi でマスの幅は 88px ほど。マスの中の数字と線の間（40px ほど）を等間隔と取り違えないための下限
MIN_CELL_PX = 60
MIN_SEPARATORS = 8
SPACING_TOLERANCE = 0.25
HLINE_SHARE = 0.4
MIN_BAND_PX = 20
BAND_INK_PX = 3
LINE_EDGE_PX = 3
STRIP_PX = 100
REACH_PX = 20
LINE_COLUMN_SHARE = 0.25
BLANK_GAP_PX = 25


@dataclass(frozen=True)
class Gray:
    width: int
    height: int
    pixels: bytes

    def row(self, y, x0=0, x1=None):
        return self.pixels[y * self.width + x0: y * self.width + (self.width if x1 is None else x1)]


def read_pgm(data):
    magic, size, maxval, pixels = data.split(b"\n", 3)
    if magic != b"P5" or maxval != b"255":
        raise ValueError(f"8 ビットの P5 ではない: {magic!r} {maxval!r}")
    width, height = map(int, size.split())
    return Gray(width, height, pixels[: width * height])


def write_pgm(image):
    return b"P5\n%d %d\n255\n" % (image.width, image.height) + image.pixels


def runs(profile, keep, gap=LINE_GAP_PX):
    """keep(value) が真の位置を、gap 以内の隙間はつなげて (始まり, 終わり) の列にする。"""
    out = []
    for i, v in enumerate(profile):
        if not keep(v):
            continue
        if out and i - out[-1][1] <= gap:
            out[-1] = (out[-1][0], i)
        else:
            out.append((i, i))
    return out


def row_ink(image, x0=0, x1=None):
    return [sum(image.row(y, x0, x1).translate(DARK)) for y in range(image.height)]


def column_ink(image, y0, y1):
    return [sum(image.pixels[y0 * image.width + x: y1 * image.width: image.width].translate(DARK)) for x in range(image.width)]


def blocks(image):
    """何も書いていない横の帯で、ページを表ごとのかたまりに分ける。"""
    inked = runs(row_ink(image), lambda v: v > BAND_INK_PX, gap=BLANK_GAP_PX)
    return [(a, b + 1) for a, b in inked]


def centers(spans):
    return [(a + b) / 2 for a, b in spans]


def follow(xs, first, step):
    """first から step おきに、許す幅の中でいちばん近い線をたどる。"""
    series = [first]
    while True:
        expected = series[-1] + step
        near = [x for x in xs if abs(x - expected) <= step * SPACING_TOLERANCE]
        if not near:
            return series
        series.append(min(near, key=lambda x: abs(x - expected)))


def regular_series(xs):
    """ほぼ等間隔に並ぶ最長の線の連なり（金額のマスの区切り）を返す。"""
    best = []
    for i, first in enumerate(xs):
        for second in [x for x in xs[i + 1:] if x - first >= MIN_CELL_PX]:
            series = follow(xs, first, second - first)
            if len(series) > len(best):
                best = series
    return best


def vertical_lines(image, y0, y1):
    height = y1 - y0
    tall = runs(column_ink(image, y0, y1), lambda v: v >= height * DASHED_MIN_SHARE)
    return centers(tall)


def amount_grid(image, y0, y1):
    """表のかたまり y0..y1 の中の、金額のマスの区切りの x 座標（左端から右端まで）。見つからなければ空。"""
    series = regular_series(vertical_lines(image, y0, y1))
    return [round(x) for x in series] if len(series) >= MIN_SEPARATORS else []


def is_line_column(rows, x, share):
    return sum(1 for row in rows if row[x] < DARK_BELOW) >= len(rows) * share


def erase_vertical(rows, grid_x, width):
    """紙の傾きで区切り線の位置がずれるので、決まった帯ごとに線の近くを探して消す。"""
    for top in range(0, len(rows), STRIP_PX):
        strip = rows[top: top + STRIP_PX]
        for gx in grid_x:
            near = range(max(int(gx) - REACH_PX, 0), min(int(gx) + REACH_PX + 1, width))
            for x in [x for x in near if is_line_column(strip, x, LINE_COLUMN_SHARE)]:
                for row in strip:
                    row[max(x - 2, 0): min(x + 3, width)] = bytes([WHITE]) * (min(x + 3, width) - max(x - 2, 0))


def erase_horizontal(rows, width):
    lines = [i for i, row in enumerate(rows) if sum(bytes(row).translate(DARK)) > width * HLINE_SHARE]
    for i in lines:
        for j in range(max(i - LINE_EDGE_PX, 0), min(i + LINE_EDGE_PX + 1, len(rows))):
            rows[j] = bytearray([WHITE]) * width


def whiten(image, x0, x1, y0, y1, grid):
    """金額の欄だけを切り出し、マスの区切りの縦線と横の罫線を白くする。"""
    width = int(x1 - x0)
    rows = [bytearray(image.row(y, int(x0), int(x1))) for y in range(y0, y1)]
    erase_vertical(rows, [gx - x0 for gx in grid], width)
    erase_horizontal(rows, width)
    return Gray(width, y1 - y0, b"".join(bytes(r) for r in rows))


def pad(image, px):
    """tesseract は文字が端に触れると読み落とすので、白い余白を足す。"""
    width = image.width + 2 * px
    blank = bytes([WHITE]) * width
    side = bytes([WHITE]) * px
    body = [side + image.row(y) + side for y in range(image.height)]
    return Gray(width, image.height + 2 * px, blank * px + b"".join(body) + blank * px)


def text_bands(column):
    """金額の欄で数字が書いてある行（y の範囲）。"""
    inked = runs(row_ink(column), lambda v: v > BAND_INK_PX, gap=2)
    return [(a, b + 1) for a, b in inked if b - a >= MIN_BAND_PX]


def crop(image, x0, x1, y0, y1):
    rows = [image.row(y, int(x0), int(x1)) for y in range(y0, y1)]
    return Gray(int(x1) - int(x0), y1 - y0, b"".join(rows))


def cells(grid, x0):
    """マスごとの (左, 右)。x は金額の欄の左端からの位置。"""
    return [(a - x0, b - x0) for a, b in zip(grid, grid[1:])]
