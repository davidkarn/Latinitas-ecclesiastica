/**
 * Readers for parallel texts: aligned Latin verses with audio (scripts/align_split.py and align_work.py output)
 * and their English: the Douay-Rheims for the Vulgate, the works' own translations (scripts/build_works.py).
 */
import fs from "node:fs";
import path from "node:path";
import type { GrammarId, TextSources } from "../api/index.ts";

const RES = path.resolve(import.meta.dirname, "../../resources");
export const AUDIO_DIR = path.join(RES, "audio/vulgate/verses");
const WORKS_AUDIO_DIR = path.join(RES, "audio/works/verses");
const WORKS_TEXT_DIR = path.join(RES, "text/works");

export interface AlignedVerse {
  ref: string;
  chapter: number;
  verse: number;
  text: string;
  /** Relative to the text's audio dir */
  audio_file: string;
  duration: number;
  words: { word: string; start: number; end: number; confidence: number }[];
  /** Works only: a section heading before this unit ("Prosa I", "Caput II") */
  heading?: string;
  /** Works only: verse, shown line by line */
  poem?: true;
  /** Works only: the citation, where it isn't chapter:verse ("1.2.2") */
  label?: string;
  /** Works only: the number shown for the unit, where it isn't the verse ("12b") */
  number?: string;
}

export interface TextDef {
  id: string;
  title: string;
  /** English name, where it differs from the Vulgate one ("Numbers" for Numeri, "1 Samuel" for I Regum) */
  aka?: string;
  /** Book name in the aligned audio metadata */
  vulgateBook: string;
  /** Book name in the Douay-Rheims JSON */
  englishBook: string;
  sources: TextSources;
  /** The collection it is listed under, and that previous/next run on through ("Biblia Sacra") */
  group: string;
  /** What a chapter is called, if not "Chapter" ("Psalm", "Book") */
  unit?: string;
  /** A work from resources/text/works (build_works.py) rather than a book of the Vulgate */
  work?: true;
  /** Where its clips are, and the path they are served under (audio/<prefix>/...) */
  audio: { dir: string; prefix: string };
  /** Grammars with notes on it, the main one first (the one the reader's "§ Grammar" link opens) */
  grammars: GrammarId[];
}

const VULGATE_SOURCES: TextSources = {
  latin: "Clementine Vulgate (vulsearch.sourceforge.net, via github.com/BibleGet-I-O/Clementine-Vulgate)",
  english: "Douay-Rheims Bible, 1899 American Edition (public domain, via github.com/midvash/bible-data)",
  audio: "LibriVox, Biblia Sacra Vulgata Clementina (public domain); verse clips by forced alignment",
  labels: { latin: "Vulgata Clementina", english: "Douay–Rheims" },
};
/** Tobias and Judith, which the midvash Douay-Rheims leaves out */
const DEUTEROCANON_SOURCES: TextSources = {
  ...VULGATE_SOURCES,
  english: "Douay-Rheims Bible, 1899 American Edition (public domain, via eBible.org engDRA)",
};

/**
 * Genesis to the Psalms (1–108, where the LibriVox recording ends). Titles are the Vulgate's own (short) names, as in the Clementine headings ("Liber
 * Numeri", "Liber Primus Regum"), and `aka` gives the English name where it differs. The Vulgate counts
 * four books of Kings, which modern Bibles call 1–2 Samuel and 1–2 Kings.
 * `id` is the URL segment (English, kept stable for links and grammar citations); `vulgateBook` is the book
 * name scripts/align_split.py writes; `englishBook` is the name in the Douay-Rheims JSON, whose verse
 * numbering matches the Clementine text apart from a few verses the endpoint joins (Psalms 15, 42, 125, 135).
 */
const book = (id: string, title: string, aka?: string, vulgateBook?: string, englishBook?: string): TextDef => {
  const english = englishBook ?? aka ?? title;
  return {
    id,
    title,
    ...(aka ? { aka } : {}),
    vulgateBook: vulgateBook ?? english,
    englishBook: english,
    sources: VULGATE_SOURCES,
    group: "Biblia Sacra",
    audio: { dir: AUDIO_DIR, prefix: "vulgate" },
    grammars: ["vulgate"],
  };
};

interface WorkFile {
  id: string;
  title: string;
  aka?: string;
  author: string;
  sources: TextSources;
  units: { chapter: number; verse: number; latin: string; english: string; heading?: string; poem?: true; ref?: string; label?: string }[];
}
const readWork = (id: string): WorkFile => JSON.parse(fs.readFileSync(path.join(WORKS_TEXT_DIR, `${id}.json`), "utf8")) as WorkFile;

/** A work Bedwere also read (scripts/build_works.py), listed under its author; each chapter is a book of it. */
/** Arts's syntax is of the Confessions; Plater & White's constructions, apart from the Bible-only ones, are found
 *  in late Latin generally, and in Augustine's quotations from Scripture. */
const WORK_GRAMMARS: Record<string, GrammarId[]> = { confessions: ["arts", "vulgate"], consolation: ["vulgate"] };

const work = (id: string): TextDef[] => {
  if (!fs.existsSync(path.join(WORKS_TEXT_DIR, `${id}.json`))) return [];
  const w = readWork(id);
  return [{
    id: w.id, title: w.title, ...(w.aka ? { aka: w.aka } : {}),
    vulgateBook: "", englishBook: "", sources: w.sources,
    group: w.author, unit: "Book", work: true,
    audio: { dir: WORKS_AUDIO_DIR, prefix: "works" },
    grammars: WORK_GRAMMARS[id] ?? [],
  }];
};

