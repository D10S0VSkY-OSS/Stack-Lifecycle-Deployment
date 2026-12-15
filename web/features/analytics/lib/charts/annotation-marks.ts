/** Dated notes drawn as vertical lines on time charts (category axis of `date` buckets). */
import type { ChartAnnotation, ChartColours, EChartsOption } from "../chart-input";

/** The time column the API names in every series table (day `YYYY-MM-DD`, month `YYYY-MM`). */
export const TIME_COLUMN = "date";

/** One line per note, on the bucket that contains its day; notes outside the axis are left out. */
export function annotationMarks(
  categories: string[],
  notes: ChartAnnotation[],
): { xAxis: string; name: string }[] {
  const marks: { xAxis: string; name: string }[] = [];
  for (const note of notes) {
    const bucket = categories.find((category) => note.day.startsWith(category));
    if (bucket) marks.push({ xAxis: bucket, name: note.text });
  }
  return marks;
}

/** markLine items for the notes, styled apart from the dashed reference lines. */
export function annotationLines(
  categories: string[],
  notes: ChartAnnotation[],
  colours: ChartColours,
): EChartsOption[] {
  return annotationMarks(categories, notes).map((mark) => ({
    ...mark,
    lineStyle: { type: "solid", color: colours.muted, width: 1 },
    label: { formatter: mark.name, position: "insideEndTop", color: colours.text, fontSize: 11 },
  }));
}
