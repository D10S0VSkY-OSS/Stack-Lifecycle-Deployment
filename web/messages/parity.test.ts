import { describe, expect, it } from "vitest";
import { format, type Values } from "@/lib/i18n";
import { LOCALES } from "@/lib/locales";
import { de } from "./de";
import { en } from "./en";
import { es } from "./es";
import { fr } from "./fr";
import { pt } from "./pt";

const CATALOGS = { es, en, fr, de, pt };

function leaves(node: unknown, path: string[] = []): [string, string][] {
  if (typeof node === "string") return [[path.join("."), node]];
  if (typeof node !== "object" || node === null) return [];
  return Object.entries(node).flatMap(([key, value]) => leaves(value, [...path, key]));
}

/** The arguments a message reads, at the top level only (`{name}`, `{name, plural, …}`):
 * words in plural/select option bodies (`f {Nueva}`) are wording, not arguments. */
function argumentsOf(text: string): Set<string> {
  const found = new Set<string>();
  let depth = 0;
  for (let i = 0; i < text.length; i++) {
    const char = text[i];
    if (char === "{") {
      const name = depth === 0 ? /^\{(\w+)(?=[,}])/.exec(text.slice(i))?.[1] : undefined;
      if (name) found.add(name);
      depth++;
    } else if (char === "}") depth--;
  }
  return found;
}

// Grammar only: a language without gender agreement may drop the select; never add it.
const DROPPABLE = new Set(["gender"]);

const dummy = (text: string, gender: string, count: number): Values =>
  Object.fromEntries([...argumentsOf(text)].map((n) => [n, n === "gender" ? gender : count]));

/** Rendered with every gender and plural form: what braces are left over. */
const leftover = (text: string) =>
  ["m", "f", "n"].flatMap((g) =>
    [0, 1, 5].map((c) => format(text, dummy(text, g, c)).replace(/[^{}]/g, "")),
  );

const spanish = new Map(leaves(es));

describe.each(LOCALES.filter((l) => l !== "es"))("%s messages", (locale) => {
  const mine = new Map(leaves(CATALOGS[locale]));

  it("has exactly the Spanish keys", () => {
    expect([...mine.keys()].sort()).toEqual([...spanish.keys()].sort());
  });

  it("reads the same placeholders per key", () => {
    const wrong = [...spanish].filter(([key, source]) => {
      const want = argumentsOf(source);
      const got = argumentsOf(mine.get(key) ?? "");
      const added = [...got].some((n) => !want.has(n));
      const lost = [...want].some((n) => !got.has(n) && !DROPPABLE.has(n));
      return added || lost;
    });
    expect(wrong.map(([key]) => key)).toEqual([]);
  });

  it("renders every message without stray braces", () => {
    const broken = [...mine].filter(
      ([key, text]) => leftover(text).join() !== leftover(spanish.get(key) ?? "").join(),
    );
    expect(broken.map(([key]) => key)).toEqual([]);
  });

  it("gives each preset a gender its messages can select", () => {
    const genders = [...mine].filter(([key]) => /^projectTerm\.presets\.\w+\.gender$/.test(key));
    expect(genders.length).toBeGreaterThan(0);
    expect(genders.filter(([, g]) => !["m", "f", "n"].includes(g))).toEqual([]);
  });
});
