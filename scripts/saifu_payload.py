"""党首の財布：2 つの読み手（言語モデルと tesseract）の読みを突き合わせ、足し算で確かめ、確認した値で決める純粋関数。"""
import unicodedata
from difflib import SequenceMatcher

# (欄の key, ラベルで探す語)。並びは様式の上から下
FIELDS = {
    "その2": [
        ("income_total", "収入総額"), ("carried_in", "前年"), ("income_year", "本年"), ("spend_total", "支出総額"),
        ("carried_out", "翌年"), ("party_fee", "金額"), ("party_members", "員数"), ("don_individual", "個人"),
        ("don_specified", "特定"), ("don_corporate", "法人"), ("don_political", "政治団体"), ("don_subtotal", "小計"),
        ("don_mediated", "あっせん"), ("don_anonymous", "匿名"), ("don_total", "合計"),
    ],
    "その13": [
        ("personnel", "人件費"), ("utilities", "光熱水費"), ("supplies", "備品"), ("office", "事務所費"),
        ("ordinary_subtotal", "小計"), ("organization", "組織活動費"), ("election", "選挙関係費"),
        ("events_total", "発行その他の事業"), ("newsletter", "機関紙誌の発行事業費"), ("publicity", "宣伝事業費"),
        ("party_events", "パーティ"), ("other_events", "その他の事業費"), ("research", "調査研究費"),
        ("donations", "寄附"), ("other", "その他の経費"), ("political_subtotal", "小計"), ("spend_total", "合計"),
    ],
}
KINDS = tuple(FIELDS)
HQ = "政党本部"

# (確かめる欄, 足す欄, 引く欄)
CHECKS = {
    "その2": [
        ("income_total", ["carried_in", "income_year"], []),
        ("carried_out", ["income_total"], ["spend_total"]),
        ("don_subtotal", ["don_individual", "don_corporate", "don_political"], []),
        ("don_total", ["don_subtotal", "don_anonymous"], []),
    ],
    "その13": [
        ("ordinary_subtotal", ["personnel", "utilities", "supplies", "office"], []),
        ("events_total", ["newsletter", "publicity", "party_events", "other_events"], []),
        ("political_subtotal", ["organization", "election", "events_total", "research", "donations", "other"], []),
        ("spend_total", ["ordinary_subtotal", "political_subtotal"], []),
    ],
}

# ページに出す使い道（その13 の内訳の葉）。小計や事業費の合計は重ねて数えないので入れない
SPEND_CATEGORIES = [
    ("personnel", "人件費", "スタッフの給料"),
    ("utilities", "光熱水費", "電気・ガス・水道"),
    ("supplies", "備品・消耗品", "事務用品や車の燃料など"),
    ("office", "事務所費", "家賃・電話・郵送など"),
    ("organization", "組織活動費", "会合・交際・会議など"),
    ("election", "選挙関係費", "選挙の費用"),
    ("newsletter", "機関紙誌", "会報などの発行"),
    ("publicity", "宣伝", "広告・動画・ポスター・ちらし"),
    ("party_events", "政治資金パーティー", "パーティーの開催費"),
    ("other_events", "その他の事業", "そのほかの事業"),
    ("research", "調査研究費", "調べもの・研修"),
    ("donations", "寄附・交付金", "ほかの政治団体などへ渡したお金"),
    ("other", "その他の経費", "上のどれにも入らない支出"),
]
INCOME_CATEGORIES = [
    ("don_individual", "個人からの寄附"),
    ("don_corporate", "会社・団体からの寄附"),
    ("don_political", "政治団体からの寄附"),
    ("party_fee", "党費・会費"),
    ("rest", "そのほか（党からの交付金・パーティー・事業など）"),
]
# 円グラフは色の数を 8 までにする。色は使い道ごとに固定し（並べ替えで色が変わらない）、残りは「その他」にまとめる
SLICES = ["personnel", "office", "organization", "publicity", "donations", "election", "supplies"]
OTHER_SLICE = "rest"
FIELD_LABELS = {
    "income_total": "収入総額", "carried_in": "前年からの繰越額", "income_year": "本年の収入額", "spend_total": "支出総額",
    "carried_out": "翌年への繰越額", "party_fee": "党費・会費", "party_members": "党費・会費を納めた人数",
    "don_individual": "個人からの寄附", "don_specified": "特定寄附", "don_corporate": "法人その他の団体からの寄附",
    "don_political": "政治団体からの寄附", "don_subtotal": "寄附の小計", "don_mediated": "あっせんによる寄附",
    "don_anonymous": "政党匿名寄附", "don_total": "寄附の合計",
    "ordinary_subtotal": "経常経費の小計", "events_total": "機関紙誌の発行その他の事業費", "political_subtotal": "政治活動費の小計",
    **{k: l for k, l, _ in SPEND_CATEGORIES},
}
SHEET_NAMES = {"その2": "収支の総括表（その2）", "その13": "支出の総括表（その13）"}
MANUAL = "確認した値"
BOTH = "2 つの読みが一致"
MODEL_ONLY = "言語モデルの読みだけ"
BLANK_AS_ZERO = "空欄を 0 とした"


