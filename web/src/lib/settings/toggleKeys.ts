/** Controls that toggle the fixed screen mode (`screen_mode = true` on a key). */

type Tree = Record<string, unknown>;

const isTree = (value: unknown): value is Tree =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

export function toggleKeys(config: unknown): string[] {
  const found = new Set<string>();
  const walk = (node: unknown): void => {
    if (!isTree(node)) return;
    for (const [key, value] of Object.entries(node)) {
      if (key === 'keys' && isTree(value)) {
        for (const [control, entry] of Object.entries(value)) {
          if (isTree(entry) && entry.screen_mode) found.add(control);
        }
      } else {
        walk(value);
      }
    }
  };
  walk(isTree(config) ? config.mapping : null);
  return [...found].sort();
}
