"""dousei/ と parsed/ から site/ の HTML を生成する。

  python3 build_pages.py index    # site/index.html（歴代 1 年目の草だけ。時系列は埋めない）
  python3 build_pages.py multi    # site/pm-first-year-grass.html（歴代 1 年目、比較表と commit log つき）
  python3 build_pages.py all      # site/all.html（2011 年以降の全期間を暦年ごとに。dousei/ を直接読む）
  python3 build_pages.py zaisei   # site/zaisei.html（税と保険料の 100 円。zaisei/ の CSV を読む）
  python3 build_pages.py tedori   # site/tedori.html（記事「手取りは激減したのか」。zaisei/ の CSV を読む）
  python3 build_pages.py kyujin   # site/kyujin.html（求人「国会議員」。データは埋めない）
  python3 build_pages.py iryo     # site/iryo.html（医療費シミュレーター。zaisei/ の CSV を読む）
  python3 build_pages.py houan    # site/houan.html（法案の矛盾を Lean で数える。houan/ と lean/ を読む）
  python3 build_pages.py saifu    # site/saifu.html（党首の財布。saifu/ の読み取り結果を読む）
  python3 build_pages.py sitemap  # site/sitemap.xml（site_nav.PAGES から）
"""
import csv, datetime, json, re, sys
from by_year import days_in_year, event_list, events_in, group_by_year, pm_id_of, segments_in, terms_of, year_span, years_covered
from config import PARSED_DIR, PMS, ROOT, SITE_DIR, TEMPLATE_DIR
from events import EVENTS, KINDS
from parse_days import load_dousei
from site_nav import site_nav_html, sitemap_xml
from tedori_payload import tedori_payload
from iryo_payload import iryo_payload
from houan_payload import LEAN_CROSSLAW_FILE, LEAN_FILE, houan_payload
from zaisei_payload import pay_payload, spending_payload
from saifu_html import page_body
from saifu_payload import saifu_payload


def compact_day(d):
    return {"d": d["date"], "m": d["work_min"] or 0, "k": d["meetings"], "f": d["first_work"], "src": d["source"],
            "e": [[e["time"] or "", e["label"], e["category"]] for e in d["events"]]}


def render(template_name, payload, out_name, filled=None):
    """filled は、データを JSON で埋めずに書き出し済みの HTML を差し込む位置と中身。"""
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = (TEMPLATE_DIR / template_name).read_text(encoding="utf-8")
    for marker, html in (filled or {}).items():
        page = page.replace(marker, html)
    page = page.replace("__STACKED_COLUMNS__\n", (TEMPLATE_DIR / "stacked_columns.js").read_text(encoding="utf-8"))
    page = page.replace("__IRYO_MODEL__\n", (TEMPLATE_DIR / "iryo_model.js").read_text(encoding="utf-8"))
    page = page.replace("__DATA__", text)
    page = page.replace("__SITE_NAV__", site_nav_html(out_name))
    SITE_DIR.mkdir(exist_ok=True)
    (SITE_DIR / out_name).write_text(page, encoding="utf-8")
    print("wrote", SITE_DIR / out_name, len(page.encode("utf-8")), "bytes")


def with_data(pms):
    """収録が 1 日もない総理（鳩山）はページに出さない。"""
    return [p for p in pms if p["days"]]


FLIGHT = re.compile(r"空港|政府専用機|チャーター機")
MIN_PER_DAY = 24 * 60


def is_abroad(d):
    """外遊で終日扱いの日、または外遊・空港利用の行がある日。「最も長い国内の一日」から除く。"""
    return (d["work_min"] or 0) >= MIN_PER_DAY or any(e["category"] == "外遊" or FLIGHT.search(e["label"] or "") for e in d["events"])


def lean_day(d):
    return {"d": d["date"], "m": d["work_min"] or 0, "k": d["meetings"], "f": d["first_work"], "a": 1 if is_abroad(d) else 0}


def build_index():
    pms = with_data(json.load(open(PARSED_DIR / "pms-first-year.json")))
    render("vue_index_template.html", {
        "pms": [{"id": p["id"], "name": p["name"], "party": p["party"], "start": p["start"], "fyEnd": p["fy_end"], "note": p["note"],
                 "days": [lean_day(d) for d in p["days"]]} for p in pms],
        "generated": datetime.date.today().isoformat(),
    }, "index.html")


def build_multi():
    pms = with_data(json.load(open(PARSED_DIR / "pms-first-year.json")))
    render("vue_multi_template.html", {
        "pms": [{"id": p["id"], "name": p["name"], "party": p["party"], "start": p["start"], "fyEnd": p["fy_end"], "note": p["note"],
                 "days": [compact_day(d) for d in p["days"]]} for p in pms],
        "generated": datetime.date.today().isoformat(),
    }, "pm-first-year-grass.html")


