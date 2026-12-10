"""附則が他の法律を書き換える前提（書き換える文言・号・表の項が、施行日にその法律にあるか）を確かめる（純粋関数）。"""
import re
import xml.etree.ElementTree as ET

ROW_LABEL = re.compile(r"^([一二三四五六七八九十百千]+(?:の[一二三四五六七八九十百千]+)*)")


AMENDING_ARTICLE = re.compile(
    r"^第([一二三四五六七八九十]+)条　[^\n]*?の一部を次のように改正する。\n(.*?)(?=^　（|^第[一二三四五六七八九十]+条　|\Z)", re.M | re.S)
INSTRUCTION = re.compile(r"^　　(?!　)((?:第|別表|附則)[^\n]*(?:改める|加える|削る)。)$", re.M)


def amendment_instructions(supplementary_text, kanji_to_int):
    """附則のうちほかの法律を書き換える条ごとに、改め文（「…を加える。」「…に改める。」の行）を並べる。

    加える中身の行（「三十六　…」）と、加える条の中の改め文（字下げが一段深い）は除く。
    """
    return {f"附則第{kanji_to_int(m.group(1))}条": INSTRUCTION.findall(m.group(2))
            for m in AMENDING_ARTICLE.finditer(supplementary_text)}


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


def original_suppl_provision(root):
    """制定時の附則（改正法の附則は AmendLawNum を持つので除く）。"""
    found = next((s for s in root.iter("SupplProvision") if not s.get("AmendLawNum")), None)
    if found is None:
        raise ValueError("制定時の附則がない XML")
    return found


def provision(root, suppl):
    return original_suppl_provision(root) if suppl else main_provision(root)


def article(root, num, suppl=False):
    found = next((a for a in provision(root, suppl).iter("Article") if a.get("Num") == num), None)
    if found is None:
        raise ValueError(f"{'附則' if suppl else ''}第{num}条がない")
    return found


def paragraph(root, article_num, paragraph_num, suppl=False):
    art = article(root, article_num, suppl)
    if paragraph_num is None:
        return art
    para = next((p for p in art.iter("Paragraph") if p.get("Num") == paragraph_num), None)
    if para is None:
        raise ValueError(f"第{article_num}条第{paragraph_num}項がない")
    return para


def paragraph_text(root, article_num, paragraph_num, suppl=False):
    return squeeze("".join(paragraph(root, article_num, paragraph_num, suppl).itertext()))


def table_title_matches(title, wanted):
    """「別表」は「別表第二」などと区別する。題名の後ろの（第九条関係）は無視する。"""
    head = squeeze(title).split("（")[0]
    return head == wanted


def row_labels(root, table):
    tables = tables_titled(root, table)
    if len(tables) != 1:
        raise ValueError(f"{table} が一つに決まらない（{len(tables)} 個）")
    labels = []
    for row in tables[0].iter("TableRow"):
        first = squeeze("".join(row[0].itertext())) if len(row) else ""
        match = ROW_LABEL.match(first)
        if match:
            labels.append(match.group(1))
    return labels


def tables_titled(root, table):
    return [t for t in root.iter("AppdxTable") if table_title_matches(t.findtext("AppdxTableTitle") or "", table)]


def check_phrase(root, check):
    """phrases がその項にちょうど一つずつ。table があれば、その題名の表がちょうど一つあることも。"""
    text = paragraph_text(root, check["article"], check.get("paragraph"), check.get("suppl", False))
    counts = {p: text.count(p) for p in check["phrases"]}
    detail = {"counts": counts}
    if "table" in check:
        detail["tables_found"] = len(tables_titled(root, check["table"]))
    return all(n == 1 for n in counts.values()) and detail.get("tables_found", 1) == 1, detail


def numbers_in(root, check):
    """check の scope（item なら条・項の中の号、article なら本則の条）の Num を並び順に。"""
    if check["scope"] == "article":
        return [a.get("Num") for a in provision(root, check.get("suppl", False)).iter("Article")]
    return [i.get("Num") for i in paragraph(root, check["article"], check.get("paragraph"), check.get("suppl", False)).findall("Item")]


def check_next_num(root, check):
    """after の次が next（null なら after が最後）。「○の次に一号を加える」「一号を加える」の前提。"""
    nums = numbers_in(root, check)
    if check["after"] not in nums:
        return False, {"after_found": False, "next": None}
    i = nums.index(check["after"])
    following = nums[i + 1] if i + 1 < len(nums) else None
    return following == check["next"], {"after_found": True, "next": following}


def run_position(labels, run):
    """run が labels の中に、この順で途切れずに並んでいる位置。無ければ None。"""
    return next((i for i in range(len(labels) - len(run) + 1) if labels[i:i + len(run)] == run), None)


def check_table_rows(root, check):
    """書き換えが前提にする並び（present がこの順で続き、その次が followed_by、null なら表の終わり）を確かめる。"""
    labels = row_labels(root, check["table"])
    start = run_position(labels, check["present"])
    after = None if start is None or start + len(check["present"]) >= len(labels) else labels[start + len(check["present"])]
    duplicated = sorted({l for l in labels if labels.count(l) > 1})
    unexpected = [a for a in check["absent"] if a in labels]
    ok = start is not None and after == check["followed_by"] and not duplicated and not unexpected
    return ok, {"run_found": start is not None, "followed_by": after, "duplicated": duplicated, "unexpected": unexpected}


CHECKS = {"phrase": check_phrase, "next_num": check_next_num, "table_rows": check_table_rows}


def run_check(check, xml_text):
    try:
        ok, detail = CHECKS[check["kind"]](ET.fromstring(xml_text), check)
    except ValueError as err:
        return {"ok": False, "error": str(err)}
    return {"ok": ok, **detail}
