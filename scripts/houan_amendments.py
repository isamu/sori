"""houan/amendments.json の確かめを、施行日の前日の版・当日の版（同じ日に施行される他の改正も入った版）・
後の版（施行日より後に施行される、すでに成立した改正の版）で走らせ、
houan/amendments_result.json に書く。e-Gov の版は raw/egov/ に取る（手元だけ）。

  python3 houan_amendments.py
"""
import datetime, json, time, urllib.error, urllib.request
from amendment_checks import later_revisions, revision_at, run_check, same_day_revisions
from config import ROOT
from egov_fetch import API, EGOV_DIR, LAWS, PAUSE_S, TIMEOUT_S, law_id_of

CHECKS_PATH = ROOT / "houan" / "amendments.json"
RESULT_PATH = ROOT / "houan" / "amendments_result.json"


def get(url, path):
    if not path.exists():
        try:
            with urllib.request.urlopen(url, timeout=TIMEOUT_S) as res:
                path.write_bytes(res.read())
        except urllib.error.HTTPError:
            raise
        except OSError as err:
            raise SystemExit(f"取得に失敗: {url}: {err}")
        time.sleep(PAUSE_S)
    return path.read_text(encoding="utf-8")


def title_of(alias):
    return next(title for title, a in LAWS.items() if alias in (title, a))


def revisions(law_id):
    path = EGOV_DIR / f"revisions-{law_id}-{datetime.date.today().isoformat()}.json"
    return json.loads(get(f"{API}/law_revisions/{law_id}", path))["revisions"]


def revision_xml(revision_id):
    """e-Gov が本文を出していない版（404）は None。"""
    path = EGOV_DIR / f"rev-{revision_id}.xml"
    url = f"{API}/law_data/{revision_id}?response_format=xml&law_full_text_format=xml"
    try:
        return get(url, path)
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None
        raise SystemExit(f"取得に失敗: {url}: {err}")


def check_version(check, revision_id):
    xml_text = revision_xml(revision_id)
    if xml_text is None:
        return {"revision": revision_id, "ok": None, "error": "e-Gov に本文がない版"}
    return {"revision": revision_id, **run_check(check, xml_text)}


def versions(check, revs):
    named = {"前日の版": revision_at(revs, check["effective"], same_day=False)}
    named.update({f"当日の版（{rid}）": rid for rid in same_day_revisions(revs, check["effective"])})
    named.update({f"後の版（{rid}）": rid for rid in later_revisions(revs, check["effective"])})
    if check.get("also_current"):
        named["いまの版"] = next(r["law_revision_id"] for r in revs if r.get("current_revision_status") == "CurrentEnforced")
    return named


def main():
    checks = json.loads(CHECKS_PATH.read_text(encoding="utf-8"))["checks"]
    results = []
    for check in checks:
        law_id = law_id_of(title_of(check["law"]))
        found = {name: check_version(check, rid) for name, rid in versions(check, revisions(law_id)).items()}
        results.append({"id": check["id"], "law_id": law_id, "versions": found})
        print(check["id"], {k: v["ok"] for k, v in found.items()})
    RESULT_PATH.write_text(json.dumps({"checked": datetime.date.today().isoformat(), "results": results}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
