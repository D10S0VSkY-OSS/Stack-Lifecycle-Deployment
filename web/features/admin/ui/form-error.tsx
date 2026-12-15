/** API error of a mutation, read out to screen readers. */
export function FormError({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <p className="text-sm text-destructive" role="alert">
      {error instanceof Error ? error.message : String(error)}
    </p>
  );
}
