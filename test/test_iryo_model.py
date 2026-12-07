"""templates/iryo_model.js（医療費シミュレーターの計算）を node で動かして確かめる。node がなければ飛ばす。"""
import csv, json, random, shutil, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from iryo_payload import inputs_by_key, iryo_payload

MODEL = ROOT / "templates" / "iryo_model.js"
NODE = shutil.which("node")
TOLERANCE_CHO = 0.05
SMALL_TOLERANCE_CHO = 0.005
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
    deltas: Object.fromEntries(m.PRESETS.map(p => [p.key, m.presetDelta(data, s, p)])),
    total: m.scenarioOf(data, s).uses.reduce((t, u) => t + u.cho, 0),
    sources_total: m.scenarioOf(data, s).sources.reduce((t, u) => t + u.cho, 0),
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


V = inputs_by_key(rows("simulation_inputs.csv"))
OKU_PER_CHO = 10_000


def future_by_hand():
    """CSV の人口と医療費から、モデルを通さずに 2040 年の医療費と収支を出す。"""
    grow = {k: V[f"pop2040_{k}"] / V[f"pop2023_{k}"] for k in ("age0", "age15", "age65", "age75")}
    cost_now = {"age0": V["medical_0to14"], "age15": V["medical_15to44"] + V["medical_45to64"],
                "age65": V["medical_65plus"] - V["medical_75plus"], "age75": V["medical_75plus"]}
    total = sum(cost_now[k] * grow[k] for k in grow) / OKU_PER_CHO
    cost_grow = total / (V["medical_total"] / OKU_PER_CHO)
    premiums = (V["fund_premium_insured"] + V["fund_premium_employer"]) / OKU_PER_CHO * grow["age15"]
    patient = V["fund_other"] / OKU_PER_CHO * cost_grow
    return {"grow": grow, "total": total, "cost_grow": cost_grow, "premiums": premiums, "patient": patient,
            "balance": premiums + BASE["tax"] + patient - total}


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
class FutureTest(unittest.TestCase):
    def test_future_sources_still_cover_uses(self):
        r = one(state={"y2040": True})
        self.assertAlmostEqual(r["sources_total"], r["total"], delta=TOLERANCE_CHO)

    def test_future_balance_from_csv(self):
        expected = future_by_hand()
        r = one(state={"y2040": True})
        self.assertAlmostEqual(r["total"], expected["total"], delta=TOLERANCE_CHO)
        self.assertAlmostEqual(r["balance"], expected["balance"], delta=TOLERANCE_CHO)
        self.assertLess(r["balance"], one()["balance"])

    def test_future_button_effects_from_csv(self):
        expected = future_by_hand()
        deltas = one(state={"y2040": True})["deltas"]
        self.assertAlmostEqual(deltas["work2"], expected["premiums"], delta=TOLERANCE_CHO)
        self.assertAlmostEqual(deltas["kogaku"], V["kogaku_total"] * expected["cost_grow"], delta=SMALL_TOLERANCE_CHO)
        self.assertAlmostEqual(deltas["child"], V["medical_0to14"] / OKU_PER_CHO * 0.25 * expected["grow"]["age0"], delta=SMALL_TOLERANCE_CHO)
        self.assertAlmostEqual(deltas["ten"], expected["total"] - expected["patient"], delta=TOLERANCE_CHO)

    def test_future_keeps_presets_working(self):
        self.assertEqual(one(press=["kogaku"], state={"y2040": True})["active"], ["kogaku"])


@unittest.skipUnless(NODE, "node がない")
class DeltaTest(unittest.TestCase):
    def test_delta_is_balance_after_press_minus_now(self):
        runs = [{"press": [], "state": st} for st in ({}, {"y2040": True}, {"workPct": 100, "companyPct": 100})]
        for run, r in zip(runs, run_model(runs)):
            for key, d in r["deltas"].items():
                after = one(press=[key], state=run["state"])["balance"]
                self.assertAlmostEqual(d, after - r["balance"], places=9, msg=(run["state"], key))

    def test_active_preset_delta_undoes_it(self):
        r = one(press=["kogaku"])
        self.assertAlmostEqual(r["deltas"]["kogaku"], -DATA["medical"]["kogaku_cho"], delta=TOLERANCE_CHO)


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
