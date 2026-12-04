# learnlatin

Generates a static JSON API for the learnlatin React frontend in `web/`. The output is flat files that
nginx serves; there is no application server.

```
scripts/fetch_sources.sh      download Perseus Lewis & Short + Wiktionary (kaikki.org)
scripts/convert_*.py          slim the raw dumps into resources/dictionaries/{perseus_ls,wiktionary}
src/cli.ts                    generate web/dist/api/** from the converted dictionaries
src/api/                      types, paths and Latin normalization shared with the frontend (no Node deps)
web/                          React reader (Vite): Latin | English verses, audio with word highlighting, dictionary popups
deploy/nginx.conf             example server block
```

## Usage

```sh
npm install
npm run data:fetch        # ~1.3 GB download, only needed once
npm run data:convert      # ~20 s
npm run generate          # ~25 s → web/dist/api   (add -- --gzip to precompress, --out <dir> to change target)
npm test && npm run typecheck
```

Texts and audio, Genesis to the Psalms: the Pentateuch, Joshua, Judges, Ruth, the four books of Kings
(which modern Bibles call 1–2 Samuel and 1–2 Kings), 1–2 Paralipomenon (Chronicles), Esdras and Nehemias,
Tobias, Judith, Esther, Job, and Psalms 1–108, where the recording so far ends. The Latin is the Clementine
Vulgate (`resources/text/vulgate/*.txt`, from BibleGet-I-O/Clementine-Vulgate `src/iso-encoded`, converted
from cp1252). The English is the Douay-Rheims 1899 (`resources/text/douay_rheims/dra.json`, plus Tobias and
Judith in `dra_tobias_judith.json`, made from eBible.org's `engDRA_vpl.txt` by `scripts/dr_deuterocanon.py`).
Its verse numbering matches the Latin except in a few psalms and Judith 4, where one English verse covers two
Latin ones. The audio is the LibriVox *Biblia Sacra Vulgata Clementina*, read by Bedwere, parts 001–068
(archive.org item `Vulgata_Clementina`, saved to
`resources/audio/vulgate/`). Verse clips and word
timings come from a Python 3 venv with `mlx-whisper`, `torch` and `torchaudio`:

```sh
.venv/bin/python scripts/transcribe.py  resources/audio/vulgate/bibliasacra_0*_128kb.mp3   # Whisper anchors → work/whisper
.venv/bin/python scripts/align_split.py resources/audio/vulgate/bibliasacra_0*_128kb.mp3   # → resources/audio/vulgate/verses
```

Both skip parts already done. Parts 001–007 (Genesis and Exodus 1–22) and 062–068 (Job 33–Psalms) have a
broadband hiss, and 058 a noise band in its first minutes, that the rest of the recording doesn't; after
aligning, clean them (each part gets its filter from `denoise_verses.py`) and re-cut their clips at the same points (word timings are
unchanged; `--filter none` restores the original audio):

```sh
.venv/bin/python scripts/denoise_verses.py resources/audio/vulgate/bibliasacra_0{0[1-7],58,6[2-8]}_vulgataclementina_128kb.mp3
```

Re-aligning a part overwrites its clips with unfiltered ones, so run the denoise again after.

To add a book, add it to `BOOKS` in `align_split.py` and to `TEXTS` in `src/sources/texts.ts`; books without aligned verses are skipped by `npm run generate`.

Two other works Bedwere read for LibriVox are listed under their authors, with each of their books as a
chapter:

- Boethius, *De Consolatione Philosophiae* (archive.org `de_consolatione_philosophiae_1606_librivox`, 11
  parts, saved to `resources/audio/boethius/`). Text: the Loeb edition of 1918 (Rand's Latin facing "I.T."'s
  English of 1609 revised by Stewart; Project Gutenberg #13316, `resources/text/boethius/`). One unit per
  metrum and per paragraph of a prosa, under "Metrum I", "Prosa I" headings.
- Augustine, *Confessiones* (archive.org `confessionsofaugustine_1310_librivox`, 31 parts, saved to
  `resources/audio/augustine/`). Latin from The Latin Library, English from Pilkington's translation in the
  Nicene and Post-Nicene Fathers (CCEL `npnf101.xml`; `resources/text/augustine/`). One unit per numbered
  section (1.1.1, 1.2.2, …), under chapter headings. Section 9.30 has no English of its own; Pilkington
  runs it into 9.29.

The Consolation is read two lines of verse at a time (a poem's odd last line joins the couplet before) and
in prose pieces of 10-40 words. A couplet's English is the lines of the translation at the same point in the
poem (its long lines halved at a comma where the English has fewer lines than the Latin has couplets).
Where a prosa's Latin and English paragraphs don't correspond, its English is shared out among the Latin
pieces clause by clause.

The Confessions are read in short pieces: each section is cut into pieces of 10-40 words (`FINE_MIN`,
`FINE_MAX` in `build_works.py`) at the strongest break available (a sentence end, then ; or :, then a comma),
numbered 12, 12b, 12c… after the section. The English is cut at the clause break nearest the same relative
point, so each English piece is a close but not exact match for its Latin.

`build_works.py` turns the sources into `resources/text/works/*.json`; `align_work.py` shares each book's
units out among its parts by the Whisper transcript, then aligns and cuts them like `align_split.py` (whose
aligner it uses) into `resources/audio/works/verses/`:

```sh
python3 -I scripts/build_works.py
.venv/bin/python scripts/transcribe.py resources/audio/{boethius,augustine}/*_128kb.mp3
.venv/bin/python scripts/align_work.py consolation confessions
```

Of the grammar notes below, the works get only the constructions that hold in their Latin (`inWorks` in
`RULES`): *ecce* with a nominative, *coram*, and *quia*/*quoniam* after verbs of knowing. The rest are
Hebraisms that Augustine's and Boethius's Latin only seems to have ("in memoriam" isn't a factitive *in*).

The Confessions also have notes from M. R. Arts, *The Syntax of the Confessions of Saint Augustine*
(Catholic University of America Patristic Studies 14, 1927; public domain in the US; archive.org
`syntaxofconfessi00arts`, saved as `resources/text/arts/arts_1927.pdf`), OCR'd with Surya
(`resources/text/arts/surya.json`). `scripts/convert_arts.py` turns it into a grammar file of headed sections
(`resources/text/arts/grammar.json`), served at `grammar/arts.json` and read at `/grammar/arts`. Arts cites
his examples by book and chapter ("fonte *lactis*, Conf. 1, 7"); the script places each in the section of the
chapter that has its words (1,138 of 1,200), and the reader marks the words he italicizes. It needs
`resources/text/works/confessions.json`, so run it after `build_works.py`:

```sh
surya_ocr resources/text/arts/arts_1927.pdf --output_dir <dir>   # → <dir>/arts_1927/results.json
python3 -I scripts/convert_arts.py [<dir>/arts_1927/results.json]
```

And notes from J. Gibb & W. Montgomery's edition, *The Confessions of Augustine* (Cambridge Patristic Texts,
1908; public domain; archive.org `TheConfessionsOfAugustine`, saved as
`resources/text/gibb_montgomery/gibb_montgomery_1908.pdf`), OCR'd with Surya (`surya.json` beside it).
`scripts/convert_gibb.py` keeps their introduction and commentary (not their Latin text or apparatus) as
`resources/text/gibb_montgomery/commentary.json`, served at `grammar/gibb.json` and read at `/grammar/gibb`:
one section per chapter of the Confessions, under the editors' summary of it. Each note explains the words
before its "]" ("inquietum...requiescat] our hearts are restless…"); the script finds the section near the
note's page that has them (2,397 of 2,591 notes; the rest have OCR slips in those words), and the reader marks
them. Also run after `build_works.py`:

```sh
surya_ocr resources/text/gibb_montgomery/gibb_montgomery_1908.pdf --output_dir <dir>
python3 -I scripts/convert_gibb.py [<dir>/gibb_montgomery_1908/results.json]
```

Grammar notes come from W. E. Plater & H. J. White, *A Grammar of the Vulgate* (Oxford, 1926; public
domain), OCR'd with Surya. `scripts/convert_grammar.py` turns the OCR output
(`resources/text/plater_white/surya.json`) into sections and citations of Genesis–Psalms (psalms by their Vulgate number, given in brackets)
(`resources/text/plater_white/grammar.json`); the generator then writes `grammar.json` and attaches
`notes` to verses: the book's own remarks on verses it cites, matched to the words it quotes, and the
constructions it describes (`RULES` in `src/endpoints/grammar.ts`) wherever they occur.

```sh
python3 -I scripts/convert_grammar.py [path/to/surya/results.json]
```

Frontend:

```sh
npm --prefix web install
npm run web:dev           # http://localhost:5173/genesis/1, serves web/dist/api at /api (API_DIR=... to change)
npm run web:build         # → web/dist (empties it first, except web/dist/api)
DEPLOY_TARGET=host:/srv/learnlatin/web npm run deploy   # build, then rsync all of web/dist
```

`web/dist` is the whole site: the frontend build at the top and the generated API in `web/dist/api`, so
one rsync deploys both. `npm run deploy` uses `--delay-updates` so the new files appear together at the
end rather than one by one (otherwise a reader could pick up the new `manifest.json` or `index.html` before
the files they point to have arrived), and `--delete-delay` so stale files are removed only after that
(plain `--delete` removes the old assets while the old `index.html` is still live, leaving a blank page
until the upload finishes, or for good if it's interrupted). It skips the
generator's in-progress `api.staging-*` directories.

The reader plays a chapter one verse clip at a time and highlights each word from the token timings
(space = play/pause, ←/→ = chapter). Clicking a word opens its Lewis & Short, Wiktionary and
Lexicon of St. Thomas entries, each with its source attribution.

Generation writes to `<out>.staging-<id>` and renames it into place only on success, so a live
nginx keeps serving the previous build until the new one is complete.

## Endpoints

| Path | Type (`src/api/types.ts`) | Contents |
| --- | --- | --- |
| `manifest.json` | `Manifest` | build id, counts, sources/licenses |
| `texts/index.json` | `TextIndex` | available texts and their chapters |
| `texts/{text}/{chapter}.json` | `ChapterFile` | verses (Latin, English, audio clip, timed tokens with word ids) + a `WordSummary` per word id: principal parts, inflection class, gender, short L&S definition |
| `audio/vulgate/Genesis/*.mp3` | — | one clip per verse (hard-linked from `resources/audio`) |
| `words/{slug}.json` | `WordFile` | Wiktionary entries (full paradigms), Lewis & Short and Lexicon of St. Thomas entries for one lookup key; a token's `wordId` is a `WiktionaryEntry.id` in `words/{summary.file}` |
| `grammar.json` | `GrammarFile` | Plater & White, *A Grammar of the Vulgate*: every section (§ 1–144), for the grammar reader |
| `grammar/gibb.json` | `GrammarFile` | Gibb & Montgomery's introduction and commentary on the Confessions, by chapter |
| `grammar/arts.json` | `GrammarFile` | Arts, *The Syntax of the Confessions*: every section, for the grammar reader (notes name their grammar: `GRAMMARS` in `src/api/grammars.ts`) |
| `forms/_shards.json` | `FormShardList` | shard prefixes for form lookup |
| `forms/{prefix}.json` | `FormShard` | inflected form → lemma(s) with grammatical analyses |

Looking up a word from running text in the frontend:

```ts
import { lookupCandidates, lookupKey, paths, shardFor, type FormShard } from "learnlatin/api";

for (const key of lookupCandidates("Dixitque")) {           // ["dixitque", "dixit"]
  const shard: FormShard = await get(paths.formShard(shardFor(key, shards)));
  const hits = shard[lookupKey(key)];
  if (hits) return hits;                                       // → get(paths.word(hits[0].word))
}
```

## Data licenses

Lewis & Short: Perseus Digital Library, CC BY-SA 4.0 (http://www.perseus.tufts.edu/).
Wiktionary: CC BY-SA 4.0 / GFDL. Generated output must carry the same attribution.
