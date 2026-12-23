"""党首の財布のページ本体を、ブラウザでの組み立てなしで読める HTML にする純粋関数。

Vue のテンプレートは開いたときに文字列から組み立てるので、eval を禁じた画面（プレビューなど）では白くなる。データは決まっているので、ここで書き出す。
"""
from html import escape
from math import pi

MAN_YEN = 10000
OKU_YEN = 100_000_000
SWATCH = ["bg-s1 dark:bg-s1d", "bg-s2 dark:bg-s2d", "bg-s3 dark:bg-s3d", "bg-s4 dark:bg-s4d",
          "bg-s5 dark:bg-s5d", "bg-s6 dark:bg-s6d", "bg-s7 dark:bg-s7d", "bg-s8 dark:bg-s8d"]
STROKE = [c.replace("bg-", "stroke-") for c in SWATCH]
DONUT_R = 46
RING = 2 * pi * DONUT_R
DONUT_GAP = 1.5
MIN_ARC = 0.5
OTHER = "rest"
MIN_SEGMENT_SHARE = 0.004
STUB_WIDTH = "2px"
INCOME_COLORS = {"don_individual": 0, "don_corporate": 1, "don_political": 2, "party_fee": 3, "rest": 7}
LINK = "text-link underline-offset-2 hover:underline dark:text-linkd"
MUTED = "text-muted dark:text-mutedd"
CARD = "rounded-md border border-rule p-4 dark:border-ruled"


