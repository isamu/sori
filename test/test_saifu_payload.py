import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from saifu_payload import (flow_summary, transfers, unseen_share, BLANK_AS_ZERO, BOTH, MANUAL, MODEL_ONLY, cells_number, confirmed, failed_checks, fully_agreed, headline, label_fields, ITEMIZED, INDIVIDUAL, detail_check, detail_targets, payee_totals, person_details, HQ, issues, leaders, parties,
                           saifu_payload, settle, slices, spend_mismatch)

# 新時代政策研究会 2025 年分 その13（PDF の 140 ページ。読み手 2 つと目視で一致を確かめた値）
SHINJIDAI_13 = [
    ("1 経常経費", None), ("(1) 人件費", 0), ("(2) 光熱水費", 0), ("(3) 備品・消耗品費", 3982706), ("(4) 事務所費", 5184332),
    ("小計", 9167038), ("2 政治活動費", None), ("(1) 組織活動費", 0), ("(2) 選挙関係費", 0),
    ("(3) 機関紙誌の発行その他の事業費", 42551457), ("ア 機関紙誌の発行事業費", 0), ("イ 宣伝事業費", 42551457),
    ("ウ 政治資金パーティー開催事業費", 0), ("エ その他の事業費", 0), ("(4) 調査研究費", 0), ("(5) 寄附・交付金", 2724720),
    ("(6) その他の経費", 0), ("小計", 45276177), ("合計", 54443215),
]
# 自由民主党奈良県第二選挙区支部 2025 年分 その2（訂正後の値）
NARA_2 = [
    ("収入総額", 194165614), ("（前年からの繰越額）", 50658532), ("（本年の収入額）", 143507082), ("支出総額", 135463611),
    ("翌年への繰越額", 58702003), ("金額", 1672600), ("員数", 1536), ("（ア）個人からの寄附", 50140920), ("（うち特定寄附）", 0),
    ("（イ）法人その他の団体からの寄附", 65626000), ("（ウ）政治団体からの寄附", 5260000), ("小計 （ア）＋（イ）＋（ウ）", 121026920),
    ("（寄附のうち寄附のあっせんによるもの）", 0), ("イ 政党匿名寄附", 0), ("合計 （ア＋イ）", 121026920),
]


def answer(rows, corrected=False, notes=""):
    return {"page_title": "", "rows": [{"label": l, "value": v} for l, v in rows], "corrected": corrected, "notes": notes}


def entry(group, kind, page, rows, **kw):
    return {"group": group, "kind": kind, "page": page, "model": "m", "read_at": "t", "answer": answer(rows, **kw)}


def group_row(person, group, **kw):
    base = {"person": person, "party": "党", "role": "代表", "group": group, "kind": "資金管理団体", "filer": "総務省", "url": "u", "note": ""}
    return {**base, **kw}


class CellsNumberTest(unittest.TestCase):
    def test_right_aligned_digits(self):
        self.assertEqual(cells_number("     3982706"), 3982706)
        self.assertEqual(cells_number("           0"), 0)

    def test_unreadable_or_gapped_or_empty(self):
        for cells in ("    39?2706", "  4  5  9  3", "            ", "", "5         6 ", "3982706     "):
            self.assertIsNone(cells_number(cells), cells)


