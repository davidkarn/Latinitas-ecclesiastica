import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { GRAMMARS, isGrammarId, type ChapterFile, type GrammarId, type GrammarNote, type TextIndex, type Token, type Verse } from "../../src/api/index.ts";
import { getChapter, getTextIndex } from "./api.ts";
import { loadPosition, savePosition } from "./position.ts";
import { groups, TopBar } from "./Contents.tsx";
import { VerseNotesPopup } from "./GrammarNotes.tsx";
import { GrammarPage } from "./GrammarPage.tsx";
import { PlayerBar } from "./PlayerBar.tsx";
import { Reader } from "./Reader.tsx";
import { useChapterAudio } from "./useChapterAudio.ts";
import { WordPopup } from "./WordPopup.tsx";

interface Route { text: string; chapter: number }

const START: Route = { text: "genesis", chapter: 1 };

/** The chapter named in the URL, if it names one */
function parseRoute(): Route | null {
  const m = /^\/([a-z0-9-]+)\/(\d+)\/?$/.exec(location.pathname);
  return m && m[1] !== "grammar" ? { text: m[1]!, chapter: Number(m[2]) } : null;
}

/**
 * Where to open: the chapter in the URL, else where the reader left off (the URL is updated to match),
 * else Genesis 1. Returns the verse to resume at when the saved position is the chapter being opened.
 */
function startingPoint(): { route: Route; resumeVerse?: number } {
  history.scrollRestoration = "manual";   // the saved verse, or the top, not the browser's guess
  const saved = loadPosition();
  let route = parseRoute();
  if (!route) {
    route = saved ? { text: saved.text, chapter: saved.chapter } : START;
    if (saved && parseGrammar() === undefined) history.replaceState(null, "", `/${route.text}/${route.chapter}`);
  }
  const here = saved && saved.text === route.text && saved.chapter === route.chapter;
  return { route, ...(here && saved.verse !== undefined ? { resumeVerse: saved.verse } : {}) };
}

/** A grammar open at a section (null: its start) */
export interface GrammarAt { id: GrammarId; section: number | null }

/** /grammar/23 is Plater & White's § 23 (the first grammar, whose links predate the others); /grammar/arts/12 is
 *  section 12 of Arts. undefined: reading a text. */
function parseGrammar(): GrammarAt | undefined {
  const m = /^\/grammar(?:\/([a-z]+))?(?:\/(\d+))?\/?$/.exec(location.pathname);
  if (!m) return undefined;
  const id = m[1] ?? "vulgate";
  return isGrammarId(id) ? { id, section: m[2] ? Number(m[2]) : null } : undefined;
}
const grammarUrl = ({ id, section }: GrammarAt) =>
  `/grammar${id === "vulgate" ? "" : `/${id}`}${section !== null ? `/${section}` : ""}`;

function readFlag(name: string): boolean {
  try { return localStorage.getItem(name) !== "0"; } catch { return true; }
}
function useFlag(name: string): [boolean, () => void] {
  const [on, setOn] = useState(() => readFlag(name));
  const toggle = useCallback(() => setOn(v => {
    try { localStorage.setItem(name, v ? "0" : "1"); } catch { /* private mode: not remembered */ }
    return !v;
  }), [name]);
  return [on, toggle];
}

export type Selection =
  | { kind: "word"; token: Token; verse: Verse; notes: GrammarNote[]; anchor: HTMLElement; seq: number }
  | { kind: "verse"; verse: Verse; anchor: HTMLElement; seq: number };
let selectionSeq = 0;

