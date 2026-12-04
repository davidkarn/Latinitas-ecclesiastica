"""M. R. Arts, The Syntax of the Confessions of Saint Augustine (Catholic University of America Patristic Studies
14, Washington, 1927): Surya OCR output -> a GrammarFile (src/api/types.ts) plus its citations of the Confessions.

Usage: python3 -I scripts/convert_arts.py [results.json]
  default input: resources/text/arts/surya.json (Surya `results.json` for arts_1927.pdf, archive.org
                 syntaxofconfessi00arts)
  needs:         resources/text/works/confessions.json (scripts/build_works.py), to place citations
  output:        resources/text/arts/grammar.json

Arts's sections are headed, not numbered ("III. Case. D. Genitive Case. 1. Genitive with Nouns. a. Genitive of
Quality or Description"); each heading starts a section, numbered here in order. His examples are quoted with
the words that show the construction in italics and cited by book and chapter, "fonte <i>lactis</i>, Conf. 1, 7".
Each citation is placed in the section of the chapter (1.7.11) whose Latin has most of the example's words; the
italic words are what the note marks in the reader.
"""
import html as htmllib
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from convert_grammar import parts_of, plain   # noqa: E402  (the same sanitizing as Plater & White)

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "resources" / "text" / "arts"
WORK = ROOT / "resources" / "text" / "works" / "confessions.json"

ROMAN = {r: i for i, r in enumerate("I II III IV V VI VII VIII IX X".split(), 1)}
# Pages (0-based, in the PDF) of the parts kept: the Introduction, Chapters I-IX, the Summary
INTRO, BODY, SUMMARY, INDEX = 16, 20, 139, 148

# ---------- reading the pages ----------
def blocks(pages):
    """(page, label, html) of every block worth keeping, in reading order"""
    for i, p in enumerate(pages):
        if i < INTRO or i >= INDEX:
            continue
        for b in sorted(p["blocks"], key=lambda b: b["reading_order"]):
            if b["label"] in ("PageHeader", "PageFooter", "BlankPage", "Picture"):
                continue
            yield i, b["label"], b["html"]


def heading_text(h):
    return re.sub(r"\s+", " ", plain(h)).strip()


def rank(title):
    """Depth of a heading by its marker: I. (1), A. (2), 1. (3), a. (4); None for a plain heading"""
    if re.match(r"^[IVX]+\.\s", title):
        return 1
    if re.match(r"^[A-H]\.\s", title):
        return 2
    if re.match(r"^\d+\.\s", title):
        return 3
    if re.match(r"^[a-h]\.\s", title):
        return 4
    return None


def tidy_title(t):
    t = re.sub(r"^(?:[IVX]+|[A-Ha-h]|\d+)\.\s*", "", t).rstrip(". ")
    t = re.sub(r"\d+$", "", t).strip()   # a footnote number on the heading
    if t.isupper():
        small = {"of", "and", "the", "with", "for", "in"}
        t = " ".join(w.lower() if k and w.lower() in small else w.capitalize() for k, w in enumerate(t.split()))
    return t


def joins(prev, nxt):
    """A paragraph running on from the previous page"""
    return bool(prev) and (re.match(r"^\s*[a-z(]", plain(nxt)) is not None or plain(prev).endswith("-")
                           or not re.search(r"[.:?!”\")]\s*$", plain(prev)))


