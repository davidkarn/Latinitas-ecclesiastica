"""Parallel Latin/English texts of the non-biblical works Bedwere read for LibriVox, as units the aligner and
the API use: resources/text/works/{consolation,confessions}.json.

  Boethius, De Consolatione Philosophiae: the Loeb edition (1918; Project Gutenberg #13316, via archive.org
    item thetheologicaltr13316gut), which prints Rand's Latin facing "I.T."'s 1609 English as revised by
    H. F. Stewart. Chapter = Liber, one unit per Latin paragraph of a prosa and one per metrum (a whole poem).
    Where a prosa's Latin and English paragraph counts differ, English paragraphs go with the Latin paragraph
    at the same relative position.
  Augustine, Confessiones: Latin from The Latin Library (augustine/conf1-13.shtml), English from
    J. G. Pilkington's translation in Schaff's Nicene and Post-Nicene Fathers I.1 (1886; CCEL npnf101.xml).
    Chapter = Liber, one unit per section, numbered within the book as in both texts (1.1.1, 1.2.2, ...).

Usage: python3 -I scripts/build_works.py
"""
import html, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEXT = ROOT / "resources" / "text"
OUT = TEXT / "works"
ROMAN = {r: i for i, r in enumerate(
    "I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX".split(), 1)}


def roman(n):
    out = ""
    for v, r in ((50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= v:
            out, n = out + r, n - v
    return out


# ---------- splitting long prose ----------
# Bedwere reads about 95 words a minute. Units longer than MAX_WORDS are cut at sentence ends into chunks of
# about TARGET_WORDS, so no clip runs much past two minutes.
MAX_WORDS, TARGET_WORDS, MIN_WORDS = 200, 120, 50
SHORT_PARAGRAPH = 15   # Loeb paragraphs shorter than this (a line of Greek) join the next
SENTENCE_END = re.compile(r"(?<=[.?!])[\"'”’)\]]*\s+")
CLAUSE_END = re.compile(r"(?<=[;:])\s+")


def sentences(text, max_words=MAX_WORDS):
    """Sentences, with any longer than max_words cut again at ; and :"""
    out = []
    for sent in (x for x in SENTENCE_END.split(text) if x and x.strip()):
        out.extend(CLAUSE_END.split(sent) if len(sent.split()) > max_words else [sent])
    return [x.strip() for x in out if x.strip()]


def chunk_latin(latin):
    """A long unit's Latin cut at sentence ends into runs of about TARGET_WORDS (none under MIN_WORDS)"""
    if len(latin.split()) <= MAX_WORDS:
        return [latin]
    chunks, cur = [], []
    for sent in sentences(latin):
        cur.append(sent)
        if sum(len(x.split()) for x in cur) >= TARGET_WORDS:
            chunks.append(cur)
            cur = []
    if cur:
        if chunks and sum(len(x.split()) for x in cur) < MIN_WORDS:
            chunks[-1] += cur
        else:
            chunks.append(cur)
    return [" ".join(c) for c in chunks]


def cut_english(la, english):
    """The English for Latin chunks `la`, which it doesn't divide sentence by sentence: cut at the sentence ends
    nearest each Latin cut's relative position, every chunk getting at least one sentence while there are
    enough. Close, but approximate."""
    if len(la) == 1:
        return [english]
    es = sentences(english, max_words=10 ** 6)
    if not es:
        return [""] * len(la)
    total_e, acc, ends = sum(len(x) + 1 for x in es), 0, []
    for x in es:
        acc += len(x) + 1
        ends.append(acc / total_e)            # relative position after each English sentence
    total_l, acc, cuts = sum(len(x) + 1 for x in la), 0, []
    for k, x in enumerate(la[:-1]):
        acc += len(x) + 1
        lo = cuts[-1] + 1 if cuts else 0
        hi = len(es) - (len(la) - k)            # leave a sentence for each chunk still to come
        options = range(lo, hi + 1) if lo <= hi else range(min(lo, len(es) - 1), len(es))
        cuts.append(min(options, key=lambda i: abs(ends[i] - acc / total_l)))
    en, start = [], 0
    for c in cuts + [len(es) - 1]:
        en.append(" ".join(es[start:c + 1]))
        start = c + 1
    return en


# ---------- the Confessions: short pieces ----------
# Each section is cut into pieces of FINE_MIN-FINE_MAX words, at the strongest break available: a sentence end,
# then ; or :, then a comma; a clause longer than FINE_MAX is cut evenly between words.
FINE_MIN, FINE_MAX = 10, 40
BREAKS = [re.compile(r"(?<=[.?!])[\"'”’)\]]*\s+"), re.compile(r"(?<=[;:])\s+"), re.compile(r"(?<=,)\s+")]


def clauses(text, level=0):
    """Text cut at its breaks, weakest last, until every part is at most FINE_MAX words"""
    if len(text.split()) <= FINE_MAX:
        return [text]
    if level == len(BREAKS):
        w = text.split()
        k = -(-len(w) // FINE_MAX)   # parts needed
        size = -(-len(w) // k)
        return [" ".join(w[i:i + size]) for i in range(0, len(w), size)]
    return [x for part in BREAKS[level].split(text) if part.strip() for x in clauses(part.strip(), level + 1)]


def fine_latin(latin):
    """Pieces of FINE_MIN-FINE_MAX words: clauses gathered up to FINE_MAX, a piece closing once it has FINE_MIN
    and the next clause would overfill it; a short last piece joins the one before if they fit together"""
    pieces, cur = [], []
    count = lambda xs: sum(len(x.split()) for x in xs)
    for c in clauses(latin):
        if cur and count(cur) >= FINE_MIN and count(cur) + len(c.split()) > FINE_MAX:
            pieces.append(cur)
            cur = []
        cur.append(c)
    if cur:
        if pieces and count(cur) < FINE_MIN:
            # too short to stand: join the piece before, or, if together they're too long, share them out again
            both = pieces.pop() + cur
            if count(both) <= FINE_MAX:
                pieces.append(both)
            else:
                words = [w for c in both for w in c.split()]
                ends = [sum(len(c.split()) for c in both[:i + 1]) for i in range(len(both) - 1)]
                ok = [e for e in ends if FINE_MIN <= e and len(words) - e >= FINE_MIN]
                cut = min(ok, key=lambda e: abs(e - len(words) / 2)) if ok else len(words) // 2
                pieces += [[" ".join(words[:cut])], [" ".join(words[cut:])]]
        else:
            pieces.append(cur)
    return [" ".join(p) for p in pieces]


def fine_english(la, english):
    """The English cut to go with Latin pieces `la`: at the clause break (sentence end, ; : , or dash) nearest
    each Latin cut's relative position, every piece getting some English while there are breaks enough"""
    if len(la) == 1:
        return [english]
    parts = [x for x in re.split(r"(?<=[.?!;:,—])[\"'”’)\]]*\s+", english) if x.strip()]
    if not parts:
        return [""] * len(la)
    total_e, acc, ends = sum(len(x) + 1 for x in parts), 0, []
    for x in parts:
        acc += len(x) + 1
        ends.append(acc / total_e)
    total_l, acc, cuts = sum(len(x) + 1 for x in la), 0, []
    for k, x in enumerate(la[:-1]):
        acc += len(x) + 1
        lo = cuts[-1] + 1 if cuts else 0
        hi = len(parts) - (len(la) - k)
        options = range(lo, hi + 1) if lo <= hi else range(min(lo, len(parts) - 1), len(parts))
        cuts.append(min(options, key=lambda i: abs(ends[i] - acc / total_l)))
    en, start = [], 0
    for c in cuts + [len(parts) - 1]:
        en.append(" ".join(parts[start:c + 1]))
        start = c + 1
    return en


def fine_pieces(latin, english):
    """[(latin, english)]: a unit cut into pieces of 10-40 words"""
    la = fine_latin(latin)
    return list(zip(la, fine_english(la, english)))


def couplets(latin, english):
    """A poem two lines at a time (a last odd line joins the couplet before), each with the lines of the English
    verse at the same point in the poem: the translation has its own line count, so the pairing is by position"""
    la = [x for x in latin.split("\n") if x.strip()]
    groups = [la[i:i + 2] for i in range(0, len(la), 2)]
    if len(groups) > 1 and len(groups[-1]) == 1:
        groups[-2] += groups.pop()
    en = [x for x in english.split("\n") if x.strip()]
    # long English lines, fewer than the couplets: halve the longest at a comma near its middle until each couplet
    # can have a part
    mid_commas = lambda line: [m.end() for m in re.finditer(r",\s+", line) if 0.25 < m.end() / len(line) < 0.75]
    while 0 < len(en) < len(groups):
        can = [j for j in range(len(en)) if mid_commas(en[j])]
        if not can:
            break
        i = max(can, key=lambda j: len(en[j]))
        c = min(mid_commas(en[i]), key=lambda x: abs(x - len(en[i]) / 2))
        en[i:i + 1] = [en[i][:c].rstrip(), en[i][c:].strip()]
    # where each couplet's English starts: the same point in the poem, rounded, each after the one before while
    # there are lines enough
    G, total, starts, at = len(groups), len(la), [], 0
    for k, g in enumerate(groups):
        a = round(at / total * len(en))
        if len(en) >= G:
            a = min(max(a, starts[-1] + 1 if starts else 0), len(en) - (G - k))
        starts.append(a)
        at += len(g)
    ends = starts[1:] + [len(en)]
    return [("\n".join(g), "\n".join(en[a:b])) for g, a, b in zip(groups, starts, ends)]


def piece_label(s, k):
    """12, 12b, 12c, … 12z, 12aa, 12ab: the section number, and a letter for each piece after the first"""
    if k == 0:
        return str(s)
    letters = "abcdefghijklmnopqrstuvwxyz"
    return str(s) + (letters[k] if k < 26 else letters[k // 26 - 1] + letters[k % 26])


def split_prose(latin, english):
    """[(latin, english)] chunks of one long unit"""
    la = chunk_latin(latin)
    return list(zip(la, cut_english(la, english)))


# ---------- Boethius ----------
def clean_loeb(t, lang):
    t = re.sub(r"\[\d+\]", "", t)                          # footnote markers
    t = re.sub(r"\[Greek: ([^\]]*)\]", r"\1", t)           # transliterated Greek
    t = re.sub(r"_([^_]+)_", r"\1", t)                     # italics
    return re.sub(r"[ \t]+", " ", t).strip()


def loeb_paragraphs(lines, poem):
    out, p = [], []
    for l in lines + [""]:
        if l.strip():
            p.append(l)
        elif p:
            out.append(p)
            p = []
    res = []
    for p in out:
        flat = " ".join(x.strip() for x in p)
        if re.match(r"^\[\d+\]", flat) or re.fullmatch(r"[A-Z .,]+", flat):   # notes / apparatus, running heads
            continue
        if poem:   # keep the lines; drop the Latin's line numbers ("...rigant.     10")
            res.append("\n".join(re.sub(r"\s{3,}\d+$", "", x.strip()) for x in p))
        else:
            res.append(flat)
    return res


def boethius():
    L = (TEXT / "boethius" / "loeb_pg13316.txt").read_text(encoding="utf-8").splitlines()
    start = next(i for i, l in enumerate(L) if l.strip() == "LIBER I.")
    end = next(i for i, l in enumerate(L) if l.startswith("SYMMACHI VERSVS"))
    head = re.compile(r"^(\s*)([IVXL]+)\.?(?:\[\d+\])?\s*$")
    book, secs, cur = 0, [], None
    for i in range(start, end):
        l = L[i]
        if re.match(r"^(LIBER [IVX]+\.|INCIPIT LIBER [IVX]+\.?)$", l.strip()):
            book += 1
            continue
        if head.match(l):
            # The headings' own indent is inconsistent; the English text after them is always indented
            english = next(x for x in L[i + 1:] if x.strip()).startswith("  ")
            n = head.match(l).group(2)
            if english:
                assert cur and cur["n"] == n and not cur["english"], (book, i, l)
                cur["english"] = True
            else:
                cur = {"book": book, "n": n, "la": [], "en": [], "english": False}
                secs.append(cur)
            continue
        if cur:
            cur["en" if cur["english"] else "la"].append(l)

    units, kinds = [], {}
    for s in secs:
        lines = [l for p in s["la"] for l in [p] if l.strip()]
        poem = sum(len(l.strip()) < 60 for l in lines) / max(1, len(lines)) > 0.6
        kind = "Metrum" if poem else "Prosa"
        # Each book alternates prose and verse; count each kind separately (Book I opens with a metrum)
        kinds[(s["book"], kind)] = kinds.get((s["book"], kind), 0) + 1
        assert ROMAN[s["n"]] == kinds[(s["book"], kind)], (s["book"], kind, s["n"])
        la = [clean_loeb(p, "la") for p in loeb_paragraphs(s["la"], poem)]
        en = [clean_loeb(p, "en") for p in loeb_paragraphs(s["en"], poem)]
        if poem:
            la, en = ["\n".join(la)], ["\n\n".join(en)]
        if poem:
            pieces = couplets(la[0], en[0])
        elif len(la) == len(en):
            # paragraphs pair up: a very short one (a line of Greek, "Tum ego:") joins the next, then each is cut
            # into pieces of 10-40 words, its English at the nearest clause breaks
            pairs = []
            for l, e in zip(la, en):
                if pairs and len(pairs[-1][0].split()) < SHORT_PARAGRAPH:
                    pairs[-1] = (pairs[-1][0] + " " + l, pairs[-1][1] + " " + e)
                else:
                    pairs.append((l, e))
            pieces = [x for l, e in pairs for x in fine_pieces(l, e)]
        else:
            # they don't: cut the Latin, then share the section's English out among the pieces clause by clause
            chunks = []
            for l in la:
                if chunks and len(chunks[-1].split()) < SHORT_PARAGRAPH:
                    chunks[-1] += " " + l
                else:
                    chunks.append(l)
            la_pieces = [x for l in chunks for x in fine_latin(l)]
            pieces = list(zip(la_pieces, fine_english(la_pieces, " ".join(en))))
        for k, (pl, pe) in enumerate(pieces):
            units.append({"chapter": s["book"], "latin": pl, "english": pe,
                          **({"heading": f"{kind} {s['n']}"} if k == 0 else {}), **({"poem": True} if poem else {})})
    for b in range(1, 6):
        for v, u in enumerate((u for u in units if u["chapter"] == b), 1):
            u["verse"] = v
    return {
        "id": "consolation", "title": "De Consolatione Philosophiae", "aka": "The Consolation of Philosophy",
        "author": "Boethius", "unit": "Liber",
        "sources": {
            "latin": "Boethius, De Consolatione Philosophiae, ed. E. K. Rand (Loeb Classical Library, 1918; Project Gutenberg #13316)",
            "english": "“I.T.” (1609), revised by H. F. Stewart (Loeb Classical Library, 1918; public domain)",
            "audio": "LibriVox, De Consolatione Philosophiae, read by Bedwere (public domain); clips by forced alignment",
            "labels": {"latin": "ed. Rand (Loeb, 1918)", "english": "“I.T.” (1609)"},
        },
        "units": units,
    }


# ---------- Augustine ----------
def confessions():
    la = {}
    for b in range(1, 14):
        t = (TEXT / "augustine" / "latinlibrary" / f"conf{b}.shtml").read_text(encoding="latin-1")
        t = re.sub(r"(?is)<p class=(pagehead|border|citation)>.*?</p>", "", t)
        t = re.sub(r"(?is)<(head|div class=footer)>.*?</\1>", "", t)
        body = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()
        body = re.sub(r"\s*Augustine\s+Christian Latin\s+The Latin Library\s+The Classics Page\s*$", "", body)
        parts = re.split(r"(?<!\S)(\d{1,2}\.\d{1,2}\.\d{1,2})(?!\S)", body)
        for label, text in zip(parts[1::2], parts[2::2]):
            bb, c, s = map(int, label.split("."))
            assert bb == b, label
            la[(b, s)] = (c, text.strip())

    x = (TEXT / "augustine" / "npnf101.xml").read_text(encoding="utf-8")
    en = {}
    for rb, body in re.findall(r'(?s)<div3 [^>]*?id="vi\.([IVXL]+)(?:_\d+)?\.[IVXL]+"[^>]*>(.*?)</div3>', x):
        if rb not in ROMAN or ROMAN[rb] > 13:
            continue
        b = ROMAN[rb]
        body = re.sub(r"(?s)<note.*?</note>", "", body)
        for p in re.findall(r'(?s)<p (?:class="(?!c41)[^"]*" )?id="[^"]*-p\d+"[^>]*>(.*?)</p>', body):
            t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", p))).strip()
            last = max((s for bb, s in en if bb == b), default=0)
            m = re.match(r"(\d+)\.\s+(.*)", t)
            if m:
                n = int(m[1])
                if n <= last and str(last + 1).endswith(m[1]):   # a dropped digit: "2." for 22 in Book XI
                    n = last + 1
                en[(b, n)] = m[2]
            elif last:
                en[(b, last)] += " " + t

    # Units are numbered in order within each book; a long section split in pieces is labelled 12, 12b, 12c, so
    # the numbers people cite stay visible
    units, prev_ch, n = [], None, {}
    for (b, s), (c, text) in sorted(la.items()):
        heading = f"Caput {roman(c)}" if (b, c) != prev_ch else None
        prev_ch = (b, c)
        la_pieces = fine_latin(text)
        for k, (pl, pe) in enumerate(zip(la_pieces, fine_english(la_pieces, en.get((b, s), "")))):
            n[b] = n.get(b, 0) + 1
            units.append({"chapter": b, "verse": n[b], "ref": f"{b}.{c}.{piece_label(s, k)}",
                          "label": piece_label(s, k), "latin": pl, "english": pe,
                          **({"heading": heading} if heading and k == 0 else {})})
    missing = [u["ref"] for u in units if not u["english"]]
    print(f"confessions: {len(units)} sections, English missing for {missing} (merged into the previous section)")
    return {
        "id": "confessions", "title": "Confessiones", "aka": "Confessions", "author": "Augustine", "unit": "Liber",
        "sources": {
            "latin": "Augustine, Confessiones (The Latin Library, thelatinlibrary.com)",
            "english": "J. G. Pilkington (1876), in Nicene and Post-Nicene Fathers I.1, ed. P. Schaff (public domain, via ccel.org)",
            "audio": "LibriVox, Confessionum Libri Tredecim, read by Bedwere (public domain); clips by forced alignment",
            "labels": {"latin": "The Latin Library", "english": "Pilkington (1876)"},
        },
        "units": units,
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for work in (boethius(), confessions()):
        (OUT / f"{work['id']}.json").write_text(json.dumps(work, ensure_ascii=False, indent=1), encoding="utf-8")
        per = {}
        for u in work["units"]:
            per[u["chapter"]] = per.get(u["chapter"], 0) + 1
        print(f"{work['id']}: {len(work['units'])} units, per book {per}")


if __name__ == "__main__":
    main()