class LabelFieldsTest(unittest.TestCase):
    def test_spending_summary_maps_every_field(self):
        values = label_fields("その13", answer(SHINJIDAI_13)["rows"])
        self.assertEqual(values["supplies"], 3982706)
        self.assertEqual(values["events_total"], 42551457)
        self.assertEqual(values["other_events"], 0)
        self.assertEqual(values["donations"], 2724720)
        self.assertEqual(values["political_subtotal"], 45276177)
        self.assertEqual(len(values), 17)

    def test_income_summary_maps_every_field(self):
        values = label_fields("その2", answer(NARA_2)["rows"])
        self.assertEqual(values["party_fee"], 1672600)
        self.assertEqual(values["don_subtotal"], 121026920)
        self.assertEqual(values["don_total"], 121026920)
        self.assertEqual(len(values), 15)

    def test_wording_of_other_forms(self):
        rows = answer([("（３）機関紙誌の発行その他の事業", 5), ("ア　機関紙誌の発行事業費", 0), ("イ　宣伝事業費", 5),
                       ("ウ　政治資金パーティ開催事業費", 0), ("エ　その他の事業費", 0)])["rows"]
        self.assertEqual(label_fields("その13", rows), {"events_total": 5, "newsletter": 0, "publicity": 5, "party_events": 0, "other_events": 0})

    def test_blank_rows_only_fill_the_next_field(self):
        rows = answer([("（1）人件費", None), ("（2）光熱水費", None), ("（3）備品・消耗品費", 3)])["rows"]
        self.assertEqual(label_fields("その13", rows), {"personnel": None, "utilities": None, "supplies": 3})
        heading = answer([("収入総額", 1), ("（前年からの繰越額）", 1), ("（本年の収入額）", 0), ("支出総額", 0), ("翌年への繰越額", 1),
                          ("(1) 個人の負担する党費又は会費", None), ("金額", 7)])["rows"]
        values = label_fields("その2", heading)
        self.assertEqual(values["party_fee"], 7)
        self.assertNotIn("don_individual", values)

    def test_blank_is_settled_as_zero_and_reported(self):
        fields = settle("その13", {"personnel": None, "supplies": 3}, [], {})
        self.assertEqual(fields["personnel"], {"value": 0, "how": BLANK_AS_ZERO, "reason": ""})

    def test_unknown_and_empty_rows_are_skipped(self):
        self.assertEqual(label_fields("その13", answer([("見出し", None), ("関係ない行", 5), ("(1) 人件費", 7)])["rows"]), {"personnel": 7})
        self.assertEqual(label_fields("その13", []), {})


class ChecksTest(unittest.TestCase):
    def test_known_pages_add_up(self):
        self.assertEqual(failed_checks("その13", label_fields("その13", answer(SHINJIDAI_13)["rows"])), [])
        self.assertEqual(failed_checks("その2", label_fields("その2", answer(NARA_2)["rows"])), [])

    def test_one_misread_digit_breaks_a_sum(self):
        values = label_fields("その13", answer(SHINJIDAI_13)["rows"])
        values["office"] = 5184333
        self.assertEqual([f["field"] for f in failed_checks("その13", values)], ["ordinary_subtotal"])

    def test_missing_field_cannot_be_checked(self):
        values = label_fields("その13", answer(SHINJIDAI_13)["rows"])
        del values["research"]
        problems = failed_checks("その13", values)
        self.assertEqual([(f["field"], f["problem"]) for f in problems], [("political_subtotal", "欄が欠けて確かめられない")])


class SettleTest(unittest.TestCase):
    def test_agreement_with_tesseract_and_manual_override(self):
        model = {"personnel": 0, "supplies": 3982706, "office": 5184332}
        agreed = confirmed("その13", model, [0, 3982706, 9999])
        self.assertEqual(agreed, {"personnel", "supplies"})
        fields = settle("その13", model, [0, 3982706, 9999], {"office": (5184332, "画像で確認")})
        self.assertEqual(fields["supplies"]["how"], BOTH)
        self.assertEqual(fields["office"]["how"], MANUAL)
        self.assertEqual(fields["office"]["reason"], "画像で確認")
        self.assertEqual(settle("その13", model, [], {})["supplies"]["how"], MODEL_ONLY)

    def test_spend_mismatch_between_pages(self):
        def sheet(v):
            return {"fields": {"spend_total": {"value": v}}}
        self.assertFalse(spend_mismatch({"その2": sheet(1), "その13": sheet(1)}))
        self.assertTrue(spend_mismatch({"その2": sheet(1), "その13": sheet(2)}))
        self.assertIsNone(spend_mismatch({"その2": None, "その13": sheet(2)}))


class SlicesTest(unittest.TestCase):
    def test_named_slices_keep_fixed_order_and_rest_collects_the_others(self):
        spend = {"personnel": 10, "office": 0, "organization": 0, "publicity": 60, "donations": 0, "election": 0,
                 "supplies": 0, "research": 20, "other": 10, "utilities": 0}
        got = slices(spend)
        self.assertEqual([s["key"] for s in got], ["personnel", "publicity", "rest"])
        self.assertEqual([s["yen"] for s in got], [10, 60, 30])
        self.assertAlmostEqual(sum(s["share"] for s in got), 1.0)


