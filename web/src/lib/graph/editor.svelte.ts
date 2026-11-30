/**
 * State and operations of one open graph.
 *
 * The canvas, the inspector and the list view are thin: everything they do to
 * a graph goes through this class, so a wire made by dragging, by the source
 * list or by the keyboard is the same model change, checked the same way.  The
 * class edits through `edit`, which is the draft of the shared `ConfigStore`
 * (undo, save, conflict handling live there); without `edit` the graph is
 * read-only.
 */

import { indexTypes, paramValue, resolvePorts } from './catalog';
import type { GraphCatalog, GraphNodeType } from './catalog';
import {
  brokenWires,
  candidateTargets,
  checkConnection,
  missingInputs,
  sourceChoices,
  stateLessLoops,
  type Candidate,
  type SourceChoice,
} from './check';
import type { ErrorTarget } from './errors';
import { nodeError } from './errors';
import {
  GRID,
  arrange,
  boundsOf,
  clampZoom,
  fitView,
  freeSpot,
  placeNodes,
  snap,
  zoomAt,
  type PlacedNode,
  type Point,
  type View,
} from './layout';
import {
  addNode,
  connect,
  copyNodes,
  disconnect,
  idStem,
  moveNodes,
  parseRef,
  pasteClip,
  refOf,
  removeNodes,
  setParam,
  uniqueId,
  type Clip,
  type GraphModel,
  type PortRef,
} from './model';
import { editableParams } from './catalog';
import { blockLayout } from './blocks';
import { deviceOf, type DeviceContext, type DeviceTag } from './devices';
import {
  admittedFunctions,
  functionsOf,
  nodesOf,
  pruneFunctionSelection,
  visibleFunctions,
  type GraphFunction,
} from './functions';
import { nodeDetail } from './nodeDetail';
import { validateValue } from '../settings/validate';

export interface EditorOptions {
  graphId: () => string;
  model: () => GraphModel | null;
  catalog: () => GraphCatalog | null;
  /** Apply a change to the draft; `null` makes the editor read-only. */
  edit: ((change: (model: GraphModel) => GraphModel) => void) | null;
  /** The last rejected write, to mark the node, port or field it concerns. */
  error?: () => (ErrorTarget & { message: string }) | null;
  /** Configured devices, to mark which device a node belongs to. */
  devices?: () => DeviceContext | null;
}

export interface PendingReplace {
  source: PortRef;
  target: PortRef;
  /** The wire (`node.output`) the target input has now. */
  replaces: string;
}

export class GraphEditor {
  private readonly options: EditorOptions;

  selection = $state.raw<string[]>([]);
  /** Selected wire, named by its input (`node.input`). */
  selectedWire = $state<string | null>(null);
  view = $state.raw<View>({ x: 0, y: 0, zoom: 1 });
  size = $state.raw({ width: 800, height: 520 });
  /** Output a wire is being made from (by click or by dragging). */
  armed = $state.raw<PortRef | null>(null);
  /** Pointer position (graph coordinates) while a wire is dragged. */
  cursor = $state.raw<Point | null>(null);
  nodeDrag = $state.raw<{ ids: string[]; dx: number; dy: number } | null>(null);
  /** Why the last action was refused, or what it changed. */
  notice = $state<string | null>(null);
  pendingReplace = $state.raw<PendingReplace | null>(null);
  clip = $state.raw<Clip | null>(null);
  /** Selected devices; none = no device filter. */
  deviceFilters = $state.raw<string[]>([]);
  /** Selected functions (ids of `functions`); none = every admitted function. */
  functionFilters = $state.raw<string[]>([]);
  /**
   * What the filters showed when they last changed: the visible node ids and
   * every node id that existed then.  A node that did not exist yet (just
   * added, pasted, restored) counts as visible, so editing never hides a node.
   * `null` without a filter.
   */
  private filterView = $state.raw<{ visible: ReadonlySet<string>; known: ReadonlySet<string> } | null>(null);
  /**
   * Positions of the filtered view (functions as blocks).  Only the view uses
   * them; the draft keeps its own coordinates.  `null` without a filter.
   */
  private overlay = $state.raw<Record<string, Point> | null>(null);

  constructor(options: EditorOptions) {
    this.options = options;
  }