def cells_number(cells):
    """1 マス 1 桁の読み（右詰め）を数にする。空白をはさむ・読めないマスがある・空なら None。"""
    digits = cells.strip()
    if not digits or not cells.endswith(digits[-1]) or not digits.isdigit():
        return None
    return int(digits)


def label_fields(kind, rows):
    """モデルが読んだ行（ラベルと値）を、様式の上から順に欄へ当てはめる。当てはまらない行は飛ばす。空欄は None。"""
    fields, out, at = FIELDS[kind], {}, 0
    for row in rows:
        # 空欄の行は、見出しの行を取り違えないよう、次に来るはずの欄にだけ当てはめる
        reach = range(at, min(at + 1, len(fields))) if row["value"] is None else range(at, len(fields))
        hit = next((i for i in reach if fields[i][1] in row["label"]), None)
        if hit is None:
            continue
        out[fields[hit][0]] = row["value"]
        at = hit + 1
    return out


def confirmed(kind, model_values, tesseract_numbers):
    """モデルの値の並びと tesseract の数の並びを突き合わせ、両方が同じ数を読んだ欄の集まり。"""
    keys = [k for k, _ in FIELDS[kind] if model_values.get(k) is not None]
    values = [model_values[k] for k in keys]
    matcher = SequenceMatcher(a=values, b=tesseract_numbers, autojunk=False)
    return {keys[block.a + i] for block in matcher.get_matching_blocks() for i in range(block.size)}


def failed_checks(kind, values):
    """足し算が合わない式の一覧。欄が読めていない式は「確かめられない」として返す。"""
    out = []
    for total, plus, minus in CHECKS[kind]:
        needed = [total, *plus, *minus]
        if any(values.get(k) is None for k in needed):
            out.append({"kind": kind, "field": total, "problem": "欄が欠けて確かめられない"})
        elif values[total] != sum(values[k] for k in plus) - sum(values[k] for k in minus):
            out.append({"kind": kind, "field": total, "problem": "足し算が合わない"})
    return out


def settle(kind, model_values, tesseract_numbers, manual):
    """欄ごとの値と、その決まり方。manual は {欄: (値, 理由)}。"""
    agreed = confirmed(kind, model_values, tesseract_numbers)
    out = {}
    for key, _ in FIELDS[kind]:
        if key in manual:
            out[key] = {"value": manual[key][0], "how": MANUAL, "reason": manual[key][1]}
        elif key in model_values and model_values[key] is None:
            out[key] = {"value": 0, "how": BLANK_AS_ZERO, "reason": ""}
        elif key in model_values:
            out[key] = {"value": model_values[key], "how": BOTH if key in agreed else MODEL_ONLY, "reason": ""}
    return out


def tesseract_numbers(ocr_rows, group, kind):
    return [n for n in (cells_number(r["cells"]) for r in ocr_rows if r["group"] == group and r["kind"] == kind) if n is not None]


def manual_for(checks, group, kind):
    return {r["field"]: (int(r["value"]), r["reason"]) for r in checks if r["group"] == group and r["kind"] == kind}


def page_result(group, kind, page, entry, ocr_rows, checks):
    """1 ページ分の決まった値・足し算の結果・読み取りの記録。"""
    answer = entry["answer"] if entry else {"rows": [], "corrected": False, "notes": ""}
    numbers = tesseract_numbers(ocr_rows, group, kind)
    fields = settle(kind, label_fields(kind, answer["rows"]), numbers, manual_for(checks, group, kind))
    values = {k: v["value"] for k, v in fields.items()}
    return {"page": page, "fields": fields, "failed": failed_checks(kind, values),
            "corrected": answer["corrected"], "notes": answer["notes"], "model": entry["model"] if entry else ""}


