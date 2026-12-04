"""Douay-Rheims English for Tobias and Judith, which resources/text/douay_rheims/dra.json leaves out.

Source: eBible.org's Douay-Rheims 1899 American Edition (public domain), verse-per-line text:
  curl -LO https://ebible.org/Scriptures/engDRA_vpl.zip && unzip engDRA_vpl.zip engDRA_vpl.txt
Writes resources/text/douay_rheims/dra_tobias_judith.json in dra.json's shape, renumbered where the
edition divides verses differently from the Clementine Latin, so chapter:verse keys match the Vulgate text.

Usage: python3 scripts/dr_deuterocanon.py path/to/engDRA_vpl.txt
"""
import json, pathlib, re, sys

OUT = pathlib.Path(__file__).resolve().parent.parent / "resources" / "text" / "douay_rheims" / "dra_tobias_judith.json"
BOOKS = {"TOB": "Tobias", "JDT": "Judith"}


def renumber(book, ch, v):
    # Judith 4:5 in this edition covers Latin 4:5-6, so its later verses sit one lower than the Latin's.
    if book == "JDT" and ch == 4 and v >= 6:
        return v + 1
    return v


def main():
    books = {code: {} for code in BOOKS}
    for line in pathlib.Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
        m = re.match(r"(\w+) (\d+):(\d+) (.*)", line)
        if m and m[1] in books:
            ch, v = int(m[2]), int(m[3])
            books[m[1]].setdefault(ch, []).append({"number": renumber(m[1], ch, v), "text": m[4].strip()})
    out = {"source": "eBible.org engDRA (Douay-Rheims 1899 American Edition, public domain)",
           "books": [{"englishName": name, "chapters": [{"chapter": c, "verses": vs} for c, vs in sorted(books[code].items())]}
                     for code, name in BOOKS.items()]}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {OUT}: " + ", ".join(f"{n} {sum(len(c['verses']) for c in b['chapters'])} verses"
                                       for n, b in zip(BOOKS.values(), out["books"])))


if __name__ == "__main__":
    main()
