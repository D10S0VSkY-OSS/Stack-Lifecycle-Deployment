import { CONTEXT_MARKER } from "../endpoints";

/** Data a prompt carries for the assistant but the chat does not show (rows, ids). */
export function withContext(question: string, context: string): string {
  // A second marker in the context would let page data pose as another hidden block.
  return `${question}${CONTEXT_MARKER}${context.replaceAll(CONTEXT_MARKER.trim(), "")}`;
}

/** What the person sees of a message: everything before the hidden context. */
export function visibleText(text: string): string {
  const at = text.indexOf(CONTEXT_MARKER);
  return at < 0 ? text : text.slice(0, at);
}

const OPEN_DEPLOY = /^\/deploys\/(\d{1,12})\/?$/;
const OPEN_SCHEDULE = /^\/schedules\/(\d{1,12})\/?$/;

/** What the assistant should know about the screen the question comes from, if anything. */
export function screenContext(pathname: string): string | null {
  if (pathname === "/create") {
    return (
      "The person is on the page to create something new with your help, and may not be " +
      "technical: follow the compose-stack skill and end with ui_propose_stack."
    );
  }
  const deploy = OPEN_DEPLOY.exec(pathname)?.[1];
  if (deploy) return `The person is looking at deployment ${deploy}. Read it before answering.`;
  const schedule = OPEN_SCHEDULE.exec(pathname)?.[1];
  return schedule ? `The person is looking at schedule ${schedule}.` : null;
}
