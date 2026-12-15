/** Where a visitor without a session goes: the home sends them to the public landing,
 *  any other page straight to sign-in. */
export const guestEntry = (pathname: string): string =>
  pathname === "/" ? "/welcome" : "/auth/login";