class FullyAgreedTest(unittest.TestCase):
    def test_every_read_field_must_agree_or_be_checked(self):
        def sheet(*hows):
            return {"fields": {str(i): {"how": h} for i, h in enumerate(hows)}}
        self.assertTrue(fully_agreed(sheet(BOTH, BOTH, BLANK_AS_ZERO)))
        self.assertTrue(fully_agreed(sheet(BOTH, MANUAL)))
        self.assertFalse(fully_agreed(sheet(BOTH, MODEL_ONLY)))
        self.assertFalse(fully_agreed(sheet(MANUAL)))
        self.assertFalse(fully_agreed(sheet()))


class HeadlineTest(unittest.TestCase):
    def person(self, name, spend, groups=("g",)):
        total = sum(spend.values())
        return {"person": name, "spend": spend, "spend_total": total, "top": max(spend, key=spend.get) if total else None, "groups": list(groups)}

    def test_gap_between_largest_and_smallest_and_who_spent_less_than_the_top_use(self):
        people = [self.person("A", {"publicity": 80, "office": 20}), self.person("B", {"office": 50}),
                  self.person("C", {"office": 4}), self.person("D", {"office": 0}, groups=())]
        h = headline(people)
        self.assertEqual((h["top"], h["top_use"], h["top_use_yen"], h["bottom"], h["ratio"]), ("A", "publicity", 80, "C", 25))
        self.assertEqual((h["below_top_use"], h["spent_people"], h["no_group"]), (2, 3, ["D"]))

    def test_nobody_spent(self):
        self.assertIsNone(headline([self.person("D", {"office": 0}, groups=())]))
        self.assertIsNone(headline([]))


class DetailTargetsTest(unittest.TestCase):
    def test_largest_itemized_use_per_leader_and_the_groups_that_spent_on_it(self):
        def sheet(**values):
            return {"page": 9, "fields": {k: {"value": v} for k, v in values.items()}}
        results = [{"person": "A", "group": "a1", "sheets": {"その13": sheet(personnel=90, publicity=5)}},
                   {"person": "A", "group": "a2", "sheets": {"その13": sheet(publicity=7, office=8)}},
                   {"person": "B", "group": "b1", "sheets": {"その13": None}},
                   {"person": "A", "group": "A党本部", "sheets": {"その13": sheet(publicity=999)}}]
        people = [{"person": "A", "groups": ["a1", "a2"], "spend_total": 110, "spend": {**{k: 0 for k in ITEMIZED}, "publicity": 12, "office": 8}},
                  {"person": "B", "groups": ["b1"], "spend_total": 0, "spend": {k: 0 for k in ITEMIZED}}]
        got = detail_targets(people, results)
        self.assertEqual([(t["group"], t["category"], t["summary_yen"]) for t in got], [("a1", "publicity", 5), ("a2", "publicity", 7)])

    def test_donations_are_read_as_well_but_only_once(self):
        def sheet(**values):
            return {"page": 9, "fields": {k: {"value": v} for k, v in values.items()}}
        results = [{"person": "A", "group": "a1", "sheets": {"その13": sheet(publicity=50, donations=3)}},
                   {"person": "A", "group": "a2", "sheets": {"その13": sheet(publicity=1)}}]
        base = {"person": "A", "groups": ["a1", "a2"], "spend_total": 54}
        people = [{**base, "spend": {**{k: 0 for k in ITEMIZED}, "publicity": 51, "donations": 3}}]
        got = [(t["group"], t["category"]) for t in detail_targets(people, results)]
        self.assertEqual(got, [("a1", "publicity"), ("a2", "publicity"), ("a1", "donations")])
        top_is_donations = [{**base, "spend": {**{k: 0 for k in ITEMIZED}, "donations": 3}}]
        self.assertEqual([t["category"] for t in detail_targets(top_is_donations, results)], ["donations"])

    def test_person_details_can_pick_one_category(self):
        entries = [{"person": "A", "group": "g", "category": c, "summary_yen": 0, "pages": []} for c in ("publicity", "donations")]
        self.assertEqual(person_details("A", entries, "donations")["category"], "donations")
        self.assertIsNone(person_details("A", entries, "office"))

    def test_detail_pages_must_add_up_to_the_summary(self):
        def page(other, *yens):
            return {"rows": [{"yen": y} for y in yens], "other_spending": other}
        target = {"summary_yen": 100}
        self.assertTrue(detail_check(target, [page(None, 50, 30), page(20, 0)])["matches"])
        self.assertEqual(detail_check(target, [page(None, 50, 30), page(20, 0)])["items_total"], 100)
        self.assertFalse(detail_check(target, [page(None, 50, 30)])["matches"])
        self.assertFalse(detail_check(target, [page(20, 80, None)])["matches"])
        self.assertFalse(detail_check({"summary_yen": 0}, [])["matches"])
        self.assertTrue(detail_check(target, [page(100)])["matches"])


