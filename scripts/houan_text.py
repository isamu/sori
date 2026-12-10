"""法案本文の切り出しと、委任・評価語の数え上げ（純粋関数）。"""
import html
import re

DELEGATION_KINDS = ("政令", "内閣府令", "総務省令", "命令")
PRIORITY_TERMS = ("にかかわらず", "この限りでない")
EVALUATIVE_TERMS = ("正当な理由", "やむを得ない理由", "必要があると認める", "明らかであると認める", "不正の手段", "速やかに")
ARTICLE_HEAD = re.compile(r"^第([一二三四五六七八九十]+)条")
KANJI_DIGITS = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def html_to_text(page_html):
    text = re.sub(r"<[^>]*>", "", page_html, flags=re.DOTALL)
    return "\n".join(line.rstrip() for line in html.unescape(text).splitlines() if line.strip())


def kanji_to_int(kanji):
    tens, _, ones = kanji.rpartition("十")
    head = (KANJI_DIGITS.get(tens, 1) * 10) if "十" in kanji else 0
    return head + KANJI_DIGITS.get(ones, 0)


def chapter_lines(text, start_heading, end_heading):
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip().startswith(start_heading)]
    ends = [i for i, line in enumerate(lines) if line.strip().startswith(end_heading)]
    if not starts or not ends:
        raise ValueError(f"見出しが見つからない: {start_heading} / {end_heading}")
    body_start = starts[-1]
    return lines[body_start + 1:min(i for i in ends if i > body_start)]


def split_articles(lines):
    articles = []
    for line in lines:
        head = ARTICLE_HEAD.match(line)
        if head:
            articles.append({"article": kanji_to_int(head.group(1)), "text": line})
        elif articles and not line.lstrip().startswith("（") and not line.lstrip().startswith("第"):
            articles[-1]["text"] += "\n" + line
    return articles


QUOTED = re.compile(r"「[^」]*」")
BACK_REFERENCE = re.compile(r"([号項]の(当該年度の)?|当該)$")


def new_delegations(text, kind):
    """新しく委ねる言い回しだけを数える。読み替えで引用した「」の中、「〇項の（当該年度の）政令で定める」「当該政令で定める」のような指し直し、
    「政令で定めるに当たり」は数えない。"""
    unquoted = QUOTED.sub("", text)
    other_ordinance = "(?<![府省])" if kind == "命令" else ""
    hits = re.finditer(f"{other_ordinance}{kind}で定める(?!に当たり)", unquoted)
    return sum(1 for m in hits if not BACK_REFERENCE.search(unquoted[max(0, m.start() - 8):m.start()]))


def term_counts(text, terms):
    return {t: text.count(t) for t in terms if t in text}


def count_terms(articles):
    rows = []
    for a in articles:
        delegations = {k: new_delegations(a["text"], k) for k in DELEGATION_KINDS}
        rows.append({"article": a["article"], "delegations": {k: v for k, v in delegations.items() if v},
                     "evaluative": term_counts(a["text"], EVALUATIVE_TERMS),
                     "priority": term_counts(QUOTED.sub("", a["text"]), PRIORITY_TERMS)})
    return rows


def totals(rows, key):
    summed = {}
    for row in rows:
        for name, n in row[key].items():
            summed[name] = summed.get(name, 0) + n
    return summed
