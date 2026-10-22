/** @odoo-module **/

/**
 * Whether a widget's box can grow with its content: tables and texts have a
 * height of their own, charts scale to their box.
 *
 * @param {Object} widget as the dashboard view receives it
 * @returns {Boolean}
 */
export function canFitContent(widget) {
    return (
        widget._widget_model === "text" ||
        (widget._widget_model === "data" && widget.widget_type === "table")
    );
}

/**
 * @param {Object} a
 * @param {Object} b
 * @returns {Boolean} whether two placements share a column
 */
function shareColumns(a, b) {
    return a.x < b.x + b.w && b.x < a.x + a.w;
}

/**
 * Where a moved or grown box goes on paper.
 *
 * @param {Object} placement
 * @param {Object|undefined} fit what its content measures, when it fits it
 * @param {Number} top the row it would start on
 * @param {Number} height the rows it would take
 * @param {Number} rowsPerPage
 * @returns {Object} `y` and `h`
 */
function settleOnPaper(placement, fit, top, height, rowsPerPage) {
    const page = (row) => Math.floor(row / rowsPerPage);
    const nextPage = (row) => (page(row) + 1) * rowsPerPage;
    const pageEnds = (start, rows) => page(start + rows - 1) - page(start);
    let y = top;
    let h = height;

    if (placement.page_break_before && y % rowsPerPage) {
        y = nextPage(y);
    }
    // Kept whole when a page can hold it: half a chart is useless
    const runsAcross = (fit && placement.allow_page_break) || h > rowsPerPage;
    if (!runsAcross && pageEnds(y, h)) {
        y = nextPage(y);
    }
    if (fit && runsAcross) {
        const perEnd = Math.min(fit.splitRows, rowsPerPage - 1);
        // Too close to a page end for its title, header and a row, the
        // browser would push it, and the grid rows beside it, to the next page
        if (pageEnds(y, h) && nextPage(y) - y < perEnd) {
            y = nextPage(y);
        }
        // Each page end adds room, which may cross one more; each adds less
        // than a page, so this ends
        let ends = 0;
        while (pageEnds(y, h) > ends) {
            ends = pageEnds(y, h);
            h = height + ends * perEnd;
        }
    }
    return {y, h};
}

/**
 * Where the placements show once boxes fitting their content have grown.
 *
 * A box grows to its content's rows, never below its own height; boxes
 * under it in its columns move down by as much, keeping their gaps. On
 * paper, a moved or grown box starts the next page instead of crossing a
 * page end, unless it fits its content and may break: then it runs across,
 * with room for what each page end adds (the repeated table header).
 *
 * @param {Object[]} placements as stored
 * @param {Map<Number, Object>} measured by item id: `rows` the content takes
 *   and `splitRows` a page end adds (also the room needed before the first)
 * @param {Number} [rowsPerPage] rows of a page, on paper
 * @returns {Map<Number, Object>} `y` and `h` by item id
 */
export function fitLayout(placements, measured, rowsPerPage = 0) {
    const shown = new Map();
    const settled = [];
    // Top-down, so the boxes above have settled
    for (const placement of [...placements].sort((a, b) => a.y - b.y || a.x - b.x)) {
        let shift = 0;
        for (const above of settled) {
            if (above.y + above.h <= placement.y && shareColumns(above, placement)) {
                const box = shown.get(above.item_id);
                shift = Math.max(shift, box.y + box.h - above.y - above.h);
            }
        }
        const fit = measured.get(placement.item_id);
        let y = placement.y + shift;
        let h = fit ? Math.max(placement.h, fit.rows) : placement.h;
        if (rowsPerPage && (fit || y !== placement.y || h !== placement.h)) {
            ({y, h} = settleOnPaper(placement, fit, y, h, rowsPerPage));
        }
        shown.set(placement.item_id, {y, h});
        settled.push(placement);
    }
    return shown;
}

/**
 * The stored row for a box to show at `row`, or at the first row below where
 * it can. Under a grown box, boxes show lower than stored by as much as it
 * grew; a box dropped onto the rows it grew into lands below it.
 *
 * @param {Number} row the grid row to show at
 * @param {Object} area its columns, `x` and `w`
 * @param {Object[]} others the other boxes: `placement` (stored) and `shown`
 * @returns {Number}
 */
export function storedRow(row, area, others) {
    for (let y = 0; ; y++) {
        let shift = 0;
        for (const {placement, shown} of others) {
            if (placement.y + placement.h <= y && shareColumns(placement, area)) {
                shift = Math.max(shift, shown.y + shown.h - placement.y - placement.h);
            }
        }
        // Shifts are never negative, so this ends by `row`
        if (y + shift >= row) {
            return y;
        }
    }
}

/**
 * The stored height of a box whose bottom edge is dragged `dy` rows from
 * where it shows. A box grown to its content cannot show shorter, so
 * dragging up never raises its stored height.
 *
 * @param {Number} stored its stored height
 * @param {Number} shown its shown height
 * @param {Number} dy rows dragged, down is positive
 * @param {Number} least its minimum height
 * @returns {Number}
 */
export function resizedHeight(stored, shown, dy, least) {
    if (!dy) {
        return stored;
    }
    const height = shown + dy;
    return Math.max(dy < 0 ? Math.min(height, stored) : height, least);
}
