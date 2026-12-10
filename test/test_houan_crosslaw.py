import json, re, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from amendment_checks import amendment_instructions, later_revisions, revision_at, row_labels, run_check, same_day_revisions
from houan_payload import LEAN_CROSSLAW_FILE, amendment_rows, theorem_lines
from law_refs import WHOLE_LAW, check_reference, egov_num, find_references, kanji_num, location_label
import xml.etree.ElementTree as ET

LAWS = ["所得税法", "地方税法"]


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class KanjiNumTest(unittest.TestCase):
    def test_hundreds_and_thousands(self):
        cases = {"三百十四": 314, "百": 100, "百三十八": 138, "七百四十七": 747, "千": 1000, "二千三百": 2300, "十": 10}
        for kanji, n in cases.items():
            self.assertEqual(kanji_num(kanji), n, kanji)

    def test_branch_numbers(self):
        self.assertEqual(egov_num("三百十四", "の二"), "314_2")
        self.assertEqual(egov_num("七百四十七", "の五"), "747_5")
        self.assertEqual(egov_num("二", ""), "2")


class FindReferencesTest(unittest.TestCase):
    def refs(self, text):
        return [(r["law"], r["article"], r["paragraph"], r["item"]) for r in find_references(text, LAWS)]

    def test_law_number_and_chain(self):
        text = "所得税法（昭和四十年法律第三十三号）第二十八条第二項に規定する給与等"
        self.assertEqual(self.refs(text), [("所得税法", "28", "2", None)])

    def test_same_law_follows_the_last_named_law(self):
        text = "地方税法第二十三条第一項第二号に規定する所得割及び同法第五十条の二の規定"
        self.assertEqual(self.refs(text), [("地方税法", "23", "1", "2"), ("地方税法", "50_2", None, None)])

    def test_internal_reference_does_not_reset_same_law(self):
        text = "所得税法第二条第一項第三号に規定する居住者（第十条に規定する者を除く。）及び同法第三十五条"
        self.assertEqual(self.refs(text)[-1], ("所得税法", "35", None, None))

    def test_internal_reference_resets_same_paragraph(self):
        self.assertEqual(self.refs("地方税法第三百十三条第一項の規定。前項の場合において、同項第二号"), [("地方税法", "313", "1", None)])

    def test_same_paragraph_fills_article_and_paragraph(self):
        self.assertEqual(self.refs("地方税法第二百九十二条第一項第十三号に規定する金額及び同項第九号"),
                         [("地方税法", "292", "1", "13"), ("地方税法", "292", "1", "9")])

    def test_quoted_and_heading_references_are_skipped(self):
        self.assertEqual(self.refs("同項中「所得税法第二条」とあるのは「地方税法第三条」とする。"), [])
        self.assertEqual(self.refs("地方税法第三百十四条の二第一項第三号中"), [])

    def test_bare_law_name_is_not_a_reference(self):
        self.assertEqual(self.refs("所得税法の規定により、同法第九条"), [("所得税法", "9", None, None)])

    def test_appendix_table_reference(self):
        laws = ["消費税法"]
        refs = find_references("飲食料品（消費税法別表第一第一号に規定する飲食料品をいう。）", laws)
        self.assertEqual([(r["appendix"], r["article"], r["item"]) for r in refs], [("別表第一", None, "1")])
        self.assertEqual(location_label(refs[0]), "別表第一第1号")

    def test_whole_law_citation_with_its_number_is_kept(self):
        text = "所得税法（昭和四十年法律第三十三号）の期間に関する規定を準用する。ただし、所得税法による。"
        self.assertEqual(self.refs(text), [("所得税法", None, None, None)])
        self.assertEqual(location_label(find_references(text, LAWS)[0]), WHOLE_LAW)

    def test_whole_law_citation_borrows_no_term(self):
        ref = find_references("所得税法（昭和四十年法律第三十三号）に規定する居住者", LAWS)[0]
        root = ET.fromstring("<Law><LawBody><MainProvision><Article Num=\"2\"><Paragraph Num=\"1\"><ParagraphSentence><Sentence>居住者</Sentence></ParagraphSentence></Paragraph></Article></MainProvision></LawBody></Law>")
        self.assertEqual(check_reference(ref, root), {"exists": True, "broken_at": None, "term": None})

    def test_whole_law_then_same_law_article(self):
        text = "地方税法（昭和二十五年法律第二百二十六号）の規定により、同法第九条"
        self.assertEqual(self.refs(text), [("地方税法", None, None, None), ("地方税法", "9", None, None)])

    def test_relative_without_antecedent_is_dropped(self):
        self.assertEqual(self.refs("同法第九条及び同項第二号"), [])

    def test_empty(self):
        self.assertEqual(self.refs(""), [])


