# sori — 首相動静の元データと「草」ページ

歴代総理の首相動静（分単位の行動記録）を官邸ログから取り込み、公務 1 時間 = 1 commit として GitHub の草に描くプロジェクト。
この CLAUDE.md が引き継ぎ資料。README はない。

## 置き場所

| パス | 中身 |
|---|---|
| `dousei/<pm>/<YYYY-MM-DD>.json` | **git に入れるのはここだけ。** 動静の事実部分（時刻・内容・場所・分類・時間配分の数値）。官邸ログの要約文やページの見た目は入れない |
| `raw/html/<pm>/<YYYY-MM-DD>.html.gz` | 官邸ログ日別ページの HTML そのまま（gzip）。**手元だけ、`.gitignore` 済み。** 他人のページの複製なので公開リポジトリに入れない |
| `zaisei/` | 財政のデータ（CSV）。政府全体の使い道（機能別支出と利払い）、国民負担率、勤労者世帯の年収別の税と社会保険料。出典と決め事は下の「財政データ」 |
| `raw/zaisei/` | 財政データの元の Excel / PDF（手元だけ、`.gitignore` 済み）。`zaisei_fetch.py` で取り直せる |
| `parsed/pms-first-year.json` | 総理ごとに就任日から 365 日分を `dousei/` からまとめたもの |
| `templates/` | Vue 3 + Tailwind v4（どちらも CDN）の単一 HTML テンプレート。`__DATA__` に JSON を埋める。`stacked_columns.js`（1 年 1 本の積み上げ棒）は `__STACKED_COLUMNS__` の位置に差し込む共通部品。`iryo_model.js`（医療費シミュレーターの計算）は `__IRYO_MODEL__` の位置に差し込み、テストは node で動かす。高市単独版は削除済み（タイトルや OGP に個人名を出さず「歴代」で通す方針） |
| `site/index.html` | 公開用トップ「総理の１年」。歴代 1 年目の草と各総理の統計行、決め方だけ（比較表・commit log なし、時系列データも埋めない）。SEO/OGP/JSON-LD 入り。`build_pages.py index` で生成 |
| `site/og.png` | OGP 画像（2000×1414）。ユーザーが用意した草とタイルのスクリーンショット。上書きしない |
| `site/og-grass.png` | `build_og.py` が作る代替の OGP 画像（1200×630、7 人分の草を 2 列）。使うなら index の og:image を差し替える |
| `site/pm-first-year-grass.html` | 歴代総理 1 年目の草を 1 枚に並べたもの |
| `site/all.html` | 「総理の毎年」。2011-03-11 以降の全期間を暦年ごとに 1 枚の草で並べ、草の下に在任バー、年ごとに 5 タイル。`build_pages.py all` で生成。`parsed/` を経由せず `dousei/` を直接読む |
| `site/zaisei.html` | 「税と保険料の 100 円」。払う（勤労者世帯の収入 100 円から引かれる税と社会保険料、年収 10 段階）と使う（政府全体の支出＋利払いを 100 円とした使い道、1995 年度〜）を、最新年は 10×10 のマス、年ごとの変化は 1 年 1 本の積み上げ棒で（切り替えのボタンなし）。`build_pages.py zaisei` で生成。計画は `plans/feat-zaisei-page.md` |
| `site/tedori.html` | 記事「手取りは激減したのか」。給料明細で引かれる割合（家計調査）、国民負担率と潜在的国民負担率、消費税と会社負担の社会保険料（対国民所得比）、物価を差し引いた手取りと実質賃金、世帯主と配偶者の稼ぎ、世帯主の年齢をそろえた比較、年収 10 段階ごとの実質手取りの変化、食料とエネルギーの物価を並べ、だれが苦しくなったかの考察と、本当の部分と違う部分を書く。文中の数字はすべてデータからテンプレートで組み立てる。`build_pages.py tedori` で生成。計画は `plans/feat-tedori-article.md` |
| `site/kyujin.html` | 「求人：国会議員」。国会議員の待遇（歳費・期末手当・活動費・JR・秘書・議員宿舎）を求人票の形で見せ、求める人物像で皮肉を書くアート作品。データは埋めないが、ページ間リンクを差し込むため `templates/kyujin_template.html` から `build_pages.py kyujin` で生成。数字の出典はページ下部、計画は `plans/feat-kyujin-page.md` |
| `site/iryo.html` | 「医療費シミュレーター」。1 年の国民医療費を、出どころ（保険料・税金・借金・窓口負担）と使い道（年齢ごと）の 2 本の帯で見せ、現役世代の保険料・高い給料への税・株の利益への税と保険料・高齢者の窓口負担・高額療養費・子どもの医療費助成・医療費 10 割負担をボタン（組み合わせられる）とつまみで変えると、医療費のための借金がすぐ変わる。2023 年度と 2040 年（人の数だけ社人研の推計にした試算）を切り替えられる。手で写した数字は `zaisei/simulation_inputs.csv`（出典つき）。`build_pages.py iryo` で生成。計画は `plans/feat-iryo-simulator.md` と `plans/feat-iryo-2040.md` |
| `site/houan.html` | 「法案の矛盾を Lean で数える」。第222回国会 閣法第1号の第3章（就業者負担軽減支援金）を Lean 4 で形式化し、矛盾・あいまい・読み替えによる差・衝突（解消済み）・整合・委任に分けて数える。5 節は他の法律との関係（名指しの参照・附則の書き換え・同じ事柄を決める法律）。`build_pages.py houan` で生成。計画は `plans/done/feat-houan-lean.md`・`plans/done/feat-houan-cross-law.md` |
| `lean/` | Lean 4 のプロジェクト（core だけ、toolchain は `lean-toolchain`）。`Houan/Basic.lean` が条文の読み、`Houan/Findings.lean` が定理、`Houan/CrossLaw.lean` が附則の書き換えと施行日のかみ合い。定理名は `houan/findings.json` と `houan/amendments.json` の `theorems` と 1 対 1（テストで確かめる） |
| `houan/` | `findings.json`（見つかったことを手で書いたもの）と `counts.json`（`houan_count.py` が条文から数えた委任・評価語・優先の言い回し）。法案本文は `raw/houan/`（手元だけ、`houan_fetch.py` で取り直せる）。他の法律との関係は `refs.json`（名指しの参照）、`amendments.json`／`amendments_result.json`（附則の書き換えの前提と、e-Gov の版ごとの結果）、`crosslaw.json`／`crosslaw_result.json`（同じ事柄を決める法律の組と引用の確かめ）。e-Gov の条文は `raw/egov/`（手元だけ） |
| `site/saifu.html` | 「党首の財布」。各党の党首の政治団体の 2025 年の支出を、党首どうしの横棒と、党首ごとの「いちばん多い使い道」→ 円グラフと総額 → 主な支払先の順に見せ、人件費・事務所費のように中身の見えない支出の割合と団体のあいだを回るお金を説明し、党の本部の収入と政党交付金を並べてお金の少ない党が動きにくい仕組みを書く。冒頭に分析しづらい理由と、国民が確かめられないのは問題だという問題意識、末尾にあいまいな点と確かめ方。Vue を使わない静的な HTML（`scripts/saifu_html.py` と `templates/saifu_template.html`）。`build_pages.py saifu` で生成。計画は `plans/feat-tousyu-saifu.md` |
| `saifu/` | 党首の財布の材料。`groups_2025.csv`（党首と団体と PDF の URL、手で作る）、`pages_2025.csv`（総括表のページ）、`llm_2025.json`（言語モデルの読み。モデル名と日時つき）、`ocr_2025.csv`（tesseract の 1 マス 1 桁の読み）、`checks_2025.csv`（画像を見て決めた値と理由）、`details_2025.json`（いちばん多い使い道と、寄附・交付金の明細。支払先は会社と団体だけ名前を残す）、`subsidy_2025.csv`（政党交付金、出典つき）。党の本部の報告書も `groups_2025.csv` に「政党本部」として入れるが、党首の合計には入れない。PDF と tesseract の学習データは `raw/saifu/`・`raw/ocr/`（手元だけ） |
| `site/og-kyujin.png` | `kyujin.html` の OGP 画像（1200×630）。`templates/og_kyujin.html` をヘッドレスの Chrome で撮る（下のパイプライン） |
| `site/sitemap.xml` | 公開ページの一覧。`build_pages.py sitemap` で `scripts/site_nav.py` の `PAGES` から生成 |
| `scripts/` | 取り込み → 解析 → 生成。`by_year.py` は暦年への振り分け・在任区間・出来事の窓の純粋関数。`events.py` は草の色を変える出来事の一覧（選挙・震度 7 の地震・豪雨、出典 URL つき）。`site_nav.py` は公開ページの一覧（`PAGES`）と、各ページのフッター（とトップの見出し）に `__SITE_NAV__` として差し込むページ間リンク・サイトマップ。ページを足したら `PAGES` に足して全ページを作り直す |
| `test/` | `python3 -m unittest discover -s test -p 'test_*.py'` |

