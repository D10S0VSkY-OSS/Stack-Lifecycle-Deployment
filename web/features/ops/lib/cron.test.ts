import { describe, expect, it } from "vitest";
import { isValidCron } from "./cron";

describe("cron check", () => {
  it.each(["0 6 * * 1-5", "*/15 * * * *", "0 0 1,15 * mon-fri", " 5 4 * * 0 "])(
    "accepts %s",
    (cron) => expect(isValidCron(cron)).toBe(true),
  );

  it.each(["", "* * * *", "* * * * * *", "0 6 * * 1-5; rm", "a b c d e!"])(
    "rejects %s",
    (cron) => expect(isValidCron(cron)).toBe(false),
  );
});