REVISIONS = [
    {"law_revision_id": "later", "amendment_enforcement_date": "2029-01-01"},
    {"law_revision_id": "same_b", "amendment_enforcement_date": "2027-04-01"},
    {"law_revision_id": "same_a", "amendment_enforcement_date": "2027-04-01"},
    {"law_revision_id": "undated", "amendment_enforcement_date": None},
    {"law_revision_id": "before", "amendment_enforcement_date": "2026-12-01"},
    {"law_revision_id": "old", "amendment_enforcement_date": "2020-04-01"},
]


class RevisionTest(unittest.TestCase):
    def test_day_before_and_same_day(self):
        self.assertEqual(revision_at(REVISIONS, "2027-04-01", same_day=False), "before")
        self.assertEqual(revision_at(REVISIONS, "2027-04-01", same_day=True), "same_b")
        self.assertEqual(same_day_revisions(REVISIONS, "2027-04-01"), ["same_b", "same_a"])
        self.assertEqual(later_revisions(REVISIONS, "2027-04-01"), ["later"])

    def test_boundaries(self):
        self.assertEqual(revision_at(REVISIONS, "2026-12-02", same_day=False), "before")
        self.assertEqual(revision_at(REVISIONS, "2026-12-01", same_day=False), "old")
        self.assertEqual(same_day_revisions(REVISIONS, "2027-04-02"), [])

    def test_nothing_in_force_raises(self):
        with self.assertRaises(ValueError):
            revision_at(REVISIONS, "2020-04-01", same_day=False)
        with self.assertRaises(ValueError):
            revision_at([], "2027-04-01", same_day=True)


LAW_XML = """<Law><LawBody><MainProvision>
<Article Num="10"><Paragraph Num="1"><ParagraphSentence><Sentence>次に掲げる経費</Sentence></ParagraphSentence>
<Item Num="1"><ItemSentence><Sentence>甲</Sentence></ItemSentence></Item><Item Num="35"><ItemSentence><Sentence>乙</Sentence></ItemSentence></Item></Paragraph></Article>
<Article Num="747_5"><Paragraph Num="1"><ParagraphSentence><Sentence>国税通則法、税理士法第五十六条及び同法第五十六条の規定</Sentence></ParagraphSentence></Paragraph>
<Paragraph Num="2"><ParagraphSentence><Sentence>税理士法第五十六条</Sentence></ParagraphSentence></Paragraph></Article>
</MainProvision>
<SupplProvision AmendLawNum="改正法"><Article Num="2"><Paragraph Num="1"><Item Num="9"><ItemSentence><Sentence>別</Sentence></ItemSentence></Item></Paragraph></Article></SupplProvision>
<SupplProvision><Article Num="2"><Paragraph Num="1"><ParagraphSentence><Sentence>附則</Sentence></ParagraphSentence>
<Item Num="5"><ItemSentence><Sentence>五号</Sentence></ItemSentence></Item><Item Num="6"><ItemSentence><Sentence>六号</Sentence></ItemSentence></Item></Paragraph></Article></SupplProvision>
<AppdxTable><AppdxTableTitle>別表第二（第三十条の十一関係）</AppdxTableTitle><TableStruct><Table>
<TableRow><TableColumn><Sentence>一の九</Sentence><Sentence>市町村長</Sentence></TableColumn><TableColumn><Sentence>事務</Sentence></TableColumn></TableRow>
<TableRow><TableColumn><Sentence>一の十指定都市の長</Sentence></TableColumn><TableColumn><Sentence>事務</Sentence></TableColumn></TableRow>
<TableRow><TableColumn><Sentence>二</Sentence></TableColumn><TableColumn><Sentence>事務</Sentence></TableColumn></TableRow>
</Table></TableStruct></AppdxTable>
<AppdxTable><AppdxTableTitle>別表第二十</AppdxTableTitle><TableStruct><Table>
<TableRow><TableColumn><Sentence>一の十一</Sentence></TableColumn></TableRow></Table></TableStruct></AppdxTable>
</LawBody></Law>"""