  get readOnly(): boolean {
    return this.options.edit === null;
  }

  get graphId(): string {
    return this.options.graphId();
  }

  get catalog(): GraphCatalog | null {
    return this.options.catalog();
  }

  types = $derived.by(() => {
    const catalog = this.options.catalog();
    return catalog ? indexTypes(catalog) : new Map<string, GraphNodeType>();
  });

  /** The graph as stored in the draft, without a drag in progress. */
  model = $derived.by(() => this.options.model());

  /** The graph with the positions of the filtered view, if a filter is active. */
  private arranged = $derived.by(() => {
    const model = this.model;
    const overlay = this.overlay;
    return model && overlay ? moveNodes(model, overlay) : model;
  });

  /** The graph as drawn: a node drag in progress already moves its nodes. */
  shown = $derived.by(() => {
    const model = this.arranged;
    const drag = this.nodeDrag;
    const catalog = this.options.catalog();
    if (!model || !catalog || !drag) return model;
    const placed = placeNodes(model, catalog);
    const positions: Record<string, Point> = {};
    for (const node of placed) {
      if (drag.ids.includes(node.id)) {
        positions[node.id] = { x: snap(node.box.x + drag.dx), y: snap(node.box.y + drag.dy) };
      }
    }
    return moveNodes(model, positions);
  });

  placed = $derived.by((): PlacedNode[] => {
    const catalog = this.options.catalog();
    return this.shown && catalog ? placeNodes(this.shown, catalog) : [];
  });

  /** Nodes placed as the draft stores them: no filtered view, no drag in progress. */
  storedPlaced = $derived.by((): PlacedNode[] => {
    const catalog = this.options.catalog();
    return this.model && catalog ? placeNodes(this.model, catalog) : [];
  });

  /** The functions of the graph, from the draft (not from a drag in progress). */
  functions = $derived.by((): GraphFunction[] =>
    this.model
      ? functionsOf(this.model, {
          typeLabel: (id) => nodeDetail(this, id).typeLabel,
          // The device is in the filter already; the name keeps what tells functions apart.
          detail: (id) => {
            const { tag, text } = nodeDetail(this, id);
            const prefix = tag ? `${tag.name} · ` : '';
            return prefix && text.startsWith(prefix) ? text.slice(prefix.length) : text === tag?.name ? '' : text;
          },
        })
      : [],
  );

  private nodeDevice = (id: string): string | null => this.deviceOf(id)?.name ?? null;

  /** Devices named by at least one node (plus a chosen one that is gone), with their colour. */
  deviceChips = $derived.by((): { name: string; color: string }[] => {
    const chips = new Map<string, string>();
    for (const id of Object.keys(this.model?.nodes ?? {})) {
      const tag = this.deviceOf(id);
      if (tag) chips.set(tag.name, tag.color);
    }
    for (const name of this.deviceFilters) if (!chips.has(name)) chips.set(name, 'var(--text-muted)');
    return [...chips].map(([name, color]) => ({ name, color })).sort((a, b) => a.name.localeCompare(b.name));
  });

  /** The functions the user may pick now: those the device filter admits. */
  functionChoices = $derived.by(() =>
    admittedFunctions(this.functions, this.nodeDevice, this.deviceFilters).map(({ id, name, group }) => ({
      id,
      name,
      group,
    })),
  );

  get filterActive(): boolean {
    return this.filterView !== null;
  }

  /** Whether a node belongs in the view: always without a filter. */
  passesFilter(id: string): boolean {
    const view = this.filterView;
    return !view || view.visible.has(id) || !view.known.has(id);
  }

  /** Placed nodes that pass the filter. */
  filteredPlaced = $derived.by((): PlacedNode[] =>
    this.filterView ? this.placed.filter((node) => this.passesFilter(node.id)) : this.placed,
  );

  /** Required inputs without a wire. */
  missing = $derived.by(() => {
    const catalog = this.options.catalog();
    return this.model && catalog ? missingInputs(this.model, catalog) : [];
  });

  broken = $derived.by(() => {
    const catalog = this.options.catalog();
    return this.model && catalog ? brokenWires(this.model, catalog) : [];
  });

