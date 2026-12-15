import { type NextRequest, NextResponse } from "next/server";
import { guestEntry } from "@/features/shell/lib/guest-entry";
import { SLD_TOKEN_COOKIE } from "@/lib/server/bff";

/** No session cookie: send the visitor away before the console is drawn (the client
 *  check stays for an expired cookie). */
export function proxy(request: NextRequest) {
  if (request.cookies.has(SLD_TOKEN_COOKIE)) return NextResponse.next();
  const { pathname, search } = request.nextUrl;
  const target = new URL(guestEntry(pathname), request.url);
  if (pathname !== "/") target.searchParams.set("returnTo", pathname + search);
  return NextResponse.redirect(target);
}

// Pages of the console only: public pages, the BFF, assets and files stay open.
export const config = {
  matcher: ["/((?!welcome|auth|api|cli|invitations|w/|_next|.*\\..*).*)"],
};