def group_result(row, pages, llm_entries, ocr_rows, checks):
    group = row["group"]
    out = {k: row[k] for k in ("person", "party", "role", "group", "kind", "filer", "url", "note")}
    out["pdf_pages"] = next((int(p["pdf_pages"]) for p in pages if p["group"] == group and p.get("pdf_pages")), None)
    out["sheets"] = {}
    for kind in KINDS:
        page = next((int(p["page"]) for p in pages if p["group"] == group and p["kind"] == kind and p["page"]), None)
        entry = next((e for e in llm_entries if e["group"] == group and e["kind"] == kind), None)
        out["sheets"][kind] = page_result(group, kind, page, entry, ocr_rows, checks) if page else None
    out["mismatch"] = spend_mismatch(out["sheets"])
    out["issues"] = issues(out)
    return out


def sheet_issues(kind, sheet):
    name = SHEET_NAMES[kind]
    if sheet is None:
        return [f"{name}のページが見つからなかった"]
    where = f"{name}（PDF の {sheet['page']} ページ）"
    out = [f"{where}：{FIELD_LABELS[f['field']]}の{f['problem']}" for f in sheet["failed"]]
    out += [f"{where}：{FIELD_LABELS[k]}は {f['value']:,} 円とした。{f['reason']}" for k, f in sheet["fields"].items() if f["how"] == MANUAL]
    blanks = [FIELD_LABELS[k] for k, f in sheet["fields"].items() if f["how"] == BLANK_AS_ZERO]
    if blanks:
        out.append(f"{where}：{'、'.join(f'「{b}」' for b in blanks)}の欄が空欄だったので 0 とした")
    if sheet["corrected"]:
        out.append(f"{where}：訂正線で消して書き直した数字がある（訂正後の数字を使った）")
    if sheet["notes"]:
        out.append(f"{where}：読み取りのメモ「{sheet['notes']}」")
    return out


def issues(result):
    """あいまいな点・確かめきれない点を、記事にそのまま出せる文の列にする。"""
    sheets = result["sheets"]
    if result["kind"] == HQ:
        out = sheet_issues("その2", sheets["その2"]) + ["党の本部は、収支の総括表（その2）の 1 年の収入と支出だけを使った（分冊の 1 冊目だけを読んだ）"]
    elif sheets["その13"] is None and value(sheets["その2"], "spend_total") == 0:
        out = sheet_issues("その2", sheets["その2"]) + ["支出が 0 円なので、支出の総括表（その13）は出ていない"]
    else:
        out = [line for kind in KINDS for line in sheet_issues(kind, sheets[kind])]
    if result["mismatch"]:
        out.append("収支の総括表の支出総額と、支出の総括表の合計が食い違う")
    return out


def value(sheet, key):
    field = sheet["fields"].get(key) if sheet else None
    return field["value"] if field else None


def spend_mismatch(sheets):
    """その2 の支出総額と その13 の合計が食い違うか（どちらかが無ければ None）。"""
    a, b = value(sheets["その2"], "spend_total"), value(sheets["その13"], "spend_total")
    return None if a is None or b is None else a != b


def income_parts(sheet):
    parts = {k: value(sheet, k) or 0 for k, _ in INCOME_CATEGORIES if k != "rest"}
    parts["rest"] = (value(sheet, "income_year") or 0) - (value(sheet, "don_total") or 0) - parts["party_fee"]
    return parts


def slices(spend):
    """円グラフの切れ目。並びは SLICES の順（色と同じ）、金額 0 の切れは出さない。"""
    total = sum(spend.values())
    named = [(k, spend[k]) for k in SLICES]
    rest = total - sum(v for _, v in named)
    parts = [(k, v) for k, v in named + [(OTHER_SLICE, rest)] if v > 0]
    return [{"key": k, "yen": v, "share": v / total} for k, v in parts]