export function App() {
  const [start] = useState(startingPoint);
  const [route, setRoute] = useState(start.route);
  const [grammarAt, setGrammarAt] = useState(parseGrammar);
  const [index, setIndex] = useState<TextIndex>();
  const [chapter, setChapter] = useState<ChapterFile>();
  const [error, setError] = useState<string>();
  const [selection, setSelection] = useState<Selection | null>(null);
  const [showEnglish, toggleEnglish] = useFlag("showEnglish");
  const [showNotes, toggleNotes] = useFlag("showNotes");
  const audio = useChapterAudio(chapter?.verses);

  useEffect(() => { getTextIndex().then(setIndex, e => setError(String(e))); }, []);

  useEffect(() => {
    let live = true;
    setError(undefined);
    setSelection(null);
    getChapter(route.text, route.chapter).then(
      c => { if (live) { setChapter(c); window.scrollTo({ top: 0 }); } },
      e => { if (live) setError(String(e)); },
    );
    return () => { live = false; };
  }, [route.text, route.chapter]);

  useEffect(() => {
    const onPop = () => {
      const g = parseGrammar();
      setGrammarAt(g);
      if (g === undefined) setRoute(parseRoute() ?? START);
    };
    addEventListener("popstate", onPop);
    return () => removeEventListener("popstate", onPop);
  }, []);

  const text = index?.texts.find(t => t.id === route.text);
  const chapters = text?.chapters.map(c => c.chapter) ?? [];
  const unit = text?.unit ?? "Chapter";   // "Psalm" in the Psalms, "Book" in the works
  // Previous/next run on across books of one collection (Genesis 50 → Exodus 1), not from the Bible into Boethius
  const all = index?.texts.filter(t => t.group === text?.group)
    .flatMap(t => t.chapters.map(c => ({ text: t.id, title: t.title, chapter: c.chapter }))) ?? [];
  const pos = all.findIndex(r => r.text === route.text && r.chapter === route.chapter);
  const prev = pos > 0 ? all[pos - 1] : undefined;
  const next = pos >= 0 && pos < all.length - 1 ? all[pos + 1] : undefined;
  const label = (r: { text: string; title: string; chapter: number }) =>
    r.text === route.text ? `${unit} ${r.chapter}` : `${r.title} ${r.chapter}`;

  const go = useCallback((r: Route) => {
    history.pushState(null, "", `/${r.text}/${r.chapter}`);
    setRoute({ text: r.text, chapter: r.chapter });
    setGrammarAt(undefined);
  }, []);

  // Grammar pages opened from the reader count their depth, so "back" returns to the reader in one step
  const readerScroll = useRef(0);
  const openGrammar = useCallback((id: GrammarId, section: number | null) => {
    const depth = (history.state as { grammarDepth?: number } | null)?.grammarDepth ?? 0;
    if (grammarAt === undefined) readerScroll.current = scrollY;
    const at = { id, section };
    history.pushState({ grammarDepth: grammarAt === undefined ? 1 : depth + (depth ? 1 : 0) }, "", grammarUrl(at));
    setSelection(null);
    if (audio.playing) audio.toggle();
    setGrammarAt(at);
  }, [audio, grammarAt]);
  // The text's own grammar (Arts for the Confessions), else Plater & White
  const mainGrammar = (text?.grammars[0] ?? "vulgate") as GrammarId;
  const grammarIds = [...new Set(index?.texts.flatMap(t => t.grammars) ?? [])].filter(isGrammarId);
  const openNote = useCallback((n: GrammarNote) => openGrammar(isGrammarId(n.grammar) ? n.grammar : "vulgate", n.section), [openGrammar]);
  const leaveGrammar = useCallback(() => {
    const depth = (history.state as { grammarDepth?: number } | null)?.grammarDepth;
    if (depth) history.go(-depth);
    else go(route);
  }, [go, route]);
  // Back in the reader: where it was
  useLayoutEffect(() => {
    if (grammarAt === undefined && readerScroll.current) {
      scrollTo({ top: readerScroll.current });
      readerScroll.current = 0;
    }
  }, [grammarAt]);

  useEffect(() => {
    if (chapter) document.title = `${chapter.title} ${chapter.chapter} — Learn Latin`;
  }, [chapter]);

  // Space toggles playback; ← / → change chapter (unless typing or a popup is open)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLElement && e.target.closest("input, select, textarea")) return;
      if (e.metaKey || e.ctrlKey || e.altKey || selection || grammarAt !== undefined) return;
      if (e.key === " ") { e.preventDefault(); audio.toggle(); }
      else if (e.key === "ArrowLeft" && prev !== undefined) go(prev);
      else if (e.key === "ArrowRight" && next !== undefined) go(next);
      else if (e.key === "e") toggleEnglish();
      else if (e.key === "g") toggleNotes();
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [audio, prev, next, go, selection, toggleEnglish, toggleNotes, grammarAt]);

  const select = useCallback((token: Token, anchor: HTMLElement, verse: Verse) => {
    const i = verse.tokens.indexOf(token);
    const notes = verse.notes?.filter(n => n.tokens.includes(i)) ?? [];
    setSelection({ kind: "word", token, verse, notes, anchor, seq: ++selectionSeq });
  }, []);
  const selectVerse = useCallback((verse: Verse, anchor: HTMLElement) =>
    setSelection({ kind: "verse", verse, anchor, seq: ++selectionSeq }), []);
  const closePopup = useCallback(() => setSelection(null), []);

  // The compact top bar shows once the masthead has scrolled out of view
  const masthead = useRef<HTMLElement>(null);
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const el = masthead.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => setScrolled(!e!.isIntersecting));
    io.observe(el);
    return () => io.disconnect();
  }, [grammarAt]);

  const current = chapter && chapter.text === route.text && chapter.chapter === route.chapter ? chapter : undefined;

  // Remember the chapter, and the verse being played in it
  useEffect(() => {
    const prev = loadPosition();
    const same = prev?.text === route.text && prev.chapter === route.chapter;
    savePosition({ text: route.text, chapter: route.chapter, ...(same && prev.verse !== undefined ? { verse: prev.verse } : {}) });
  }, [route.text, route.chapter]);
  const playingVerse = audio.playing && current ? current.verses[audio.verseIndex]?.verse : undefined;
  useEffect(() => {
    if (current && playingVerse !== undefined) savePosition({ text: current.text, chapter: current.chapter, verse: playingVerse });
  }, [current, playingVerse]);

  // Reopened where a verse was last played: bring it into view and cue it, so play continues from there
  const resume = useRef(start.resumeVerse);
  const { cue } = audio;
  useEffect(() => {
    const verse = resume.current;
    if (verse === undefined || !current) return;
    resume.current = undefined;
    if (current.text !== start.route.text || current.chapter !== start.route.chapter) return;   // moved on already
    const i = current.verses.findIndex(v => v.verse === verse);
    if (i < 0) return;
    cue(i);
    document.getElementById(`v-${verse}`)?.scrollIntoView({ block: "center" });
  }, [current, cue, start]);

  if (grammarAt !== undefined) {
    return <GrammarPage id={grammarAt.id} section={grammarAt.section} onOpen={s => openGrammar(grammarAt.id, s)} onBack={leaveGrammar}
      backLabel={`${text?.title ?? "Back"} ${route.chapter}`} />;
  }

  const switches = (
    <>
      <button className="toggle" role="switch" aria-checked={showEnglish} onClick={toggleEnglish}
        title="Show or hide the English translation (E)">
        <span className="toggle-track" aria-hidden="true"><span className="toggle-thumb" /></span>
        English
      </button>
      <button className="toggle" role="switch" aria-checked={showNotes} onClick={toggleNotes}
        title="Mark words the grammars comment on (G)">
        <span className="toggle-track" aria-hidden="true"><span className="toggle-thumb" /></span>
        Grammar
      </button>
    </>
  );

  return (
    <>
      <TopBar visible={scrolled} texts={index?.texts} route={route} onGo={go} grammars={grammarIds}
        onOpenGrammar={id => openGrammar(id, null)}>
        {switches}
      </TopBar>
      <header className="masthead" ref={masthead}>
        <h1>{text?.title ?? ""} <span className="chapter-no">{route.chapter}</span>
          {text?.aka && <span className="book-aka">{text.aka} {route.chapter}</span>}</h1>
        <div className="masthead-tools">
        {switches}
        <a className="grammar-link" href={grammarUrl({ id: mainGrammar, section: null })} title={GRAMMARS[mainGrammar].title}
          onClick={e => { e.preventDefault(); openGrammar(mainGrammar, null); }}>§ Grammar</a>
        {index && index.texts.length > 1 && (
          <label className="chapter-select">
            <span className="visually-hidden">Book</span>
            <select value={route.text} onChange={e => {
              const t = index.texts.find(x => x.id === e.target.value);
              if (t?.chapters[0]) go({ text: t.id, chapter: t.chapters[0].chapter });
            }}>
              {groups(index.texts).map(([group, ts]) => (
                <optgroup key={group} label={group}>
                  {/* The works' English names are long ("The Consolation of Philosophy") and widen the menu; the title
                      under the heading still gives them */}
                  {ts.map(t => <option key={t.id} value={t.id}>{t.aka && t.group === "Biblia Sacra" ? `${t.title} (${t.aka})` : t.title}</option>)}
                </optgroup>
              ))}
            </select>
          </label>
        )}
        {chapters.length > 0 && (
          <label className="chapter-select">
            <span className="visually-hidden">{unit}</span>
            <select value={route.chapter} onChange={e => go({ text: route.text, chapter: Number(e.target.value) })}>
              {chapters.map(c => <option key={c} value={c}>{unit} {c}</option>)}
            </select>
          </label>
        )}
        </div>
      </header>

      <main className="page">
        {error && <p className="error">Couldn’t load this chapter: {error}</p>}
        {!current && !error && <p className="loading">Loading…</p>}
        {current && (
          <Reader
            chapter={current}
            audio={audio}
            selectedToken={selection?.kind === "word" ? selection.token : null}
            showEnglish={showEnglish}
            showNotes={showNotes}
            onSelect={select}
            onVerseNotes={selectVerse}
          />
        )}
      </main>

      <PlayerBar
        title={`${text?.title ?? ""} ${route.chapter}`.trim()}
        playing={audio.playing}
        verse={current && audio.verseIndex >= 0 ? current.verses[audio.verseIndex]?.verse : undefined}
        verseCount={current?.verses.length}
        verseNumber={current && audio.verseIndex >= 0 ? current.verses[audio.verseIndex]?.number : undefined}
        verseWord={text?.unit === "Book" ? "Section" : "Verse"}
        canPlay={!!current?.verses.some(v => v.audio)}
        onToggle={audio.toggle}
        prev={prev && label(prev)}
        next={next && label(next)}
        onPrev={() => prev && go(prev)}
        onNext={() => next && go(next)}
      />

      {selection?.kind === "word" && current && (
        <WordPopup
          key={selection.seq}
          token={selection.token}
          anchor={selection.anchor}
          words={current.words}
          notes={showNotes ? selection.notes : []}
          onOpenGrammar={openNote}
          onClose={closePopup}
        />
      )}
      {selection?.kind === "verse" && (
        <VerseNotesPopup
          key={selection.seq}
          title={selection.verse.ref}
          notes={selection.verse.notes?.filter(n => !n.tokens.length) ?? []}
          anchor={selection.anchor}
          onOpen={openNote}
          onClose={closePopup}
        />
      )}
    </>
  );
}
