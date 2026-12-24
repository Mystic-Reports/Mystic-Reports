/** @odoo-module **/

import "./builtin_widget_kinds";
import {
    Component,
    onMounted,
    onPatched,
    onWillStart,
    onWillUnmount,
    onWillUpdateProps,
    toRaw,
    useEffect,
    useRef,
    useState,
} from "@odoo/owl";
import {canFitContent, widgetKind} from "./widget_kinds";
import {fitLayout, resizedHeight, storedRow} from "./fit_layout";
import {DashboardLayoutPanel} from "./dashboard_layout_panel";
import {DashboardWidget} from "./dashboard_widget";
import {_t} from "@web/core/l10n/translation";
import {fitPaperTables} from "./fit_tables";
import {loadPaperFonts} from "./paper_fonts";

const MIN_CELLS = 1;

/**
 * Whether a dashboard with these props draws its layout on a sheet of paper.
 *
 * @param {Object} props
 * @returns {Boolean}
 */
function drawsSheet(props) {
    return Boolean(props.layout?.page && props.sheet);
}

/**
 * @param {Object} a
 * @param {Object} b
 * @returns {Boolean} whether two placements share a cell
 */
function overlaps(a, b) {
    return (
        a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h
    );
}

/**
 * Push whatever the moved placement lands on downwards, cascading to whatever
 * those in turn land on.
 *
 * @param {Object[]} placements
 * @param {Object} moved
 */
function pushDown(placements, moved) {
    let front = [moved];
    // A placement only ever moves down, so the cascade ends by itself; the
    // cap only guards against a cycle in a corrupt layout
    for (let sweep = 0; sweep <= placements.length && front.length; sweep++) {
        const pushed = [];
        for (const current of front) {
            for (const other of placements) {
                if (other.id !== current.id && overlaps(current, other)) {
                    other.y = current.y + current.h;
                    pushed.push(other);
                }
            }
        }
        front = pushed;
    }
}

/**
 * @param {Object[]} placements
 * @param {Object[]} before copies of the same placements, as they were
 * @returns {Object[]} the placements whose cell changed since
 */
function changedSince(placements, before) {
    const was = new Map(before.map((placement) => [placement.id, placement]));
    return placements.filter((placement) => {
        const old = was.get(placement.id);
        return (
            !old ||
            ["x", "y", "w", "h"].some((key) => old[key] !== placement[key])
        );
    });
}

/**
 * Pull every placement up until it rests on another or on the top edge.
 * Placements settle top-down, so one never lands on another still to move.
 *
 * @param {Object[]} placements
 */
function compact(placements) {
    const settled = [];
    for (const placement of [...placements].sort((a, b) => a.y - b.y || a.x - b.x)) {
        let y = placement.y;
        while (
            y > 0 &&
            !settled.some((other) => overlaps({...placement, y: y - 1}, other))
        ) {
            y -= 1;
        }
        placement.y = y;
        settled.push(placement);
    }
}

function clamp(value, min, max) {
    return Math.min(Math.max(value, min), max);
}

// A wheel reports lines or pages as readily as pixels
const LINE_HEIGHT = 16;
const PAGE_HEIGHT = 400;

/**
 * @param {WheelEvent} ev
 * @returns {Number} the event's scroll distance in pixels
 */
function wheelPixels(ev) {
    if (ev.deltaMode === WheelEvent.DOM_DELTA_LINE) {
        return ev.deltaY * LINE_HEIGHT;
    }
    if (ev.deltaMode === WheelEvent.DOM_DELTA_PAGE) {
        return ev.deltaY * PAGE_HEIGHT;
    }
    return ev.deltaY;
}

/**
 * The dashboard's widgets on their grid, and the gestures that arrange them
 * while editing. The parent loads the data and saves the layout.
 */
