/** Latin text normalization shared by the generator and the frontend. No Node dependencies. */

/** Strip diacritics (macrons, breves, diaeresis), lowercase, and fold orthographic variants:
 *  j → i, æ → ae, œ → oe. Keeps u/v distinct, as both Wiktionary and Lewis & Short do. */
export function lookupKey(s: string): string {
  return s
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .replace(/j/g, "i")
    .replace(/æ/g, "ae")
    .replace(/œ/g, "oe")
    .replace(/[ˈ'’]/g, "")
    .trim();
}

/** Filesystem- and URL-safe slug for a lookup key: runs of anything outside [a-z0-9-] become "_".
 *  Distinct words can share a slug ("a.d." and "a d"); endpoint files hold an array for that reason. */
export function slug(s: string): string {
  const k = lookupKey(s).replace(/[^a-z0-9-]+/g, "_").replace(/^_+|_+$/g, "");
  return k || "_";
}

const ENCLITICS = ["que", "ne", "ve", "ce"] as const;

/** Lookup keys to try for a token from running text, most specific first:
 *  "Dixitque" → ["dixitque", "dixit"]. A real word ending in -que/-ne (e.g. "quoque", "bene")
 *  is tried whole first, so the caller should stop at the first hit. */
export function lookupCandidates(token: string): string[] {
  const k = lookupKey(token).replace(/[^\p{L}-]/gu, "");
  const out = [k];
  for (const e of ENCLITICS) {
    if (k.length > e.length + 1 && k.endsWith(e)) out.push(k.slice(0, -e.length));
  }
  return out;
}

/** Other spellings of a lookup key in editions that write consonantal v as u ("uultus", "seruus", "breui")
 *  and capital U as V ("Vt", "Vxoris"): the key with v for each u before a vowel (not after q, g or s, as
 *  in "quae", "sanguis", "suadeo"), and u for v before a consonant. At most 16, the original excluded;
 *  try them only when the key itself has no hits. */
export function spellingVariants(key: string): string[] {
  const k = key.replace(/v(?=[^aeiouy]|$)/g, "u");
  const at: number[] = [];
  for (let i = 0; i < k.length - 1; i++) if (k[i] === "u" && /[aeiouy]/.test(k[i + 1]!) && !/[qgs]/.test(k[i - 1] ?? "")) at.push(i);
  const out = new Set<string>();
  for (let mask = 0; mask < 1 << Math.min(at.length, 4); mask++) {
    const cs = [...k];
    at.forEach((i, b) => { if (mask & (1 << b)) cs[i] = "v"; });
    out.add(cs.join(""));
  }
  out.delete(key);
  return [...out];
}
