/** Preview of an ASL colour index: RGB with 2 bits per channel (16*R + 4*G + B). */

export interface ColorPreview {
  index: number;
  /** Palette name for the index, when the catalog knows one. */
  name: string | null;
  /** CSS colour of the swatch. */
  css: string;
}

export function swatchColor(index: number): string {
  const r = ((index >> 4) & 3) * 85;
  const g = ((index >> 2) & 3) * 85;
  const b = (index & 3) * 85;
  return `rgb(${r} ${g} ${b})`;
}

export function previewColor(index: number, names: Record<string, number>): ColorPreview {
  const name = Object.entries(names).find(([, value]) => value === index)?.[0] ?? null;
  return { index, name, css: swatchColor(index) };
}

export function previewText(preview: ColorPreview): string {
  return preview.name ? `Index ${preview.index} · ${preview.name}` : `Index ${preview.index}`;
}
