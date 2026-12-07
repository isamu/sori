"""zaisei/ の CSV から、ページ「医療費シミュレーター」に埋める医療費の出どころと使い道、ボタンの計算に使う数字を作る純粋関数。"""

OKU_PER_CHO = 10_000
MILLION_PER_CHO = 1_000_000
LOCAL_RATE_ON_FINANCE = 0.05
DECIMALS = 2
MEDICAL_YEAR = 2023

# (key, ページの名前, 足す国民医療費の年齢階級)
AGE_GROUPS = [
    ("age0", "0〜14 歳", ["medical_0to14"]),
    ("age15", "15〜64 歳", ["medical_15to44", "medical_45to64"]),
    ("age65", "65〜74 歳", ["medical_65plus", "-medical_75plus"]),
    ("age75", "75 歳以上", ["medical_75plus"]),
]


def inputs_by_key(rows):
    return {r["key"]: float(r["value"]) for r in rows}


def cho(oku):
    return round(oku / OKU_PER_CHO, DECIMALS)


def signed_sum(v, keys):
    return sum(-v[k[1:]] if k.startswith("-") else v[k] for k in keys)


def uses(v):
    return [{"key": key, "label": label, "cho": cho(signed_sum(v, keys))} for key, label, keys in AGE_GROUPS]


def borrowed_share(burden_row):
    """国と地方が税金でまかなうはずの支出のうち、借金で埋めている割合（財政赤字 ÷ (租税負担 + 財政赤字)）。"""
    deficit = float(burden_row["fiscal_deficit_pct"])
    return round(deficit / (float(burden_row["tax_burden_pct"]) + deficit), 3)


def sources(v, share):
    public = cho(v["fund_public_national"] + v["fund_public_local"])
    borrowed = round(public * share, DECIMALS)
    return [
        {"key": "premium_worker", "label": "保険料（本人）", "cho": cho(v["fund_premium_insured"])},
        {"key": "premium_company", "label": "保険料（会社）", "cho": cho(v["fund_premium_employer"])},
        {"key": "tax", "label": "税金", "cho": round(public - borrowed, DECIMALS)},
        {"key": "debt", "label": "借金（次の世代へ）", "cho": borrowed},
        {"key": "patient", "label": "窓口負担など", "cho": cho(v["fund_other"])},
    ]


def salary_bands(v):
    """年収の線ごとに、線より上の人数と、線を超える部分の給与の合計（兆円）。"""
    bands = [(1000, ["1000", "1500", "2000", "2500"]), (1500, ["1500", "2000", "2500"]),
             (2000, ["2000", "2500"]), (2500, ["2500"])]
    out = []
    for line_man, keys in bands:
        people_thousand = sum(v[f"salary_{k}_n"] for k in keys)
        total_cho = sum(v[f"salary_{k}_yen"] for k in keys) / OKU_PER_CHO
        above_cho = total_cho - people_thousand * 1000 * line_man * 10_000 / 1e12
        out.append({"line_man": line_man, "people_man": round(people_thousand / 10, 1), "above_cho": round(above_cho, DECIMALS)})
    return out


def finance_income_cho(v):
    """住民税の配当割と株式等譲渡所得割（個人だけに 5%）から、NISA の外の配当と売却益の合計を逆算する。"""
    return round((v["haitowari"] + v["kabushikiwari"]) / MILLION_PER_CHO / LOCAL_RATE_ON_FINANCE, 1)


def people_man(v, cost_key, per_person_key):
    return v[cost_key] / v[per_person_key] * 10


def medical_payload(v):
    koki_effective = v["koki_patient_budget"] / v["koki_cost_budget"]
    koki_nominal = (0.3 * v["koki_share_30"] + 0.2 * v["koki_share_20"] + 0.1 * v["koki_share_10"]) / 100
    return {
        "total_cho": cho(v["medical_total"]),
        "patient_cho": cho(v["medical_patient"]),
        "age75_cho": cho(v["medical_75plus"]),
        "age75_people_man": round(people_man(v, "medical_75plus", "medical_75plus_per_person"), -1),
        "age70to74_cho": cho(v["medical_70plus"] - v["medical_75plus"]),
        "age70to74_people_man": round(people_man(v, "medical_70plus", "medical_70plus_per_person")
                                      - people_man(v, "medical_75plus", "medical_75plus_per_person"), -1),
        "child_cho": cho(v["medical_0to14"]),
        "child_people_man": round(people_man(v, "medical_0to14", "medical_0to14_per_person"), -1),
        "cap_factor": round(koki_effective / koki_nominal, DECIMALS),
        "koki_shares": {"30": v["koki_share_30"], "20": v["koki_share_20"], "10": v["koki_share_10"]},
        "kogaku_cho": v["kogaku_total"],
        "kogaku_cases_man": v["kogaku_cases"],
    }


FUTURE_YEAR = 2040
THOUSAND_PER_MAN = 10


def population_man(v, year, key):
    """比の計算に使うので丸めない（千人単位の 1 桁まで残す）。表示はページで丸める。"""
    return round(v[f"pop{year}_{key}"] / THOUSAND_PER_MAN, 1)


def future_payload(v, uses_now):
    """年齢ごとの 1 人あたり医療費は今のまま、人の数だけ 2040 年にした医療費。"""
    groups = [g["key"] for g in uses_now]
    people = {k: {"now": population_man(v, MEDICAL_YEAR, k), "future": population_man(v, FUTURE_YEAR, k)} for k in groups + ["age85"]}
    uses_future = [{**g, "cho": round(g["cho"] * v[f"pop{FUTURE_YEAR}_{g['key']}"] / v[f"pop{MEDICAL_YEAR}_{g['key']}"], DECIMALS)}
                   for g in uses_now]
    return {"year": FUTURE_YEAR, "uses": uses_future, "people_man": people}


def iryo_payload(burden_rows, input_rows):
    v = inputs_by_key(input_rows)
    share = borrowed_share(next(r for r in burden_rows if int(r["fiscal_year"]) == MEDICAL_YEAR))
    uses_now = uses(v)
    return {
        "year": MEDICAL_YEAR,
        "uses": uses_now,
        "future": future_payload(v, uses_now),
        "sources": sources(v, share),
        "borrowed_share": share,
        "medical": medical_payload(v),
        "salary": salary_bands(v),
        "salary_all_man": round(v["salary_all_n"] / 10),
        "finance_cho": finance_income_cho(v),
        "workers_man": v["workers"],
        "population_man": v["population"],
        "births_man": v["births"],
        "citations": [{"item": r["item"], "year": r["year"], "source": r["source"]} for r in input_rows],
    }
