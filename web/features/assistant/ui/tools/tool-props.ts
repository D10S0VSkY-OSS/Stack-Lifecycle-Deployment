export type ToolResult = { text: string; error?: string };

/** What every tool renderer gets: the raw call, its result once it arrives, and the chat. */
export type ToolProps = {
  name: string;
  args: string;
  result?: ToolResult;
  running: boolean;
  send: (text: string) => void;
  /** Text of the next user message after this call, if the person already answered. */
  followUp?: string;
  /** True once if this call's result arrived live in this session (never on replay). */
  claimLive?: () => boolean;
};