  /** Members of loops without a state node, as the client sees them. */
  loops = $derived.by(() => {
    const catalog = this.options.catalog();
    return this.model && catalog ? stateLessLoops(this.model, catalog) : [];
  });

  loopNodes = $derived(new Set(this.loops.flat()));

  /** Inputs a wire from the armed output may go to, by `node.input`. */
  candidates = $derived.by((): Map<string, Candidate> => {
    const catalog = this.options.catalog();
    const armed = this.armed;
    if (!this.model || !catalog || !armed) return new Map();
    return new Map(
      candidateTargets(this.model, catalog, armed).map((item) => [
        refOf(item.target.node, item.target.port),
        item,
      ]),
    );
  });

  /** Parameters whose value the catalog's checks refuse, by node: blocks saving. */
  invalidParams = $derived.by((): { node: string; param: string; label: string; message: string }[] => {
    const model = this.model;
    if (!model) return [];
    const found: { node: string; param: string; label: string; message: string }[] = [];
    for (const [id, node] of Object.entries(model.nodes)) {
      const type = this.types.get(node.type);
      if (!type) continue;
      for (const spec of editableParams(type)) {
        const message = validateValue(spec, paramValue(type, node.params, spec.path));
        if (message) found.push({ node: id, param: spec.path, label: spec.label, message });
      }
    }
    return found;
  });

  /** Daemon error of the last save, if it belongs to this graph. */
  error = $derived.by(() => this.options.error?.() ?? null);

  nodeError(node: string): { text: string | null; param: string | null; port: string | null } {
    return nodeError(this.error, this.graphId, node);
  }

  typeOf(node: string): GraphNodeType | undefined {
    const raw = this.model?.nodes[node];
    return raw ? this.types.get(raw.type) : undefined;
  }

  // -------------------------------------------------------------------------
  // Selection

  select(ids: string[], additive = false): void {
    this.selectedWire = null;
    this.selection = additive ? [...new Set([...this.selection, ...ids])] : ids;
  }

  toggle(id: string): void {
    this.selectedWire = null;
    this.selection = this.selection.includes(id)
      ? this.selection.filter((item) => item !== id)
      : [...this.selection, id];
  }

  selectWire(target: string | null): void {
    this.selection = [];
    this.selectedWire = target;
  }

  selectAll(): void {
    this.select(Object.keys(this.model?.nodes ?? {}));
  }

  /** Forget selected nodes that are gone (after undo or a reload). */
  pruneSelection(): void {
    const nodes = this.model?.nodes ?? {};
    const kept = this.selection.filter((id) => id in nodes);
    if (kept.length !== this.selection.length) this.selection = kept;
    if (this.selectedWire && !(this.selectedWire in (this.model?.wires ?? {}))) this.selectedWire = null;
  }

  clearSelection(): void {
    this.selection = [];
    this.selectedWire = null;
    this.disarm();
  }

  /** The node the inspector shows: the only selected one. */
  get focused(): string | null {
    return this.selection.length === 1 ? this.selection[0] : null;
  }

  // -------------------------------------------------------------------------
  // Editing

  private change(change: (model: GraphModel) => GraphModel): boolean {
    if (!this.options.edit) return false;
    this.options.edit(change);
    return true;
  }

  /** Add a node of `typeId`; it lands at `at`, else at the middle of the view, and is selected. */
  addNode(typeId: string, at?: Point): string | null {
    const type = this.types.get(typeId);
    const model = this.model;
    if (!type || !model || this.readOnly) return null;
    const id = uniqueId(Object.keys(model.nodes), idStem(typeId));
    const spot = this.spotFor(at);
    this.change((current) => addNode(current, id, typeId, spot));
    this.select([id]);
    this.notice = null;
    return id;
  }

  /** A grid spot at `at` or the view centre that no node covers. */
  private spotFor(at?: Point): Point {
    const centre = {
      x: this.view.x + this.size.width / 2 / this.view.zoom - 105,
      y: this.view.y + this.size.height / 2 / this.view.zoom - 40,
    };
    const visible = this.filteredPlaced;
    const start = at ?? (visible.length ? centre : freeSpot(visible, centre));
    let spot = freeSpot(visible, start);
    const covers = (point: Point): boolean =>
      visible.some(
        (node) =>
          Math.abs(node.box.x - point.x) < 40 && Math.abs(node.box.y - point.y) < 40,
      );
    while (covers(spot)) spot = { x: spot.x + GRID * 2, y: spot.y + GRID * 2 };
    return spot;
  }

