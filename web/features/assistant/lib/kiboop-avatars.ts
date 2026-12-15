/** The four OpenDots avatars (MIT, see public/kiboops/LICENSE) a person can pick. */
export const AVATARS = ["blue", "mint", "orange", "purple"] as const;
export type Avatar = (typeof AVATARS)[number];
export const DEFAULT_AVATAR: Avatar = "blue";

type Box = readonly [x0: number, x1: number, y0: number, y1: number];
/** Where the parts sit, in the 512px originals: the painted-out eyes (scripts/kiboop_bodies.py
 * keeps the same boxes) and the shoulder the cut-off right arm turns around to wave. */
type Parts = {
  eyes: readonly [Box, Box];
  shoulder: readonly [x: number, y: number];
  /** How far up the arm goes to wave, in degrees: the star's own point would hide it higher. */
  reach: number;
};

export const KIBOOP_PARTS: Record<Avatar, Parts> = {
  blue: { eyes: [[157, 205, 208, 271], [305, 353, 208, 270]], shoulder: [434, 302], reach: -125 },
  mint: { eyes: [[173, 213, 231, 282], [296, 332, 231, 282]], shoulder: [416, 300], reach: -125 },
  orange: { eyes: [[177, 217, 193, 245], [309, 348, 172, 223]], shoulder: [400, 284], reach: -125 },
  purple: { eyes: [[156, 204, 196, 254], [304, 352, 196, 254]], shoulder: [416, 308], reach: -75 },
};
