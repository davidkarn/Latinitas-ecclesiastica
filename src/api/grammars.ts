/** The grammars whose notes appear in the reader. Each is a GrammarFile at paths.grammar(id), read whole at
 *  /grammar (Plater & White) or /grammar/<id>; a GrammarNote names the one it comes from. */
export const GRAMMARS = {
  vulgate: {
    title: "A Grammar of the Vulgate",
    citation: "W. E. Plater & H. J. White, A Grammar of the Vulgate (Oxford, 1926)",
  },
  arts: {
    title: "The Syntax of the Confessions",
    citation: "M. R. Arts, The Syntax of the Confessions of Saint Augustine (Washington, 1927)",
  },
} as const;

export type GrammarId = keyof typeof GRAMMARS;
export const isGrammarId = (s: string): s is GrammarId => s in GRAMMARS;