def year_payload(year, by_year, terms, until):
    start, end = year_span(year, until)
    days = [d for d in by_year.get(year, []) if start <= d["date"] <= end]
    return {"year": year, "start": start, "end": end, "full": start.endswith("-01-01") and end.endswith("-12-31"),
            "days_in_year": days_in_year(year), "segments": segments_in(terms, start, end), "events": events_in(EVENTS, start, end),
            "days": [{**lean_day(d), "p": pm_id_of(d["pm"], terms)} for d in days]}


def build_all():
    today = datetime.date.today().isoformat()
    all_days = [d for pm in PMS for d in load_dousei(pm["id"])]
    until = max((d["date"] for d in all_days), default=today)
    terms = terms_of(PMS, until)
    by_year = group_by_year(all_days)
    render("vue_all_template.html", {
        "pms": [{"id": t["id"], "name": t["name"], "party": t["party"]} for t in terms],
        "years": [year_payload(y, by_year, terms, until) for y in years_covered(until)],
        "kinds": KINDS, "events": event_list(EVENTS), "until": until, "generated": today,
    }, "all.html")


def zaisei_rows(name):
    path = ROOT / "zaisei" / name
    try:
        with open(path, encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except OSError as e:
        sys.exit(f"{path} を読めない（先に zaisei_extract.py を回す）: {e}")


def build_zaisei():
    render("vue_zaisei_template.html", {
        "pay": pay_payload(zaisei_rows("household_by_income.csv")),
        "spend": spending_payload(zaisei_rows("spending_by_function.csv")),
        "generated": datetime.date.today().isoformat(),
    }, "zaisei.html")


def build_tedori():
    payload = tedori_payload(*(zaisei_rows(f"{name}.csv") for name in
                               ("household_by_income", "burden_ratio", "social_contributions", "consumption_tax", "prices_wages", "household_by_age")))
    payload["generated"] = datetime.date.today().isoformat()
    render("vue_tedori_template.html", payload, "tedori.html")



def build_kyujin():
    render("kyujin_template.html", {}, "kyujin.html")


def build_iryo():
    payload = iryo_payload(zaisei_rows("burden_ratio.csv"), zaisei_rows("simulation_inputs.csv"))
    payload["generated"] = datetime.date.today().isoformat()
    render("vue_iryo_template.html", payload, "iryo.html")


HOUAN_OTHER_LAWS = ("refs", "amendments", "amendments_result", "crosslaw", "crosslaw_result")


def houan_json(name):
    return json.loads((ROOT / "houan" / f"{name}.json").read_text(encoding="utf-8"))


def build_houan():
    lean = [(ROOT / f).read_text(encoding="utf-8") for f in (LEAN_FILE, LEAN_CROSSLAW_FILE)]
    payload = houan_payload(houan_json("findings"), houan_json("counts"), *lean, [houan_json(n) for n in HOUAN_OTHER_LAWS])
    payload["generated"] = datetime.date.today().isoformat()
    render("vue_houan_template.html", payload, "houan.html")


def saifu_file(name):
    path = ROOT / "saifu" / name
    try:
        if path.suffix == ".json":
            return json.loads(path.read_text(encoding="utf-8"))
        with open(path, encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except (OSError, ValueError) as e:
        sys.exit(f"{path} を読めない（先に saifu_llm.py と saifu_ocr.py を回す）: {e}")


def build_saifu():
    year = 2025
    names = (f"groups_{year}.csv", f"pages_{year}.csv", f"llm_{year}.json", f"ocr_{year}.csv", f"checks_{year}.csv")
    details = saifu_file(f"details_{year}.json") if (ROOT / "saifu" / f"details_{year}.json").exists() else []
    payload = saifu_payload(*(saifu_file(n) for n in names), details, saifu_file(f"subsidy_{year}.csv"))
    filled = {"__SAIFU_BODY__": page_body(payload), "__GENERATED__": datetime.date.today().isoformat()}
    render("saifu_template.html", {}, "saifu.html", filled)


def build_sitemap():
    SITE_DIR.mkdir(exist_ok=True)
    (SITE_DIR / "sitemap.xml").write_text(sitemap_xml(), encoding="utf-8")
    print("wrote", SITE_DIR / "sitemap.xml")

if __name__ == "__main__":
    {"index": build_index, "multi": build_multi, "all": build_all, "zaisei": build_zaisei, "tedori": build_tedori,
     "kyujin": build_kyujin, "iryo": build_iryo, "houan": build_houan, "saifu": build_saifu, "sitemap": build_sitemap}[sys.argv[1]]()
