"""法案本文から他の法律の条・項・号への参照を拾い、e-Gov の法令 XML と突き合わせる（純粋関数）。"""
import re
import unicodedata
import xml.etree.ElementTree as ET
from houan_text import kanji_to_int

KANJI_NUM = "一二三四五六七八九十百千"
IROHA = "イロハニホヘトチリヌルヲワカヨタレソツネナラムウヰノオクヤマケフコエテアサキユメミシヱヒモセス"
ARTICLE = rf"第([{KANJI_NUM}]+)条((?:の[{KANJI_NUM}]+)*)"
PARAGRAPH = rf"第([{KANJI_NUM}]+)項"
ITEM = rf"第([{KANJI_NUM}]+)号((?:の[{KANJI_NUM}]+)*)"
SUBITEM1 = rf"([{IROHA}])"
SUBITEM2 = r"\((\d+)\)"
CHAIN = rf"(?:{ARTICLE})?(?:{PARAGRAPH})?(?:{ITEM})?(?:{SUBITEM1}(?![{IROHA}ー]))?(?:{SUBITEM2})?"
APPENDIX = rf"(別表(?:第[{KANJI_NUM}]+(?:の[{KANJI_NUM}]+)*)?)?"
LAW_NUMBER = r"（[^（）]*?(?:明治|大正|昭和|平成|令和)[^（）]*?法律第[^（）]*?号[^（）]*?）"
RELATIVE = ("同法", "同条", "同項")
TERM_MAX_CHARS = 20
WHOLE_LAW = "（条を指さず法律を挙げる）"


def kanji_num(kanji):
    """千・百を含む漢数字（三百十四 など）を整数にする。"""
    total, rest = 0, kanji
    for unit, size in (("千", 1000), ("百", 100)):
        head, sep, tail = rest.partition(unit)
        if sep:
            total += (kanji_to_int(head) if head else 1) * size
            rest = tail
    return total + (kanji_to_int(rest) if rest else 0)


def egov_num(main, branches):
    """第三百十四条の二 → "314_2"（e-Gov の Num 属性の書き方）。"""
    parts = [str(kanji_num(main))] + [str(kanji_num(b)) for b in branches.split("の") if b]
    return "_".join(parts)


def law_pattern(law_names):
    names = sorted(law_names, key=len, reverse=True)
    alternatives = "|".join(re.escape(n) for n in names) + "|" + "|".join(RELATIVE)
    return re.compile(rf"({alternatives})(?:{LAW_NUMBER})?{APPENDIX}{CHAIN}")


def parse_chain(m):
    """マッチの別表・条・項・号・イロハ・(1) を、無いものは None にして返す。"""
    appendix, art, art_br, para, item, item_br, sub1, sub2 = m.group(2, 3, 4, 5, 6, 7, 8, 9)
    return {"appendix": appendix, "article": egov_num(art, art_br or "") if art else None,
            "paragraph": str(kanji_num(para)) if para else None,
            "item": egov_num(item, item_br or "") if item else None,
            "subitem1": sub1, "subitem2": sub2}


def resolve(head, chain, last_law, last_ref):
    """同法は直前に出た他の法律で、同条・同項は直前の他の法律の条・項で補う。補えなければ None。"""
    if head not in RELATIVE:
        return {"law": head, **chain}
    if head == "同法":
        return {"law": last_law, **chain} if last_law else None
    if last_ref is None:
        return None
    if head == "同条":
        return {**chain, "law": last_ref["law"], "article": last_ref["article"]}
    return {**chain, "law": last_ref["law"], "article": last_ref["article"], "paragraph": last_ref["paragraph"]}


def quoted_spans(text):
    return [(m.start(), m.end()) for m in re.finditer(r"「[^」]*」", text)]


def reference_events(text, law_names):
    internal = re.compile(rf"(?<![法条項号]){ARTICLE}|前条|次条|前項|次項")
    events = [(m.start(), "law", m) for m in law_pattern(law_names).finditer(text)]
    events += [(m.start(), "internal", m) for m in internal.finditer(text)]
    return sorted(events, key=lambda e: e[0])


