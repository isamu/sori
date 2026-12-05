import re, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from site_nav import PAGES, other_pages, site_nav_html, sitemap_xml

SITE_DIR = Path(__file__).resolve().parents[1] / "site"


class SiteNavTest(unittest.TestCase):
    def test_every_listed_page_exists(self):
        for p in PAGES:
            self.assertTrue((SITE_DIR / p["file"]).exists(), p["file"])

    def test_files_and_hrefs_are_unique(self):
        self.assertEqual(len({p["file"] for p in PAGES}), len(PAGES))
        self.assertEqual(len({p["href"] for p in PAGES}), len(PAGES))

    def test_nav_excludes_only_current_page(self):
        for p in PAGES:
            nav = site_nav_html(p["file"])
            self.assertNotIn(f'href="{p["href"]}"', nav)
            self.assertEqual(len(re.findall(r"<a ", nav)), len(PAGES) - 1)

    def test_unknown_current_lists_all(self):
        self.assertEqual(len(other_pages("missing.html")), len(PAGES))
        self.assertEqual(len(other_pages("")), len(PAGES))

    def test_titles_are_escaped(self):
        pages = [{"file": "a.html", "href": "a.html?x=1&y=2", "title": "<b>&</b>"}, {"file": "b.html", "href": "b.html", "title": "B"}]
        nav = site_nav_html("b.html", pages)
        self.assertIn("&lt;b&gt;&amp;&lt;/b&gt;", nav)
        self.assertIn('href="a.html?x=1&amp;y=2"', nav)
        self.assertNotIn("<b>", nav)

    def test_empty_page_list(self):
        self.assertIn("ほかのページ：</nav>", site_nav_html("index.html", []))
        self.assertEqual(sitemap_xml([]).count("<url>"), 0)

    def test_sitemap_lists_every_page_once(self):
        xml = sitemap_xml()
        self.assertEqual(xml.count("<url>"), len(PAGES))
        self.assertIn("<loc>https://isamu.github.io/sori/</loc>", xml)
        self.assertIn("<loc>https://isamu.github.io/sori/kyujin.html</loc>", xml)


if __name__ == "__main__":
    unittest.main()
