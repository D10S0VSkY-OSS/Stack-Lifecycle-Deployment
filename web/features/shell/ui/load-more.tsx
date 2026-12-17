"use client";

import { useReveal } from "@sld/ui/use-reveal";

/** The end of a list that is not a table: asks for the next page as it comes into view. */
export function LoadMore({ hasMore, loadMore }: { hasMore: boolean; loadMore: () => void }) {
  const { sentinel } = useReveal(0, { hasMore, onEndReached: loadMore });
  return hasMore ? <div aria-hidden className="h-px" ref={sentinel} /> : null;
}
