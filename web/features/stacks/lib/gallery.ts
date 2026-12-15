/** The original SLD image gallery, served from public/static/assets/img/gallery.
 *  A stack keeps the picked image in icon_path, in the same form the v1 dashboard stored. */
export const GALLERY_PREFIX = "/static/assets/img/gallery/";
export const GALLERY_FLAVORS = ["AWS", "Azure", "GCP", "Custom"] as const;
export type GalleryFlavor = (typeof GALLERY_FLAVORS)[number];
/** flavor -> category ("" when flat) -> file names; generated from the folder. */
export type GalleryIndex = Record<GalleryFlavor, Record<string, string[]>>;

// Same rule as sld-api-backend/src/stacks/domain/icons.py: one of our files, never a URL.
const PATH = /^\/static\/assets\/img\/gallery\/(?:[A-Za-z0-9 ._+&(),-]+\/){1,2}[A-Za-z0-9 ._+&(),-]+\.svg$/;

export const isGalleryPath = (path: string | null | undefined): path is string =>
  PATH.test(path ?? "") && !(path ?? "").includes("..");

export function galleryPath(flavor: GalleryFlavor, category: string, file: string): string {
  return GALLERY_PREFIX + [flavor, category, file].filter(Boolean).join("/");
}

/** What the browser fetches: each segment escaped (names hold spaces and &). */
export const galleryUrl = (path: string): string =>
  path.split("/").map(encodeURIComponent).join("/");

/** "Amazon-Simple-Queue-Service.svg" -> "Amazon Simple Queue Service". */
export const galleryLabel = (file: string): string =>
  file.replace(/\.svg$/, "").replace(/[-_]+/g, " ").trim();

export type GalleryItem = { path: string; label: string; category: string };

/** A flavor's images whose name or category contains the query, case-insensitive. */
export function searchGallery(index: GalleryIndex, flavor: GalleryFlavor, query: string): GalleryItem[] {
  const q = query.trim().toLowerCase();
  return Object.entries(index[flavor] ?? {}).flatMap(([category, files]) =>
    files
      .map((file) => ({ path: galleryPath(flavor, category, file), label: galleryLabel(file), category }))
      .filter((item) => !q || item.label.toLowerCase().includes(q) || category.toLowerCase().includes(q)),
  );
}