`<pm>` は `config.py` の `PMS` の id: hatoyama / kan / noda / abe / suga / kishida / ishiba / takaichi。

## パイプライン

```sh
cd scripts
python3 fetch_days.py <pm>            # 就任日から 365 日を raw/html/<pm>/ へ（取得済みは飛ばす）
python3 fetch_days.py takaichi 2026-10-21 2026-12-31   # 範囲指定（現職の追加取り込み、在任期間の残り）
python3 extract_days.py <pm>          # raw/html/<pm>/ → dousei/<pm>/<date>.json（事実部分だけ）
python3 parse_all.py                  # dousei/ → parsed/pms-first-year.json
python3 build_pages.py index          # site/index.html（草だけ）
python3 build_pages.py multi          # site/pm-first-year-grass.html（比較表と commit log つき）
python3 build_pages.py all            # site/all.html（全期間を暦年ごとに）
python3 build_pages.py zaisei         # site/zaisei.html（税と保険料の 100 円。zaisei/*.csv を読む）
python3 build_pages.py tedori         # site/tedori.html（記事「手取りは激減したのか」。zaisei/*.csv を読む）
python3 build_pages.py kyujin         # site/kyujin.html（求人「国会議員」）
python3 build_pages.py iryo           # site/iryo.html（医療費シミュレーター。zaisei/*.csv を読む）
python3 build_pages.py houan          # site/houan.html（法案の矛盾を Lean で数える。houan/ と lean/ を読む）
python3 build_pages.py saifu          # site/saifu.html（党首の財布。saifu/ を読む）
python3 build_pages.py sitemap        # site/sitemap.xml
python3 -m unittest discover -s test -p 'test_*.py'   # by_year.py・events.py・site_nav.py・iryo_payload.py・iryo_model.js（node があれば）と、生成したページのリンクの検証
python3 houan_fetch.py                # 法案本文を raw/houan/ へ
python3 houan_count.py                # raw/houan/ → houan/counts.json（第3章の委任・評価語を条ごとに）
python3 egov_fetch.py                 # e-Gov 法令 API から関係する法律の現行条文を raw/egov/ へ（手元の版がいまの版と違えば取り直す）
python3 houan_refs.py                 # 第3章が名指しで引く条・項・号・別表、または法律全体を e-Gov の条文で確かめ houan/refs.json へ
python3 houan_amendments.py           # 附則の書き換えの前提を施行日の前後の版で確かめ houan/amendments_result.json へ
python3 houan_crosslaw.py             # houan/crosslaw.json の両側の引用を確かめ houan/crosslaw_result.json へ
(cd ../lean && lake build)            # Lean の証明を検査（elan で入れた lake。テストからも走る）
python3 build_og.py                   # site/og-grass.png（代替 OGP 画像。og.png は手製なので触らない）
python3 parse_days.py <raw/html/.../x.html.gz>   # 1 ページ分の解析結果を眺める（デバッグ用）
python3 saifu_fetch.py                # 収支報告書の PDF を raw/saifu/2025/ へ、tesseract の学習データ（版固定）を raw/ocr/tessdata/ へ
python3 saifu_llm.py pages            # 総括表のページを言語モデル（Codex CLI）に探させる → saifu/pages_2025.csv
python3 saifu_llm.py read             # 総括表を言語モデルに読ませる → saifu/llm_2025.json（読んだページは飛ばす。団体名を渡すと読み直す）
python3 saifu_ocr.py                  # 1 マス 1 桁の様式を tesseract で読む → saifu/ocr_2025.csv
python3 saifu_details.py              # 党首ごとのいちばん多い使い道と寄附・交付金の明細を言語モデルに探させて読む → saifu/details_2025.json（団体名を渡すと読み直す）
python3 zaisei_fetch.py               # 財政データの元資料を raw/zaisei/ へ（xls は soffice で xlsx に変換）
python3 zaisei_extract.py             # raw/zaisei/ → zaisei/*.csv（pdftotext も使う）
# kyujin.html の OGP 画像（リポジトリ直下で http.server を立ててから）
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --hide-scrollbars --window-size=1200,630 --virtual-time-budget=8000 --screenshot=site/og-kyujin.png http://localhost:8765/templates/og_kyujin.html
```