def yen_text(yen):
    """1 億円以上は「1 億 8,991 万円」、1 万円以上は「8,202 万円」、それ未満は円。"""
    if yen >= OKU_YEN:
        oku, man = divmod(round(yen / MAN_YEN), OKU_YEN // MAN_YEN)
        return f"{oku} 億 {man:,} 万円" if man else f"{oku} 億円"
    if yen >= MAN_YEN:
        return f"{round(yen / MAN_YEN):,} 万円"
    return f"{yen:,} 円"


def pct(share):
    return f"{share * 100:.1f}%"


def color_index(key, slices):
    return slices.index(key) if key in slices else slices.index(OTHER)


def swatch(cls, size="size-2.5"):
    return f'<i class="mr-1.5 inline-block {size} shrink-0 rounded-sm align-middle {cls}" aria-hidden="true"></i>'


def visible_parts(parts, scale):
    """見えないほど細い切れは描かない。全部が細いときは、いちばん大きい切れを 1 本の細い線にする（目盛りより太く見せない）。"""
    wide = [p for p in parts if p[1] / scale >= MIN_SEGMENT_SHARE]
    if wide or not any(p[1] > 0 for p in parts):
        return [(cls, f"{yen / scale * 100:.3f}%", tip) for cls, yen, tip in wide]
    cls, _, tip = max(parts, key=lambda p: p[1])
    return [(cls, STUB_WIDTH, tip)]


def stacked_bar(parts, scale, label):
    """1 本の横棒。parts は (色の class, 金額, 説明)。scale が棒の全幅に当たる金額。"""
    segments = "".join(f'<span class="h-full {cls}" style="width:{width}" title="{escape(tip)}"></span>'
                       for cls, width, tip in visible_parts(parts, scale))
    return f'<div class="flex h-5 gap-[2px] overflow-hidden rounded-sm bg-panel dark:bg-paneld" role="img" aria-label="{escape(label)}">{segments}</div>'


def legend(items):
    """items は (色の class, 名前)。"""
    spans = "".join(f'<span class="inline-flex items-center">{swatch(cls)}{escape(name)}</span>' for cls, name in items)
    return f'<div class="flex flex-wrap gap-x-4 gap-y-1 text-[12px] {MUTED}">{spans}</div>'


def spend_parts(person, cats, slices):
    keyed = {}
    for c in cats:
        yen = person["spend"][c["key"]]
        slot = color_index(c["key"], slices)
        keyed.setdefault(slot, []).append((c["label"], yen))
    return [(SWATCH[slot], sum(y for _, y in items), "・".join(f"{n} {yen_text(y)}" for n, y in items if y))
            for slot, items in sorted(keyed.items())]


def comparison_row(name, sub, total_text, bar, note=""):
    below = f'<p class="mt-0.5 text-[12px] {MUTED}">{escape(note)}</p>' if note else ""
    return (f'<li class="py-1.5"><div class="flex items-baseline justify-between gap-2 text-[13px]">'
            f'<span class="font-semibold">{escape(name)} <span class="font-normal {MUTED}">{escape(sub)}</span></span>'
            f'<span class="shrink-0 whitespace-nowrap tabular-nums font-semibold">{escape(total_text)}</span></div>{bar}{below}</li>')


def spend_comparison(people, cats, slices):
    spent = sorted([p for p in people if p["spend_total"] > 0], key=lambda p: -p["spend_total"])
    scale = spent[0]["spend_total"] if spent else 1
    rows = [comparison_row(p["person"], p["party"], yen_text(p["spend_total"]),
                           stacked_bar(spend_parts(p, cats, slices), scale, f'{p["person"]} の 1 年の支出 {yen_text(p["spend_total"])}'))
            for p in spent]
    return f'<ol class="mt-3 divide-y divide-rule/60 dark:divide-ruled/60">{"".join(rows)}</ol>'


def slice_legend(cats, slices):
    names = {c["key"]: c["label"] for c in cats}
    return legend([(SWATCH[i], names.get(k, "その他")) for i, k in enumerate(slices)])


def income_comparison(people, income_cats):
    have = sorted([p for p in people if p["income_total"] > 0], key=lambda p: -p["income_total"])
    scale = have[0]["income_total"] if have else 1
    rows = []
    for p in have:
        parts = [(SWATCH[INCOME_COLORS[c["key"]]], max(p["income"][c["key"]], 0), f'{c["label"]} {yen_text(max(p["income"][c["key"]], 0))}')
                 for c in income_cats]
        rows.append(comparison_row(p["person"], p["party"], yen_text(p["income_total"]),
                                   stacked_bar(parts, scale, f'{p["person"]} の 1 年の収入 {yen_text(p["income_total"])}')))
    return f'<ol class="mt-3 divide-y divide-rule/60 dark:divide-ruled/60">{"".join(rows)}</ol>'


def income_legend(income_cats):
    return legend([(SWATCH[INCOME_COLORS[c["key"]]], c["label"]) for c in income_cats])


def donut(slices_of_person, slices, label):
    circles, start = [], 0.0
    for s in slices_of_person:
        length = max(s["share"] * RING - (DONUT_GAP if len(slices_of_person) > 1 else 0), MIN_ARC)
        circles.append(f'<circle cx="60" cy="60" r="{DONUT_R}" fill="none" stroke-width="22" class="{STROKE[color_index(s["key"], slices)]}" '
                       f'stroke-dasharray="{length:.2f} {RING - length:.2f}" stroke-dashoffset="{-start:.2f}"></circle>')
        start += s["share"] * RING
    return f'<svg viewBox="0 0 120 120" class="size-28 shrink-0 -rotate-90" role="img" aria-label="{escape(label)}">{"".join(circles)}</svg>'


def uses_table(person, cats, slices):
    rows = sorted([(c, person["spend"][c["key"]]) for c in cats if person["spend"][c["key"]] > 0], key=lambda r: -r[1])
    body = "".join(
        f'<tr class="border-t border-rule/60 dark:border-ruled/60"><th scope="row" class="py-1 text-left font-normal">'
        f'{swatch(SWATCH[color_index(c["key"], slices)])}{escape(c["label"])}</th>'
        f'<td class="py-1 text-right tabular-nums">{pct(yen / person["spend_total"])}</td>'
        f'<td class="py-1 pl-3 text-right tabular-nums {MUTED}">{yen_text(yen)}</td></tr>' for c, yen in rows)
    return f'<table class="mt-3 w-full text-[13px]"><caption class="sr-only">{escape(person["person"])} の支出の内訳</caption><tbody>{body}</tbody></table>'


def leader_card(person, cats, slices, income_cats):
    cat = {c["key"]: c for c in cats}
    top = cat[person["top"]]
    income_rows = "".join(f'<tr class="border-t border-rule/60 dark:border-ruled/60"><th scope="row" class="py-1 text-left font-normal">{escape(c["label"])}</th>'
                          f'<td class="py-1 text-right tabular-nums">{yen_text(max(person["income"][c["key"]], 0))}</td></tr>' for c in income_cats)
    return f'''<article class="{CARD}" id="p-{escape(person["person"])}">
<h3 class="text-base font-semibold">{escape(person["person"])} <span class="text-[13px] font-normal {MUTED}">{escape(person["party"])} {escape(person["role"])}</span></h3>
<p class="mt-2 text-[13px] {MUTED}">いちばん多い使い道</p>
<p class="flex items-center text-2xl font-bold">{swatch(SWATCH[color_index(person["top"], slices)], "size-4")}{escape(top["label"])}<span class="ml-2 text-lg font-semibold tabular-nums">{pct(person["top_share"])}</span></p>
<p class="text-[13px] {MUTED}">{escape(top["hint"])} · {yen_text(person["spend"][person["top"]])}</p>
<div class="mt-3 flex items-center gap-4">{donut(person["slices"], slices, person["person"] + " の支出の内訳")}
<div><p class="text-[13px] {MUTED}">1 年の支出</p><p class="text-xl font-bold tabular-nums">{yen_text(person["spend_total"])}</p><p class="text-[12px] {MUTED}">{len(person["groups"])} 団体の合計</p></div></div>
{uses_table(person, cats, slices)}
{details_block(person.get("details"), cat)}
<details class="mt-2 text-[13px]"><summary class="cursor-pointer text-link dark:text-linkd">お金の入り方と団体</summary>
<table class="mt-2 w-full"><tbody>{income_rows}</tbody></table><p class="mt-2 {MUTED}">団体：{escape("、".join(person["groups"]))}</p></details>
</article>'''


def headline_section(h, cat):
    if h is None:
        return ""
    use = cat[h["top_use"]]["label"]
    return f'''<section class="mt-5" aria-label="まとめ">
<p class="text-[22px] font-bold leading-snug">いちばん多い党首と少ない党首で、1 年に使ったお金は <span class="tabular-nums">{h["ratio"]:,.0f}</span> 倍ちがう。</p>
<div class="mt-3 grid grid-cols-2 gap-3">
<div class="{CARD}"><p class="text-[12px] {MUTED}">いちばん多い：{escape(h["top"])}</p><p class="text-xl font-bold tabular-nums">{yen_text(h["top_total"])}</p></div>
<div class="{CARD}"><p class="text-[12px] {MUTED}">いちばん少ない：{escape(h["bottom"])}</p><p class="text-xl font-bold tabular-nums">{yen_text(h["bottom_total"])}</p></div>
</div>
<p class="mt-3">{escape(h["top"])}氏の団体が「{escape(use)}」に使った {yen_text(h["top_use_yen"])}だけで、ほかの党首 {h["spent_people"] - 1} 人のうち {h["below_top_use"]} 人の 1 年分の支出より多い。</p>
</section>'''


def intro_section(e):
    return f'''<section class="mt-6 rounded-md border border-warn/40 bg-panel p-4 dark:border-warnd/40 dark:bg-paneld" aria-labelledby="hard">
<h2 id="hard" class="text-base font-semibold">はじめに：このデータは、とても分析しづらい</h2>
<p class="mt-2">政治資金収支報告書はだれでも見られる公開の資料です。ところが、数字を集めて比べようとすると、ほとんど手が出せません。{e["people"]} 人の党首の {e["groups"]} 団体の報告書を集めたところ、次のような状態でした。</p>
<ul class="mt-2 list-disc space-y-1 pl-5">
<li>報告書は<strong>紙をスキャンした画像の PDF</strong>で、文字のデータが入っていない。{e["groups"]} 団体で合わせて {e["pdf_pages"]:,} ページ。</li>
<li>出す先が総務省と都道府県に分かれ、<strong>{e["filers"]} か所のサイトをそれぞれ探す</strong>必要がある。</li>
<li>様式が 2 通りある（1 マスに 1 けたずつ書く手書き用と、数字を印字したもの）。文字認識（tesseract）ですべての欄を読み取れたのは、総括表 {e["summary_pages"]} ページのうち {e["both_full_pages"]} ページだけ。</li>
<li>訂正が出ると、<strong>前の数字に線を引いて書き直した画像</strong>に差し替わる（{e["corrected_pages"]} ページ）。</li>
<li>1 人が<strong>いくつもの団体</strong>を持ち、団体どうしでお金を渡し合う。</li>
<li>総務省のデータベースは <strong>2026 年分の報告から</strong>で、2025 年分は入らない。民間の整理済みデータは転載や機械での取得を禁じていたり有料だったりする。</li>
</ul>
<p class="mt-3 font-semibold">お金の流れを国民が確かめられるようにするのが、政治資金を公開するそもそもの目的です。データが読める形で出ていないため、普通の人にはまず確かめられません。これは大きな問題です。</p>
<p class="mt-2 text-[13px] {MUTED}">画像を読める AI（言語モデル）と文字認識の 2 つで読み、小計や合計の足し算で確かめました。確かめきれなかったことは<a class="{LINK}" href="#aimai">あいまいな点</a>に、やり直す手順は<a class="{LINK}" href="#kensho">確かめ方</a>にあります。</p>
</section>'''


def compare_section(payload):
    cats, slices, people = payload["spendCategories"], payload["slices"], payload["leaders"]
    none = [p for p in people if not p["groups"]]
    missing = "、".join(f'{p["person"]}（{p["party"]}）' for p in none)
    return f'''<section class="mt-8" aria-labelledby="compare">
<h2 id="compare" class="text-lg font-semibold">1 年に使ったお金（同じ物差しで）</h2>
<p class="mt-1 text-[13px] {MUTED}">棒の長さはいちばん多い人を端までとした金額。色は使い道。党首本人の資金管理団体・後援会・党の支部の合計で、団体どうしで渡したお金も差し引いていない。</p>
<div class="mt-2">{slice_legend(cats, slices)}</div>
{spend_comparison(people, cats, slices)}
<p class="mt-2 text-[13px] {MUTED}">本人の団体が見つからなかった党首：{escape(missing) or "なし"}</p>
<h3 class="mt-6 text-base font-semibold">お金の出どころ</h3>
<p class="mt-1 text-[13px] {MUTED}">その年に入ったお金（前の年からの繰越は除く）。「そのほか」は党からの交付金・パーティー・事業の収入など。</p>
<div class="mt-2">{income_legend(payload["incomeCategories"])}</div>
{income_comparison(people, payload["incomeCategories"])}
</section>'''


def cards_section(payload):
    cats, slices = payload["spendCategories"], payload["slices"]
    people = sorted([p for p in payload["leaders"] if p["top"]], key=lambda p: -p["spend_total"])
    cards = "".join(leader_card(p, cats, slices, payload["incomeCategories"]) for p in people)
    return f'''<section class="mt-10" aria-labelledby="leaders">
<h2 id="leaders" class="text-lg font-semibold">党首ごとの、いちばんの使い道</h2>
<div class="mt-4 grid gap-4 md:grid-cols-2">{cards}</div>
<p class="mt-3 text-[12px] {MUTED}">色は使い道ごとに決めてあり、どの党首でも同じ。灰色の使い道（光熱水費・調査研究費・その他の経費など）は、円グラフでは「その他」にまとめた。表は報告書の {len(cats)} 分類のまま。</p>
</section>'''


def page_text(group):
    return " / ".join(f'p.{group["sheets"][k]["page"]}' if group["sheets"][k] else "—" for k in ("その2", "その13"))


def group_spend(group):
    sheet = group["sheets"]["その13"]
    return yen_text(sheet["fields"]["spend_total"]["value"]) if sheet and "spend_total" in sheet["fields"] else "—"


def groups_section(groups):
    rows = "".join(
        f'<tr class="border-t border-rule dark:border-ruled"><td class="py-1 pr-2">{escape(g["person"])}</td>'
        f'<td class="py-1 pr-2">{escape(g["group"])}<span class="{MUTED}">（{escape(g["kind"])}）</span></td>'
        f'<td class="py-1 pr-2">{escape(g["filer"])}</td><td class="py-1 text-right tabular-nums">{group_spend(g)}</td>'
        f'<td class="py-1 pl-3"><a class="{LINK}" href="{escape(g["url"])}" rel="noopener">PDF</a> {page_text(g)}</td></tr>' for g in groups)
    return f'''<section class="mt-10" aria-labelledby="dantai"><h2 id="dantai" class="text-lg font-semibold">読んだ報告書</h2>
<div class="mt-3 overflow-x-auto"><table class="w-full min-w-[640px] text-[13px]"><thead class="text-left {MUTED}"><tr>
<th class="py-1 font-normal">党首</th><th class="py-1 font-normal">団体</th><th class="py-1 font-normal">出した先</th><th class="py-1 text-right font-normal">支出</th><th class="py-1 pl-3 font-normal">読んだページ</th>
</tr></thead><tbody>{rows}</tbody></table></div></section>'''


def issues_section(payload):
    e = payload["effort"]
    per_group = "".join(
        f'<div><dt class="font-semibold">{escape(g["group"])}（{escape(g["person"])}）</dt>'
        + (f'<dd class="pl-4">{escape(g["note"])}</dd>' if g["note"] else "")
        + "".join(f'<dd class="pl-4">{escape(line)}</dd>' for line in g["issues"]) + "</div>"
        for g in payload["groups"] if g["issues"] or g["note"])
    return f'''<section id="aimai" class="mt-10 scroll-mt-4" aria-labelledby="aimai-h"><h2 id="aimai-h" class="text-lg font-semibold">あいまいな点・確かめきれなかった点</h2>
<ul class="mt-2 list-disc space-y-1 pl-5">
<li>数字の決まり方：全 {e["fields"]:,} 欄のうち、AI と文字認識の読みが一致したのが {e["both"]:,} 欄、AI の読みだけが {e["model_only"]:,} 欄（数字を印字した様式は文字認識では読めない）、2 つの読みが食い違って画像を見て決めたのが {e["manual"]:,} 欄、空欄を 0 としたのが {e["blank"]:,} 欄。AI の読みだけの欄も、小計・合計・繰越の足し算と、2 枚の総括表の支出総額が合うことで確かめた。足し算が合わない・確かめられない式は {e["failed"]} 個。</li>
<li>団体どうしのお金のやりとりは差し引いていない。支部から資金管理団体へ寄附すると、支部の「寄附・交付金」と、受け取った団体の使い道の両方に出る。</li>
<li>党首本人が代表の団体だけを数えている。党の本部が党首の活動に使ったお金は入っていない。</li>
<li>党首は 2026 年 12 月時点。2025 年の 1 年間はほかの人が党首だった党もある。</li>
</ul>
{details_issues(payload)}
<h3 class="mt-4 text-base font-semibold">報告書ごと</h3><dl class="mt-2 space-y-3 text-[13px]">{per_group}</dl></section>'''


def details_issues(payload):
    cat = {c["key"]: c for c in payload["spendCategories"]}
    lines = [f'{u["group"]}（{p["person"]}）：「{cat[d["category"]]["label"]}」の明細（PDF の {"・".join(map(str, u["pages"])) or "見つからない"} ページ）を足すと '
             f'{u["items_total"]:,} 円、支出の総括表では {u["summary_yen"]:,} 円'
             for p in payload["leaders"] for d in (p.get("details"), p.get("donation_details")) if d
             for u in d["unmatched"] if not u["no_duty"]]
    if not lines:
        return ""
    items = "".join(f"<li>{escape(line)}</li>" for line in lines)
    return f'<h3 class="mt-4 text-base font-semibold">明細が総括表と合わないもの</h3><ul class="mt-2 list-disc space-y-1 pl-5 text-[13px]">{items}</ul>'


def verify_section(models):
    return f'''<section id="kensho" class="mt-10 scroll-mt-4" aria-labelledby="kensho-h"><h2 id="kensho-h" class="text-lg font-semibold">確かめ方</h2>
<ol class="mt-2 list-decimal space-y-1 pl-5">
<li>「読んだ報告書」の PDF を開き、書いてあるページ（収支の総括表と支出の総括表）の数字を見比べる。いちばん確かな方法です。</li>
<li>同じ手順をやり直すなら、<a class="{LINK}" href="https://github.com/isamu/sori">ソースコード</a>を取ってきて <code class="font-mono">scripts/</code> で次を順に動かします（AI の読み取りには Codex CLI が要ります）。</li>
</ol>
<pre class="mt-2 overflow-x-auto rounded-md bg-panel p-3 font-mono text-[12px] leading-5 dark:bg-paneld">python3 saifu_fetch.py        # 報告書の PDF と文字認識の学習データ（版を固定）を取る
python3 saifu_llm.py pages     # 総括表のページを AI に探させる → saifu/pages_2025.csv
python3 saifu_llm.py read      # 総括表を AI に読ませる → saifu/llm_2025.json
python3 saifu_ocr.py           # 1 マス 1 けたの様式を文字認識で読む → saifu/ocr_2025.csv
python3 build_pages.py saifu   # 突き合わせ・足し算の確認 → このページ</pre>
<p class="mt-2 text-[13px]">AI の答えは毎回同じとは限らないため、使ったモデル（{escape("、".join(models))}）と読んだ日時、答えそのものを <code class="font-mono">saifu/llm_2025.json</code> に残しています。画像を見て決めた値は理由といっしょに <code class="font-mono">saifu/checks_2025.csv</code> にあります。</p>
</section>'''


def models_of(groups):
    return sorted({s["model"] for g in groups for s in g["sheets"].values() if s and s["model"]})


def page_body(payload):
    cat = {c["key"]: c for c in payload["spendCategories"]}
    return "\n".join([
        headline_section(payload["headline"], cat), intro_section(payload["effort"]), compare_section(payload),
        unseen_section(payload), small_money_section(payload), cards_section(payload), groups_section(payload["groups"]),
        issues_section(payload), verify_section(models_of(payload["groups"])),
    ])


def details_block(d, cat):
    """いちばん多い使い道（明細のあるもの）の主な支払先。個人には名前がない。"""
    if not d:
        return ""
    label = cat[d["category"]]["label"]
    rows = "".join(f'<li class="flex justify-between gap-2 border-t border-rule/60 py-1 dark:border-ruled/60"><span>{escape(p["name"])}'
                   f'<span class="{MUTED}">（{p["count"]} 件）</span></span><span class="tabular-nums">{yen_text(p["yen"])}</span></li>' for p in d["payees"])
    extra = []
    if d["more_payees"]:
        extra.append(f'ほか {d["more_payees"]} 社・団体')
    if d["individual_yen"]:
        extra.append(f'個人への支払い {yen_text(d["individual_yen"])}（名前は載せない）')
    if d["small_yen"]:
        extra.append(f'明細を書かない少額の支出 {yen_text(d["small_yen"])}')
    if d["matches"]:
        status = "明細を足すと総括表の金額と一致"
    elif all(u["no_duty"] for u in d["unmatched"]):
        status = "事務所費などは、国会議員に関係する団体か資金管理団体でなければ明細を書かなくてよい（政治資金規正法 第12条）ので、支払先はわからない"
    else:
        status = "明細を足しても総括表の金額と合わない（あいまいな点を参照）"
    note = "・".join(extra) + ("。" if extra else "")
    return (f'<div class="mt-3 rounded-md bg-panel p-3 text-[13px] dark:bg-paneld">'
            f'<p class="font-semibold">「{escape(label)}」{yen_text(d["summary_yen"])}の主な支払先</p><ol class="mt-1">{rows}</ol>'
            f'<p class="mt-1 {MUTED}">{escape(note)}{d["items"]} 件の明細から。{status}。</p></div>')


DISTRICT_DEPOSIT_YEN = 3_000_000
LIST_DEPOSIT_YEN = 6_000_000
SUBSIDY_SLOT = 0
OTHER_SLOT = 7
SMALL_MONEY_SOURCES = [
    ("令和7年分政党交付金の変更決定等（総務省、2025-09-12）", "https://www.soumu.go.jp/main_content/001029283.pdf"),
    ("令和7年分政党交付金使途等報告書等の概要（総務省、2026-09-25）", "https://www.soumu.go.jp/main_content/001091774.pdf"),
    ("政党の本部の令和7年分 収支報告書（総務省、2026-11-27 公表）", "https://www.soumu.go.jp/senkyo/seiji_s/seijishikin/reports/SS20261127/"),
    ("政党助成法 第2条・第3条（e-Gov 法令検索）", "https://laws.e-gov.go.jp/law/406AC0000000005"),
    ("公職選挙法 第92条・第93条（e-Gov 法令検索）", "https://laws.e-gov.go.jp/law/325AC1000000100"),
    ("政治資金規正法 第12条・第19条の5の2・第19条の10（e-Gov 法令検索）", "https://laws.e-gov.go.jp/law/323AC1000000194"),
    ("日本共産党が助成金を受け取らないのはなぜ？（日本共産党）", "https://www.jcp.or.jp/seisaku/seitou-jyoseikin/jyoseikin-no.html"),
]


def party_parts(p):
    subsidy = p["subsidy"] or 0
    rest = max(p["income_year"] - subsidy, 0)
    return [(SWATCH[SUBSIDY_SLOT], subsidy, f"政党交付金 {yen_text(subsidy)}"),
            (SWATCH[OTHER_SLOT], rest, f"そのほかの収入 {yen_text(rest)}")]


def party_row(p, scale):
    share = f"うち交付金 {pct(p['subsidy_share'])}" if p["subsidy_share"] is not None else "交付金なし"
    bar = stacked_bar(party_parts(p), scale, f'{p["party"]} の本部の 2025 年の収入 {yen_text(p["income_year"])}、{share}')
    return comparison_row(p["party"], f'{p["person"]}・{share}', yen_text(p["income_year"]), bar)


def deposit_line(people):
    spent = [p for p in people if 0 < p["spend_total"] < DISTRICT_DEPOSIT_YEN]
    if not spent:
        return ""
    low = min(spent, key=lambda p: p["spend_total"])
    times = DISTRICT_DEPOSIT_YEN // low["spend_total"]
    return (f'<li>{escape(low["person"])}さんの団体が 2025 年に使ったお金は {yen_text(low["spend_total"])}。'
            f'小選挙区に 1 人立てるときの供託金 {yen_text(DISTRICT_DEPOSIT_YEN)}は、その {times} 倍にあたる。</li>')


def small_money_section(payload):
    """党の本部の収入と政党交付金を並べ、お金の少ない党や党首が動きにくい仕組みを書く。"""
    ps = [p for p in payload["parties"] if p["income_year"]]
    if not ps:
        return ""
    top, low = ps[0], ps[-1]
    rows = "".join(party_row(p, top["income_year"]) for p in ps)
    no_group = "・".join(p["person"] for p in payload["leaders"] if not p["groups"])
    no_group_line = (f"<li>{escape(no_group)}さんは、党首として自分の団体を持っていない。党の本部がそのまま財布で、"
                     "上の党首ごとの比べ方では 0 円に見える。</li>") if no_group else ""
    sources = "".join(f'<li><a class="{LINK}" href="{escape(u)}">{escape(t)}</a></li>' for t, u in SMALL_MONEY_SOURCES)
    legend_html = legend([(SWATCH[SUBSIDY_SLOT], "政党交付金（国から）"), (SWATCH[OTHER_SLOT], "そのほかの収入（党費・寄附・事業など）")])
    return f'''<section class="mt-10"><h2 class="text-xl font-bold">お金の少ない党は、どう戦うのか</h2>
<p class="mt-2">党首の財布とは別に、党そのものの財布（本部）がある。2025 年の 1 年の収入（前の年からの繰越は除く）を並べた。
いちばん多い{escape(top["party"])}は {yen_text(top["income_year"])}、いちばん少ない{escape(low["party"])}は {yen_text(low["income_year"])}で、
{round(top["income_year"] / low["income_year"])} 倍ちがう。</p>
<div class="mt-3">{legend_html}</div>
<ol class="mt-2 divide-y divide-rule/60 dark:divide-ruled/60">{rows}</ol>
<ul class="mt-4 list-disc space-y-2 pl-5">
<li>国からの政党交付金は、議員の数と選挙の得票の数で分けられる（政党助成法 第3条）。受け取れるのは、議員が 5 人以上いる党か、議員がいて得票が 2% 以上の党だけ（第2条）。
議席の多い党ほど多く受け取り、議員のいない新しい党は 0 円から始まる。チームみらいの分は 2025 年 7 月の参院選のあとに決まった分だけ。日本共産党は受け取らない方針をとっている。</li>
<li>選挙に出るにも、まずお金が要る。小選挙区の候補者 1 人に {yen_text(DISTRICT_DEPOSIT_YEN)}、比例の名簿 1 人に {yen_text(LIST_DEPOSIT_YEN)}を預け、票が足りなければ国に没収される（公職選挙法 第92条・第93条）。
この額は党の大きさに関係なく同じ。</li>
{deposit_line(payload["leaders"])}{no_group_line}
</ul>
<p class="mt-4 rounded-md border-l-4 border-warn bg-panel p-3 dark:bg-paneld">お金の差は、立てられる候補者の数、宣伝、事務所や人の差になる。
国のお金は今の議席に応じて配られるので、小さな党や新しい党は、支持を広げるための元手を自分で集めるしかない。
小さな党が動きにくいのは、支持が少ないからだけではなく、お金の仕組みにもよる。
そして、どの党のお金も、何に使われたかを国民が確かめにくい点は変わらない。</p>
<details class="mt-3 text-[13px]"><summary class="cursor-pointer {MUTED}">この節の出典</summary><ul class="mt-2 list-disc space-y-1 pl-5">{sources}</ul>
<p class="mt-2 {MUTED}">本部の収入は、各党の収支報告書の総括表（その2）の「本年の収入額」を、上の党首の団体と同じ手順（言語モデルで読み、合計で確かめる）で読んだもの。
党の名前は 2025 年のもの（れいわ新選組は 2026 年 8 月に「いのちの党」に名前を変えた）。</p></details></section>'''


FLOW_KINDS = [("own", "同じ党首の団体", 2), ("party", "党首が率いる党", 0), ("branch", "党の支部・県連など", 1),
              ("supporters", "候補者などの後援会", 3), ("other", "そのほかの団体", 4)]
SMALL_FLOW_SLOT = 7


def unseen_row(person, slices):
    parts = [(SWATCH[color_index(k, slices)], person["spend"][k], f'{label} {yen_text(person["spend"][k])}')
             for k, label in (("personnel", "人件費"), ("office", "事務所費"))]
    bar = stacked_bar(parts, person["spend_total"], f'{person["person"]} の支出のうち人件費と事務所費 {pct(person["unseen_share"])}')
    return comparison_row(person["person"], f'1 年の支出 {yen_text(person["spend_total"])}', pct(person["unseen_share"]), bar)


def flow_parts(s):
    yen = {k["kind"]: (k["count"], k["yen"]) for k in s["kinds"]}
    parts = [(SWATCH[slot], yen[k][1], f"{label} {yen[k][0]} 件 {yen_text(yen[k][1])}") for k, label, slot in FLOW_KINDS if k in yen]
    small = s["small_yen"] + s["individual_yen"]
    return parts + ([(SWATCH[SMALL_FLOW_SLOT], small, f"明細を書かない少額・個人 {yen_text(small)}")] if small else [])


def flow_row(s, scale):
    top = s["top"]
    where = f'いちばん多い行き先：{top["to"]}（{yen_text(top["yen"])}）' if top else ""
    kinds = "・".join(f'{label} {k["count"]} 件' for k in s["kinds"] for kk, label, _ in FLOW_KINDS if kk == k["kind"])
    bar = stacked_bar(flow_parts(s), scale, f'{s["person"]} の団体の寄附・交付金 {yen_text(s["total"])}：{kinds}')
    return comparison_row(s["person"], kinds, yen_text(s["total"]), bar, where)


def own_double_count(flows):
    own = {}
    for f in (f for f in flows if f["kind"] == "own"):
        own[f["person"]] = own.get(f["person"], 0) + f["yen"]
    return "".join(f"<li>{escape(who)}さんの 1 年の支出のうち {yen_text(yen)}は、自分の団体から自分の団体へ渡したお金で、"
                   "渡した側と受け取って使った側で 2 回数えられている。</li>" for who, yen in own.items())


def flows_block(summary, flows):
    if not summary:
        return ""
    scale = max(s["total"] for s in summary)
    legend_html = legend([(SWATCH[slot], label) for _, label, slot in FLOW_KINDS] + [(SWATCH[SMALL_FLOW_SLOT], "明細を書かない少額・個人")])
    return f'''<p class="mt-3">党首の団体が 2025 年に出した「寄附・交付金」の行き先を、明細から種類ごとにまとめた：</p>
<div class="mt-2">{legend_html}</div>
<ol class="mt-2 divide-y divide-rule/60 dark:divide-ruled/60">{"".join(flow_row(s, scale) for s in summary)}</ol>
<ul class="mt-3 list-disc space-y-2 pl-5">{own_double_count(flows)}
<li>党首の名前のついた後援会でも、代表者が党首本人でない団体は「党首の団体」に数えていない（受け取った側の報告書は読んでいない）。</li></ul>'''


def donation_check(people):
    ds = [p["donation_details"] for p in people if p.get("donation_details")]
    if not ds:
        return "。"
    bad = sum(1 for d in ds if not d["matches"])
    tail = "明細を足すと、どの党首も総括表の金額と一致した" if not bad else f"{bad} 人分は総括表の金額と合わない（あいまいな点を参照）"
    return f"（{len(ds)} 人分）。{tail}。"


def unseen_section(payload):
    """人件費・事務所費のように中身の見えない支出と、団体のあいだを回るお金を説明する。"""
    people = sorted([p for p in payload["leaders"] if p["spend_total"]], key=lambda p: -p["unseen_share"])
    if not people:
        return ""
    slices = payload["slices"]
    rows = "".join(unseen_row(p, slices) for p in people)
    legend_html = legend([(SWATCH[color_index("personnel", slices)], "人件費（明細なし）"),
                          (SWATCH[color_index("office", slices)], "事務所費（明細は一部の団体だけ）")])
    return f'''<section class="mt-10"><h2 class="text-xl font-bold">見えにくいお金：人と事務所、団体のあいだを回るお金</h2>
<p class="mt-2">収支報告書を開いても、何に使ったかがわからない支出がある。</p>
<ul class="mt-2 list-disc space-y-2 pl-5">
<li><b>人件費</b>は、どの団体も明細を書かなくてよい（政治資金規正法 第12条・第19条の5の2・第19条の10）。秘書やスタッフにだれがいくら受け取ったかは、どこにも載らない。</li>
<li><b>事務所費</b>（家賃・電話・郵送など）は、国会議員に関係する団体か資金管理団体なら明細を書くが、ほかの団体（党の支部や後援会など）は書かなくてよい（第12条）。</li>
</ul>
<p class="mt-3">1 年の支出のうち、人件費と事務所費が占める割合：</p>
<div class="mt-2">{legend_html}</div>
<ol class="mt-2 divide-y divide-rule/60 dark:divide-ruled/60">{rows}</ol>
<h3 class="mt-6 text-base font-semibold">お金は団体から団体へ回る</h3>
<p class="mt-2">政治家は 1 人で何団体も持ち、党の本部・支部・資金管理団体・後援会のあいだでお金を寄附や交付金として渡し合う。
国の政党交付金も、党の本部から支部へと交付金として流れていく。
渡すたびに、渡した団体の「寄附・交付金」と、受け取った団体の収入と使い道に分かれて載る。</p>
{flows_block(payload.get("flowSummary", []), payload.get("transfers", []))}
<p class="mt-4 rounded-md border-l-4 border-warn bg-panel p-3 dark:bg-paneld">1 つのお金の流れを追うには、団体ごとの報告書を 1 冊ずつ開くしかない。
報告書の出し先は団体によって総務省と都道府県に分かれ、置き場所も様式も違う。
渡った先でさらに人件費や事務所費になれば、そこで中身は見えなくなる。
回るほど、最後に何に使われたかを国民がたどるのは難しくなる。</p>
<p class="mt-2 text-[13px] {MUTED}">寄附・交付金を出した党首の団体は、すべて明細を読んだ{donation_check(payload["leaders"])}
受け取った側の団体の報告書は読んでいないので、その先でさらにどこへ渡ったかは追えていない。上の党首ごとの合計も、団体どうしのやりとりを差し引いていない。</p></section>'''
