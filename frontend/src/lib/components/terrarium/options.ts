/** Catalogue entries as the option map used by the shared segmented choice. */
export function optionMap(entries: { id: string; label: string; hint: string }[]): Record<string, { label: string; hint: string }> {
  return Object.fromEntries(entries.map((e) => [e.id, { label: e.label, hint: e.hint }]));
}
