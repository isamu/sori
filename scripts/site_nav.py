"""公開ページの一覧と、そこから作るページ間リンクとサイトマップ（純粋関数）。"""
from html import escape

BASE_URL = "https://isamu.github.io/sori/"

PAGES = [
    {"file": "index.html", "href": "./", "title": "総理の１年"},
    {"file": "all.html", "href": "all.html", "title": "総理の毎年"},
    {"file": "pm-first-year-grass.html", "href": "pm-first-year-grass.html", "title": "歴代総理 1 年目の草（詳細）"},
    {"file": "zaisei.html", "href": "zaisei.html", "title": "税と保険料の 100 円"},
    {"file": "tedori.html", "href": "tedori.html", "title": "手取りは激減したのか"},
    {"file": "iryo.html", "href": "iryo.html", "title": "医療費シミュレーター"},
    {"file": "houan.html", "href": "houan.html", "title": "法案の矛盾を Lean で数える"},
    {"file": "saifu.html", "href": "saifu.html", "title": "党首の財布"},
    {"file": "kyujin.html", "href": "kyujin.html", "title": "求人：国会議員"},
]

LINK_CLASS = "text-link underline-offset-2 hover:underline dark:text-linkd"


def other_pages(current_file, pages=PAGES):
    return [p for p in pages if p["file"] != current_file]


def site_nav_html(current_file, pages=PAGES):
    links = [f'<a class="{LINK_CLASS}" href="{escape(p["href"])}">{escape(p["title"])}</a>' for p in other_pages(current_file, pages)]
    return f'<nav aria-label="ほかのページ" class="mt-2">ほかのページ：{" ・ ".join(links)}</nav>'


def sitemap_xml(pages=PAGES, base_url=BASE_URL):
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    lines += [f"  <url><loc>{escape(base_url + ('' if p['href'] == './' else p['href']))}</loc></url>" for p in pages]
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"