class AmendmentCheckTest(unittest.TestCase):
    def test_row_labels_split_label_from_body(self):
        self.assertEqual(row_labels(ET.fromstring(LAW_XML), "別表第二"), ["一の九", "一の十", "二"])

    def test_table_rows_in_order_and_what_follows(self):
        check = {"kind": "table_rows", "table": "別表第二", "present": ["一の九", "一の十"], "followed_by": "二", "absent": ["一の十一"]}
        self.assertTrue(run_check(check, LAW_XML)["ok"])
        self.assertFalse(run_check({**check, "present": ["一の十", "一の九"]}, LAW_XML)["ok"])
        self.assertFalse(run_check({**check, "present": ["一の九", "二"]}, LAW_XML)["ok"])
        self.assertFalse(run_check({**check, "followed_by": None}, LAW_XML)["ok"])
        self.assertTrue(run_check({**check, "present": ["二"], "followed_by": None}, LAW_XML)["ok"])
        result = run_check({**check, "absent": ["二"]}, LAW_XML)
        self.assertEqual((result["ok"], result["unexpected"]), (False, ["二"]))

    def test_duplicated_labels_fail(self):
        doubled = LAW_XML.replace("<Sentence>二</Sentence>", "<Sentence>一の十</Sentence>")
        check = {"kind": "table_rows", "table": "別表第二", "present": ["一の九"], "followed_by": "一の十", "absent": []}
        result = run_check(check, doubled)
        self.assertEqual((result["ok"], result["duplicated"]), (False, ["一の十"]))

    def test_missing_table_is_an_error_not_a_pass(self):
        result = run_check({"kind": "table_rows", "table": "別表第三", "present": [], "followed_by": None, "absent": ["一"]}, LAW_XML)
        self.assertEqual(result["ok"], False)
        self.assertIn("error", result)

    def test_phrase_must_appear_exactly_once_in_the_paragraph(self):
        check = {"kind": "phrase", "article": "747_5", "paragraph": "1", "phrases": ["及び同法第五十六条"]}
        self.assertTrue(run_check(check, LAW_XML)["ok"])
        self.assertFalse(run_check({**check, "phrases": ["税理士法第五十六条", "地方税法"]}, LAW_XML)["ok"])
        self.assertFalse(run_check({**check, "paragraph": None, "phrases": ["税理士法第五十六条"]}, LAW_XML)["ok"])
        self.assertIn("error", run_check({**check, "paragraph": "9"}, LAW_XML))

    def test_phrase_with_table_requires_the_table(self):
        check = {"kind": "phrase", "article": "747_5", "paragraph": "2", "phrases": ["税理士法第五十六条"], "table": "別表第二"}
        self.assertEqual(run_check(check, LAW_XML)["tables_found"], 1)
        self.assertTrue(run_check(check, LAW_XML)["ok"])
        self.assertFalse(run_check({**check, "table": "別表第三"}, LAW_XML)["ok"])
        self.assertNotIn("tables_found", run_check({k: v for k, v in check.items() if k != "table"}, LAW_XML))

    def test_next_num_items(self):
        check = {"kind": "next_num", "scope": "item", "article": "10", "paragraph": "1", "after": "35", "next": None}
        self.assertTrue(run_check(check, LAW_XML)["ok"])
        self.assertTrue(run_check({**check, "after": "1", "next": "35"}, LAW_XML)["ok"])
        self.assertEqual(run_check({**check, "after": "1", "next": "2"}, LAW_XML)["next"], "35")
        self.assertEqual(run_check({**check, "after": "36"}, LAW_XML)["after_found"], False)
        self.assertIn("error", run_check({**check, "article": "11"}, LAW_XML))

    def test_next_num_articles_and_suppl(self):
        check = {"kind": "next_num", "scope": "article", "after": "10", "next": "747_5"}
        self.assertTrue(run_check(check, LAW_XML)["ok"])
        self.assertFalse(run_check({**check, "next": None}, LAW_XML)["ok"])
        suppl = {"kind": "next_num", "scope": "item", "suppl": True, "article": "2", "paragraph": "1", "after": "6", "next": None}
        self.assertTrue(run_check(suppl, LAW_XML)["ok"])
        self.assertTrue(run_check({"kind": "phrase", "suppl": True, "article": "2", "paragraph": "1", "phrases": ["六号"]}, LAW_XML)["ok"])