export class Dashboard extends Component {
    static template = "mystic_reports_dashboard.Dashboard";
    static components = {DashboardLayoutPanel};
    static props = {
        widgets: Array,
        // What the widgets are given of where they are drawn (see `WidgetContext`)
        widgetContext: Object,
        layout: Object,
        // A print layout on a sheet of its paper, viewed or edited; the
        // print page, which is the paper itself, leaves it out
        sheet: {type: Boolean, optional: true},
        editMode: {type: Boolean, optional: true},
        // Whether widgets may be added, copied and removed while editing
        editContent: {type: Boolean, optional: true},
        // Opens the editor; given to those who may, while viewing
        onEdit: {type: Function, optional: true},
        // The editor's callbacks, only given along with editMode
        onPlacementsChanged: {type: Function, optional: true},
        onPlaceItem: {type: Function, optional: true},
        onPlaceAll: {type: Function, optional: true},
        onRemovePlacement: {type: Function, optional: true},
        onClearPlacements: {type: Function, optional: true},
        onEditWidget: {type: Function, optional: true},
        onAddItem: {type: Function, optional: true},
        onSwitchLayoutKind: {type: Function, optional: true},
        // The kind of layout the dashboard opens on, while it has two to
        // choose from, and how to choose
        openingLayout: {type: String, optional: true},
        onSetOpeningLayout: {type: Function, optional: true},
        onSave: {type: Function, optional: true},
        onRemoveItem: {type: Function, optional: true},
        onDuplicateItem: {type: Function, optional: true},
        onPageSetup: {type: Function, optional: true},
        // Changes when the widgets finish loading, so that the sheet's tables
        // are fitted again
        lastUpdated: {type: [Date, {value: null}], optional: true},
    };

    setup() {
        this.canvasRef = useRef("canvas");
        // Outline of where a widget dragged out of the palette would land
        this.state = useState({ghost: null});
        // Measured content of each box fitting its content, by item id
        this.fitState = useState({measured: {}});
        // Observed widgets by item id, and measure versions: the canvas is
        // marked pending until a render uses the latest (the print page waits
        // for it). One object, because template getters run on a derived
        // context where assignments to `this` are lost.
        this._fit = {observed: new Map(), version: 0, drawnVersion: 0};
        this._fitObserver = new ResizeObserver(() => this._measureFit());
        onMounted(() => this._observeFit());
        onWillUnmount(() => this._fitObserver.disconnect());
        // A sheet is drawn once the paper's font is in, so that its tables
        // are fitted and its charts drawn in the font they print in
        onWillStart(() => drawsSheet(this.props) && loadPaperFonts());
        onWillUpdateProps((nextProps) => drawsSheet(nextProps) && loadPaperFonts());
        // The sheet sets its tables at the size they print at
        onPatched(() => {
            this._observeFit();
            if (this.onPaper) {
                requestAnimationFrame(() => {
                    if (this.canvasRef.el) {
                        fitPaperTables(this.canvasRef.el);
                    }
                });
            }
        });
        this.onPointerMove = this.onPointerMove.bind(this);
        this.onPointerUp = this.onPointerUp.bind(this);
        onWillUnmount(() => this.stopGesture());
        // The browser prints a sheet on its paper, which only a page rule in
        // the document can set
        useEffect(
            (rule) => {
                if (!rule) {
                    return;
                }
                const style = document.createElement("style");
                style.textContent = rule;
                document.head.append(style);
                return () => style.remove();
            },
            () => [this.pageRule]
        );
    }

    // -------------------------------------------------------------------------
    // Grid
    // -------------------------------------------------------------------------

    get placements() {
        return this.props.layout.placements;
    }

    /**
     * Placements paired with their widget, stale ones skipped, and where each
     * shows (`shown`) once boxes fitting their content have grown.
     *
     * @returns {Object[]}
     */
    get placedWidgets() {
        const placed = this._pairs();
        this._fit.drawnVersion = this._fit.version;
        const shown = this._shown(placed);
        for (const entry of placed) {
            const {x, w} = entry.placement;
            entry.shown = {x, w, ...shown.get(entry.placement.item_id)};
        }
        return placed;
    }

    /**
     * Placements paired with their widget, stale ones skipped.
     *
     * @returns {Object[]} `placement`, `widget`, `canFit` and `fits`
     */
    _pairs() {
        const byItem = new Map(
            this.props.widgets.map((widget) => [widget.item_id, widget])
        );
        return this.placements
            .filter((placement) => byItem.has(placement.item_id))
            .map((placement) => {
                const widget = byItem.get(placement.item_id);
                const canFit = canFitContent(widget);
                const fits = canFit && placement.fit_content;
                return {placement, widget, canFit, fits};
            });
    }

    /**
     * @param {Object[]} pairs placements with whether they fit their content
     * @returns {Map<Number, Object>} shown `y` and `h` by item id
     */
    _shown(pairs) {
        const measured = new Map();
        for (const {placement, fits} of pairs) {
            const measure = fits && this.fitState.measured[placement.item_id];
            if (measure) {
                measured.set(placement.item_id, measure);
            }
        }
        return fitLayout(
            pairs.map(({placement}) => placement),
            measured,
            this.props.layout?.page?.rows_per_page || 0
        );
    }

