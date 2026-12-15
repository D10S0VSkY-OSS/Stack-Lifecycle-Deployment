import { de } from "@/messages/de";
import { en } from "@/messages/en";
import { es } from "@/messages/es";
import { fr } from "@/messages/fr";
import { pt } from "@/messages/pt";
import { DEFAULT_LOCALE, type Locale } from "./locales";

/**
 * A tiny message lookup with the call shape of next-intl (`t(key, values)`), so the
 * copied components stay readable. One catalogue per language (Spanish is the source);
 * ICU support covers `{name}`, `{count, plural, =0 {…} one {…} other {…}}` with `#`, and
 * `{gender, select, …}`.
 */
export type Values = Record<string, string | number | undefined>;
type Tree = { [key: string]: string | Tree };

const CATALOGS: Record<Locale, Tree> = { es, en, fr, de, pt };

function find(tree: Tree | undefined, path: string): string | undefined {
  const found = path
    .split(".")
    .reduce<string | Tree | undefined>(
      (node, key) => (typeof node === "object" ? node[key] : undefined),
      tree,
    );
  return typeof found === "string" ? found : undefined;
}

/** The language's message; a key it lacks (the parity test forbids it) falls back to es. */
function lookup(path: string, locale: Locale = DEFAULT_LOCALE): string | undefined {
  return find(CATALOGS[locale], path) ?? find(es, path);
}

/** The body of each `{...}` option of a plural block, by selector. */
function pluralOptions(body: string): Map<string, string> {
  const options = new Map<string, string>();
  const pattern = /\s*(=\d+|\w+)\s*\{/g;
  let match: RegExpExecArray | null;
  while ((match = pattern.exec(body))) {
    let depth = 1;
    let end = pattern.lastIndex;
    while (end < body.length && depth) depth += { "{": 1, "}": -1 }[body[end++] ?? ""] ?? 0;
    options.set(match[1] ?? "other", body.slice(pattern.lastIndex, end - 1));
    pattern.lastIndex = end;
  }
  return options;
}

function plural(body: string, count: number): string {
  const options = pluralOptions(body);
  const chosen =
    options.get(`=${count}`) ??
    (count === 1 ? options.get("one") : undefined) ??
    options.get("other");
  return (chosen ?? "").replace(/#/g, String(count));
}

/** `{gender, select, f {…} other {…}}`: the option named by the value, else `other`. */
function select(body: string, value: string): string {
  const options = pluralOptions(body);
  return options.get(value) ?? options.get("other") ?? "";
}

const PLURAL = /\{(\w+), plural,((?:[^{}]|\{[^{}]*\})*)\}/g;
const SELECT = /\{(\w+), select,((?:[^{}]|\{[^{}]*\})*)\}/g;

export function format(template: string, values: Values = {}): string {
  return template
    .replace(SELECT, (_, name: string, body: string) => select(body, String(values[name] ?? "")))
    .replace(PLURAL, (_, name: string, body: string) => plural(body, Number(values[name] ?? 0)))
    .replace(/\{(\w+)\}/g, (whole, name: string) =>
      values[name] === undefined ? whole : String(values[name]),
    );
}

/** What a workspace calls its projects: words plus the gender the language agrees with
 * (custom words are m or f; a German preset may be n). */
export type TermWords = { singular: string; plural: string; gender: "m" | "f" | "n" };

const GENDERS: Record<string, TermWords["gender"]> = { m: "m", f: "f", n: "n" };

const capital = (word: string) => word.charAt(0).toLocaleUpperCase() + word.slice(1);

/** The values every term-aware message reads: `{term}`, `{Terms}`, `{gender, select, …}`. */
export function termValues(words: TermWords): Values {
  return {
    term: words.singular,
    terms: words.plural,
    Term: capital(words.singular),
    Terms: capital(words.plural),
    gender: words.gender,
  };
}

/** A preset's words in the UI's language; undefined for an unknown key. */
export function presetWords(key: string, locale: Locale = DEFAULT_LOCALE): TermWords | undefined {
  const word = (part: string) => lookup(`projectTerm.presets.${key}.${part}`, locale);
  const singular = word("singular");
  if (singular === undefined) return undefined;
  return { singular, plural: word("plural") ?? singular, gender: GENDERS[word("gender") ?? ""] ?? "m" };
}

const FALLBACK: TermWords = { singular: "proyecto", plural: "proyectos", gender: "m" };

/** The message in that language, with the default term unless values bring the workspace's. */
export function translate(path: string, values?: Values, locale: Locale = DEFAULT_LOCALE): string {
  const template = lookup(path, locale);
  const term = termValues(presetWords("project", locale) ?? FALLBACK);
  return template === undefined ? path : format(template, { ...term, ...values });
}
