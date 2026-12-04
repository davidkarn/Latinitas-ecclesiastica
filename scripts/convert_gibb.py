"""J. Gibb & W. Montgomery, The Confessions of Augustine (Cambridge Patristic Texts, 1908): Surya OCR output ->
a GrammarFile (src/api/types.ts) of their introduction and commentary, plus where each note goes in the text.

Usage: python3 -I scripts/convert_gibb.py [results.json]
  default input: resources/text/gibb_montgomery/surya.json (Surya `results.json` for gibb_montgomery_1908.pdf,
                 archive.org TheConfessionsOfAugustine)
  needs:         resources/text/works/confessions.json (scripts/build_works.py), to place the notes
  output:        resources/text/gibb_montgomery/commentary.json

Each page of the edition has the Latin text at the top (sections numbered in the margin, "2 II. Et quomodo
inuocabo"), the critical apparatus ("9 nesciens] +te BMPQ edd."), then the commentary: a summary of each chapter
("II. How can he call on God…") and notes keyed by line to the words they explain ("6. inuocabo ... inuocabo]
The reading 'uocabo'…"). The apparatus is left out. A note goes to whichever section on its page (or the one
running on from the page before) has the words before its "]"; the reader marks them.

The commentary becomes one section per chapter of the Confessions, headed by Gibb & Montgomery's summary;
the introduction keeps its own headings.
"""
import html as htmllib
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from convert_grammar import parts_of, plain   # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "resources" / "text" / "gibb_montgomery"
WORK = ROOT / "resources" / "text" / "works" / "confessions.json"

ROMAN_LIST = "I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX XXI XXII XXIII XXIV XXV XXVI " \
             "XXVII XXVIII XXIX XXX XXXI XXXII XXXIII XXXIV XXXV XXXVI XXXVII XXXVIII XXXIX XL XLI XLII XLIII".split()
MISSED = []   # notes not placed, for checking
ROMAN = {r: i for i, r in enumerate(ROMAN_LIST, 1)}
ORDINALS = ["PRIMUS", "SECUNDUS", "TERTIUS", "QUARTUS", "QUINTUS", "SEXTUS", "SEPTIMUS", "OCTAVUS", "NONUS",
            "DECIMUS", "UNDECIMUS", "DUODECIMUS", "TERTIUS DECIMUS"]

# A note: "6. inuocabo ... inuocabo]", "ib. superbis resistis]" (the line number has a dot; the apparatus's doesn't)
NOTE = re.compile(r"^\s*(?:<[^>]+>\s*)*(?:(\d{1,2})\.|ib\.|Title\.)\s+(?:<[^>]+>\s*)*([^\]]{1,160}?)\s*(?:</?[bi]>\s*)*\]")
APPARATUS = re.compile(r"^\s*\d{1,2}\s+\S[^\]]{0,80}\]")
SECTION_START = re.compile(r"^\s*(\d{1,3})\s+(?:([IVXL]+)\.\s+)?(?=\S)")
# Where a second note starts inside a paragraph: after a full stop (and any closing tag), a space or line break,
# then "ib. words]" or "14. words]"
NOTE_INSIDE = re.compile(r"([.)’'\"”](?:</[bi]>)?)(?:\s|<br\s*/?>)+"
                         r"(?=(?:<[^>]+>\s*)*(?:\d{1,2}|ib)\.\s+(?:<[^>]+>\s*)*[^\]<]{1,80}(?:\s*</[bi]>)*\])")
CHAPTER_START = re.compile(r"^\s*([IVXL]+)\.\s+(?=[A-Z])")
SUMMARY = re.compile(r"^\s*([IVXL]+)\.\s+(?!.*\])")


def norm(w):
    w = w.lower().replace("v", "u").replace("j", "i").replace("y", "i")
    return re.sub(r"[^a-z]", "", w)


def load_text():
    """(book, section number) -> (ref 'b.c.s', [normalized words]) from the Confessions text"""
    work = json.loads(WORK.read_text(encoding="utf-8"))
    out = {}
    for u in work["units"]:
        ref = re.sub(r"[a-z]$", "", u["ref"])
        b, c, s = map(int, ref.split("."))
        out.setdefault((b, s), (ref, []))[1].extend(norm(w) for w in u["latin"].split())
    return out