    /**
     * The other boxes of a drag, stored and shown without the dragged one.
     *
     * @param {Number|null} itemId the dragged box, when placed
     * @returns {Object[]} `placement` (a copy), `fits` and `shown`
     */
    _othersShown(itemId) {
        const pairs = this._pairs().filter(({placement}) => placement.item_id !== itemId);
        const shown = this._shown(pairs);
        return pairs.map(({placement, fits}) => ({
            placement: {...placement},
            fits,
            shown: shown.get(placement.item_id),
        }));
    }

    /** Bottom row of the lowest box, as shown */
    get usedRows() {
        return Math.max(0, ...this.placedWidgets.map(({shown}) => shown.y + shown.h));
    }

    /** Widgets the layout does not place: the palette's contents */
    get unplacedWidgets() {
        const placed = new Set(this.placements.map((placement) => placement.item_id));
        return this.props.widgets.filter((widget) => !placed.has(widget.item_id));
    }

    /** Smallest placement each widget accepts, by dashboard item */
    get minSizes() {
        return new Map(
            this.props.widgets.map((widget) => [
                widget.item_id,
                {w: widget.min_w || MIN_CELLS, h: widget.min_h || MIN_CELLS},
            ])
        );
    }

    areaStyle(area) {
        return `grid-column: ${area.x + 1} / span ${area.w}; grid-row: ${area.y + 1} / span ${area.h};`;
    }

    /**
     * @param {Object} widget as the dashboard view receives it
     * @returns {Function} the component that draws it, by its kind
     */
    widgetComponent(widget) {
        return widgetKind(widget).component || DashboardWidget;
    }

    /** Rows a page ends on, for the lines drawn across a print layout */
    get pageBoundaries() {
        const page = this.props.layout?.page;
        if (!page?.rows_per_page) {
            return [];
        }
        const used = Math.max(page.rows_per_page, this.usedRows);
        const pages = Math.ceil(used / page.rows_per_page);
        return Array.from({length: pages}, (_, index) => ({
            // 1-based grid row of the first row of the next page
            row: (index + 1) * page.rows_per_page + 1,
            page: index + 1,
        }));
    }

    /**
     * Does this box sit across a page break?
     *
     * @param {Object} placement where the box shows
     * @returns {Boolean}
     */
    straddlesPage(placement) {
        const rows = this.props.layout?.page?.rows_per_page;
        if (!rows) {
            return false;
        }
        return (
            Math.floor(placement.y / rows) !==
            Math.floor((placement.y + placement.h - 1) / rows)
        );
    }

    /**
     * What to say on an empty grid, and whether to offer the editor.
     *
     * @returns {Object|null} null when something is placed
     */
    get emptyState() {
        if (this.placedWidgets.length) {
            return null;
        }
        const waiting = this.unplacedWidgets.length;
        if (this.props.editMode) {
            return {
                text: waiting
                    ? _t("Drag a widget from the panel onto the grid, or click Add all.")
                    : this.props.editContent
                      ? _t("Add a widget from Manage in the panel.")
                      : _t("This dashboard has no widgets."),
            };
        }
        return {
            text: waiting
                ? _t("Nothing is on the grid yet; %s widgets wait to be arranged.", waiting)
                : _t("This dashboard has no widgets yet."),
            edit: Boolean(this.props.onEdit),
        };
    }

    /** The cells drawn behind the widgets while editing */
    get editCells() {
        const columns = this.props.layout.columns;
        const rows = this.usedRows + 4;
        const cells = [];
        for (let y = 0; y < rows; y++) {
            for (let x = 0; x < columns; x++) {
                cells.push({x, y});
            }
        }
        return cells;
    }

    gridStyle() {
        const layout = this.props.layout;
        const page = layout.page;
        if (!this.onPaper) {
            return `grid-template-columns: repeat(${layout.columns}, 1fr); grid-auto-rows: ${layout.row_height}px;`;
        }
        // A sheet is drawn at the paper's own size, in a window narrower than
        // the paper too, where it scrolls sideways: narrowed, its tables would
        // wrap and shrink otherwise than they print. Its rows come from
        // paper.scss, which divides a page into them
        return [
            `grid-template-columns: repeat(${layout.columns}, minmax(0, 1fr))`,
            `width: ${page.width_mm}mm`,
            `padding: ${page.margin_mm}mm`,
            `--mystic-page-content: ${page.height_mm - 2 * page.margin_mm}mm`,
            `--mystic-rows-per-page: ${page.rows_per_page}`,
        ].join("; ");
    }

