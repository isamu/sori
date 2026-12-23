import csv, json, re, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from saifu_html import unseen_section, DISTRICT_DEPOSIT_YEN, STUB_WIDTH, deposit_line, headline_section, small_money_section, page_body, pct, stacked_bar, visible_parts, yen_text
from saifu_payload import saifu_payload


def rows(name):
    with open(ROOT / "saifu" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def payload():
    llm = json.loads((ROOT / "saifu" / "llm_2025.json").read_text(encoding="utf-8"))
    return saifu_payload(rows("groups_2025.csv"), rows("pages_2025.csv"), llm, rows("ocr_2025.csv"), rows("checks_2025.csv"))


class TextTest(unittest.TestCase):
    def test_yen_text(self):
        self.assertEqual(yen_text(189906826), "1 億 8,991 万円")
        self.assertEqual(yen_text(100_000_000), "1 億円")
        self.assertEqual(yen_text(82_020_000), "8,202 万円")
        self.assertEqual(yen_text(264000), "26 万円")
        self.assertEqual(yen_text(9000), "9,000 円")
        self.assertEqual(yen_text(0), "0 円")

    def test_pct(self):
        self.assertEqual(pct(0.41), "41.0%")
        self.assertEqual(pct(1), "100.0%")


class BarTest(unittest.TestCase):
    def test_widths_follow_the_shared_scale(self):
        parts = visible_parts([("a", 50, "A"), ("b", 25, "B"), ("c", 0, "C")], 100)
        self.assertEqual(parts, [("a", "50.000%", "A"), ("b", "25.000%", "B")])

    def test_slivers_are_dropped_and_an_all_sliver_bar_becomes_one_stub(self):
        self.assertEqual(visible_parts([("a", 50, "A"), ("b", 0.1, "B")], 100), [("a", "50.000%", "A")])
        self.assertEqual(visible_parts([("a", 1, "A"), ("b", 2, "B")], 10_000), [("b", STUB_WIDTH, "B")])
        self.assertEqual(visible_parts([("a", 0, "A")], 100), [])

    def test_tooltips_are_escaped(self):
        html = stacked_bar([("a", 10, '<b>"x"</b>')], 10, "棒 & 図")
        self.assertIn("&lt;b&gt;&quot;x&quot;&lt;/b&gt;", html)
        self.assertIn('aria-label="棒 &amp; 図"', html)


class PageTest(unittest.TestCase):
    def test_page_has_no_template_markers_and_names_every_leader_with_money(self):
        p = payload()
        html = page_body(p)
        self.assertIsNone(re.search(r"\{\{|__[A-Z_]+__", html))
        for person in p["leaders"]:
            self.assertIn(person["person"], html)

    def test_headline_is_empty_without_spending(self):
        self.assertEqual(headline_section(None, {}), "")


if __name__ == "__main__":
    unittest.main()


class SmallMoneyTest(unittest.TestCase):
    def party(self, name, income, subsidy):
        return {"party": name, "person": "x", "income_year": income, "spend_total": income,
                "subsidy": subsidy, "subsidy_share": subsidy / income if subsidy is not None else None}

    def test_parties_are_compared_and_people_without_a_group_are_named(self):
        payload = {"parties": [self.party("大党", 1000, 400), self.party("小党", 10, None)],
                   "leaders": [{"person": "甲", "groups": [], "spend_total": 0}, {"person": "乙", "groups": ["g"], "spend_total": 50}]}
        html = small_money_section(payload)
        self.assertIn("100 倍ちがう", html)
        self.assertIn("うち交付金 40.0%", html)
        self.assertIn("交付金なし", html)
        self.assertIn("甲さんは、党首として自分の団体を持っていない", html)
        self.assertNotIn("乙さんは", html)

    def test_section_is_empty_without_party_readings(self):
        self.assertEqual(small_money_section({"parties": [self.party("党", None, None) | {"income_year": None}], "leaders": []}), "")

    def test_deposit_comparison_uses_the_smallest_spender_under_one_deposit(self):
        people = [{"person": "甲", "spend_total": 300_000}, {"person": "乙", "spend_total": 0}, {"person": "丙", "spend_total": DISTRICT_DEPOSIT_YEN}]
        self.assertIn("甲さん", deposit_line(people))
        self.assertIn("その 10 倍", deposit_line(people))
        self.assertEqual(deposit_line([{"person": "丙", "spend_total": DISTRICT_DEPOSIT_YEN}]), "")


class UnseenSectionTest(unittest.TestCase):
    def person(self, name, personnel, office, other):
        spend = {"personnel": personnel, "office": office, "publicity": other}
        total = sum(spend.values())
        return {"person": name, "spend": spend, "spend_total": total, "unseen_share": (personnel + office) / total if total else None}

    def flow(self, to, yen, kind="other", who="甲"):
        return {"person": who, "from": "甲会", "to": to, "yen": yen, "kind": kind}

    def test_people_are_sorted_by_unseen_share_and_flows_are_summarised(self):
        flows = [self.flow("甲支部", 200, "own"), self.flow("党", 100, "party")]
        summary = [{"person": "甲", "total": 350, "small_yen": 50, "individual_yen": 0, "top": flows[0],
                    "kinds": [{"kind": "own", "count": 1, "yen": 200}, {"kind": "party", "count": 1, "yen": 100}]}]
        payload = {"leaders": [self.person("乙", 10, 0, 90), self.person("甲", 50, 30, 20) | {"donation_details": {"matches": True}}, self.person("丙", 0, 0, 0)],
                   "slices": ["personnel", "office", "publicity", "rest"], "transfers": flows, "flowSummary": summary}
        html = unseen_section(payload)
        self.assertLess(html.index(">甲 <span"), html.index(">乙 <span"))
        self.assertNotIn(">丙 <span", html)
        self.assertIn("80.0%", html)
        self.assertIn("甲さんの 1 年の支出のうち 200 円は、自分の団体から自分の団体へ", html)
        self.assertIn("同じ党首の団体 1 件・党首が率いる党 1 件", html)
        self.assertIn("いちばん多い行き先：甲支部（200 円）", html)
        self.assertIn("明細を書かない少額・個人 50 円", html)
        self.assertIn("（1 人分）。明細を足すと、どの党首も", html)

    def test_section_without_spending_or_flows(self):
        self.assertEqual(unseen_section({"leaders": [self.person("丙", 0, 0, 0)], "slices": ["rest"], "transfers": []}), "")
        html = unseen_section({"leaders": [self.person("乙", 1, 0, 1)], "slices": ["personnel", "office", "rest"], "transfers": []})
        self.assertNotIn("お金の例", html)

