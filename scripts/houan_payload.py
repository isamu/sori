"""法案の形式化ページに埋める JSON を、findings.json・counts.json・Lean のソースから組み立てる（純粋関数）。"""
import re
from law_refs import WHOLE_LAW

LEAN_FILE = "lean/Houan/Findings.lean"
LEAN_CROSSLAW_FILE = "lean/Houan/CrossLaw.lean"
SOURCE_BASE = "https://github.com/isamu/sori/blob/main/"
THEOREM_LINE = re.compile(r"^theorem (\w+)", re.MULTILINE)


def theorem_lines(lean_source, file=LEAN_FILE):
    return {m.group(1): (file, lean_source.count("\n", 0, m.start()) + 1) for m in THEOREM_LINE.finditer(lean_source)}


def theorem_links(names, lines):
    missing = [n for n in names if n not in lines]
    if missing:
        raise ValueError(f"Lean のソースにない定理: {missing}")
    return [{"name": n, "url": f"{SOURCE_BASE}{lines[n][0]}#L{lines[n][1]}"} for n in names]


def kind_counts(kinds, findings):
    return [{**k, "count": sum(1 for f in findings if f["kind"] == k["id"])} for k in kinds]


def delegation_rows(articles):
    return [{"article": a["article"], **a["delegations"]} for a in articles if a["delegations"]]


def amendment_rows(checks, results):
    """書き換えごとに、確かめた版のうち本文を取れたものがすべて通ったか（ok）と、いまの版の結果を並べる。"""
    by_id = {r["id"]: r for r in results}
    rows = []
    for check in checks:
        versions = by_id[check["id"]]["versions"]
        judged = {name: v["ok"] for name, v in versions.items() if v["ok"] is not None and name != "いまの版"}
        unavailable = sum(1 for v in versions.values() if v["ok"] is None)
        rows.append({**{k: check[k] for k in ("id", "supp", "law", "effective", "purpose")}, "ok": bool(judged) and all(judged.values()),
                     "complete": unavailable == 0, "versions_checked": len(judged), "versions_unavailable": unavailable,
                     "current_ok": versions.get("いまの版", {}).get("ok")})
    return rows


def crosslaw_rows(crosslaw, results):
    by_id = {r["id"]: r for r in results}
    def verified(found):
        return found["bill_quote_found"] and found["law_quote_found"] and found.get("absent_ok") is not False
    return [{**r, "verified": verified(by_id[r["id"]])} for r in crosslaw["relations"]]


def other_laws_payload(refs, amendments, amendment_results, crosslaw, crosslaw_results, lines):
    relations = crosslaw_rows(crosslaw, crosslaw_results["results"])
    return {"refs": refs["refs"], "refs_found": sum(1 for r in refs["refs"] if r["exists"]),
            "refs_whole_law": sum(1 for r in refs["refs"] if r["location"] == WHOLE_LAW),
            "refs_cite_term": sum(1 for r in refs["refs"] if r["term"] is not None),
            "refs_term_found": sum(1 for r in refs["refs"] if r["term"]), "refs_laws": sorted({r["law"] for r in refs["refs"]}),
            "amendments": amendment_rows(amendments["checks"], amendment_results["results"]),
            "amendments_out_of_scope": amendments["out_of_scope"], "amendments_checked": amendment_results["checked"], "amendment_theorems": theorem_links(amendments["theorems"], lines),
            "relation_kinds": kind_counts(crosslaw["kinds"], relations), "relations": relations}


def houan_payload(findings_doc, counts, lean_source, crosslaw_lean_source, other_laws):
    lines = {**theorem_lines(lean_source), **theorem_lines(crosslaw_lean_source, LEAN_CROSSLAW_FILE)}
    findings = [{**f, "theorems": theorem_links(f["theorems"], lines)} for f in findings_doc["findings"]]
    return {"bill": findings_doc["bill"], "kinds": kind_counts(findings_doc["kinds"], findings), "findings": findings,
            "delegations": counts["delegations"], "delegation_rows": delegation_rows(counts["articles"]),
            "evaluative": counts["evaluative"], "priority": counts["priority"],
            "theorem_count": len(lines), "lean_url": SOURCE_BASE + "lean/",
            "other_laws": other_laws_payload(*other_laws, lines)}