def match_score(lemma, words):
    """How many of the lemma's words occur in order in `words` ('...' in the lemma skips any distance)"""
    want = [norm(w) for w in re.split(r"\s+|\.\.\.|…", lemma) if norm(w)]
    if not want:
        return 0, 0
    best = 0
    for start in range(len(words)):
        if words[start] != want[0]:
            continue
        got, at = 1, start
        for w in want[1:]:
            try:
                at = words.index(w, at + 1, at + 60)
                got += 1
            except ValueError:
                pass
        best = max(best, got)
    if not best:   # the first word may differ (a variant reading): count the rest anywhere
        best = sum(w in set(words) for w in want[1:])
    return best, len(want)


def pages_of(d):
    return d[next(iter(d))]


def text_blocks(page):
    return [b for b in sorted(page["blocks"], key=lambda b: b["reading_order"])
            if b["label"] not in ("PageFooter", "BlankPage", "Picture")]


def header_of(page):
    return " ".join(plain(b["html"]) for b in page["blocks"] if b["label"] == "PageHeader")


def build(pages, text):
    intro, notes, summaries = [], [], {}   # notes: dicts; summaries: (book, chapter) -> html
    intro_notes = []   # the introduction's footnotes, with where they fell among its blocks
    first_of = {}   # (book, chapter) -> its first section
    for ref, _ in text.values():
        b, c, s = map(int, ref.split("."))
        first_of[(b, c)] = min(s, first_of.get((b, c), s))
    book, chapter, section = 0, 0, 0
    started = False   # the Latin text has begun (LIBER PRIMUS)
    in_intro = False
    note = None
    unplaced = 0
    for pi, page in enumerate(pages):
        blocks = text_blocks(page)
        heads = [plain(b["html"]) for b in blocks if b["label"] == "SectionHeader"]
        if any(re.search(r"\bINDEX\b", h) for h in heads) and started and book >= 13:
            break
        if not started and any(re.match(r"^INTRODUCTION", h) for h in heads):
            in_intro = True
        for h in heads:
            m = re.search(r"LIBER\s+([A-Z ]+?)\.?$", h)
            if m and m[1].strip() in ORDINALS:
                book = ORDINALS.index(m[1].strip()) + 1
                started, in_intro = True, False
                section, chapter = 0, 0   # each book numbers its sections afresh
        if in_intro and not started:
            for b in blocks:
                if b["label"] == "PageHeader":
                    continue
                if b["label"] == "SectionHeader":
                    t = plain(b["html"])
                    # not the book's title, nor a running head read as a heading ("… TEXT lxxiii")
                    if not re.match(r"^INTRODUCTION\.?$", t) and not re.search(r"\s[ivxlc]+$", t):
                        intro.append({"type": "h", "html": htmllib.escape(t, quote=False)})
                    continue
                if b["label"] == "Footnote":
                    for _, part in parts_of(b["html"]):
                        if re.match(r"^\s*(?:<sup>)?\d+", part) or not intro_notes:
                            intro_notes.append({"type": "fn", "html": part, "at": len(intro)})
                        else:   # running on from the last page
                            intro_notes[-1]["html"] += " " + part
                    continue
                for kind, part in parts_of(b["html"]):
                    prev = intro[-1] if intro else None
                    if (prev and prev["type"] == "p" and kind == "p"
                            and (re.match(r"^[a-z(]", plain(part)) or not re.search(r"[.:?!”\")]$", plain(prev["html"])))):
                        prev["html"] = (prev["html"][:-1] + part) if prev["html"].endswith("-") else prev["html"] + " " + part
                    else:
                        intro.append({"type": kind, "html": part})
            continue
        if not started:
            continue
        if (m := re.search(r"LIBER\s+([IVX]+)\b", header_of(page))) and ROMAN.get(m[1], book) != book:
            book, section, chapter = ROMAN[m[1]], 0, 0
        # sections whose text is on this page: the one running on from the last page, and any that start here
        on_page = [(book, section)] if section else []
        zone = "text"
        # two notes can share a printed paragraph: "... Cf. de Inc. xvii 5. ib. mundus...erat] Jn i 10."
        pieces = []
        for b in blocks:
            if b["label"] in ("PageHeader", "SectionHeader"):
                continue
            for part in NOTE_INSIDE.sub("\\1\x00", b["html"]).split("\x00"):
                if part.strip():
                    pieces.append(part if part.lstrip().startswith("<p") else f"<p>{part}</p>")
        for h in pieces:
            p = plain(h)
            if re.fullmatch(r"\d{1,3}", p):
                continue   # a line number
            if zone == "text":
                if NOTE.match(h) or NOTE.match(p) or APPARATUS.match(p) or (SUMMARY.match(p) and "<i>" in h and "]" not in p):
                    zone = "notes"
                else:
                    if (m := CHAPTER_START.match(p)) and m[1] in ROMAN and (book, ROMAN[m[1]]) in first_of:
                        # a chapter printed without its section number (the first of a book): its first section
                        chapter = ROMAN[m[1]]
                        n = first_of[(book, chapter)]
                        if n > section:
                            section = n
                            on_page.append((book, section))
                    elif m := SECTION_START.match(p):
                        n = int(m[1])
                        if (book, n) in text and n > section:
                            section = n
                            on_page.append((book, section))
                            if m[2] and m[2] in ROMAN:
                                chapter = ROMAN[m[2]]
                    continue
            # the commentary
            if APPARATUS.match(p) and not NOTE.match(p):
                note = None
                continue
            if (m := SUMMARY.match(p)) and m[1] in ROMAN and not NOTE.match(p):
                summaries.setdefault((book, ROMAN[m[1]]), re.sub(r"^\s*(?:<[^>]+>\s*)*[IVXL]+\.\s*", "", h_inner(h)))
                note = None
                continue
            m = NOTE.match(h) or NOTE.match(p)
            if m:
                lemma = re.sub(r"\s+etc\.?$", "", plain(m[2]).strip(" .,")).strip()
                body = h_inner(h)
                body = re.sub(r"^.*?\](?:\s*</[bi]>)*", "", body, count=1).strip()
                note = {"book": book, "near": max(section, 1), "lemma": lemma, "html": body,
                        "title": p.startswith("Title")}
                notes.append(note)
            elif note is not None:
                note["html"] += " " + h_inner(h)
    # place the notes
    placed = []
    for nt in notes:
        if nt["title"]:
            continue
        # The section count read off the page can lag (a section often starts mid-paragraph, "conputrui 2 II. Et
        # quid erat"), so look a few sections either side and take the nearest with most of the words
        # Further off, only a section with all of a lemma of two words or more will do
        best, best_rank, need = None, None, 1
        for s in range(1, 200):
            key = (nt["book"], s)
            if key not in text:
                continue
            near = nt["near"] - 3 <= s <= nt["near"] + 7
            got, n = match_score(nt["lemma"], text[key][1])
            need = max(1, -(-n * 6 // 10)) if near else max(2, n)
            if got < need:
                continue
            rank = (got, -abs(s - nt["near"] - 1))   # most words, then nearest (just after the count is likeliest)
            if best_rank is None or rank > best_rank:
                best, best_rank = key, rank
        if best is None:
            unplaced += 1
            MISSED.append(nt)
            continue
        ref = text[best][0]
        b, c, s = map(int, ref.split("."))
        placed.append({**nt, "ref": ref, "chapter_no": c})
    return (intro, intro_notes), placed, summaries, len(notes), unplaced


def h_inner(h):
    """A block's HTML without its outer <p>, sanitized"""
    return " ".join(part for _, part in parts_of(h))


def balance(h):
    """Drop closing tags with no opening one (left by cutting the lemma off) and close any left open"""
    out, open_ = [], []
    for tok in re.split(r"(</?(?:b|i|sup)>)", h):
        m = re.fullmatch(r"<(/?)(b|i|sup)>", tok)
        if not m:
            out.append(tok)
        elif not m[1]:
            open_.append(m[2]); out.append(tok)
        elif m[2] in open_:
            while open_:
                t = open_.pop(); out.append(f"</{t}>")
                if t == m[2]:
                    break
    out += [f"</{t}>" for t in reversed(open_)]
    return "".join(out).strip()


def roman(n):
    return ROMAN_LIST[n - 1]


def main():
    src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else OUT_DIR / "surya.json"
    pages = pages_of(json.loads(src.read_text(encoding="utf-8")))
    text = load_text()
    (intro, intro_notes), notes, summaries, total, unplaced = build(pages, text)

    # The introduction: eight untitled parts (I.-VIII.), the table of dates and the history of the text
    chapters, sections, citations = [{"id": "intro", "title": "Introduction"}], [], []
    starts = [i for i, b in enumerate(intro) if b["type"] == "h"] or [0]
    if starts[0] != 0:
        starts.insert(0, 0)
    for k, a in enumerate(starts):
        z = starts[k + 1] if k + 1 < len(starts) else len(intro)
        head = plain(intro[a]["html"]) if intro[a]["type"] == "h" else ""
        title = (f"Introduction {head.rstrip('.')}" if re.fullmatch(r"[IVX]+\.?", head)
                 else head.rstrip(".").title().replace(" Of ", " of ").replace(" The ", " the ") or "Introduction")
        sections.append({"n": len(sections) + 1, "chapter": "intro", "topic": title, "heading": title, "depth": 1,
                         "blocks": [b for b in intro[a:z] if b["type"] != "h"],
                         "footnotes": [f["html"] for f in intro_notes if a <= f["at"] < z]})
    by_chapter = {}
    for nt in notes:
        by_chapter.setdefault((nt["book"], nt["chapter_no"]), []).append(nt)
    for b in range(1, 14):
        chapters.append({"id": roman(b), "title": f"Book {roman(b)}"})
        for c in sorted({c for bb, c in by_chapter if bb == b} | {c for bb, c in summaries if bb == b}):
            n = len(sections) + 1
            summary = summaries.get((b, c), "")
            blocks = [{"type": "p", "html": f"<b>{htmllib.escape(nt['ref'].rsplit('.', 1)[1])} "
                                            f"<i>{htmllib.escape(nt['lemma'])}</i>]</b> {balance(nt['html'])}"}
                      for nt in by_chapter.get((b, c), [])]
            sections.append({"n": n, "chapter": roman(b), "topic": f"Book {roman(b)}, chapter {roman(c)}",
                             "heading": f"{roman(c)}. {plain(summary)}" if summary else f"{roman(c)}.", "depth": 1,
                             "blocks": blocks, "footnotes": []})
            for nt in by_chapter.get((b, c), []):
                citations.append({"text": "confessions", "chapter": b, "ref": nt["ref"], "section": n,
                                  "clause": plain(balance(nt["html"])), "quotes": [nt["lemma"].replace("...", " ... ")],
                                  "lead": "", "in": "text"})
    for c in chapters:
        ns = [s["n"] for s in sections if s["chapter"] == c["id"]]
        c["sections"] = [min(ns), max(ns)] if ns else [0, 0]
    chapters = [c for c in chapters if c["sections"] != [0, 0]]
    out = {
        "id": "gibb",
        "title": "The Confessions of Augustine, edited by John Gibb and William Montgomery",
        "authors": ["John Gibb", "William Montgomery"],
        "published": "Cambridge, 1908 (Cambridge Patristic Texts)",
        "license": "Public domain",
        "source": "OCR of a scan of the 1908 edition (Surya); archive.org TheConfessionsOfAugustine",
        "note": "Text from an OCR scan of the 1908 edition: the introduction, and the commentary arranged by chapter "
                "of the Confessions under the editors' summary of each. Each note is headed by the section it is on and "
                "the words it explains. Their Latin text and critical apparatus are left out; Greek may be garbled.",
        "numbered": False,
        "chapters": chapters,
        "sections": sections,
        "conclusion": {"blocks": [], "footnotes": []},
        "citations": citations,
    }
    (OUT_DIR / "commentary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(sections)} sections ({len(intro)} introduction blocks, {len(intro_notes)} footnotes), {total} notes, {len(citations)} placed, "
          f"{unplaced} not placed, {len(summaries)} chapter summaries")


if __name__ == "__main__":
    main()
