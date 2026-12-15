/** What "Nuevo deployment" can work out by itself, kept pure so it is tested apart. */

const NAME_MAX = 100;

/** `pulumi-sqs` + `dev` → `pulumi-sqs-dev`, kept within the API's name rule. */
export function suggestName(stackName: string, environmentSlug: string): string {
  const raw = [stackName, environmentSlug].filter(Boolean).join("-");
  return raw.replace(/[^A-Za-z0-9_-]+/g, "-").replace(/-+/g, "-").replace(/^-|-$/g, "").slice(0, NAME_MAX);
}

/** The suggestion replaces the name only while nobody has typed a different one. */
export function nextName(current: string, previousSuggestion: string, suggestion: string): string {
  return current === "" || current === previousSuggestion ? suggestion : current;
}

type Placed = { name: string; stack_name: string; squad: string; environment: string };

/** True when a deployment you can see already uses that name for that stack, project and
 *  environment (the API's unique key). Deployments you cannot see still answer 409. */
export function nameTaken(deploys: Placed[], wanted: Placed): boolean {
  return deploys.some(
    (d) =>
      d.name === wanted.name &&
      d.stack_name === wanted.stack_name &&
      d.squad === wanted.squad &&
      d.environment === wanted.environment,
  );
}

/** Every tag used in the workspace, once, sorted. */
export function tagSuggestions(deploys: { tags?: string[] | null }[]): string[] {
  return [...new Set(deploys.flatMap((d) => d.tags ?? []))].sort();
}

/** The options of a dropdown, always holding the current value (a clone may name a
 *  branch or file the repo no longer lists). */
export function withCurrent(options: string[], current: string): string[] {
  return !current || options.includes(current) ? options : [current, ...options];
}
