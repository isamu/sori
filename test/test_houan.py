import json, os, re, shutil, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_pages import HOUAN_OTHER_LAWS
from houan_payload import LEAN_CROSSLAW_FILE, LEAN_FILE, houan_payload, kind_counts, theorem_lines, theorem_links
from houan_text import chapter_lines, count_terms, html_to_text, kanji_to_int, new_delegations, split_articles, totals

LEAN_DIR = ROOT / "lean"
LAKE = shutil.which("lake") or str(Path.home() / ".elan" / "bin" / "lake")


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class KanjiTest(unittest.TestCase):
    def test_article_numbers(self):
        cases = {"一": 1, "九": 9, "十": 10, "十一": 11, "十九": 19, "二十": 20, "二十八": 28, "三十五": 35, "九十九": 99}
        for kanji, n in cases.items():
            self.assertEqual(kanji_to_int(kanji), n, kanji)


class DelegationCountTest(unittest.TestCase):
    def test_new_delegation_counts(self):
        self.assertEqual(new_delegations("政令で定める額を超えること。", "政令"), 1)
        self.assertEqual(new_delegations("内閣府令で定めるところにより", "内閣府令"), 1)

    def test_cabinet_office_order_is_not_a_cabinet_order(self):
        self.assertEqual(new_delegations("内閣府令で定めるところにより", "政令"), 0)

    def test_back_references_are_not_counted(self):
        for text in ("前条第一項の政令で定める日", "第九条第一項第四号の政令で定める額", "同条第一項の当該年度の政令で定める日", "当該政令で定めるところにより"):
            self.assertEqual(new_delegations(text, "政令"), 0, text)

    def test_original_with_fiscal_year_is_counted(self):
        self.assertEqual(new_delegations("ときは、当該年度の政令で定める日までに", "政令"), 1)

    def test_quoted_and_considering_are_not_counted(self):
        self.assertEqual(new_delegations("同項中「内閣府令で定めるものを除く」とあるのは「いう」とする。", "内閣府令"), 0)
        self.assertEqual(new_delegations("これらの額を政令で定めるに当たり考慮すべき", "政令"), 0)

    def test_kinds_do_not_overlap(self):
        text = "政令で定める。総務省令で定める。内閣府令で定める。命令で定める。"
        self.assertEqual({k: new_delegations(text, k) for k in ("政令", "内閣府令", "総務省令", "命令")},
                         {"政令": 1, "内閣府令": 1, "総務省令": 1, "命令": 1})

    def test_empty_text(self):
        self.assertEqual(new_delegations("", "政令"), 0)


class ChapterTest(unittest.TestCase):
    TEXT = "\n".join(["目次", "　第三章　支給", "　第四章　検討等", "　　　第二章　前の章", "第八条　政令で定める。正当な理由。にかかわらず",
                      "　　　第三章　支給", "　（見出し）", "第九条　政令で定める額", "２　正当な理由",
                      "３　同項中「第一項の規定にかかわらず」とあるのは「前項の規定にかかわらず」とする。",
                      "第十条　内閣府令で定める。この限りでない。", "　　　第四章　検討等", "第三十六条　政令で定める"])

    def test_body_starts_after_the_table_of_contents(self):
        articles = split_articles(chapter_lines(self.TEXT, "第三章　支給", "第四章　検討等"))
        self.assertEqual([a["article"] for a in articles], [9, 10])
        self.assertIn("正当な理由", articles[0]["text"])

    def test_counts_and_totals(self):
        rows = count_terms(split_articles(chapter_lines(self.TEXT, "第三章　支給", "第四章　検討等")))
        self.assertEqual(totals(rows, "delegations"), {"政令": 1, "内閣府令": 1})
        self.assertEqual(totals(rows, "evaluative"), {"正当な理由": 1})
        self.assertEqual(totals(rows, "priority"), {"この限りでない": 1})
        self.assertEqual(totals([], "delegations"), {})

    def test_missing_heading_raises(self):
        with self.assertRaises(ValueError):
            chapter_lines(self.TEXT, "第五章", "第四章　検討等")
        with self.assertRaises(ValueError):
            chapter_lines("", "第三章　支給", "第四章　検討等")

    def test_html_to_text_strips_tags_across_lines(self):
        self.assertEqual(html_to_text("<p>第九条<span\nlang=EN>(2)</span></p>\n\n&amp;"), "第九条(2)\n&")