ページはブラウザで `site/*.html` を直接開けば動く（CDN に届く必要あり）。
mulmoclaude の画面に出すときは `~/mulmoclaude/artifacts/html/2026/10/` にコピーして presentHtml の `path` で指す。

## データ源と作法

- 官邸ログ https://www.kanteilog.com/day/YYYY-MM-DD 。時事通信・日経・朝日の首相動静を構造化している第三者サイトで、収録は **2011-03-11 から**。鳩山政権はデータなし、菅直人政権は 1 年目のうち 2011-03-11 以降の 89 日だけ。
- 原文の確認は時事ドットコム `https://www.jiji.com/jc/article?k=YYYYMMDD00NNN&g=pol`（全文無料だが一覧を辿れない）。NHK の首相動静は本文が冒頭 4 行で切れていて使えない。
- **取り込みは毎分 50 件以内**。2 本並行（毎分 150 件）で 403（Vercel の制限）が返った。`fetch_days.py` は 1.5 秒間隔、403/429/503 なら 90 秒待って再試行。
- 著作権は各報道機関と官邸ログにある。公開するなら出典を明示し、原文の転載はしない。
- 官邸ログの利用規約 https://www.kanteilog.com/terms （2026-10-30 に確認）: 集計データ・グラフ・比較結果は出典（官邸ログ / kanteilog.com）を明記すれば引用・共有できる。動静記事の原文の大量転載・再配布は許諾範囲外。ページに埋めているのは日ごとの数値だけなので範囲内だが、`dousei/` の `events[].label` と `parsed/` は原文の行を含む。この扱いは未決（落とす・そのまま・官邸ログに確認、のいずれか）。
- このリポジトリのコードとページは MIT ライセンス（`LICENSE`）。`dousei/` のデータは上の出典から取り出したもので、出典の明示は変わらず必要。