def leader_summary(person_rows, results):
    """党首ごとに、団体の支出を使い道ごとに足す。団体どうしのお金のやりとりは差し引かない。"""
    mine = [r for r in results if r["person"] == person_rows[0]["person"]]
    spend = {k: sum(value(r["sheets"]["その13"], k) or 0 for r in mine) for k, _, _ in SPEND_CATEGORIES}
    income = {k: sum(income_parts(r["sheets"]["その2"])[k] for r in mine if r["sheets"]["その2"]) for k, _ in INCOME_CATEGORIES}
    total = sum(spend.values())
    top = max(spend, key=spend.get) if total else None
    head = person_rows[0]
    return {"person": head["person"], "party": head["party"], "role": head["role"], "note": head["note"] if not head["group"] else "",
            "groups": [r["group"] for r in mine], "spend": spend, "spend_total": total, "top": top,
            "top_share": spend[top] / total if total else None, "slices": slices(spend) if total else [],
            "income": income, "income_total": sum(income.values())}


def party_name(group):
    """本部の報告書の団体名から、2025 年の党の名前を取り出す。"""
    return group.removesuffix("本部").removesuffix("中央委員会")


def leaders(group_rows, results):
    """党首の財布。党の本部は党のお金なので入れない。"""
    hq = {r["group"] for r in group_rows if r["kind"] == HQ}
    own = [r for r in group_rows if r["kind"] != HQ]
    own_results = [r for r in results if r["group"] not in hq]
    people = list(dict.fromkeys(r["person"] for r in own))
    return [leader_summary([r for r in own if r["person"] == p], own_results) for p in people]


def parties(group_rows, results, subsidy_rows):
    """党の本部の 1 年の収入と支出、そのうちの政党交付金。"""
    subsidy = {r["party_2025"]: int(r["subsidy_yen"]) for r in subsidy_rows}
    by_group = {r["group"]: r for r in results}
    rows = []
    for g in (r for r in group_rows if r["kind"] == HQ):
        sheet = by_group[g["group"]]["sheets"]["その2"] if g["group"] in by_group else None
        name = party_name(g["group"])
        income = value(sheet, "income_year") if sheet else None
        given = subsidy.get(name)
        rows.append({"party": name, "person": g["person"], "income_year": income,
                     "spend_total": value(sheet, "spend_total") if sheet else None, "subsidy": given,
                     "subsidy_share": given / income if income and given is not None else None})
    return sorted(rows, key=lambda r: -(r["income_year"] or 0))


def fully_agreed(sheet):
    """空欄以外のすべての欄で、2 つの読みが一致したか、食い違いを画像で確かめたページか。"""
    read = [f for f in sheet["fields"].values() if f["how"] != BLANK_AS_ZERO]
    return bool(read) and all(f["how"] in (BOTH, MANUAL) for f in read) and any(f["how"] == BOTH for f in read)


def effort(results):
    """読み取りの手間を、記事の冒頭に出す数にまとめる。"""
    sheets = [s for r in results for s in r["sheets"].values() if s]
    fields = [f for s in sheets for f in s["fields"].values()]
    return {
        "groups": len(results), "people": len({r["person"] for r in results}),
        "filers": len({r["filer"] for r in results}), "pdf_pages": sum(r["pdf_pages"] or 0 for r in results),
        "summary_pages": len(sheets), "both_full_pages": sum(fully_agreed(s) for s in sheets),
        "corrected_pages": sum(s["corrected"] for s in sheets),
        "fields": len(fields), "both": sum(f["how"] == BOTH for f in fields),
        "model_only": sum(f["how"] == MODEL_ONLY for f in fields), "manual": sum(f["how"] == MANUAL for f in fields),
        "blank": sum(f["how"] == BLANK_AS_ZERO for f in fields),
        "failed": sum(len(s["failed"]) for s in sheets),
    }


# 人件費は様式に明細がない
ITEMIZED = [k for k, _, _ in SPEND_CATEGORIES if k != "personnel"]
FORM_NAMES = {
    "utilities": "光熱水費", "supplies": "備品・消耗品費", "office": "事務所費", "organization": "組織活動費",
    "election": "選挙関係費", "newsletter": "機関紙誌の発行事業費", "publicity": "宣伝事業費",
    "party_events": "政治資金パーティー開催事業費", "other_events": "その他の事業費", "research": "調査研究費",
    "donations": "寄附・交付金", "other": "その他の経費",
}


DONATIONS = "donations"


def top_itemized(person):
    return max(ITEMIZED, key=lambda k: person["spend"][k]) if person["spend_total"] else None