def build(pages):
    chapters, sections, conclusion = [], [], {"blocks": [], "footnotes": []}
    footnotes = {}          # number -> html
    cur = None              # the section being filled
    stack = []              # (rank, title) of the headings above
    chapter = None
    pending_chapter = False
    last_kind = None
    last_fn = None
    in_summary = False

    def new_section(topic_path, heading=None, depth=0):
        nonlocal cur
        cur = {"n": len(sections) + 1, "chapter": chapter["id"], "topic": topic_path,
               **({"heading": heading, "depth": depth} if heading else {}), "blocks": [], "footnotes": []}
        sections.append(cur)

    def topic():
        titles = [t for _, t in stack]
        tail = titles[-2:]
        return " › ".join([chapter["title"], *tail]) if tail else chapter["title"]

    for page, label, h in blocks(pages):
        if page >= SUMMARY and not in_summary:
            in_summary = True
            cur = None
        if label == "Footnote":
            for kind, part in parts_of(h):
                m = re.match(r"^\s*<sup>(\d+)</sup>\s*(.*)$", part)
                if m:
                    last_fn = int(m[1])
                    footnotes[last_fn] = m[2]
                elif last_fn is not None:   # a footnote running on from the previous page
                    footnotes[last_fn] += " " + part
            continue
        if label == "SectionHeader":
            t = heading_text(h)
            if in_summary or page < BODY:
                target = conclusion if in_summary else None
                if page < BODY and cur is None:
                    chapter = {"id": "intro", "title": "Introduction"}
                    chapters.append(chapter)
                    new_section("Introduction")
                    continue
                if target is not None and not re.match(r"^SUMMARY", t):
                    target["blocks"].append({"type": "h", "html": htmllib.escape(tidy_title(t), quote=False)})
                continue
            if m := re.match(r"^CHAPTER ([IVX]+)\.?$", t):
                chapter = {"id": m[1], "title": ""}
                chapters.append(chapter)
                pending_chapter, stack = True, []
                continue
            if pending_chapter:
                chapter["title"] = tidy_title(t)
                pending_chapter = False
                new_section(chapter["title"])
                continue
            r = rank(t)
            if r is None:   # "Examples of universus for totus:" heads a list inside a section
                cur["blocks"].append({"type": "h", "html": htmllib.escape(t, quote=False)})
                last_kind = "h"
                continue
            while stack and stack[-1][0] >= r:
                stack.pop()
            stack.append((r, tidy_title(t)))
            # the heading as printed, marker and all ("D. Genitive Case."), at its depth among the others
            marker = re.match(r"^((?:[IVX]+|[A-Ha-h]|\d+)\.)", t)[1]
            new_section(topic(), heading=f"{marker} {tidy_title(t)}.", depth=len(stack))
            last_kind = "h"
            continue
        # body text
        target = conclusion if in_summary else cur
        if target is None:
            continue
        kind = {"Table": "table", "TableOfContents": "table", "ListGroup": "p"}.get(label, "p")
        if kind == "table":
            target["blocks"].append({"type": "table", "html": re.sub(r"</?(?!/?(?:table|thead|tbody|tr|td|th|i|b|sup|br)\b)[^>]*>", "", h)})
            last_kind = "table"
            continue
        for k, part in parts_of(h):
            if k == "h":
                target["blocks"].append({"type": "h", "html": part})
                last_kind = "h"
                continue
            prev = target["blocks"][-1] if target["blocks"] else None
            if prev and prev["type"] == "p" and last_kind == "p" and joins(prev["html"], part):
                if prev["html"].rstrip().endswith("-"):
                    prev["html"] = prev["html"].rstrip()[:-1] + part.lstrip()
                else:
                    prev["html"] += " " + part
            else:
                target["blocks"].append({"type": "p", "html": part})
            last_kind = "p"

    # footnotes go to the section that refers to them
    placed = set()
    for s in [*sections, conclusion]:
        text = " ".join(b["html"] for b in s["blocks"])
        for n in map(int, re.findall(r"<sup>(\d+)</sup>", text)):
            if n in footnotes and n not in placed:
                s["footnotes"].append(f"<sup>{n}</sup> {footnotes[n]}")
                placed.add(n)
    for c in chapters:
        ns = [s["n"] for s in sections if s["chapter"] == c["id"]]
        c["sections"] = [min(ns), max(ns)]
    return chapters, sections, conclusion, len(footnotes) - len(placed)


# ---------- citations ----------
CITE = re.compile(r"(?:\bCf\.\s*)?\bConf\.?\s*(\d{1,2})\s*[,.]\s*(\d{1,2})((?:\s*[;,]\s*\(?\s*\d{1,2}\s*,\s*\d{1,2}\s*\)?)*)")
MORE = re.compile(r"\(?\s*(\d{1,2})\s*,\s*(\d{1,2})\s*\)?")
ENGLISH = re.compile(r"\b(the|of|is|are|following|thus|with|as|used|found|which|in the|for|this|e\.\s*g)\b")


def norm(w):
    w = w.lower().replace("v", "u").replace("j", "i").replace("y", "i")
    return re.sub(r"[^a-z]", "", w)


def marked(h):
    """Plain text of a paragraph with italics marked \x01…\x02 and line breaks as \n"""
    t = re.sub(r"<br\s*/?>", "\n", h)
    t = re.sub(r"<i>", "\x01", t)
    t = re.sub(r"</i>", "\x02", t)
    t = re.sub(r"<sup>\d+</sup>", " ", t)
    return htmllib.unescape(re.sub(r"<[^>]+>", "", t))


def example_before(t, start, floor):
    """The example a citation at `start` closes: back to the last citation, line break, or an English lead-in
    ending in ':' ("in the following passage:")"""
    seg = t[floor:start]
    cut = max(seg.rfind("\n"), 0)
    for m in re.finditer(r":", seg):
        if m.start() > cut and ENGLISH.search(seg[cut:m.start()]):
            cut = m.end()
    seg = seg[cut:]
    seg = re.sub(r"^[\s.;,)]*(?:e\.\s*g\.|thus,|so|cf\.|compare)?[\s,:]*", "", seg, flags=re.I)
    return seg.strip(" ,;")