## 財政データ（`zaisei/`）

税金と社会保険料の使い道と負担を見せるページの材料。ページは大人向けだが、グラフと数値は子どもでも読める難しさにする（1 つの図で言うことは 1 つ、「100 円のうち何円」の丸めた数、棒やマスを数える図、専門用語は言い換えて注に）。ページは `site/zaisei.html`。計画は `plans/feat-zaisei-data.md`。

| ファイル | 中身 | 出典 |
|---|---|---|
| `spending_by_function.csv` | 一般政府（国・地方・社会保障基金）の機能別支出（COFOG）10 分類と中分類、利払い。10 億円、年度 | 内閣府 国民経済計算。1995〜2009 年度は 2000 年基準（10 分類のみ）、2005 年度以降は 2020 年基準。利払いは部門別勘定の「支払利子（FISIM 調整前）」 |
| `burden_ratio.csv` | 国民負担率（対国民所得比）: 国税・地方税・社会保障負担・財政赤字 | 財務省「国民負担率の推移」。直近 2 年度は実績見込みと見通し |
| `household_by_income.csv` | 二人以上の世帯のうち勤労者世帯の年間収入階級別: 実収入（2000 年以降は世帯主・配偶者・ほかの家族の勤め先収入も）・所得税・住民税・社会保険料（年金・健康・介護）など。円/月 | 総務省 家計調査。2000 年以降は十分位（e-Stat の年次表、ID は `zaisei_fetch.py`）、1995〜1999 年は五分位（統計局 長期統計系列 20-7-c、農林漁家世帯を除く） |
| `household_by_age.csv` | 勤労者世帯の世帯主の年齢階級別（平均と 10 歳刻み）: 世帯数分布・世帯主の年齢・有業人員・実収入・勤め先収入・世帯主収入・配偶者の収入・可処分所得。2000 年〜 | 総務省 家計調査 年次 第 3-2 表（e-Stat、ID は `zaisei_fetch.py`）
| `social_contributions.csv` | 社会保障負担の雇主（会社）と家計の分。10 億円、年度 | 内閣府 国民経済計算 付表 10 社会保障負担の明細表（2020 年基準）。家計の分には自営業や年金生活の人の保険料も入る |
| `consumption_tax.csv` | 消費税収: 国（一般会計の決算）と地方消費税。億円、年度 | 財務省「税収の推移」（zeisyu.xls）、総務省「地方税に関する参考計数資料」の税目別収入額。地方消費税は丸 1 年分そろう 1998 年度から |
| `prices_wages.csv` | 消費者物価指数（総合・食料・エネルギー）と実質賃金指数（毎月勤労統計、現金給与総額、5 人以上）。2020 年＝100、暦年 | 総務省 消費者物価指数（e-Stat、2020 年基準の長期時系列）、厚生労働省 毎月勤労統計（e-Stat） |
| `simulation_inputs.csv` | 医療費シミュレーターの数字: 年齢別の国民医療費と財源、2023 年と 2040 年の年齢別人口、窓口負担の割合別の人数、高額療養費、年収 1000 万円超の人数と給与、住民税の配当割・株式等譲渡所得割、就業者数・人口・出生数 | 厚生労働省 国民医療費・後期高齢者医療の資料、国立社会保障・人口問題研究所 日本の将来推計人口（令和5年推計）、国税庁 民間給与実態統計、総務省 地方税の税目別収入額ほか（行ごとに出典と年度） |

