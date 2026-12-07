"""templates/iryo_model.js（医療費シミュレーターの計算）を node で動かして確かめる。node がなければ飛ばす。"""
import csv, json, random, shutil, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from iryo_payload import iryo_payload

MODEL = ROOT / "templates" / "iryo_model.js"
NODE = shutil.which("node")
TOLERANCE_CHO = 0.05
RANDOM_RUNS = 500
RANDOM_SEED = 20261207

# stdin で payload と押す順番の一覧を受け取り、各回の状態・選ばれたボタン・収支・効果の合計を返す
RUNNER = r"""
const m = require(process.argv[1]);
const { data, runs } = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const byKey = Object.fromEntries(m.PRESETS.map(p => [p.key, p]));
const out = runs.map(run => {
  const s = { ...m.DEFAULTS, ...(run.state || {}) };
  run.press.forEach(k => m.togglePresetIn(s, byKey[k]));
  return {
    state: s,
    active: m.PRESETS.filter(p => m.isPresetActive(s, p)).map(p => p.key),
    balance: m.balanceOf(data, s),
    effects_sum: m.effectsOf(data, s).reduce((t, e) => t + e.cho, 0),
    effects: m.effectsOf(data, s).map(e => e.key),
  };
});
process.stdout.write(JSON.stringify(out));
"""


def rows(name):
    with open(ROOT / "zaisei" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


DATA = iryo_payload(rows("burden_ratio.csv"), rows("simulation_inputs.csv"))
BASE = {p["key"]: p["cho"] for p in DATA["sources"]}
TOTAL = sum(p["cho"] for p in DATA["uses"])


def run_model(runs):
    done = subprocess.run([NODE, "-e", RUNNER, str(MODEL)], input=json.dumps({"data": DATA, "runs": runs}),
                          capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def one(press=(), state=None):
    return run_model([{"press": list(press), "state": state}])[0]


@unittest.skipUnless(NODE, "node がない")
class BalanceTest(unittest.TestCase):
    def assertCho(self, actual, expected):
        self.assertAlmostEqual(actual, expected, delta=TOLERANCE_CHO)

    def test_default_balance_is_minus_debt(self):
        r = one()
        self.assertCho(r["balance"], -BASE["debt"])
        self.assertEqual(r["effects"], [])

    def test_ten_wari_moves_everything_but_patient_to_patient(self):
        self.assertCho(one(state={"tenWari": True})["balance"], -BASE["debt"] + TOTAL - BASE["patient"])

    def test_ten_wari_ignores_other_copay_switches(self):
        r = one(state={"tenWari": True, "noKogaku": True, "noChild": True, "koki": "all3"})
        self.assertEqual(r["effects"], ["ten"])

    def test_premiums_double(self):
        r = one(press=["work2"])
        self.assertCho(r["balance"], -BASE["debt"] + BASE["premium_worker"] + BASE["premium_company"])

    def test_premiums_halved_lower_balance(self):
        r = one(press=["workHalf"])
        self.assertCho(r["balance"], -BASE["debt"] - (BASE["premium_worker"] + BASE["premium_company"]) / 2)

    def test_no_kogaku(self):
        self.assertCho(one(press=["kogaku"])["balance"], -BASE["debt"] + DATA["medical"]["kogaku_cho"])

    def test_finance_insurance(self):
        self.assertCho(one(press=["finIns"])["balance"], -BASE["debt"] + DATA["finance_cho"] * 0.05)

    def test_rich_uses_selected_line(self):
        band = next(b for b in DATA["salary"] if b["line_man"] == 1000)
        self.assertCho(one(press=["rich1000"])["balance"], -BASE["debt"] + band["above_cho"] * 0.1)

    def test_all_one_lowers_balance(self):
        self.assertLess(one(state={"koki": "all1"})["balance"], -BASE["debt"])


@unittest.skipUnless(NODE, "node がない")
class PresetTest(unittest.TestCase):
    def test_nothing_active_at_defaults(self):
        self.assertEqual(one()["active"], [])

    def test_shared_dial_presets_are_exclusive(self):
        r = one(press=["work2", "company2"])
        self.assertEqual(r["active"], ["company2"])
        self.assertEqual((r["state"]["workPct"], r["state"]["companyPct"]), (0, 100))

    def test_second_press_resets_group(self):
        r = one(press=["work2", "company2", "company2"])
        self.assertEqual(r["active"], [])
        self.assertEqual((r["state"]["workPct"], r["state"]["companyPct"]), (0, 0))

    def test_independent_presets_combine(self):
        self.assertEqual(sorted(one(press=["finIns", "finTax", "work2", "kogaku"])["active"]),
                         ["finIns", "finTax", "kogaku", "work2"])

    def test_ten_and_copay_presets_clear_each_other(self):
        self.assertEqual(one(press=["kogaku", "child", "ten"])["active"], ["ten"])
        self.assertEqual(one(press=["ten", "kogaku"])["active"], ["kogaku"])

    def test_random_presses_keep_invariants(self):
        rng = random.Random(RANDOM_SEED)
        keys = ["work2", "workHalf", "company2", "rich", "rich1000", "finIns", "finTax", "line", "all3", "kogaku", "child", "ten"]
        runs = [{"press": [rng.choice(keys) for _ in range(rng.randint(0, 8))]} for _ in range(RANDOM_RUNS)]
        groups = [{"work2", "workHalf", "company2"}, {"rich", "rich1000"}, {"line", "all3"}]
        for run, r in zip(runs, run_model(runs)):
            with self.subTest(seed=RANDOM_SEED, press=run["press"]):
                active = set(r["active"])
                self.assertTrue(all(len(active & g) <= 1 for g in groups))
                self.assertFalse("ten" in active and active & {"line", "all3", "kogaku", "child"})
                self.assertAlmostEqual(r["balance"], -BASE["debt"] + r["effects_sum"], delta=TOLERANCE_CHO)


if __name__ == "__main__":
    unittest.main()
