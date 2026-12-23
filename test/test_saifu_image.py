import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from saifu_image import Gray, amount_grid, blocks, cells, pad, read_pgm, regular_series, runs, text_bands, whiten, write_pgm

WIDTH, HEIGHT = 1600, 600
TABLE_TOP, TABLE_BOTTOM = 100, 500
FIRST_X, STEP_X, SEPARATORS = 300, 88, 13
ROW_LINES = (100, 200, 300, 400, 500)
BLACK, WHITE = 0, 255


def blank():
    return [bytearray([WHITE]) * WIDTH for _ in range(HEIGHT)]


def table(digit_rows=()):
    """点線の縦線が等間隔に並ぶ金額の欄と横の罫線。digit_rows の帯にはマスごとに黒い四角（数字の代わり）。"""
    rows = blank()
    for i in range(SEPARATORS):
        x = FIRST_X + i * STEP_X
        for y in range(TABLE_TOP, TABLE_BOTTOM):
            if (y // 8) % 2 == 0:
                rows[y][x:x + 2] = b"\x00\x00"
    for y in ROW_LINES:
        rows[y][FIRST_X - 100:FIRST_X + STEP_X * SEPARATORS] = bytes([BLACK]) * (STEP_X * SEPARATORS + 100)
    for top in digit_rows:
        for i in range(SEPARATORS - 1):
            x = FIRST_X + i * STEP_X + 30
            for y in range(top, top + 30):
                rows[y][x:x + 20] = bytes([BLACK]) * 20
    return Gray(WIDTH, HEIGHT, b"".join(bytes(r) for r in rows))


class SaifuImageTest(unittest.TestCase):
    def test_pgm_round_trip(self):
        image = table()
        self.assertEqual(read_pgm(write_pgm(image)), image)

    def test_read_pgm_rejects_other_formats(self):
        with self.assertRaises(ValueError):
            read_pgm(b"P6\n1 1\n255\n\x00\x00\x00")

    def test_runs_join_small_gaps(self):
        self.assertEqual(runs([0, 1, 1, 0, 1, 0, 0, 0, 1], lambda v: v > 0, gap=2), [(1, 4), (8, 8)])
        self.assertEqual(runs([], lambda v: v > 0), [])

    def test_regular_series_finds_evenly_spaced_lines_among_noise(self):
        xs = [50, 120, 300, 388, 477, 565, 653, 700, 741, 829]
        self.assertEqual(regular_series(xs), [300, 388, 477, 565, 653, 741, 829])

    def test_amount_grid_on_synthetic_table(self):
        image = table()
        (y0, y1), = blocks(image)
        grid = amount_grid(image, y0, y1)
        self.assertEqual(len(grid), SEPARATORS)
        self.assertTrue(all(abs(g - (FIRST_X + i * STEP_X)) <= 1 for i, g in enumerate(grid)))
        self.assertEqual(len(cells(grid, grid[0])), SEPARATORS - 1)

    def test_amount_grid_is_empty_without_box_column(self):
        image = Gray(WIDTH, HEIGHT, bytes([WHITE]) * WIDTH * HEIGHT)
        self.assertEqual(blocks(image), [])
        self.assertEqual(amount_grid(image, 0, HEIGHT), [])

    def test_whiten_keeps_digits_and_drops_lines(self):
        image = table(digit_rows=(230, 330))
        (y0, y1), = blocks(image)
        grid = amount_grid(image, y0, y1)
        column = whiten(image, grid[0], grid[-1], y0, y1, grid)
        bands = [(a + y0, b + y0) for a, b in text_bands(column)]
        self.assertEqual(len(bands), 2)
        self.assertTrue(abs(bands[0][0] - 230) <= 1 and abs(bands[1][0] - 330) <= 1)

    def test_pad_adds_white_border(self):
        padded = pad(Gray(2, 1, b"\x00\x00"), 3)
        self.assertEqual((padded.width, padded.height), (8, 7))
        self.assertEqual(padded.row(3), bytes([WHITE]) * 3 + b"\x00\x00" + bytes([WHITE]) * 3)


if __name__ == "__main__":
    unittest.main()
