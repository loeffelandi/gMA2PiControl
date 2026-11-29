/**
 * State and operations of one open graph.
 *
 * The canvas, the inspector and the list view are thin: everything they do to
 * a graph goes through this class, so a wire made by dragging, by the source
 * list or by the keyboard is the same model change, checked the same way.  The
 * class edits through `edit`, which is the draft of the shared `ConfigStore`
 * (undo, save, conflict handling live there); without `edit` the graph is
 * read-only, as the standard scenarios are.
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
import { deviceOf, type DeviceContext, type DeviceTag } from './devices';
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
  /** Empty = all devices; otherwise only that device's nodes (plus nodes without a device). */
  deviceFilter = $state('');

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

  /** The graph as drawn: a node drag in progress already moves its nodes. */
  shown = $derived.by(() => {
    const model = this.model;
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

  /** Devices named by at least one node of this graph (for the filter control). */
  deviceOptions = $derived.by((): string[] => {
    const names = new Set<string>();
    if (!this.model) return this.deviceFilter ? [this.deviceFilter] : [];
    for (const id of Object.keys(this.model.nodes)) {
      const tag = this.deviceOf(id);
      if (tag) names.add(tag.name);
    }
    if (this.deviceFilter) names.add(this.deviceFilter);
    return [...names].sort();
  });

  /** Placed nodes that pass the active device filter. */
  filteredPlaced = $derived.by((): PlacedNode[] =>
    this.placed.filter((node) => this.passesDeviceFilter(node.id)),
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
    const start = at ?? (this.placed.length ? centre : freeSpot(this.placed, centre));
    let spot = freeSpot(this.placed, start);
    const covers = (point: Point): boolean =>
      this.placed.some(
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
    this.change((model) => moveNodes(model, positions));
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
    this.change((model) => moveNodes(model, positions));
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
    this.clip = copyNodes(this.model, this.selection);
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
    const origin = this.placed.length
      ? (() => {
          const box = boundsOf(this.placed);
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

  setSize(width: number, height: number): void {
    if (width <= 0 || height <= 0) return;
    this.size = { width, height };
    if (this.framing && this.placed.length > 0) this.fit();
  }

  zoomBy(factor: number, anchor?: Point): void {
    this.framing = false;
    this.view = zoomAt(this.view, anchor ?? { x: this.size.width / 2, y: this.size.height / 2 }, factor);
  }

  pan(dx: number, dy: number): void {
    this.framing = false;
    this.view = { ...this.view, x: this.view.x - dx / this.view.zoom, y: this.view.y - dy / this.view.zoom };
  }

  /** Lay the whole graph out anew (one undo step), then show all of it. */
  arrangeAll(): void {
    const model = this.options.model();
    const catalog = this.options.catalog();
    if (!model || !catalog) return;
    if (this.change((current) => moveNodes(current, arrange(current, catalog)))) this.fit();
  }

  /** The device a node belongs to, `null` for nodes without one. */
  deviceOf(id: string): DeviceTag | null {
    const node = this.shown?.nodes[id];
    return node ? deviceOf(node.params, this.options.devices?.() ?? null) : null;
  }

  /**
   * Whether a node belongs in the current view. With a device filter, nodes of
   * other devices are hidden; nodes without a device stay (shared logic).
   */
  passesDeviceFilter(id: string): boolean {
    if (!this.deviceFilter) return true;
    const tag = this.deviceOf(id);
    return tag === null || tag.name === this.deviceFilter;
  }

  /** Apply a device filter and frame the remaining nodes. */
  setDeviceFilter(name: string): void {
    this.deviceFilter = name;
    this.fit();
  }

  fit(): void {
    const nodes = this.filteredPlaced.length ? this.filteredPlaced : this.placed;
    this.view = fitView(boundsOf(nodes), this.size);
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

  /** Nodes whose id, type label or parameters mention `text` (within the device filter). */
  find(text: string): string[] {
    const needle = text.trim().toLowerCase();
    if (!needle || !this.model) return [];
    return Object.entries(this.model.nodes)
      .filter(([id, node]) => {
        if (!this.passesDeviceFilter(id)) return false;
        const type = this.types.get(node.type);
        const hay = `${id} ${type?.label ?? node.type} ${node.type} ${JSON.stringify(node.params)}`;
        return hay.toLowerCase().includes(needle);
      })
      .map(([id]) => id);
  }

  /** Select the matches and bring the first into view. */
  showMatches(text: string): number {
    const found = this.find(text);
    if (found.length) {
      this.select(found);
      this.centerOn(found[0]);
    }
    return found.length;
  }

  /** Ports of a node as the runtime resolves them for its parameters. */
  portsOf(node: string): ReturnType<typeof resolvePorts> {
    const raw = this.model?.nodes[node];
    const type = raw ? this.types.get(raw.type) : undefined;
    return raw && type ? resolvePorts(type, raw.params) : [];
  }
}