def find_references(text, law_names):
    """他の法律への参照を出てきた順に返す。

    読み替えの「」の中（元の参照の写し）と「同項第三号中」のような読み替えの見出しは数えない。
    この法案自身の条への参照は「同条」「同項」の先を切るが、「同法」の先（直前の法律名）は切らない。
    条を指さずに法律だけを挙げるものは、法律番号を添えた最初の挙げ方（「民法（明治二十九年法律第八十九号）」）を拾う。
    """
    refs, last_law, last_ref = [], None, None
    quotes = quoted_spans(text)
    for _, kind, m in reference_events(text, law_names):
        if kind == "internal":
            last_ref = last_ref if any(r["start"] <= m.start() < r["end"] for r in refs) else None
            continue
        if any(a <= m.start() < b for a, b in quotes) or text.startswith("中", m.end()):
            continue
        chain = parse_chain(m)
        ref = resolve(m.group(1), chain, last_law, last_ref)
        last_law = ref["law"] if ref else last_law
        names_a_provision = any(chain[k] for k in ("appendix", "article", "paragraph", "item"))
        cites_whole_law = m.group(1) not in RELATIVE and re.search(LAW_NUMBER, m.group(0)) is not None
        if ref is None or not (names_a_provision or cites_whole_law):
            continue
        ref.update({"start": m.start(), "end": m.end(), "cited": m.group(0), "following": text[m.end():m.end() + 40]})
        refs.append(ref)
        last_ref = ref
    return refs


def law_root(xml_text):
    root = ET.fromstring(xml_text)
    if root.find(".//MainProvision") is None:
        raise ValueError("MainProvision がない XML")
    return root


def appendix_table(root, appendix):
    """「別表第一」の題名の表。「別表第一の二」や後ろの（第何条関係）とは区別する。"""
    def head(table):
        return re.sub(r"\s+", "", "".join(table.findtext("AppdxTableTitle") or "")).split("（")[0]
    return next((t for t in root.iter("AppdxTable") if head(t) == appendix), None)


def starting_node(root, ref):
    return appendix_table(root, ref["appendix"]) if ref.get("appendix") else root.find(".//MainProvision")


def child_by_num(node, tag, num):
    if node is None or num is None:
        return node
    return next((c for c in node.iter(tag) if c.get("Num") == num), None)


def locate(root, ref):
    """参照が指す要素を返す。指す先が無ければ、どこで途切れたかを返す。"""
    node = starting_node(root, ref)
    if node is None:
        return None, "appendix"
    for tag, key in (("Article", "article"), ("Paragraph", "paragraph"), ("Item", "item")):
        if ref[key] is None and tag == "Paragraph" and ref["item"] is not None and not ref.get("appendix"):
            node = child_by_num(node, "Paragraph", "1")
            continue
        found = child_by_num(node, tag, ref[key])
        if found is None:
            return None, key
        node = found
    for tag, key in (("Subitem1", "subitem1"), ("Subitem2", "subitem2")):
        if ref[key] is None:
            continue
        found = next((c for c in node.iter(tag) if subitem_title(c) == ref[key]), None)
        if found is None:
            return None, key
        node = found
    return node, None


def subitem_title(node):
    title = node.find("./*[1]")
    text = "".join(title.itertext()).strip() if title is not None else ""
    return unicodedata.normalize("NFKC", text).strip("()")


def node_text(node):
    return "".join(node.itertext())


def cited_term(following, provision_text):
    """「〜に規定する○○」の○○のうち、参照先の条文に出てくる最も長いもの。"""
    match = re.match(r"(?:に規定する|の規定による|に掲げる)(.*)", following)
    if not match:
        return None
    words = re.split(r"をい[うい]|[、。（）]", match.group(1))[0]
    candidates = [words[:n] for n in range(min(TERM_MAX_CHARS, len(words)), 1, -1)]
    return next((c for c in candidates if c in provision_text), "")


def check_reference(ref, root):
    node, broken_at = locate(root, ref)
    if node is None:
        return {"exists": False, "broken_at": broken_at, "term": None}
    names_a_provision = any(ref.get(k) for k in ("appendix", "article", "paragraph", "item"))
    term = cited_term(ref["following"], node_text(node)) if names_a_provision else None
    return {"exists": True, "broken_at": None, "term": term}


def revision_of(xml_text):
    root = ET.fromstring(xml_text)
    return {"law_id": root.findtext(".//law_info/law_id"), "revision_id": root.findtext(".//revision_info/law_revision_id"),
            "title": root.findtext(".//revision_info/law_title")}


def location_label(ref):
    """e-Gov の番号を条文の書き方に戻す（"314_2" → 第314条の2）。"""
    def branch(num, unit):
        head, *rest = num.split("_")
        return f"第{head}{unit}" + "".join(f"の{r}" for r in rest)
    parts = [ref.get("appendix") or "", branch(ref["article"], "条") if ref["article"] else "",
             f"第{ref['paragraph']}項" if ref["paragraph"] else "",
             branch(ref["item"], "号") if ref["item"] else "",
             ref["subitem1"] or "", f"({ref['subitem2']})" if ref["subitem2"] else ""]
    return "".join(parts) or WHOLE_LAW