    /** Whether the canvas is a sheet of paper */
    get onPaper() {
        return drawsSheet(this.props);
    }

    /**
     * The page a sheet prints on: its paper, at its margins, so that the
     * browser's own printing ends each page on the row the print layout ends
     * it, as the PDF does.
     *
     * @returns {String} an `@page` rule, empty off paper
     */
    get pageRule() {
        const page = this.onPaper && this.props.layout.page;
        if (!page) {
            return "";
        }
        return `@page { size: ${page.width_mm}mm ${page.height_mm}mm; margin: ${page.margin_mm}mm; }`;
    }

    /**
     * Turn one of a placement's settings on or off.
     *
     * @param {Object} placement
     * @param {String} setting "page_break_before", "allow_page_break" or
     *   "fit_content"
     */
    togglePlacementSetting(placement, setting) {
        placement[setting] = !placement[setting];
        this.props.onPlacementsChanged?.([placement]);
    }

    // -------------------------------------------------------------------------
    // Boxes that fit their content
    // -------------------------------------------------------------------------

    /**
     * Observe the widgets of boxes fitting their content: tables grow when
     * data arrives and shrink when set to paper size.
     */
    _observeFit() {
        const canvas = this.canvasRef.el;
        const current = new Map();
        for (const box of canvas?.querySelectorAll(
            ":scope > .o_dashboard_placement.o_fit_content"
        ) || []) {
            const content = box.querySelector(
                ":scope > :not(.o_dashboard_placement_controls):not(.o_dashboard_resize)"
            );
            if (content) {
                current.set(Number(box.dataset.itemId), content);
            }
        }
        for (const [itemId, content] of this._fit.observed) {
            if (current.get(itemId) !== content) {
                this._fitObserver.unobserve(content);
            }
        }
        for (const [itemId, content] of current) {
            if (this._fit.observed.get(itemId) !== content) {
                this._fitObserver.observe(content);
            }
        }
        this._fit.observed = current;
        canvas?.toggleAttribute("data-fit-pending", this._fitPending());
    }

    /**
     * Whether a box fitting its content is drawn without its latest measure.
     *
     * @returns {Boolean}
     */
    _fitPending() {
        return (
            this._fit.drawnVersion !== this._fit.version ||
            [...this._fit.observed.keys()].some(
                (itemId) => !this.fitState.measured[itemId]
            )
        );
    }

    /** Measure the rows of the observed widgets, redrawing on change */
    _measureFit() {
        const canvas = this.canvasRef.el;
        if (!canvas) {
            return;
        }
        const {cellHeight, rowGap} = this._canvasMetrics();
        // A span of n rows covers n rows and the n - 1 gaps between them
        const rowsFor = (height) =>
            Math.max(1, Math.ceil((height + rowGap) / cellHeight - 0.01));
        let changed = false;
        for (const [itemId, content] of this._fit.observed) {
            // A loading skeleton says nothing: keep the previous measure
            if (content.querySelector(".o_dashboard_widget_loading")) {
                continue;
            }
            // Room a page end may add: the title, header and a row when they
            // move to the next page together; else the repeated header and
            // the row moved on
            const box = content.getBoundingClientRect();
            const table = content.querySelector("table");
            let pageEnd = 0;
            if (table) {
                const head =
                    table.querySelector("thead")?.getBoundingClientRect().height || 0;
                const tallestRow = Math.max(
                    0,
                    ...[...table.querySelectorAll("tbody tr")].map(
                        (row) => row.getBoundingClientRect().height
                    )
                );
                pageEnd = table.getBoundingClientRect().top - box.top + head + tallestRow;
            }
            const measure = {
                rows: rowsFor(box.height),
                splitRows: rowsFor(pageEnd),
            };
            const known = this.fitState.measured[itemId];
            if (
                !known ||
                known.rows !== measure.rows ||
                known.splitRows !== measure.splitRows
            ) {
                this.fitState.measured[itemId] = measure;
                changed = true;
            }
        }
        if (changed) {
            this._fit.version++;
            canvas.toggleAttribute("data-fit-pending", true);
        }
    }

