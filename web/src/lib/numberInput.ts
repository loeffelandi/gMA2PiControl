/** Stop the mouse wheel from stepping a focused number field. The page keeps scrolling. */

export function guardNumberInputs(root: Document | HTMLElement = document): () => void {
  const onWheel = (event: Event) => {
    if (!(event instanceof WheelEvent)) return;
    const target = event.target;
    if (!(target instanceof HTMLInputElement) || target.type !== 'number') return;
    const active = root instanceof Document ? root.activeElement : root.ownerDocument?.activeElement;
    if (active !== target) return;
    event.preventDefault();
    target.blur();
  };
  root.addEventListener('wheel', onWheel, { capture: true, passive: false });
  return () => root.removeEventListener('wheel', onWheel, { capture: true });
}
