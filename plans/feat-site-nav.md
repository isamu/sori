# 全ページの相互リンク

各ページのフッターに、ほかの公開ページへのリンクを並べる。トップ（index）は見出しの下にも出す。

- ページの一覧は `scripts/site_nav.py` の `PAGES` 一か所に置き、ナビとサイトマップの両方をそこから作る。
- `build_pages.py` の `render` がテンプレートの `__SITE_NAV__` を、出力ファイル名を除いたリンク列に置き換える。
- 求人ページも同じ仕組みに乗せるため `site/kyujin.html` を `templates/kyujin_template.html` に移し、`build_pages.py kyujin` で生成する。
- 各フッターにあった個別のページリンク（「全期間は総理の毎年へ」など）はナビに置き換える。GitHub へのリンクは残す。
- `site_nav.py` は純粋関数。`test/test_site_nav.py` で一覧のファイルが実在すること、現在のページだけが除かれること、エスケープ、空の一覧を確かめる。