- 機能別支出の表には利払いが入っていない（予算書の「国債費」は元本の借り換えが大半で、利払いはその一部）。政府の内部どうしの利払いを差し引いていないので OECD の連結値より多め
- 新旧の基準は 2005〜2009 年度が重なり、分類の仕方の違いで割合がずれる。CSV には両方をそのまま入れてある
- 家計調査は 2018 年に調査方法が変わり、介護保険料は 2005 年から別建て。消費税は入っていない
- 利用条件（2026-11-03 に調べた範囲）: e-Stat と統計局は政府標準利用規約（第 2.0 版）、財務省・厚生労働省・総務省は公共データ利用規約（第 1.0 版）で、どちらも出典の明記が条件。内閣府（国民経済計算）の規約のページは見つけていない。財務省の zeisyu.xls と総務省の資料は年ごとに中身や置き場所が変わるので、取り直すときは URL を確かめる
- 毎月勤労統計は 2004〜2011 年が補正した値（集計の誤りの後始末）で、標本の入れ替えのたびに過去の指数も改定される。追記ではなく取り直す

## 1 日分のフィールド（`dousei/<pm>/<date>.json`）

| フィールド | 内容 |
|---|---|
| `date` / `pm` / `source` | 日付、総理名、出典（古い日は出典表示なし） |
| `work_min` | 公務の合計時間（分）= 24 時間 − 居所滞在。外遊中は終日 1440 |
| `residence_min` | 居所（公邸・私邸・議員宿舎）滞在（分） |
| `meetings` / `first_work` | 面会・会談件数、最初の公務の時刻 |
| `events[]` | 時系列の各行: `time`, `label`, `place`, `category` |
| `intervals[]` | 一日の時間配分バーの区間: `start`, `end`, `category`, `label`, `minutes`（1 日の合計 1440） |
| `alloc_min` | 分類ごとの分数（`intervals` を分類で合計） |

分類（官邸ログの 14 種）: 居所 / 官邸執務 / 面会・会談 / 視察 / 式典・行事 / 国会 / 党務 / 外遊 / 取材・会見 / 会食 / 移動 / 公務（内容未詳） / 個人 / その他。定義は https://www.kanteilog.com/about 。

官邸ログの数値は時事の原文と突き合わせ済み（2026-10-26: 公邸発 10:29 → 公邸着 18:26 = 7 時間 57 分、2026-10-27: 8:13 → 17:06 = 8 時間 53 分、ともに一致）。

## ページの決め事