  removeSelection(): void {
    if (this.readOnly) return;
    if (this.selectedWire) {
      const ref = parseRef(this.selectedWire);
      if (ref) this.change((model) => disconnect(model, ref));
      this.selectedWire = null;
      return;
    }
    if (!this.selection.length) return;
    const ids = this.selection;
    this.change((model) => removeNodes(model, ids));
    this.selection = [];
  }

  /** One undo step for a whole drag. */
  startNodeDrag(ids: string[]): void {
    if (this.readOnly) return;
    this.nodeDrag = { ids, dx: 0, dy: 0 };
  }

  updateNodeDrag(dx: number, dy: number): void {
    if (this.nodeDrag) this.nodeDrag = { ...this.nodeDrag, dx, dy };
  }

  endNodeDrag(): void {
    const drag = this.nodeDrag;
    const shown = this.shown;
    this.nodeDrag = null;
    if (!drag || !shown || (drag.dx === 0 && drag.dy === 0)) return;
    const positions: Record<string, Point> = {};
    for (const id of drag.ids) {
      const node = shown.nodes[id];
      if (node && node.x !== undefined && node.y !== undefined) positions[id] = { x: node.x, y: node.y };
    }
    this.commitPositions(positions);
  }

  /**
   * Store new positions: in the draft, or, while a filter is active, only in
   * the view (the draft keeps its coordinates and gets no undo step).
   */
  private commitPositions(positions: Record<string, Point>): void {
    if (this.overlay) this.overlay = { ...this.overlay, ...positions };
    else this.change((model) => moveNodes(model, positions));
  }

  /** Move the selection by grid steps (keyboard). */
  nudge(dx: number, dy: number): void {
    if (this.readOnly || !this.selection.length) return;
    const ids = this.selection;
    const origin = new Map(this.placed.map((node) => [node.id, node.box]));
    const positions: Record<string, Point> = {};
    for (const id of ids) {
      const box = origin.get(id);
      if (box) positions[id] = { x: box.x + dx * GRID, y: box.y + dy * GRID };
    }
    this.commitPositions(positions);
  }

  setParam(node: string, path: string, value: unknown): void {
    const catalog = this.options.catalog();
    if (!catalog || this.readOnly) return;
    let dropped: string[] = [];
    this.change((model) => {
      const next = setParam(model, catalog, node, path, value);
      dropped = next.dropped;
      return next.model;
    });
    this.notice = dropped.length
      ? `Leitungen entfernt, weil die Ports nicht mehr passen: ${dropped.join(', ')}`
      : null;
  }

  // -------------------------------------------------------------------------
  // Wires

  arm(source: PortRef): void {
    if (this.readOnly) return;
    this.selection = [];
    this.selectedWire = null;
    this.armed = source;
    this.notice = null;
  }

  disarm(): void {
    this.armed = null;
    this.cursor = null;
  }

  /** Make a wire; a taken input asks first (`pendingReplace`), a refused wire explains itself in `notice`. */
  connect(source: PortRef, target: PortRef, options: { replace?: boolean } = {}): boolean {
    const catalog = this.options.catalog();
    const model = this.model;
    this.disarm();
    if (!catalog || !model || this.readOnly) return false;
    const verdict = checkConnection(model, catalog, source, target);
    if (!verdict.ok) {
      this.notice = verdict.reason;
      return false;
    }
    if (verdict.replaces && !options.replace) {
      this.pendingReplace = { source, target, replaces: verdict.replaces };
      return false;
    }
    this.notice = null;
    return this.change((current) => connect(current, source, target));
  }

  confirmReplace(): void {
    const pending = this.pendingReplace;
    this.pendingReplace = null;
    if (!pending) return;
    this.notice = null;
    this.change((model) => connect(model, pending.source, pending.target));
  }

  cancelReplace(): void {
    this.pendingReplace = null;
  }

  disconnect(target: PortRef): void {
    this.change((model) => disconnect(model, target));
    if (this.selectedWire === refOf(target.node, target.port)) this.selectedWire = null;
  }

