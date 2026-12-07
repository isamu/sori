import csv, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from iryo_payload import AGE_GROUPS, borrowed_share, finance_income_cho, inputs_by_key, salary_bands, iryo_payload


def rows(name):
    with open(ROOT / "zaisei" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def payload():
    return iryo_payload(rows("burden_ratio.csv"), rows("simulation_inputs.csv"))


class ShakaiPayloadTest(unittest.TestCase):
    def test_sources_equal_uses_equal_total(self):
        p = payload()
        total = p["medical"]["total_cho"]
        self.assertAlmostEqual(sum(x["cho"] for x in p["sources"]), total, delta=0.02)
        self.assertAlmostEqual(sum(x["cho"] for x in p["uses"]), total, delta=0.02)

    def test_age_groups_cover_every_age_once(self):
        keys = [k.lstrip("-") for _, _, ks in AGE_GROUPS for k in ks]
        self.assertEqual(sorted(keys), sorted(["medical_0to14", "medical_15to44", "medical_45to64", "medical_65plus", "medical_75plus", "medical_75plus"]))
        self.assertTrue(all(x["cho"] > 0 for x in payload()["uses"]))

    def test_borrowed_share_by_hand(self):
        # 赤字 4、税 16 → 税でまかなうはずの 20 のうち 4 が借金 = 0.2
        self.assertEqual(borrowed_share({"fiscal_deficit_pct": "4", "tax_burden_pct": "16"}), 0.2)
        self.assertEqual(borrowed_share({"fiscal_deficit_pct": "0", "tax_burden_pct": "16"}), 0)

    def test_debt_is_part_of_public_money(self):
        parts = {x["key"]: x["cho"] for x in payload()["sources"]}
        self.assertGreater(parts["debt"], 0)
        self.assertGreater(parts["tax"], parts["debt"])

    def test_higher_salary_line_has_fewer_people_and_less_money(self):
        bands = salary_bands(inputs_by_key(rows("simulation_inputs.csv")))
        self.assertEqual([b["line_man"] for b in bands], [1000, 1500, 2000, 2500])
        for lower, higher in zip(bands, bands[1:]):
            self.assertGreater(lower["people_man"], higher["people_man"])
            self.assertGreater(lower["above_cho"], higher["above_cho"])
        self.assertTrue(all(b["above_cho"] > 0 for b in bands))

    def test_salary_above_line_by_hand(self):
        v = {"salary_1000_n": 0, "salary_1000_yen": 0, "salary_1500_n": 0, "salary_1500_yen": 0,
             "salary_2000_n": 0, "salary_2000_yen": 0, "salary_2500_n": 10, "salary_2500_yen": 3000}
        top = salary_bands(v)[-1]
        # 1 万人で給与 3,000 億円 = 1 人 3,000 万円、2,500 万円を超える部分は 1 人 500 万円 → 0.05 兆円
        self.assertEqual(top["people_man"], 1.0)
        self.assertAlmostEqual(top["above_cho"], 0.05)

    def test_finance_income_from_five_percent_levies(self):
        self.assertEqual(finance_income_cho({"haitowari": 300_000, "kabushikiwari": 200_000}), 10.0)

    def test_copay_factor_shrinks_the_nominal_rate(self):
        m = payload()["medical"]
        self.assertGreater(m["cap_factor"], 0.3)
        self.assertLess(m["cap_factor"], 1)
        self.assertEqual(sum(m["koki_shares"].values()), 100)
        self.assertGreater(m["total_cho"], m["age75_cho"] + m["age70to74_cho"] + m["child_cho"])
        self.assertGreater(m["total_cho"], m["patient_cho"])


    def test_future_uses_scale_each_age_by_its_people(self):
        p = payload()
        for now, future in zip(p["uses"], p["future"]["uses"]):
            people = p["future"]["people_man"][now["key"]]
            self.assertAlmostEqual(future["cho"], now["cho"] * people["future"] / people["now"], delta=0.01)

    def test_future_people_by_hand(self):
        from iryo_payload import future_payload
        v = {"pop2023_age0": 1000, "pop2040_age0": 500, "pop2023_age85": 10, "pop2040_age85": 20}
        f = future_payload(v, [{"key": "age0", "label": "0〜14 歳", "cho": 2.0}])
        self.assertEqual(f["uses"][0]["cho"], 1.0)
        self.assertEqual(f["people_man"]["age0"], {"now": 100.0, "future": 50.0})
        self.assertEqual(future_payload({"pop2023_age0": 1234, "pop2040_age0": 1, "pop2023_age85": 1, "pop2040_age85": 1},
                                        [{"key": "age0", "label": "", "cho": 1.0}])["people_man"]["age0"]["now"], 123.4)


if __name__ == "__main__":
    unittest.main()