class AbsentTest(unittest.TestCase):
    def test_absent_word_passes_and_present_word_fails(self):
        from houan_crosslaw import absent_ok
        root = ET.fromstring(LAW_XML)
        rel = {"law_absent": {"article": "10", "paragraph": "1", "words": ["支援金"]}}
        self.assertTrue(absent_ok(rel, root))
        self.assertFalse(absent_ok({"law_absent": {**rel["law_absent"], "words": ["支援金", "経費"]}}, root))
        self.assertIsNone(absent_ok({}, root))


class AmendmentInstructionsTest(unittest.TestCase):
    SUPP = "\n".join([
        "第十八条　甲法の一部を次のように改正する。", "　　第十条に次の一号を加える。", "　　三十六　経費",
        "　　第二条中「乙」を「丙」に改める。", "　（乙法の一部改正）",
        "第十九条　乙法の一部を次のように改正する。", "　　附則第五条の次に次の一条を加える。", "　（見出し）",
        "　第五条の二　次に掲げる。", "　　　第四条中「丁」を削る。", "　（経過措置）", "第二十条　前条の規定は施行する。"])

    def test_instructions_per_article(self):
        from houan_text import kanji_to_int
        self.assertEqual(amendment_instructions(self.SUPP, kanji_to_int), {
            "附則第18条": ["第十条に次の一号を加える。", "第二条中「乙」を「丙」に改める。"],
            "附則第19条": ["附則第五条の次に次の一条を加える。"]})

    def test_empty(self):
        from houan_text import kanji_to_int
        self.assertEqual(amendment_instructions("", kanji_to_int), {})


class AmendmentRowsTest(unittest.TestCase):
    CHECK = {"id": "A", "supp": "附則", "law": "法", "effective": "2027-04-01", "purpose": "p"}

    def row(self, versions):
        return amendment_rows([self.CHECK], [{"id": "A", "versions": versions}])[0]

    def test_unavailable_versions_do_not_count_either_way(self):
        row = self.row({"前日の版": {"ok": True}, "当日の版（x）": {"ok": None}})
        self.assertEqual((row["ok"], row["complete"], row["versions_checked"], row["versions_unavailable"]), (True, False, 1, 1))
        self.assertTrue(self.row({"前日の版": {"ok": True}})["complete"])

    def test_one_failing_version_fails_the_row(self):
        self.assertFalse(self.row({"前日の版": {"ok": True}, "後の版（y）": {"ok": False}})["ok"])

    def test_current_version_is_reported_but_not_judged(self):
        row = self.row({"前日の版": {"ok": True}, "いまの版": {"ok": False}})
        self.assertEqual((row["ok"], row["current_ok"]), (True, False))

    def test_no_judged_version_is_not_a_pass(self):
        self.assertFalse(self.row({"当日の版（x）": {"ok": None}})["ok"])


def lean_def(source, name):
    return re.search(rf"def {name}[^\n]*:= *(\d+)", source).group(1)


