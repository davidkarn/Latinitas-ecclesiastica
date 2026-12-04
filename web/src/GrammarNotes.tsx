/** Notes from the grammars (Plater & White's Grammar of the Vulgate, Arts's Syntax of the Confessions): in the
 *  word popup, and in a popup for a whole verse. */
import { useRef } from "react";
import { GRAMMARS, isGrammarId, type GrammarNote } from "../../src/api/index.ts";
import { useDismiss, usePlacement } from "./WordPopup.tsx";

const grammarOf = (n: GrammarNote) => GRAMMARS[isGrammarId(n.grammar) ? n.grammar : "vulgate"];

export function GrammarNotesBox({ notes, onOpen }: { notes: GrammarNote[]; onOpen(note: GrammarNote): void }) {
  const sources = [...new Set(notes.map(n => grammarOf(n).citation))];
  return (
    <section className="grammar-notes" aria-label="Grammar notes">
      {notes.map((n, i) => (
        <article key={i} className="grammar-note">
          <header>
            <span className="label">{n.source === "cited" ? (n.grammar === "arts" ? "Arts on this passage" : "Grammar on this verse") : "Grammar"}</span>
            {/* Plater & White's sections are numbered (§ 23); Arts's are known by their headings */}
            <button className="section-link" onClick={() => onOpen(n)}>{n.grammar === "vulgate" ? `§ ${n.section} · ` : ""}{n.topic}</button>
          </header>
          {n.label && <p className="note-label">{n.label}</p>}
          <blockquote>{n.text}</blockquote>
        </article>
      ))}
      <p className="note-source">From {sources.join("; ")}. Public domain.</p>
    </section>
  );
}

interface PopupProps {
  title: string;
  notes: GrammarNote[];
  anchor: HTMLElement;
  onOpen(note: GrammarNote): void;
  onClose(): void;
}

/** Notes about a verse as a whole (the grammar cites the verse but not particular words in it) */
export function VerseNotesPopup({ title, notes, anchor, onOpen, onClose }: PopupProps) {
  const ref = useRef<HTMLDivElement>(null);
  const style = usePlacement(anchor, ref);
  useDismiss(ref, anchor, onClose);
  return (
    <div ref={ref} className="popup" role="dialog" aria-labelledby="notes-title" tabIndex={-1} style={style}>
      <button className="popup-close" onClick={onClose} aria-label="Close">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
      </button>
      <header className="popup-head">
        <p className="popup-form">Grammar notes</p>
        <h2 id="notes-title">{title}</h2>
      </header>
      <GrammarNotesBox notes={notes} onOpen={onOpen} />
    </div>
  );
}
