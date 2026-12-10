"""法案の形式化ページに埋める JSON を、findings.json・counts.json・Lean のソースから組み立てる（純粋関数）。"""
import re

LEAN_FILE = "lean/Houan/Findings.lean"
SOURCE_BASE = "https://github.com/isamu/sori/blob/main/"
THEOREM_LINE = re.compile(r"^theorem (\w+)", re.MULTILINE)


def theorem_lines(lean_source):
    return {m.group(1): lean_source.count("\n", 0, m.start()) + 1 for m in THEOREM_LINE.finditer(lean_source)}


def theorem_links(names, lines):
    missing = [n for n in names if n not in lines]
    if missing:
        raise ValueError(f"{LEAN_FILE} にない定理: {missing}")
    return [{"name": n, "url": f"{SOURCE_BASE}{LEAN_FILE}#L{lines[n]}"} for n in names]


def kind_counts(kinds, findings):
    return [{**k, "count": sum(1 for f in findings if f["kind"] == k["id"])} for k in kinds]


def delegation_rows(articles):
    return [{"article": a["article"], **a["delegations"]} for a in articles if a["delegations"]]


def houan_payload(findings_doc, counts, lean_source):
    lines = theorem_lines(lean_source)
    findings = [{**f, "theorems": theorem_links(f["theorems"], lines)} for f in findings_doc["findings"]]
    return {"bill": findings_doc["bill"], "kinds": kind_counts(findings_doc["kinds"], findings), "findings": findings,
            "delegations": counts["delegations"], "delegation_rows": delegation_rows(counts["articles"]),
            "evaluative": counts["evaluative"], "priority": counts["priority"],
            "theorem_count": len(lines), "lean_url": SOURCE_BASE + "lean/"}