  /** The outputs the source list of an input offers. */
  choicesFor(target: PortRef): SourceChoice[] {
    const catalog = this.options.catalog();
    return this.model && catalog ? sourceChoices(this.model, catalog, target) : [];
  }

  /** The input under a point (graph coordinates), for dropping a dragged wire. */
  inputAt(point: Point, radius = 14): PortRef | null {
    let best: { ref: PortRef; distance: number } | null = null;
    for (const node of this.placed) {
      for (const port of node.inputs) {
        const distance = Math.hypot(port.x - point.x, port.y - point.y);
        if (distance <= radius && (!best || distance < best.distance)) {
          best = { ref: { node: node.id, port: port.name }, distance };
        }
      }
    }
    return best?.ref ?? null;
  }

  // -------------------------------------------------------------------------
  // Copy and paste

  copy(): void {
    if (!this.model || !this.selection.length) return;
    // With a filter the copies are placed as the view shows the nodes.
    this.clip = copyNodes((this.overlay ? this.shown : this.model) ?? this.model, this.selection);
    this.notice = `${this.selection.length} Knoten kopiert`;
  }

  /** Paste below-right of the copied nodes, with new ids; the copies are selected. */
  paste(): void {
    const clip = this.clip;
    if (!clip || !this.model || this.readOnly) return;
    let ids: Record<string, string> = {};
    this.change((model) => {
      const result = pasteClip(model, clip, { x: GRID * 2, y: GRID * 2 });
      ids = result.ids;
      return result.model;
    });
    this.select(Object.values(ids));
    this.notice = null;
  }

  /** Paste a clip (a template) right of everything, or into the middle of an empty view; the new nodes are selected. */
  insert(clip: Clip): string[] {
    if (!this.model || this.readOnly) return [];
    const visible = this.filteredPlaced;
    const origin = visible.length
      ? (() => {
          const box = boundsOf(visible);
          return { x: snap(box.x + box.width + 3 * GRID), y: snap(box.y) };
        })()
      : { x: snap(this.view.x + 40), y: snap(this.view.y + 40) };
    let ids: Record<string, string> = {};
    this.change((model) => {
      const result = pasteClip(model, clip, origin);
      ids = result.ids;
      return result.model;
    });
    const created = Object.values(ids);
    this.select(created);
    this.notice = null;
    return created;
  }

  duplicateSelection(): void {
    this.copy();
    this.paste();
  }

  // -------------------------------------------------------------------------
  // View

  /** The view frames the whole graph until the user zooms or pans. */
  private framing = true;
  /** Frame id of a running zoom-to-node, so a pan or wheel zoom can stop it. */
  private glide = 0;

  private cancelGlide(): void {
    if (!this.glide || typeof cancelAnimationFrame !== 'function') return;
    cancelAnimationFrame(this.glide);
    this.glide = 0;
  }