class PayloadTest(unittest.TestCase):
    def test_theorem_lines_and_links(self):
        lines = theorem_lines("-- x\ntheorem a : True := trivial\n\ntheorem b_2 (n : Nat) : n = n := rfl\n")
        self.assertEqual(lines, {"a": (LEAN_FILE, 2), "b_2": (LEAN_FILE, 4)})
        self.assertTrue(theorem_links(["b_2"], lines)[0]["url"].endswith(f"{LEAN_FILE}#L4"))

    def test_unknown_theorem_raises(self):
        with self.assertRaises(ValueError):
            theorem_links(["missing"], {"a": (LEAN_FILE, 1)})

    def test_kind_counts_include_empty_kinds(self):
        kinds = [{"id": "x", "label": "X", "means": ""}, {"id": "y", "label": "Y", "means": ""}]
        self.assertEqual([k["count"] for k in kind_counts(kinds, [{"kind": "x"}, {"kind": "x"}])], [2, 0])


class PublishedHouanTest(unittest.TestCase):
    def setUp(self):
        self.findings = load("houan/findings.json")
        self.lean = (ROOT / LEAN_FILE).read_text(encoding="utf-8")

    def test_page_matches_the_sources(self):
        page = (ROOT / "site" / "houan.html").read_text(encoding="utf-8")
        embedded = json.loads(re.search(r"const DATA = (.*?);\n", page).group(1).replace("<\\/", "</"))
        crosslaw_lean = (ROOT / LEAN_CROSSLAW_FILE).read_text(encoding="utf-8")
        other = [load(f"houan/{n}.json") for n in HOUAN_OTHER_LAWS]
        expected = json.loads(json.dumps(houan_payload(self.findings, load("houan/counts.json"), self.lean, crosslaw_lean, other), ensure_ascii=False))
        self.assertEqual({k: v for k, v in embedded.items() if k != "generated"}, expected)

    def test_every_theorem_backs_a_finding(self):
        cited = {t for f in self.findings["findings"] for t in f["theorems"]}
        self.assertEqual(cited, set(theorem_lines(self.lean)))

    def test_findings_are_well_formed(self):
        kinds = {k["id"] for k in self.findings["kinds"]}
        ids = [f["id"] for f in self.findings["findings"]]
        self.assertEqual(len(ids), len(set(ids)))
        for f in self.findings["findings"]:
            self.assertIn(f["kind"], kinds, f["id"])
            self.assertTrue(f["theorems"], f["id"])

    def test_no_unproved_steps(self):
        for path in LEAN_DIR.joinpath("Houan").glob("*.lean"):
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"\b(sorry|admit|native_decide)\b|^axiom ", path.name)

    @unittest.skipUnless(os.path.exists(LAKE), "lake がない")
    def test_lean_proofs_check(self):
        run = subprocess.run([LAKE, "build"], cwd=LEAN_DIR, capture_output=True, text=True, timeout=600)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertNotIn("declaration uses 'sorry'", run.stdout + run.stderr)

    @unittest.skipUnless((ROOT / "raw" / "houan" / "g22209001.html").exists(), "法案本文が手元にない（houan_fetch.py）")
    def test_counts_match_the_bill_text(self):
        from houan_count import CHAPTER
        text = html_to_text((ROOT / "raw" / "houan" / "g22209001.html").read_text(encoding="utf-8"))
        rows = count_terms(split_articles(chapter_lines(text, *CHAPTER)))
        self.assertEqual(rows, load("houan/counts.json")["articles"])


if __name__ == "__main__":
    unittest.main()
