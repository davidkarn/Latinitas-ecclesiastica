"""Step 2 for the non-biblical works (resources/text/works/*.json, from build_works.py): align each LibriVox part
to its units and cut one clip per unit into resources/audio/works/verses/<Book>/, with <part>.json beside them
in the same shape as align_split.py's output.

A part's ID3 title names its book ("01 - Liber I: a principio usque ad prosam III inclusive", "Liber Tertius
Decimus - pars 2") but not reliably where in the book it starts and ends, so the units of each book are shared
out among its parts by the Whisper transcript: every unit goes to the part whose transcript matches the most
of its words, keeping the parts in order (a monotone split, by dynamic programming). Each section (a prosa or
metrum; a chapter of the Confessions) is then aligned in its own window, as align_split.py does chapters.

Usage: .venv/bin/python scripts/align_work.py consolation confessions   [--force]
"""
import argparse, json, pathlib, re, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import align_split as core   # noqa: E402  (decode, emissions, Whisper anchors, the aligner itself)

ROOT = core.ROOT
WORKS_DIR = ROOT / "resources" / "text" / "works"
OUT_DIR = ROOT / "resources" / "audio" / "works" / "verses"
WORKS = {
    "consolation": {"audio": "resources/audio/boethius", "book": "Consolation",
                    "tags": {"artist": "Boethius", "album": "De Consolatione Philosophiae"}},
    "confessions": {"audio": "resources/audio/augustine", "book": "Confessions",
                    "tags": {"artist": "Augustinus", "album": "Confessionum Libri Tredecim"}},
}
ORDINALS = ["primus", "secundus", "tertius", "quartus", "quintus", "sextus", "septimus", "octavus", "nonus",
            "decimus", "undecimus", "duodecimus", "tertius decimus"]
ROMAN = {r: i for i, r in enumerate("I II III IV V VI VII VIII IX X XI XII XIII".split(), 1)}
PUNCT = ".,:;?!()[]\"'“”‘’«»—–-"


def title_of(mp3):
    return json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format_tags=title", "-of", "json", str(mp3)],
        check=True, capture_output=True, text=True).stdout)["format"]["tags"]["title"]


def book_of(title):
    """'01 - Liber I: ...' → 1; 'Liber Tertius Decimus - pars 2' → 13"""
    m = re.search(r"Liber\s+([IVX]+)\b", title)
    if m:
        return ROMAN[m.group(1)]
    m = re.search(r"Liber\s+([A-Za-z ]+?)\s*(?:-|:|$)", title)
    return ORDINALS.index(m.group(1).strip().lower()) + 1


def load_units(work_id):
    work = json.loads((WORKS_DIR / f"{work_id}.json").read_text(encoding="utf-8"))
    section = None
    for u in work["units"]:
        u["text"] = u["latin"]
        u["words"] = [w for w in (t.strip(PUNCT) for t in u["latin"].split()) if w]
        # alignment windows: a prosa or metrum (Boethius), a chapter (Confessions: ref "book.chapter.section")
        if "ref" in u:
            section = u["ref"].rsplit(".", 1)[0]
        elif u.get("heading"):
            section = f"{u['chapter']} {u['heading']}"
        u["group"] = section
    return work, work["units"]


def split_book(units, parts):
    """Monotone split of a book's units among its parts (in order) that keeps the most Whisper-matched words
    with the part they were heard in. Returns one list of units per part."""
    if len(parts) == 1:
        return [units]
    flat = [(ui, w) for ui, u in enumerate(units) for w in u["words"]]
    score = [[0] * len(parts) for _ in units]   # score[unit][part] = matched words
    for pi, mp3 in enumerate(parts):
        for i in core.whisper_anchors(mp3.stem, [w for _, w in flat]):
            score[flat[i][0]][pi] += 1
    # best[u][p]: best total for units[:u+1] with unit u in part p
    n, P = len(units), len(parts)
    NEG = float("-inf")
    best = [[NEG] * P for _ in range(n)]
    back = [[0] * P for _ in range(n)]
    best[0][0] = score[0][0]
    for u in range(1, n):
        for p in range(P):
            prev = max(range(max(0, p - 1), p + 1), key=lambda q: best[u - 1][q])
            if best[u - 1][prev] > NEG:
                best[u][p] = best[u - 1][prev] + score[u][p]
                back[u][p] = prev
    p, assign = P - 1, [0] * n
    for u in range(n - 1, -1, -1):
        assign[u] = p
        p = back[u][p]
    out = [[units[u] for u in range(n) if assign[u] == p] for p in range(P)]
    for p, us in enumerate(out):
        lost = sum(score[units.index(u)][q] for u in us for q in range(P) if q != p)
        kept = sum(score[units.index(u)][p] for u in us)
        print(f"   {parts[p].name}: units {us[0]['verse']}-{us[-1]['verse']} "
              f"({kept} words matched here, {lost} heard in another part)", flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("works", nargs="+", choices=list(WORKS))
    ap.add_argument("--force", action="store_true", help="re-align parts already done")
    a = ap.parse_args()
    import torchaudio
    bundle = torchaudio.pipelines.MMS_FA
    model = bundle.get_model(with_star=True).to(core.DEVICE).eval()
    tokenizer = bundle.get_tokenizer()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for wid in a.works:
        cfg = WORKS[wid]
        work, units = load_units(wid)
        mp3s = sorted((ROOT / cfg["audio"]).glob("*_128kb.mp3"))
        by_book = {}
        for mp3 in mp3s:
            by_book.setdefault(book_of(title_of(mp3)), []).append(mp3)
        for b, parts in sorted(by_book.items()):
            print(f"== {work['title']} {b}: {len(parts)} part(s)", flush=True)
            shares = split_book([u for u in units if u["chapter"] == b], parts)
            for mp3, share in zip(parts, shares):
                if (OUT_DIR / f"{mp3.stem}.json").exists() and not a.force:
                    continue
                print(f"== {mp3.name}: {title_of(mp3)} ({len(share)} units)", flush=True)
                core.align_part(mp3, share, cfg["book"], OUT_DIR, model, tokenizer, group=lambda u: u["group"],
                                meta={"title": title_of(mp3), "book": cfg["book"], "work": wid,
                                      "text_source": work["sources"]["latin"]},
                                tags=cfg["tags"])


if __name__ == "__main__":
    main()