  /** Ease the view to `next`, keeping `focus` gliding toward the middle of the surface. */
  private glideTo(next: View, focus: Point): void {
    this.cancelGlide();
    const from = this.view;
    const reduce =
      typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduce || typeof requestAnimationFrame !== 'function') {
      this.view = next;
      return;
    }
    const started = performance.now();
    const duration = 380;
    const step = (now: number) => {
      const t = Math.min(1, (now - started) / duration);
      const eased = 1 - (1 - t) ** 3;
      const zoom = from.zoom + (next.zoom - from.zoom) * eased;
      const screenX = (focus.x - from.x) * from.zoom + (this.size.width / 2 - (focus.x - from.x) * from.zoom) * eased;
      const screenY = (focus.y - from.y) * from.zoom + (this.size.height / 2 - (focus.y - from.y) * from.zoom) * eased;
      this.view = {
        zoom,
        x: focus.x - screenX / zoom,
        y: focus.y - screenY / zoom,
      };
      this.glide = t < 1 ? requestAnimationFrame(step) : 0;
    };
    this.glide = requestAnimationFrame(step);
  }

  setSize(width: number, height: number): void {
    if (width <= 0 || height <= 0) return;
    const sameSize = this.size.width === width && this.size.height === height;
    if (!sameSize) this.size = { width, height };
    if (this.framing && this.filteredPlaced.length > 0) this.fit();
  }

  zoomBy(factor: number, anchor?: Point): void {
    this.framing = false;
    this.cancelGlide();
    this.view = zoomAt(this.view, anchor ?? { x: this.size.width / 2, y: this.size.height / 2 }, factor);
  }

  pan(dx: number, dy: number): void {
    this.framing = false;
    this.cancelGlide();
    this.view = { ...this.view, x: this.view.x - dx / this.view.zoom, y: this.view.y - dy / this.view.zoom };
  }

  /**
   * Lay the graph out anew, then show all of it.  Without a filter this is
   * one undo step; with a filter it only rebuilds the blocks of the view.
   */
  arrangeAll(): void {
    const model = this.options.model();
    const catalog = this.options.catalog();
    if (!model || !catalog) return;
    if (this.filterView) {
      this.applyFilters();
      return;
    }
    if (this.change((current) => moveNodes(current, arrange(current, catalog)))) this.fit();
  }

  /** The device a node belongs to, `null` for nodes without one. */
  deviceOf(id: string): DeviceTag | null {
    const node = this.model?.nodes[id];
    return node ? deviceOf(node.params, this.options.devices?.() ?? null) : null;
  }

  // -------------------------------------------------------------------------
  // Filter

  toggleDeviceFilter(name: string): void {
    this.deviceFilters = this.deviceFilters.includes(name)
      ? this.deviceFilters.filter((item) => item !== name)
      : [...this.deviceFilters, name];
    this.reconcileFilters();
  }

  clearDeviceFilters(): void {
    this.deviceFilters = [];
    this.reconcileFilters();
  }

  toggleFunctionFilter(id: string): void {
    this.functionFilters = this.functionFilters.includes(id)
      ? this.functionFilters.filter((item) => item !== id)
      : [...this.functionFilters, id];
    this.reconcileFilters();
  }

  /** Select all functions of a group, or unselect them when all are selected. */
  toggleFunctionGroup(title: string): void {
    const members = this.functionChoices.filter((item) => item.group === title).map((item) => item.id);
    const all = members.length > 0 && members.every((id) => this.functionFilters.includes(id));
    this.functionFilters = all
      ? this.functionFilters.filter((id) => !members.includes(id))
      : [...new Set([...this.functionFilters, ...members])];
    this.reconcileFilters();
  }

  clearFunctionFilters(): void {
    this.functionFilters = [];
    this.reconcileFilters();
  }

  /** Apply stored filters; unknown devices and functions are dropped. */
  restoreFilters(devices: readonly string[], functions: readonly string[]): void {
    const named = new Set(
      Object.keys(this.model?.nodes ?? {})
        .map((id) => this.deviceOf(id)?.name)
        .filter((name): name is string => Boolean(name)),
    );
    this.deviceFilters = devices.filter((name) => named.has(name));
    this.functionFilters = [...functions];
    this.reconcileFilters();
  }

  /** Drop function choices the device filter no longer admits, then rebuild the view. */
  private reconcileFilters(): void {
    this.functionFilters = pruneFunctionSelection(
      this.functions,
      this.nodeDevice,
      this.deviceFilters,
      this.functionFilters,
    );
    this.applyFilters();
  }

  /** Take a new snapshot of what is visible, arrange it in blocks, clean up and frame it. */
  private applyFilters(): void {
    const model = this.model;
    const catalog = this.options.catalog();
    if (!model || (this.deviceFilters.length === 0 && this.functionFilters.length === 0)) {
      this.filterView = null;
      this.overlay = null;
    } else {
      const visible = visibleFunctions(this.functions, this.nodeDevice, this.deviceFilters, this.functionFilters);
      this.filterView = { visible: nodesOf(visible), known: new Set(Object.keys(model.nodes)) };
      this.overlay = catalog ? blockLayout(model, catalog, visible) : null;
    }
    // What is hidden can be neither selected nor wired.
    this.selection = this.selection.filter((id) => this.passesFilter(id));
    if (this.selectedWire) {
      const ends = [this.selectedWire, this.model?.wires[this.selectedWire] ?? ''].map((ref) => parseRef(ref)?.node);
      if (!ends.every((id) => id !== undefined && this.passesFilter(id))) this.selectedWire = null;
    }
    if (this.armed && !this.passesFilter(this.armed.node)) this.armed = null;
    this.pendingReplace = null;
    this.fit();
  }

  fit(): void {
    const nodes = this.filteredPlaced;
    if (nodes.length === 0 && this.filterView) return;
    const next = fitView(boundsOf(nodes), this.size);
    const current = this.view;
    if (current.zoom === next.zoom && current.x === next.x && current.y === next.y) return;
    this.cancelGlide();
    this.view = next;
  }

  /**
   * A stored graph arrived while a filter is on. Keep the blocks and the
   * viewport. New nodes outside the filter stay hidden; new nodes of a
   * visible function join the view without moving the blocks.
   */
  sealFilter(): void {
    const model = this.model;
    const view = this.filterView;
    if (!model || !view) return;
    const ids = new Set(Object.keys(model.nodes));
    const visible = new Set([...view.visible].filter((id) => ids.has(id)));
    const catalog = this.options.catalog();
    if (catalog && (this.deviceFilters.length > 0 || this.functionFilters.length > 0)) {
      const matched = nodesOf(
        visibleFunctions(this.functions, this.nodeDevice, this.deviceFilters, this.functionFilters),
      );
      for (const id of matched) if (!view.known.has(id)) visible.add(id);
    }
    this.filterView = { visible, known: ids };
    if (this.overlay) {
      const next: Record<string, { x: number; y: number }> = {};
      for (const [id, point] of Object.entries(this.overlay)) {
        if (visible.has(id)) next[id] = point;
      }
      this.overlay = next;
    }
  }

  /** Frame the filtered blocks, not a node that only exists at its stored position. */
  fitBlocks(): void {
    const overlay = this.overlay;
    const nodes = overlay
      ? this.filteredPlaced.filter((node) => node.id in overlay)
      : this.filteredPlaced;
    const framed = nodes.length > 0 ? nodes : this.filteredPlaced;
    if (framed.length === 0 && this.filterView) return;
    this.cancelGlide();
    this.view = fitView(boundsOf(framed), this.size);
  }

  centerOn(id: string): void {
    this.framing = false;
    const node = this.placed.find((item) => item.id === id);
    if (!node) return;
    this.view = {
      ...this.view,
      x: node.box.x + node.box.width / 2 - this.size.width / 2 / this.view.zoom,
      y: node.box.y + node.box.height / 2 - this.size.height / 2 / this.view.zoom,
    };
  }

  /** Nodes whose id, type label or parameters mention `text` (within the filter). */
  find(text: string): string[] {
    const needle = text.trim().toLowerCase();
    if (!needle || !this.model) return [];
    return Object.entries(this.model.nodes)
      .filter(([id, node]) => {
        if (!this.passesFilter(id)) return false;
        const type = this.types.get(node.type);
        const hay = `${id} ${type?.label ?? node.type} ${node.type} ${JSON.stringify(node.params)}`;
        return hay.toLowerCase().includes(needle);
      })
      .map(([id]) => id);
  }

  /**
   * Select this one node and frame it.
   * Zoomed-out graphs come in to 1; a closer view stays as close as it is.
   */
  focusMatch(id: string): void {
    this.framing = false;
    const node = this.placed.find((item) => item.id === id);
    if (!node) return;
    this.select([id]);
    const zoom = clampZoom(Math.max(this.view.zoom, 1));
    const focus = { x: node.box.x + node.box.width / 2, y: node.box.y + node.box.height / 2 };
    this.glideTo(
      {
        zoom,
        x: focus.x - this.size.width / 2 / zoom,
        y: focus.y - this.size.height / 2 / zoom,
      },
      focus,
    );
  }

  /** The matches, with the first one selected and framed. */
  showMatches(text: string): string[] {
    const found = this.find(text);
    if (found[0]) this.focusMatch(found[0]);
    return found;
  }

  /** Ports of a node as the runtime resolves them for its parameters. */
  portsOf(node: string): ReturnType<typeof resolvePorts> {
    const raw = this.model?.nodes[node];
    const type = raw ? this.types.get(raw.type) : undefined;
    return raw && type ? resolvePorts(type, raw.params) : [];
  }
}
