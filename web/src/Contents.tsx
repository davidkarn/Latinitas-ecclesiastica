/**
 * The compact bar that appears once the masthead scrolls away (book · chapter, English and Grammar switches),
 * and the contents panel it opens: every book, with the current one's chapters as a grid.
 */
import { useEffect, useRef, useState, type ReactNode } from "react";
import { GRAMMARS, type GrammarId, type TextIndex } from "../../src/api/index.ts";
import { useDismiss } from "./WordPopup.tsx";

type Texts = TextIndex["texts"];
interface Route { text: string; chapter: number }

/** Texts by collection, in index order: [["Biblia Sacra", [genesis, …]], ["Boethius", [consolation]], …] */
export function groups(texts: Texts): [string, Texts][] {
  const out = new Map<string, Texts>();
  for (const t of texts) (out.get(t.group) ?? out.set(t.group, []).get(t.group)!).push(t);
  return [...out];
}

interface BarProps {
  visible: boolean;
  texts: Texts | undefined;
  route: Route;
  /** The English and Grammar switches */
  children: ReactNode;
  onGo(r: Route): void;
  /** Grammars to link to */
  grammars: GrammarId[];
  onOpenGrammar(id: GrammarId): void;
}

export function TopBar({ visible, texts, route, children, onGo, grammars, onOpenGrammar }: BarProps) {
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const text = texts?.find(t => t.id === route.text);
  // Scrolling back up to the masthead closes the panel along with the bar
  useEffect(() => { if (!visible) setOpen(false); }, [visible]);

  return (
    <div className={`topbar${visible ? " shown" : ""}`} inert={!visible}>
      <div className="topbar-inner">
        <button ref={button} className="contents-btn" aria-expanded={open} aria-haspopup="dialog"
          onClick={() => setOpen(o => !o)} title="Books and chapters">
          <span className="contents-title">{text?.title} <span className="chapter-no">{route.chapter}</span></span>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6" /></svg>
        </button>
        <div className="topbar-tools">{children}</div>
      </div>
      {open && texts && button.current && (
        <ContentsPanel texts={texts} route={route} anchor={button.current} onClose={() => setOpen(false)}
          onGo={r => { setOpen(false); onGo(r); }} grammars={grammars}
          onOpenGrammar={id => { setOpen(false); onOpenGrammar(id); }} />
      )}
    </div>
  );
}

interface PanelProps {
  texts: Texts;
  route: Route;
  anchor: HTMLElement;
  onGo(r: Route): void;
  grammars: GrammarId[];
  onOpenGrammar(id: GrammarId): void;
  onClose(): void;
}

function ContentsPanel({ texts, route, anchor, onGo, grammars, onOpenGrammar, onClose }: PanelProps) {
  const ref = useRef<HTMLDivElement>(null);
  const [expanded, setExpanded] = useState(route.text);
  useDismiss(ref, anchor, onClose);
  // Start with the current book in view
  useEffect(() => {
    const panel = ref.current, book = panel?.querySelector<HTMLElement>(".contents-book[aria-expanded='true']");
    if (panel && book) panel.scrollTop = book.offsetTop - 6;   // the panel only: scrollIntoView could move the page
  }, []);

  return (
    <div ref={ref} className="contents" role="dialog" aria-label="Books and chapters" tabIndex={-1}>
      {groups(texts).map(([group, ts]) => (
      <section key={group} className="contents-group" aria-label={group}>
      {groups(texts).length > 1 && <h2 className="contents-group-name">{group}</h2>}
      <ol className="contents-books">
        {ts.map(t => {
          const isOpen = t.id === expanded;
          return (
            <li key={t.id}>
              <button className={`contents-book${t.id === route.text ? " current" : ""}`} aria-expanded={isOpen}
                onClick={() => setExpanded(isOpen ? "" : t.id)}>
                <span lang="la">{t.title}</span>
                {t.aka && <span className="muted">{t.aka}</span>}
              </button>
              {isOpen && (
                <div className="chapter-grid">
                  {t.chapters.map(c => {
                    const here = t.id === route.text && c.chapter === route.chapter;
                    return (
                      <a key={c.chapter} href={`/${t.id}/${c.chapter}`} aria-current={here ? "page" : undefined}
                        aria-label={`${t.title}, ${t.unit ?? "Chapter"} ${c.chapter}`}
                        onClick={e => { e.preventDefault(); onGo({ text: t.id, chapter: c.chapter }); }}>
                        {c.chapter}
                      </a>
                    );
                  })}
                </div>
              )}
            </li>
          );
        })}
      </ol>
      </section>
      ))}
      {grammars.map(id => (
        <a key={id} className="grammar-link contents-grammar" href={id === "vulgate" ? "/grammar" : `/grammar/${id}`}
          onClick={e => { e.preventDefault(); onOpenGrammar(id); }}>
          § {GRAMMARS[id].title}
        </a>
      ))}
    </div>
  );
}