- 1 commit = 公務 1 時間（分 ÷ 60 を四捨五入）。
- 色は 4 時間ごとに一段濃く、**16 時間以上は同じ最濃色**（一日の仕事の上限を 16 時間程度とみなす、というユーザー指示）。外遊の 24 時間扱いが色を独占しないため。
- 収録のない日は点線のマス。
- 「最も長い一日」は外遊日と空港利用日（ラベルに 空港 / 政府専用機 / チャーター機）を除いた国内の日。
- 1 年目 = 就任日から 365 日。安倍は第 2 次政権の 1 年目。
- `all.html` は暦年ごと（1 月〜12 月）に古い年から並べる。2011 年は収録開始日から、今年は取得済みの最終日まで。範囲外は空白、範囲内で収録のない日は点線。在任は `config.py` の `start`/`end` から（退任日の前日まで）、ツールチップの総理名は各日の `pm` フィールドから。1 位 2 位は 1 月〜12 月そろった年の中だけ。そろっていない年には取得済み日数から 1 年分に引き伸ばした年換算を commit 数と数えるタイルに添える（最長連続稼働は除く）。
- `all.html` の出来事の色（GitHub のハロウィン配色の要領で、期間中のマスの色相だけ変え、濃さは公務時間のまま）: 選挙は紫で公示日〜投開票日、地震は赤で震度 7 の日から 1 週間（複数日なら最後の日から）、豪雨は青で大雨特別警報が最初に出た日から 1 週間（特定非常災害に指定された 3 件と、名指しの熊本 2025・千葉 2026）。期間中で 0 commit の日は絵文字（🗳️ 🏚️ ☔）。重なる日は地震・豪雨・選挙の順。一覧は `events.py` に手で足す（党首選は入れない、激甚災害の一覧は網羅しない）。上部のボタンで種類ごとに出し入れでき、状態は localStorage の `sori-all-event-kinds`。ページ下部に出来事ごとの期間と出典の一覧（`by_year.event_list`、古い順）と、AI が調査・集計しているので間違いがありうる旨の注意書き。
- テンプレートは Composition API、`:key` は日付などの識別子、`<style>` は Tailwind の `@theme` と `v-cloak` だけ。文言は直書き（単一 HTML なので vue-i18n は使っていない）。

## 状態（2026-10-29 時点）

- 取り込み・抽出済み: 2011-03-11〜2026-10-27 の全日（kan は収録開始から退任まで、noda / abe / suga / kishida / ishiba は在任の全期間、takaichi は就任から取得済みの最終日まで）。制限待ちも欠損もなし。取得日当日のページは数値が「—」のままなので取り込まない（`parse_days.is_unrecorded` が収録なし扱いにする）。
- `site/all.html`（「総理の毎年」）に 2011〜2026 の暦年ごとの草を並べてある。index とは見出し下の一文と footer で相互にリンク。footer には GitHub のソースへのリンク、コードとページが MIT である旨、公開時は官邸ログの利用規約を読んで出典を明記する旨も入れてある。
- 菅直人の 2011-08-31 と 09-01 は動静の行はあるのに時刻がなく、官邸ログの公務時間が 0（配分は終日「その他」）。そのまま 0 commit で出している。
- `site/index.html`（草だけ）と `site/pm-first-year-grass.html`（詳細版）に 7 人分を並べてある。収録が 1 日もない鳩山はページに出さない（`build_pages.py` の `with_data`）。トップの一文は「データが確認できた 2011/3/11 以降、総理就任からの 1 年のみ」。
- 1 年目の公務時間は 野田 3,717 / 安倍 4,385 / 菅義偉 3,532 / 岸田 3,891 / 石破 4,072 / 高市 2,961 時間（菅直人は 89 日で 1,088 時間）。高市だけ 0 commit の日が 69 日と多い（他は 4〜28 日）。公邸住まいで「終日、公邸」が週末に多いためか、媒体の書き方の違いかは未確認。比べるときはこの点に注意。
- 次にやりたいこと（ユーザーの意向）: 分類別の集計。面会・国会・会食などを総理ごと・月ごとに比べる。材料は `alloc_min` と `intervals`。

## 公開（GitHub Pages）

`site/` を GitHub Pages で公開している: https://isamu.github.io/sori/ 。
`.github/workflows/pages.yml` が main への push のたびに `site/` をそのまま配信する（変更ファイルの絞り込みは、GitHub が先頭 300 件しか見ないうえ小さな変更でも走らないことがあったので外した）。Pages の配信元は「GitHub Actions」に設定済み。
ページを更新したら `build_pages.py` で生成 → コミット → push で自動反映。

## git

このディレクトリは単独の git リポジトリ（https://github.com/isamu/sori 、公開）。
最初に raw の HTML ごと push してしまったため履歴を作り直した。**raw/ は二度と入れない**（`.gitignore` 済み）。
取り込みが進んだら `extract_days.py` → `parse_all.py` → `build_pages.py` を回して `dousei/`・`parsed/`・`site/` をコミットする。
