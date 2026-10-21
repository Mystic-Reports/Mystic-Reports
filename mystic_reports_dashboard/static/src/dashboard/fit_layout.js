/** @odoo-module **/

/**
 * Whether a widget's box can grow with its content: a table's rows and a
 * text's lines take a height of their own, a chart scales to its box.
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
 * Where a box goes on paper once the boxes above have moved it or its
 * content has grown it.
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
    // Kept whole where a page holds it: a chart cut in two shows neither half
    const runsAcross = (fit && placement.allow_page_break) || h > rowsPerPage;
    if (!runsAcross && pageEnds(y, h)) {
        y = nextPage(y);
    }
    if (fit && runsAcross) {
        const perEnd = Math.min(fit.splitRows, rowsPerPage - 1);
        // Too close to a page end for its title, its table's header and a
        // row, the browser would push it to the next page, and with it the
        // grid's rows, those of the widgets beside it too
        if (pageEnds(y, h) && nextPage(y) - y < perEnd) {
            y = nextPage(y);
        }
        // Each page end takes room of its own, which may take it past one
        // more; less than a page each, so it ends
        let ends = 0;
        while (pageEnds(y, h) > ends) {
            ends = pageEnds(y, h);
            h = height + ends * perEnd;
        }
    }
    return {y, h};
}

/**
 * Where the placements show once the boxes that fit their content have
 * grown to it.
 *
 * A box grows to the rows its content takes, never below its own height,
 * and what lies under it in its columns moves down as far as it grew, the
 * gaps kept as arranged; what stands beside it stays. On paper, a box this
 * moves or grows does not cross a page end: it starts the next page, unless
 * it fits its content and may break, when it runs across with room for what
 * each page end may add (a table's header, repeated) and with room for a
 * start before the first. A layout without such boxes shows as stored.
 *
 * @param {Object[]} placements as stored
 * @param {Map<Number, Object>} measured by item id, for the boxes that fit
 *   their content: the `rows` it takes, and the `splitRows` a page end may
 *   add to it, which is also the room it needs above the first
 * @param {Number} [rowsPerPage] rows of a page, on paper
 * @returns {Map<Number, Object>} `y` and `h` of each placement, by item id
 */
export function fitLayout(placements, measured, rowsPerPage = 0) {
    const shown = new Map();
    const settled = [];
    // Top-down, so whatever lies above a box has settled before it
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
 * The stored row of a box that is to show at `row`, or where nothing can
 * show there, at the first row below. Under a box grown to its content a
 * box shows lower than it is stored, by as much as that one grew, so a box
 * dropped just below a grown table is stored just below the table's stored
 * height; one dropped onto the rows the table grew into lands below it.
 *
 * @param {Number} row the grid row it is to show at
 * @param {Object} area its columns, `x` and `w`
 * @param {Object[]} others the other boxes: `placement` as stored, `shown`
 *   where it shows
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
        // A shift never takes a row back, so this ends by `row` at the latest
        if (y + shift >= row) {
            return y;
        }
    }
}