    /**
     * Scroll the dashboard rather than the widget under the pointer.
     *
     * A widget taller than its cell has its own scrollbar and would swallow
     * the wheel, leaving the dashboard scrollable only over the gaps. Once the
     * dashboard has nothing left to scroll, the widget gets the event.
     *
     * @param {WheelEvent} ev
     */
    onWheel(ev) {
        // Zooming and sideways scrolling are the browser's
        if (ev.ctrlKey || Math.abs(ev.deltaX) > Math.abs(ev.deltaY)) {
            return;
        }
        // The nearer one scrolls while editing or showing paper, the farther
        // one otherwise
        const content = this.canvasRef.el?.closest(
            ".o_dashboard_layout_editing .o_dashboard_scroll, " +
                ".o_mystic_dashboard_on_paper .o_dashboard_scroll, " +
                ".o_mystic_dashboard_content"
        );
        // The panel beside the canvas scrolls its own lists
        if (!content?.contains(ev.target)) {
            return;
        }
        const room =
            ev.deltaY > 0
                ? content.scrollHeight - content.clientHeight - content.scrollTop
                : content.scrollTop;
        if (room < 1) {
            return;
        }
        content.scrollTop += wheelPixels(ev);
        ev.preventDefault();
    }

    // -------------------------------------------------------------------------
    // Gestures
    // -------------------------------------------------------------------------

    /**
     * Cell geometry of the canvas, measured per gesture: it is fluid.
     *
     * @returns {Object} the canvas rect, its column count and its cell pitch
     */
    _canvasMetrics() {
        const canvas = this.canvasRef.el;
        const rect = canvas.getBoundingClientRect();
        const styles = getComputedStyle(canvas);
        // A cell's pitch includes the gap after it, which is why the gap is
        // added back before dividing
        const columnGap = parseFloat(styles.columnGap) || 0;
        const rowGap = parseFloat(styles.rowGap) || 0;
        const rowHeight =
            parseFloat(styles.gridAutoRows) || this.props.layout.row_height;
        // The rect covers the padding too, which on a sheet is the page margin
        const width = rect.width - parseFloat(styles.paddingLeft || 0) -
            parseFloat(styles.paddingRight || 0);
        return {
            rect,
            // Where the first cell starts, which on a sheet is one margin in
            left: rect.left + parseFloat(styles.paddingLeft || 0),
            top: rect.top + parseFloat(styles.paddingTop || 0),
            columns: this.props.layout.columns,
            cellWidth: (width + columnGap) / this.props.layout.columns,
            cellHeight: rowHeight + rowGap,
            rowGap,
        };
    }

    /**
     * Drag a widget out of the palette. Dropped on the canvas it lands where it
     * hovers; released anywhere else it goes to the first free spot, so a plain
     * click places it too.
     *
     * @param {PointerEvent} ev
     * @param {Object} widget
     */
    startPaletteDrag(ev, widget) {
        if (!this.props.editMode || ev.button !== 0) {
            return;
        }
        ev.preventDefault();
        const min = this.minSizes.get(widget.item_id) || {w: MIN_CELLS, h: MIN_CELLS};
        this.gesture = {
            mode: "create",
            widget,
            size: {
                w: widget.default_w || min.w,
                h: widget.default_h || min.h,
            },
            others: this._othersShown(null),
        };
        window.addEventListener("pointermove", this.onPointerMove);
        window.addEventListener("pointerup", this.onPointerUp);
    }

    /**
     * @param {PointerEvent} ev
     * @param {Object} placement
     * @param {"move"|"resize"} mode
     */
    startGesture(ev, placement, mode) {
        if (!this.props.editMode || ev.button !== 0) {
            return;
        }
        ev.preventDefault();

        const min = this.minSizes.get(placement.item_id) || {w: MIN_CELLS, h: MIN_CELLS};
        const pairs = this._pairs();
        const fits = pairs.find((pair) => pair.placement.item_id === placement.item_id)?.fits;
        const measure = fits && this.fitState.measured[placement.item_id];
        this.gesture = {
            ...this._canvasMetrics(),
            mode,
            placement,
            min,
            startX: ev.clientX,
            startY: ev.clientY,
            origin: {...placement},
            // The pointer moves over boxes as shown; the drop row is mapped
            // back to a stored row
            shownY: this._shown(pairs).get(placement.item_id).y,
            others: this._othersShown(placement.item_id),
            // Shown height of a box fitting its content
            grownH: Math.max(placement.h, measure?.rows || 0),
            // Moves are resolved from the layout as the drag found it, so
            // widgets pushed aside spring back when the pointer leaves them
            snapshot: this.placements.map((other) => ({...other})),
        };

        window.addEventListener("pointermove", this.onPointerMove);
        window.addEventListener("pointerup", this.onPointerUp);
    }

