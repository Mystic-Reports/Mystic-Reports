import {expect, test} from "@odoo/hoot";
import {fitLayout, resizedHeight, storedRow} from "@mystic_reports_dashboard/dashboard/fit_layout";

/**
 * @param {Number} item_id
 * @param {Number} x
 * @param {Number} y
 * @param {Number} w
 * @param {Number} h
 * @param {Object} [rules] page rules other than the defaults
 * @returns {Object} a stored placement
 */
function box(item_id, x, y, w, h, rules = {}) {
    return {item_id, x, y, w, h, allow_page_break: true, page_break_before: false, ...rules};
}

/**
 * @param {Map} shown
 * @returns {Object} where each item shows, as `[y, h]` by item id
 */
function rows(shown) {
    return Object.fromEntries([...shown].map(([itemId, {y, h}]) => [itemId, [y, h]]));
}

test("without boxes fitting their content, a layout shows as stored, on paper too", () => {
    // The second crosses the end of a 10-row page, as its author left it
    const placements = [box(1, 0, 0, 6, 4), box(2, 0, 8, 6, 4), box(3, 6, 0, 6, 12)];

    expect(rows(fitLayout(placements, new Map()))).toEqual({1: [0, 4], 2: [8, 4], 3: [0, 12]});
    expect(rows(fitLayout(placements, new Map(), 10))).toEqual({
        1: [0, 4],
        2: [8, 4],
        3: [0, 12],
    });
});

test("a growing box moves what lies below it in its columns, and what that moves, as far as it grew", () => {
    // The table, grown to 5 rows; two boxes beside it, the second below its
    // stored bottom; one under all three, a row below the table; one under
    // that one alone
    const placements = [
        box(1, 0, 0, 6, 2),
        box(3, 6, 0, 6, 2),
        box(5, 6, 2, 6, 1),
        box(2, 0, 3, 12, 4),
        box(4, 6, 7, 6, 2),
    ];
    const measured = new Map([[1, {rows: 5, splitRows: 2}]]);

    expect(rows(fitLayout(placements, measured))).toEqual({
        1: [0, 5],
        3: [0, 2],
        5: [2, 1],
        2: [6, 4],
        4: [10, 2],
    });
});

test("a box keeps its own height when its content takes less", () => {
    const placements = [box(1, 0, 0, 12, 4), box(2, 0, 4, 12, 3)];
    const measured = new Map([[1, {rows: 1, splitRows: 1}]]);

    expect(rows(fitLayout(placements, measured))).toEqual({1: [0, 4], 2: [4, 3]});
});

test("on paper, a widget pushed across a page end starts the next page", () => {
    const placements = [box(1, 0, 0, 12, 2), box(2, 0, 4, 12, 4)];
    const measured = new Map([[1, {rows: 6, splitRows: 2}]]);

    // Moved down 4 rows it would take rows 8 to 11 of 10-row pages
    expect(rows(fitLayout(placements, measured, 10))).toEqual({1: [0, 6], 2: [10, 4]});
});

test("on paper, a growing table runs across with room for each page end, unless kept whole", () => {
    const measured = new Map([[1, {rows: 12, splitRows: 2}]]);

    expect(rows(fitLayout([box(1, 0, 5, 12, 2)], measured, 10))).toEqual({1: [5, 14]});

    const short = new Map([[1, {rows: 6, splitRows: 2}]]);
    const keptWhole = box(1, 0, 7, 12, 2, {allow_page_break: false});
    expect(rows(fitLayout([keptWhole], short, 10))).toEqual({1: [10, 6]});
});

test("on paper, a growing table too close to a page end for its title, header and a row starts the next page", () => {
    const measured = new Map([[1, {rows: 6, splitRows: 3}]]);

    expect(rows(fitLayout([box(1, 0, 8, 12, 2)], measured, 10))).toEqual({1: [10, 6]});
});

/**
 * @param {Object[]} placements
 * @param {Map} measured
 * @returns {Object[]} the boxes a dragged one moves among
 */
function others(placements, measured) {
    const shown = fitLayout(placements, measured);
    return placements.map((placement) => ({placement, shown: shown.get(placement.item_id)}));
}

test("a box dropped under a grown table is stored under the table's own height", () => {
    // The table is stored 3 rows high and shows 15; the chart stands beside it
    const among = others(
        [box(1, 0, 0, 6, 3), box(2, 6, 0, 6, 6)],
        new Map([[1, {rows: 15, splitRows: 2}]])
    );
    const left = {x: 0, w: 6};

    // Just below it, and onto the rows it grew into: just below it
    expect(storedRow(15, left, among)).toBe(3);
    expect(storedRow(9, left, among)).toBe(3);
    // Further down, as far below
    expect(storedRow(17, left, among)).toBe(5);
    // Onto its own rows: there, where it pushes the table down
    expect(storedRow(1, left, among)).toBe(1);
    // Beside it, under the chart: where it is dropped
    expect(storedRow(6, {x: 6, w: 6}, among)).toBe(6);
});

test("a box dropped under one a grown table moved is stored under that one", () => {
    const among = others(
        [box(1, 0, 0, 6, 3), box(2, 0, 3, 12, 2)],
        new Map([[1, {rows: 15, splitRows: 2}]])
    );

    // The full-width box shows at rows 15 and 16; its right half is under
    // nothing that grew, but the box itself moved
    expect(storedRow(17, {x: 6, w: 6}, among)).toBe(5);
});

test("dragging a grown box's edge up never raises its stored height", () => {
    // Stored 2 rows high, grown to 15: it cannot show shorter, and keeps 2
    expect(resizedHeight(2, 15, -3, 1)).toBe(2);
    // Taller than it shows: stored as shown
    expect(resizedHeight(2, 15, 3, 1)).toBe(18);
    // Not grown: as dragged, down to its minimum
    expect(resizedHeight(8, 8, -3, 1)).toBe(5);
    expect(resizedHeight(8, 8, -9, 2)).toBe(2);
    // Sideways: unchanged
    expect(resizedHeight(2, 15, 0, 1)).toBe(2);
});