class PersonDetailsTest(unittest.TestCase):
    def row(self, yen, kind, name=""):
        return {"purpose": "p", "yen": yen, "date": "", "payee_kind": kind, "payee_name": name}

    def test_payees_are_summed_and_individuals_are_never_named(self):
        pages = [{"page": 3, "other_spending": 5, "rows": [self.row(50, "company", "X社"), self.row(20, "company", "X社 "),
                                                         self.row(15, "organization", "Y会"), self.row(10, INDIVIDUAL, "")]}]
        entries = [{"person": "A", "group": "a1", "category": "publicity", "summary_yen": 100, "pages": pages}]
        d = person_details("A", entries)
        self.assertEqual(d["payees"], [{"name": "X社", "yen": 70, "count": 2}, {"name": "Y会", "yen": 15, "count": 1}])
        self.assertEqual((d["individual_yen"], d["small_yen"], d["items"], d["matches"], d["unmatched"]), (10, 5, 4, True, []))

    def test_spellings_of_the_same_company_are_merged(self):
        rows = [self.row(10, "company", "PoliLab(同)"), self.row(5, "company", "ＰｏｌｉＬａｂ(同)"), self.row(3, "company", "ポリ ラボ合同会社"),
                self.row(2, "company", "㈱カエカ"), self.row(1, "company", "株式会社カエカ")]
        self.assertEqual(payee_totals(rows), [{"name": "PoliLab(同)", "yen": 15, "count": 2}, {"name": "ポリラボ(同)", "yen": 3, "count": 1},
                                              {"name": "(株)カエカ", "yen": 3, "count": 2}])

    def test_mismatch_is_reported_with_pages(self):
        entries = [{"person": "A", "group": "a1", "category": "office", "summary_yen": 999,
                    "pages": [{"page": 7, "other_spending": None, "rows": [self.row(10, "company", "Z")]}]}]
        d = person_details("A", entries)
        self.assertFalse(d["matches"])
        self.assertEqual(d["unmatched"], [{"group": "a1", "summary_yen": 999, "items_total": 10, "pages": [7], "no_duty": False}])
        none = person_details("A", [{**entries[0], "pages": []}])
        self.assertTrue(none["unmatched"][0]["no_duty"])
        political = person_details("A", [{**entries[0], "category": "publicity", "pages": []}])
        self.assertFalse(political["unmatched"][0]["no_duty"])
        self.assertIsNone(person_details("B", entries))

    def test_top_payees_are_capped(self):
        rows = [self.row(i, "company", f"c{i}") for i in range(1, 9)]
        d = person_details("A", [{"person": "A", "group": "g", "category": "office", "summary_yen": 36, "pages": [{"page": 1, "other_spending": 0, "rows": rows}]}])
        self.assertEqual([p["name"] for p in d["payees"]], ["c8", "c7", "c6", "c5", "c4"])
        self.assertEqual(d["more_payees"], 3)