def explanation(section, block_index, t_before):
    """What Arts says about the construction an example shows: his words just before it in the same paragraph
    when there are enough, else the nearest earlier paragraph without citations, else the section's first"""
    lead = re.sub(r"\s+", " ", t_before.replace("\x01", "").replace("\x02", "")).strip()
    if ":" in lead:   # "The following are late examples …: et tamen pulchrum": stop before the example
        lead = lead[:lead.rfind(":") + 1]
    if len(lead) > 80 and ENGLISH.search(lead):
        return lead
    for b in reversed(section["blocks"][:block_index]):
        if b["type"] == "h":   # "Examples of tamquam with a participle:" heads the list the example is in
            return plain(b["html"])
        if b["type"] == "p" and not CITE.search(plain(b["html"])):
            return plain(b["html"])
    first = next((b for b in section["blocks"] if b["type"] == "p"), None)
    return plain(first["html"]) if first else ""


def load_sections():
    """'b.c' -> [(ref 'b.c.s', set of normalized words, [words in order])] from the Confessions text"""
    work = json.loads(WORK.read_text(encoding="utf-8"))
    by = {}
    for u in work["units"]:
        ref = re.sub(r"[a-z]$", "", u["ref"])
        b, c, s = ref.split(".")
        words = [norm(w) for w in u["latin"].split()]
        lst = by.setdefault(f"{b}.{c}", [])
        if lst and lst[-1][0] == ref:
            lst[-1][2].extend(words)
            lst[-1][1].update(words)
        else:
            lst.append((ref, set(words), words))
    return by


def place(chapter_sections, context, italics):
    """The section of the chapter with most of the example's words (italic words count double); None if no
    section has enough of them"""
    words = [w for w in map(norm, context.split()) if len(w) >= 3]
    ital = [w for w in map(norm, " ".join(italics).split()) if len(w) >= 2]
    if len(chapter_sections) == 1:
        return chapter_sections[0][0]
    best, best_score = None, 0
    for ref, wordset, _ in chapter_sections:
        score = sum(w in wordset for w in words) + 2 * sum(w in wordset for w in ital)
        if score > best_score:
            best, best_score = ref, score
    need = min(3, len(words) + 2 * len(ital))
    return best if best_score >= max(need, 1) else None


def citations(sections, conf):
    out, unplaced, total = [], 0, 0
    for s in sections:
        for bi, b in enumerate(s["blocks"]):
            if b["type"] not in ("p", "table"):
                continue
            t = marked(b["html"])
            floor = 0
            first_cite = None
            for m in CITE.finditer(t):
                if first_cite is None:
                    first_cite = m.start()
                example = example_before(t, m.start(), floor)
                italics = [x.strip(" ,.;:") for x in re.findall(r"\x01(.*?)\x02", example) if x.strip(" ,.;:")]
                context = example.replace("\x01", "").replace("\x02", "")
                lead = explanation(s, bi, t[:first_cite])
                refs = [(int(m[1]), int(m[2]))] + [(int(a), int(c)) for a, c in MORE.findall(m[3] or "")]
                for book, cap in refs:
                    total += 1
                    chs = conf.get(f"{book}.{cap}")
                    ref = chs and place(chs, context, italics)
                    if not ref:
                        unplaced += 1
                        continue
                    out.append({"text": "confessions", "chapter": book, "ref": ref, "section": s["n"],
                                "clause": lead, "quotes": italics or ([context] if context else []),
                                "lead": "", "in": "text"})
                floor = m.end()
    return out, total, unplaced


def main():
    src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else OUT_DIR / "surya.json"
    d = json.loads(src.read_text(encoding="utf-8"))
    pages = d[next(iter(d))]
    chapters, sections, conclusion, orphans = build(pages)
    cites, total, unplaced = citations(sections, load_sections())
    out = {
        "id": "arts",
        "title": "The Syntax of the Confessions of Saint Augustine",
        "authors": ["Mary Raphael Arts"],
        "published": "Washington, 1927 (Catholic University of America Patristic Studies 14)",
        "license": "Public domain in the US (published 1927)",
        "source": "OCR of a scan of the 1927 edition (Surya); archive.org syntaxofconfessi00arts",
        "note": "Text from an OCR scan of the 1927 dissertation. Arts cites the Confessions by book and chapter "
                "(Conf. 1, 7); the reader shows each example at the section of the chapter that has its words. "
                "The page references in the original are omitted.",
        "numbered": False,
        "chapters": [{"id": c["id"], "title": c["title"], "sections": c["sections"]} for c in chapters],
        "sections": sections,
        "conclusion": conclusion,
        "citations": cites,
    }
    (OUT_DIR / "grammar.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(chapters)} chapters, {len(sections)} sections, {orphans} footnotes unreferenced; "
          f"{total} citations, {len(cites)} placed in a section, {unplaced} not placed")


if __name__ == "__main__":
    main()
