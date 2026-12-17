export const STEPS = ["project", "git", "cloud", "stack", "deploy"] as const;
export type Step = (typeof STEPS)[number];
export type Done = Record<Step, boolean>;

/** Where to take the person: the first step neither done nor skipped. */
export const nextStep = (done: Done, skipped: ReadonlySet<Step>): Step =>
  STEPS.find((step) => !done[step] && !skipped.has(step)) ?? "deploy";

/** What is missing for a first deployment; Git is optional, public repositories need none. */
export const pending = (done: Done) => STEPS.filter((step) => step !== "git" && !done[step]).length;