class PartyTest(unittest.TestCase):
    def sheet(self, income, spend):
        return {"fields": {"income_year": {"value": income, "how": BOTH}, "spend_total": {"value": spend, "how": BOTH}}}

    def test_party_hq_is_kept_out_of_the_leader_and_compared_with_the_subsidy(self):
        rows = [{"person": "A", "party": "P", "role": "代表", "group": "a1", "kind": "資金管理団体", "note": ""},
                {"person": "A", "party": "P", "role": "代表", "group": "P党本部", "kind": HQ, "note": ""},
                {"person": "B", "party": "Q", "role": "委員長", "group": "Q党中央委員会", "kind": HQ, "note": ""}]
        results = [{"person": "A", "group": "a1", "sheets": {"その2": None, "その13": None}},
                   {"person": "A", "group": "P党本部", "sheets": {"その2": self.sheet(200, 150), "その13": None}},
                   {"person": "B", "group": "Q党中央委員会", "sheets": {"その2": self.sheet(400, 390), "その13": None}}]
        self.assertEqual([p["groups"] for p in leaders(rows, results)], [["a1"]])
        got = parties(rows, results, [{"party_2025": "P党", "subsidy_yen": "50"}, {"party_2025": "Q党", "subsidy_yen": "0"}])
        self.assertEqual([(g["party"], g["income_year"], g["subsidy"], g["subsidy_share"]) for g in got],
                         [("Q党", 400, 0, 0.0), ("P党", 200, 50, 0.25)])

    def test_party_hq_issue_says_only_the_income_sheet_is_used(self):
        result = {"kind": HQ, "sheets": {"その2": None, "その13": None}, "mismatch": None}
        self.assertEqual(issues(result)[-1], "党の本部は、収支の総括表（その2）の 1 年の収入と支出だけを使った（分冊の 1 冊目だけを読んだ）")

    def test_party_without_reading_or_subsidy(self):
        rows = [{"person": "C", "party": "R", "role": "", "group": "R党本部", "kind": HQ, "note": ""}]
        got = parties(rows, [], [])
        self.assertEqual((got[0]["income_year"], got[0]["subsidy"], got[0]["subsidy_share"]), (None, None, None))


class PayloadTest(unittest.TestCase):
    def payload(self):
        groups = [group_row("A", "a1"), group_row("A", "a2"), group_row("B", "", note="団体なし")]
        pages = [{"group": "a1", "kind": "その13", "page": "140", "pdf_pages": "161"},
                 {"group": "a1", "kind": "その2", "page": "2", "pdf_pages": "161"},
                 {"group": "a2", "kind": "その13", "page": "5", "pdf_pages": "9"},
                 {"group": "a2", "kind": "その2", "page": "", "pdf_pages": "9"}]
        small = [("(1) 人件費", 100), ("(2) 光熱水費", 0), ("(3) 備品・消耗品費", 0), ("(4) 事務所費", 0), ("小計", 100), ("合計", 100)]
        llm = [entry("a1", "その13", 140, SHINJIDAI_13), entry("a1", "その2", 2, NARA_2, corrected=True), entry("a2", "その13", 5, small)]
        ocr = [{"group": "a1", "kind": "その13", "cells": "     3982706"}]
        checks = [{"group": "a2", "kind": "その13", "field": "personnel", "value": "100", "reason": "画像で確認"}]
        return saifu_payload(groups, pages, llm, ocr, checks)

    def test_leaders_sum_groups_and_pick_top_use(self):
        a, b = self.payload()["leaders"]
        self.assertEqual(a["groups"], ["a1", "a2"])
        self.assertEqual(a["spend"]["publicity"], 42551457)
        self.assertEqual(a["spend"]["personnel"], 100)
        self.assertEqual(a["spend_total"], 54443215 + 100)
        self.assertEqual(a["top"], "publicity")
        self.assertAlmostEqual(a["top_share"], 42551457 / (54443215 + 100))
        self.assertEqual(a["income"]["don_corporate"], 65626000)
        self.assertEqual(a["income"]["rest"], 143507082 - 121026920 - 1672600)
        self.assertEqual((b["groups"], b["spend_total"], b["top"], b["note"], b["slices"]), ([], 0, None, "団体なし", []))

    def test_groups_record_how_each_value_was_settled(self):
        a1, a2 = self.payload()["groups"]
        self.assertEqual(a1["sheets"]["その13"]["fields"]["supplies"]["how"], BOTH)
        self.assertTrue(a1["sheets"]["その2"]["corrected"])
        self.assertEqual(a1["pdf_pages"], 161)
        self.assertIsNone(a2["sheets"]["その2"])
        self.assertEqual(a2["sheets"]["その13"]["fields"]["personnel"]["how"], MANUAL)
        self.assertTrue(a2["sheets"]["その13"]["failed"])

    def test_issues_are_written_out(self):
        a1, a2 = self.payload()["groups"]
        self.assertEqual(a1["issues"], ["収支の総括表（その2）（PDF の 2 ページ）：訂正線で消して書き直した数字がある（訂正後の数字を使った）",
                                        "収支の総括表の支出総額と、支出の総括表の合計が食い違う"])
        self.assertIn("収支の総括表（その2）のページが見つからなかった", a2["issues"])
        self.assertIn("支出の総括表（その13）（PDF の 5 ページ）：人件費は 100 円とした。画像で確認", a2["issues"])
        self.assertTrue(any("欄が欠けて確かめられない" in line for line in a2["issues"]))

    def test_no_spending_page_when_nothing_was_spent(self):
        groups = [group_row("A", "a1")]
        pages = [{"group": "a1", "kind": "その2", "page": "2", "pdf_pages": "5"}, {"group": "a1", "kind": "その13", "page": "", "pdf_pages": "5"}]
        zero = [("収入総額", 10), ("（前年からの繰越額）", 10), ("（本年の収入額）", 0), ("支出総額", 0), ("翌年への繰越額", 10)]
        g, = saifu_payload(groups, pages, [entry("a1", "その2", 2, zero)], [], [])["groups"]
        self.assertIn("支出が 0 円なので、支出の総括表（その13）は出ていない", g["issues"])
        self.assertFalse(any("見つからなかった" in line for line in g["issues"]))

    def test_effort_counts(self):
        e = self.payload()["effort"]
        self.assertEqual((e["groups"], e["people"], e["pdf_pages"], e["summary_pages"]), (2, 1, 170, 3))
        self.assertEqual((e["both_full_pages"], e["corrected_pages"], e["both"], e["manual"]), (0, 1, 1, 1))

    def test_no_groups(self):
        self.assertEqual(saifu_payload([], [], [], [], [])["effort"]["groups"], 0)


