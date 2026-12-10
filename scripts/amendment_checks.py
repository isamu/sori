"""附則が他の法律を書き換える前提（書き換える文言・号・表の項が、施行日にその法律にあるか）を確かめる（純粋関数）。"""
import re
import xml.etree.ElementTree as ET

ROW_LABEL = re.compile(r"^([一二三四五六七八九十百千]+(?:の[一二三四五六七八九十百千]+)*)")


def revision_at(revisions, date, same_day):
    """date の時点で効いている版。same_day が真なら、その日に施行される他の改正も入った版を選ぶ。

    revisions は e-Gov の law_revisions の並び（新しい順）。施行日のない版（未施行の予定が決まっていないもの）は飛ばす。
    """
    def in_force(r):
        when = r.get("amendment_enforcement_date") or ""
        return bool(when) and (when <= date if same_day else when < date)
    found = next((r for r in revisions if in_force(r)), None)
    if found is None:
        raise ValueError(f"{date} より前の版がない")
    return found["law_revision_id"]


def same_day_revisions(revisions, date):
    """date に施行される改正の版を全部。同じ日の改正どうしの順番は e-Gov の並びに頼らず、どれでも確かめる。"""
    return [r["law_revision_id"] for r in revisions if r.get("amendment_enforcement_date") == date]


def later_revisions(revisions, date):
    """date より後に施行が決まっている版（この法案を知らずに作られた、すでに成立した改正）。"""
    return [r["law_revision_id"] for r in revisions if (r.get("amendment_enforcement_date") or "") > date]


def squeeze(text):
    return re.sub(r"\s+", "", text)


def main_provision(root):
    found = root.find(".//MainProvision")
    if found is None:
        raise ValueError("MainProvision がない XML")
    return found


def article(root, num):
    found = next((a for a in main_provision(root).iter("Article") if a.get("Num") == num), None)
    if found is None:
        raise ValueError(f"第{num}条がない")
    return found


def paragraph_text(root, article_num, paragraph_num):
    art = article(root, article_num)
    if paragraph_num is None:
        return squeeze("".join(art.itertext()))
    para = next((p for p in art.iter("Paragraph") if p.get("Num") == paragraph_num), None)
    if para is None:
        raise ValueError(f"第{article_num}条第{paragraph_num}項がない")
    return squeeze("".join(para.itertext()))


def table_title_matches(title, wanted):
    """「別表」は「別表第二」などと区別する。題名の後ろの（第九条関係）は無視する。"""
    head = squeeze(title).split("（")[0]
    return head == wanted


def row_labels(root, table):
    tables = [t for t in root.iter("AppdxTable") if table_title_matches(t.findtext("AppdxTableTitle") or "", table)]
    if len(tables) != 1:
        raise ValueError(f"{table} が一つに決まらない（{len(tables)} 個）")
    labels = []
    for row in tables[0].iter("TableRow"):
        first = squeeze("".join(row[0].itertext())) if len(row) else ""
        match = ROW_LABEL.match(first)
        if match:
            labels.append(match.group(1))
    return labels


def check_phrase(root, check):
    text = paragraph_text(root, check["article"], check.get("paragraph"))
    counts = {p: text.count(p) for p in check["phrases"]}
    return all(n == 1 for n in counts.values()), {"counts": counts}


def check_last_item(root, check):
    items = [i.get("Num") for i in article(root, check["article"]).iter("Item")]
    last = items[-1] if items else None
    return last == check["expect_last"], {"last_item": last}


def check_table_rows(root, check):
    labels = set(row_labels(root, check["table"]))
    missing = [p for p in check["present"] if p not in labels]
    unexpected = [a for a in check["absent"] if a in labels]
    return not missing and not unexpected, {"missing": missing, "unexpected": unexpected}


CHECKS = {"phrase": check_phrase, "last_item": check_last_item, "table_rows": check_table_rows}


def run_check(check, xml_text):
    try:
        ok, detail = CHECKS[check["kind"]](ET.fromstring(xml_text), check)
    except ValueError as err:
        return {"ok": False, "error": str(err)}
    return {"ok": ok, **detail}