def detail_keys(person):
    """明細を読む使い道：明細のある使い道でいちばん多いものと、お金の行き先を追うための寄附・交付金。"""
    keys = [top_itemized(person)] if person["spend_total"] else []
    return keys + [DONATIONS] if person["spend"].get(DONATIONS) and DONATIONS not in keys else keys


def detail_targets(people, results):
    """党首ごとに、明細を読む使い道と、その使い道にお金を出した団体を組にする。"""
    out = []
    for person in people:
        for key in detail_keys(person):
            for r in results:
                sheet = r["sheets"]["その13"]
                if r["group"] in person["groups"] and (value(sheet, key) or 0) > 0:
                    out.append({"person": person["person"], "group": r["group"], "category": key,
                                "summary_page": sheet["page"], "summary_yen": value(sheet, key)})
    return out


def detail_check(target, pages):
    """明細の行と「その他の支出」（1 件が少額で明細を書かない分）を足したものが、支出の総括表のその使い道の金額と合うか。

    ページの「合計」は区分の中の小分けごとにも出るので、足すと重なることがある。行から足す。
    """
    rows = [r for p in pages for r in p["rows"]]
    total = sum(r["yen"] or 0 for r in rows) + sum(p["other_spending"] or 0 for p in pages)
    return {"items_total": total, "matches": bool(pages) and total == target["summary_yen"] and all(r["yen"] is not None for r in rows)}


TOP_PAYEES = 5
# 光熱水費・備品・事務所費は、国会議員関係政治団体か資金管理団体でなければ明細を書かなくてよい（政治資金規正法 第12条1項2号）
ORDINARY = {"utilities", "supplies", "office"}
# 同じ会社が「株式会社」「(株)」「㈱」や全角・半角で書き分けられているので、まとめるときにそろえる
COMPANY_FORMS = [("株式会社", "(株)"), ("有限会社", "(有)"), ("合同会社", "(同)"), ("一般社団法人", "(一社)")]


def payee_key(name):
    text = "".join(unicodedata.normalize("NFKC", name).split())
    for long, short in COMPANY_FORMS:
        text = text.replace(long, short)
    return text
INDIVIDUAL = "individual"


def payee_totals(rows):
    """会社・団体ごとに金額と件数を足し、多い順。個人は名前を持たないので 1 つにまとめる。"""
    named = {}
    for r in rows:
        if r["payee_kind"] == INDIVIDUAL or not r["payee_name"].strip():
            continue
        key = payee_key(r["payee_name"])
        yen, count = named.get(key, (0, 0))
        named[key] = (yen + (r["yen"] or 0), count + 1)
    ranked = sorted(named.items(), key=lambda kv: -kv[1][0])
    return [{"name": n, "yen": y, "count": c} for n, (y, c) in ranked]


def person_details(person, entries, category=None):
    """党首 1 人の、1 つの使い道の明細のまとめ。category を省くと、その党首の明細すべて。"""
    mine = [e for e in entries if e["person"] == person and category in (None, e["category"])]
    if not mine:
        return None
    rows = [r for e in mine for p in e["pages"] for r in p["rows"]]
    checks = [detail_check(e, e["pages"]) for e in mine]
    payees = payee_totals(rows)
    return {
        "category": mine[0]["category"], "summary_yen": sum(e["summary_yen"] for e in mine),
        "items": len(rows), "matches": all(c["matches"] for c in checks), "payees": payees[:TOP_PAYEES],
        "more_payees": len(payees) - min(len(payees), TOP_PAYEES),
        "individual_yen": sum(r["yen"] or 0 for r in rows if r["payee_kind"] == INDIVIDUAL),
        "small_yen": sum(p["other_spending"] or 0 for e in mine for p in e["pages"]),
        "unmatched": [{"group": e["group"], "summary_yen": e["summary_yen"], "items_total": c["items_total"],
                       "pages": [p["page"] for p in e["pages"]],
                       "no_duty": not e["pages"] and e["category"] in ORDINARY}
                      for e, c in zip(mine, checks) if not c["matches"]],
    }


# 人件費はどの団体も明細を書かない（政治資金規正法 第12条・第19条の5の2・第19条の10）。事務所費は一部の団体だけ書く
UNSEEN = ("personnel", "office")
OWN, PARTY, BRANCH, SUPPORTERS, OTHER_GROUP = "own", "party", "branch", "supporters", "other"
BRANCH_ENDINGS = ("支部", "連合会", "連合", "本部")