if __name__ == "__main__":
    unittest.main()


class UnseenAndTransfersTest(unittest.TestCase):
    def person(self, name="A", groups=("後援会", "第１区支部"), party="P党", spend=None):
        spend = spend or {"personnel": 30, "office": 20, "publicity": 50}
        return {"person": name, "groups": list(groups), "party": party, "spend": spend, "spend_total": sum(spend.values())}

    def test_unseen_share_is_personnel_plus_office(self):
        self.assertEqual(unseen_share(self.person()), 0.5)
        self.assertIsNone(unseen_share(self.person(spend={"personnel": 0, "office": 0})))

    def entry(self, rows, category="donations", person="A", group="後援会"):
        return {"person": person, "group": group, "category": category, "pages": [{"rows": rows}]}

    def row(self, name, yen, kind="organization"):
        return {"payee_kind": kind, "payee_name": name, "yen": yen}

    def test_flows_are_summed_and_classified(self):
        entries = [self.entry([self.row("第1区支部", 100), self.row("第１区支部", 50), self.row("Ｐ党", 70), self.row("Q会", 10),
                               self.row("R党S県連合", 8), self.row("T後援会", 6), self.row("U協会", 4),
                               self.row("", 5), self.row("個人", 99, "individual")]),
                   self.entry([self.row("Q会", 999)], category="publicity"),
                   self.entry([self.row("Q会", 999)], person="Z")]
        flows = transfers([self.person()], entries)
        self.assertEqual([(f["to"], f["yen"], f["kind"]) for f in flows],
                         [("第1区支部", 150, "own"), ("P党", 70, "party"), ("Q会", 10, "supporters"), ("R党S県連合", 8, "branch"),
                          ("T後援会", 6, "supporters"), ("U協会", 4, "other")])
        person = self.person() | {"donation_details": {"summary_yen": 300, "small_yen": 2, "individual_yen": 99}}
        summary = flow_summary([person, self.person("B")], flows)
        self.assertEqual(len(summary), 1)
        self.assertEqual(summary[0]["kinds"][:2], [{"kind": "own", "count": 1, "yen": 150}, {"kind": "party", "count": 1, "yen": 70}])
        self.assertEqual(summary[0]["kinds"][2], {"kind": "supporters", "count": 2, "yen": 16})
        self.assertEqual((summary[0]["total"], summary[0]["top"]["to"]), (300, "第1区支部"))
        self.assertEqual(transfers([self.person()], []), [])