export const TEXTS: TextDef[] = [
  book("genesis", "Genesis"),
  book("exodus", "Exodus"),
  book("leviticus", "Leviticus"),
  book("numbers", "Numeri", "Numbers"),
  book("deuteronomy", "Deuteronomium", "Deuteronomy"),
  book("joshua", "Josue", "Joshua"),
  book("judges", "Judicum", "Judges"),
  book("ruth", "Ruth"),
  book("1-kings", "I Regum", "1 Samuel", "1Kings"),
  book("2-kings", "II Regum", "2 Samuel", "2Kings"),
  book("3-kings", "III Regum", "1 Kings", "3Kings"),
  book("4-kings", "IV Regum", "2 Kings", "4Kings"),
  book("1-chronicles", "I Paralipomenon", "1 Chronicles", "1Chronicles"),
  book("2-chronicles", "II Paralipomenon", "2 Chronicles", "2Chronicles"),
  book("ezra", "Esdræ", "Ezra"),
  book("nehemiah", "Nehemiæ", "Nehemiah"),
  { ...book("tobit", "Tobiæ", "Tobit", "Tobit", "Tobias"), sources: DEUTEROCANON_SOURCES },
  { ...book("judith", "Judith"), sources: DEUTEROCANON_SOURCES },
  book("esther", "Esther"),
  book("job", "Job"),
  { ...book("psalms", "Psalmi", "Psalms"), unit: "Psalm" },   // the recording stops at Psalm 108, so the book does too
  ...work("consolation"),
  ...work("confessions"),
];

/** The aligned parts' metadata in a dir: { book, work?, verses } per part, in file order */
function partFiles(dir: string): { book: string; work?: string; verses: AlignedVerse[] }[] {
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir).filter(f => f.endsWith(".json")).sort()
    .map(f => JSON.parse(fs.readFileSync(path.join(dir, f), "utf8")) as { book: string; work?: string; verses: AlignedVerse[] });
}

/** Texts whose verses have been aligned (align_split.py, align_work.py); the rest are skipped with a warning. */
export function availableTexts(): TextDef[] {
  const books = new Set(partFiles(AUDIO_DIR).map(p => p.book));
  const works = new Set(partFiles(WORKS_AUDIO_DIR).map(p => p.work));
  return TEXTS.filter(t => (t.work ? works.has(t.id) : books.has(t.vulgateBook))
    || (console.warn(`skipping ${t.title}: no aligned verses`), false));
}

/** Aligned Latin verses (or units of a work) of a text, in order */
export function latinVerses(def: TextDef): AlignedVerse[] {
  if (!def.work) return vulgateVerses(def.vulgateBook);
  const units = new Map(readWork(def.id).units.map(u => [`${u.chapter}:${u.verse}`, u]));
  const verses = partFiles(WORKS_AUDIO_DIR).filter(p => p.work === def.id).flatMap(p => p.verses).map(v => {
    const u = units.get(`${v.chapter}:${v.verse}`);
    return { ...v, ...(u?.heading && { heading: u.heading }), ...(u?.poem && { poem: true as const }), ...(u?.ref && { label: u.ref }), ...(u?.label && { number: u.label }) };
  });
  return verses.sort((a, b) => a.chapter - b.chapter || a.verse - b.verse);
}

/** English of a text: "chapter:verse" → text */
export function englishOf(def: TextDef): Map<string, string> {
  if (!def.work) return englishVerses(def.englishBook);
  return new Map(readWork(def.id).units.map(u => [`${u.chapter}:${u.verse}`, u.english]));
}

/** Aligned Latin verses of a book, in order. */
export function vulgateVerses(book: string): AlignedVerse[] {
  const verses: AlignedVerse[] = [];
  for (const f of fs.readdirSync(AUDIO_DIR).filter(f => f.endsWith(".json")).sort()) {
    const meta = JSON.parse(fs.readFileSync(path.join(AUDIO_DIR, f), "utf8")) as { book: string; verses: AlignedVerse[] };
    if (meta.book === book) verses.push(...meta.verses);
  }
  return verses.sort((a, b) => a.chapter - b.chapter || a.verse - b.verse);
}

/** Douay-Rheims files: dra.json has the Protestant canon; Tobias and Judith come from scripts/dr_deuterocanon.py. */
const DR_FILES = ["dra.json", "dra_tobias_judith.json"];

/** English verses of a book: "chapter:verse" → text. */
export function englishVerses(book: string): Map<string, string> {
  for (const name of DR_FILES) {
    const d = JSON.parse(fs.readFileSync(path.join(RES, "text/douay_rheims", name), "utf8")) as {
      books: { englishName: string; chapters: { chapter: number; verses: { number: number; text: string }[] }[] }[];
    };
    const b = d.books.find(x => x.englishName === book);
    if (!b) continue;
    const out = new Map<string, string>();
    for (const c of b.chapters) for (const v of c.verses) out.set(`${c.chapter}:${v.number}`, v.text.trim());
    return out;
  }
  throw new Error(`${book} not in ${DR_FILES.join(" or ")}`);
}