    onPointerMove(ev) {
        if (!this.gesture) {
            return;
        }
        if (this.gesture.mode === "create") {
            this._trackGhost(ev);
            return;
        }

        const {mode, placement, startX, startY, origin, columns, min, cellWidth, cellHeight} =
            this.gesture;
        const dx = Math.round((ev.clientX - startX) / cellWidth);
        const dy = Math.round((ev.clientY - startY) / cellHeight);

        const moveX = clamp(origin.x + dx, 0, columns - origin.w);
        // Unmoved, it keeps its stored row: on paper a page end may show it
        // lower than that row maps back to
        const moved = moveX !== origin.x || dy !== 0;
        const candidate =
            mode === "move"
                ? {
                      x: moveX,
                      y: moved
                          ? storedRow(
                                Math.max(this.gesture.shownY + dy, 0),
                                {x: moveX, w: origin.w},
                                this.gesture.others
                            )
                          : origin.y,
                      w: origin.w,
                      h: origin.h,
                  }
                : {
                      x: origin.x,
                      y: origin.y,
                      w: clamp(origin.w + dx, min.w, columns - origin.x),
                      h: resizedHeight(origin.h, this.gesture.grownH, dy, min.h),
                  };

        const byId = new Map(this.placements.map((other) => [other.id, other]));
        // The layout was replaced (a server answer) or a widget removed under
        // the drag: what it holds is no longer what is shown
        if (
            toRaw(byId.get(placement.id)) !== toRaw(placement) ||
            this.gesture.snapshot.some((saved) => !byId.has(saved.id))
        ) {
            this.stopGesture();
            return;
        }
        for (const saved of this.gesture.snapshot) {
            Object.assign(byId.get(saved.id), saved);
        }
        Object.assign(placement, candidate);
        pushDown(this.placements, placement);
    }

    /**
     * Follow the pointer with the outline of a widget being placed.
     *
     * @param {PointerEvent} ev
     */
    _trackGhost(ev) {
        const {rect, left, top, columns, cellWidth, cellHeight} =
            this._canvasMetrics();
        const inside =
            ev.clientX >= rect.left &&
            ev.clientX <= rect.right &&
            ev.clientY >= rect.top &&
            ev.clientY <= rect.bottom;
        if (!inside) {
            this.state.ghost = null;
            return;
        }
        const {w, h} = this.gesture.size;
        const x = clamp(Math.floor((ev.clientX - left) / cellWidth), 0, columns - w);
        const row = Math.max(Math.floor((ev.clientY - top) / cellHeight), 0);
        const others = this.gesture.others;
        const stored = {x, y: storedRow(row, {x, w}, others), w, h};
        // Outlined where it will show: on paper maybe the next page
        const landing = {
            placement: {
                ...stored,
                item_id: null,
                allow_page_break: true,
                page_break_before: false,
            },
            fits: false,
        };
        const shown = this._shown([...others, landing]).get(null);
        this.state.ghost = {x, w, ...shown, stored};
    }

    onPointerUp() {
        if (!this.gesture) {
            return;
        }
        const {mode, widget, snapshot} = this.gesture;
        const ghost = this.state.ghost;
        this.stopGesture();

        if (mode === "create") {
            if (ghost) {
                // Dropped onto other widgets, it pushes them down as a move
                // would; they are saved before the new placement asks the
                // server for its spot
                const before = this.placements.map((other) => ({...other}));
                pushDown(this.placements, {id: null, ...ghost.stored});
                this._placementsChanged(before);
            }
            this.props.onPlaceItem?.(widget.item_id, ghost?.stored || null);
            return;
        }
        // No gravity: a widget stays where it was dropped, gaps and all
        this._placementsChanged(snapshot);
    }

    /** Pull every widget up to the top, closing the gaps between them */
    tidyUp() {
        const before = this.placements.map((other) => ({...other}));
        compact(this.placements);
        this._placementsChanged(before);
    }

    /**
     * Report the placements a gesture moved, and only those: each one
     * reported is a write on the server.
     *
     * @param {Object[]} before copies of the placements as the gesture found them
     */
    _placementsChanged(before) {
        const changed = changedSince(this.placements, before);
        if (changed.length) {
            this.props.onPlacementsChanged?.(changed);
        }
    }

    stopGesture() {
        this.gesture = null;
        this.state.ghost = null;
        window.removeEventListener("pointermove", this.onPointerMove);
        window.removeEventListener("pointerup", this.onPointerUp);
    }
}