class PublishedCrossLawTest(unittest.TestCase):
    def setUp(self):
        self.lean = (ROOT / LEAN_CROSSLAW_FILE).read_text(encoding="utf-8")
        self.amendments = load("houan/amendments.json")

    def test_every_amendment_passes_in_every_served_version(self):
        for row in amendment_rows(self.amendments["checks"], load("houan/amendments_result.json")["results"]):
            self.assertTrue(row["ok"], row["id"])

    def test_lean_dates_match_the_checks(self):
        cases = re.findall(r"\| \.(A\d+) => (\d+)", self.lean)
        default = re.search(r"def amendmentStart[\s\S]*?\| _ => (\d+)", self.lean).group(1)
        explicit = dict(cases)
        for check in self.amendments["checks"]:
            base = re.match(r"A\d+", check["id"]).group(0)
            self.assertEqual(explicit.get(base, default), check["effective"].replace("-", ""), check["id"])
        self.assertEqual(lean_def(self.lean, "billStart"), "20270401")

    def test_every_crosslaw_theorem_is_on_the_page(self):
        self.assertEqual(set(self.amendments["theorems"]), set(theorem_lines(self.lean)))

    def test_every_relation_quote_was_found(self):
        relations = load("houan/crosslaw.json")
        kinds = {k["id"] for k in relations["kinds"]}
        results = {r["id"]: r for r in load("houan/crosslaw_result.json")["results"]}
        for r in relations["relations"]:
            self.assertIn(r["kind"], kinds, r["id"])
            self.assertTrue(results[r["id"]]["bill_quote_found"] and results[r["id"]]["law_quote_found"], r["id"])
            self.assertEqual(results[r["id"]]["absent_ok"], True if "law_absent" in r else None, r["id"])

    @unittest.skipUnless((ROOT / "raw" / "houan" / "g22209001.html").exists(), "法案本文が手元にない（houan_fetch.py）")
    def test_every_amendment_instruction_has_one_check_or_is_excluded(self):
        from houan_text import html_to_text, kanji_to_int
        text = html_to_text((ROOT / "raw" / "houan" / "g22209001.html").read_text(encoding="utf-8"))
        instructions = amendment_instructions(text[text.rfind("附　則"):], kanji_to_int)
        excluded = {x["supp"] for x in self.amendments["out_of_scope"]}
        checked = {c["supp"] for c in self.amendments["checks"]}
        self.assertEqual(set(instructions), excluded | checked)
        self.assertFalse(excluded & checked)
        for supp in checked:
            prefixes = [c["instruction"] for c in self.amendments["checks"] if c["supp"] == supp]
            matched = [[p for p in prefixes if line.startswith(p)] for line in instructions[supp]]
            self.assertEqual(sorted(sum(matched, [])), sorted(prefixes), supp)
            self.assertTrue(all(len(m) == 1 for m in matched), supp)

    def test_every_reference_resolves(self):
        refs = load("houan/refs.json")["refs"]
        self.assertTrue(refs)
        self.assertTrue(all(r["exists"] for r in refs))
        self.assertTrue(all(r["term"] is None for r in refs if r["location"] == WHOLE_LAW))


RAW = ROOT / "raw"
HAS_SOURCES = (RAW / "houan" / "g22209001.html").exists() and (RAW / "egov").is_dir()


@unittest.skipUnless(HAS_SOURCES, "法案本文と e-Gov の条文が手元にない（houan_fetch.py・egov_fetch.py・houan_amendments.py）")
class RegeneratedFromSourcesTest(unittest.TestCase):
    """保存した結果の JSON を、手元の法案本文と e-Gov の条文から計算し直したものと比べる。"""

    def test_refs(self):
        from houan_count import CHAPTER
        from houan_refs import checked_rows
        from houan_text import chapter_lines, html_to_text, split_articles
        text = html_to_text((RAW / "houan" / "g22209001.html").read_text(encoding="utf-8"))
        rows, _ = checked_rows(split_articles(chapter_lines(text, *CHAPTER)))
        self.assertEqual(rows, load("houan/refs.json")["refs"])

    def test_crosslaw(self):
        from houan_crosslaw import crosslaw_results
        self.assertEqual(crosslaw_results(load("houan/crosslaw.json")["relations"]), load("houan/crosslaw_result.json")["results"])

    def test_amendments(self):
        checks = {c["id"]: c for c in load("houan/amendments.json")["checks"]}
        for result in load("houan/amendments_result.json")["results"]:
            for name, version in result["versions"].items():
                path = RAW / "egov" / f"rev-{version['revision']}.xml"
                if version["ok"] is None or not path.exists():
                    continue
                again = {"revision": version["revision"], **run_check(checks[result["id"]], path.read_text(encoding="utf-8"))}
                self.assertEqual(again, version, f"{result['id']} {name}")


if __name__ == "__main__":
    unittest.main()