def unseen_share(person):
    """支出のうち人件費と事務所費の割合。"""
    total = person["spend_total"]
    return sum(person["spend"][k] for k in UNSEEN) / total if total else None


def transfer_kind(payee, person):
    key = payee_key(payee)
    if key in {payee_key(g) for g in person["groups"]}:
        return OWN
    if key == payee_key(person["party"]):
        return PARTY
    if key.endswith(BRANCH_ENDINGS):
        return BRANCH
    return SUPPORTERS if "後援会" in key or (key.endswith("会") and not key.endswith("協会")) else OTHER_GROUP


def flow_summary(people, flows):
    """党首ごとに、寄附・交付金の行き先を種類ごとにまとめる。明細を書かない少額の分も添える。"""
    out = []
    for p in (p for p in people if p.get("donation_details")):
        mine = [f for f in flows if f["person"] == p["person"]]
        kinds = {}
        for f in mine:
            count, yen = kinds.get(f["kind"], (0, 0))
            kinds[f["kind"]] = (count + 1, yen + f["yen"])
        d = p["donation_details"]
        out.append({"person": p["person"], "total": d["summary_yen"], "small_yen": d["small_yen"], "individual_yen": d["individual_yen"],
                    "kinds": [{"kind": k, "count": c, "yen": y} for k, (c, y) in sorted(kinds.items(), key=lambda kv: -kv[1][1])],
                    "top": mine[0] if mine else None})
    return sorted(out, key=lambda x: -x["total"])


def transfers(people, entries):
    """明細を読んだ「寄附・交付金」のうち、団体へ渡したお金。渡した団体と受け取った団体ごとに足し、多い順。"""
    by_person = {p["person"]: p for p in people}
    flows = {}
    for e in (e for e in entries if e["category"] == "donations" and e["person"] in by_person):
        for r in (r for p in e["pages"] for r in p["rows"] if r["payee_kind"] == "organization" and r["payee_name"].strip()):
            key = (e["person"], e["group"], payee_key(r["payee_name"]))
            flows[key] = flows.get(key, 0) + (r["yen"] or 0)
    out = [{"person": who, "from": src, "to": dst, "yen": yen, "kind": transfer_kind(dst, by_person[who])}
           for (who, src, dst), yen in flows.items()]
    return sorted(out, key=lambda f: -f["yen"])


def headline(people):
    """記事の頭に出す数：いちばん多い人と少ない人の差、いちばん多い人の最大の使い道より支出が少ない人の数。"""
    spent = sorted([p for p in people if p["spend_total"] > 0], key=lambda p: -p["spend_total"])
    if not spent:
        return None
    top, bottom = spent[0], spent[-1]
    biggest_use = top["spend"][top["top"]]
    smaller = [p for p in spent[1:] if p["spend_total"] < biggest_use]
    return {"top": top["person"], "top_total": top["spend_total"], "top_use": top["top"], "top_use_yen": biggest_use,
            "bottom": bottom["person"], "bottom_total": bottom["spend_total"], "ratio": top["spend_total"] / bottom["spend_total"],
            "below_top_use": len(smaller), "spent_people": len(spent), "no_group": [p["person"] for p in people if not p["groups"]]}


def saifu_payload(group_rows, pages, llm_entries, ocr_rows, checks, details=(), subsidy_rows=()):
    results = [group_result(r, pages, llm_entries, ocr_rows, checks) for r in group_rows if r["group"]]
    people = leaders(group_rows, results)
    for p in people:
        p["details"] = person_details(p["person"], details, top_itemized(p))
        p["donation_details"] = person_details(p["person"], details, DONATIONS)
        p["unseen_share"] = unseen_share(p)
    flows = transfers(people, details)
    return {
        "leaders": people, "groups": results, "effort": effort(results), "headline": headline(people),
        "parties": parties(group_rows, results, subsidy_rows), "transfers": flows, "flowSummary": flow_summary(people, flows),
        "spendCategories": [{"key": k, "label": l, "hint": h} for k, l, h in SPEND_CATEGORIES],
        "slices": SLICES + [OTHER_SLICE],
        "incomeCategories": [{"key": k, "label": l} for k, l in INCOME_CATEGORIES],
    }
