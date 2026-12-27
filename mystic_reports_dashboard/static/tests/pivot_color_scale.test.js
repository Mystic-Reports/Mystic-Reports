import {expect, test} from "@odoo/hoot";
import {pivotCellStyles} from "@mystic_reports_dashboard/utils/pivot_color_scale";

const LIGHT = "#a4c2f4";
const DARK = "#1c4587";
const STOPS = [LIGHT, DARK];

function shade(color, ink) {
    return [
        `--mystic-scale-bg: ${color}`,
        `--mystic-scale-ink: ${ink}`,
        `--table-bg: ${color}`,
        `--table-hover-bg: transparent`,
        `--table-accent-bg: transparent`,
        `background-color: ${color}`,
        `color: ${ink}`,
    ].join("; ");
}

const low = shade(LIGHT, "#1f1f1f");
const high = shade(DARK, "#ffffff");

const PALETTE = {sequential: true, colors: STOPS, dark_colors: STOPS, keys: [1, 2]};

/**
 * How a measure's figures are shaded, as the table sends it.
 *
 * @param {String} mode none, row, column, table
 * @param {Object} [palette] as the server sends a palette
 * @returns {Object}
 */
function scaled(mode, palette = PALETTE) {
    return {color_scale: mode, palette};
}

test("a row's smallest figure takes the first colour and its largest the last", () => {
    const styles = pivotCellStyles(
        {
            measure_count: 1,
            measure_formats: [scaled("row")],
            rows: [
                {cells: [1, 5, 9]},
                {cells: [0, 100], hierarchy_meta: {is_subtotal: true}},
            ],
        }
    );

    expect(styles[0][0]).toBe(low);
    expect(styles[0][2]).toBe(high);
    // The middle of the scale is a blend, neither end
    expect(typeof styles[0][1]).toBe("string");
    expect(styles[0][1] === low || styles[0][1] === high).toBe(false);
    // A subtotal is not a figure, and does not stretch the row's scale
    expect(styles[1]).toEqual([null, null]);
});

test("a column is scaled down the column, a blank is not a value", () => {
    const styles = pivotCellStyles(
        {
            measure_count: 1,
            measure_formats: [scaled("column")],
            rows: [{cells: [1, null]}, {cells: [5, 2]}, {cells: [3, 10]}],
        }
    );

    // First column runs from 1 to 5, second from 2 to 10
    expect(styles[0][0]).toBe(low);
    expect(styles[1][0]).toBe(high);
    expect(styles[0][1]).toBe(null);
    expect(styles[1][1]).toBe(low);
    expect(styles[2][1]).toBe(high);
});

test("the whole dataset scales each measure on its own", () => {
    const styles = pivotCellStyles(
        {
            measure_count: 2,
            measure_formats: [scaled("table"), scaled("table")],
            rows: [
                {cells: [1, 100, 3, 50]},
                {cells: [3, 50, 1, 100]},
            ],
        }
    );

    // Counts run from 1 to 3, amounts from 50 to 100
    expect(styles[0]).toEqual([low, high, high, low]);
    expect(styles[1]).toEqual([high, low, low, high]);
});

test("without a scale, or without a colour, nothing is shaded", () => {
    const table = {measure_count: 1, rows: [{cells: [1, 2]}]};
    const colourless = {...PALETTE, colors: [], dark_colors: []};

    expect(pivotCellStyles({...table, measure_formats: [scaled("none", null)]})).toBe(null);
    expect(pivotCellStyles({...table, measure_formats: [scaled("row", colourless)]})).toBe(
        null
    );
});

test("each measure is shaded on its own scale, in its own colours, or not at all", () => {
    const white = shade("#ffffff", "#1f1f1f");
    const black = shade("#000000", "#ffffff");
    const grey = {...PALETTE, colors: ["#ffffff", "#000000"], dark_colors: ["#ffffff", "#000000"]};
    // Two column groups of three measures: along the row, down the column, plain
    const styles = pivotCellStyles({
        measure_count: 3,
        measure_formats: [scaled("row"), scaled("column", grey), scaled("none", null)],
        rows: [{cells: [1, 100, 7, 5, 80, 8]}, {cells: [9, 50, 7, 2, 60, 9]}],
    });

    // Along its row, 80 would be the low end of the first row's 100 and 80
    expect(styles[0]).toEqual([low, black, null, high, black, null]);
    expect(styles[1]).toEqual([high, white, null, low, white, null]);
});

test("zero is a number on the scale, and a flat scale takes its first colour", () => {
    const styles = pivotCellStyles(
        {
            measure_count: 1,
            measure_formats: [scaled("row")],
            rows: [
                {cells: [0, 5, 10]},
                {cells: [-10, 0, 10]},
                {cells: [0, 0]},
                {cells: [null, 0, 5]},
            ],
        }
    );

    // 0 is the small end between 0 and 10, and the middle between -10 and 10
    expect(styles[0][0]).toBe(low);
    expect(styles[0][2]).toBe(high);
    expect(styles[0][1] === low || styles[0][1] === high).toBe(false);
    expect(styles[1][0]).toBe(low);
    expect(styles[1][2]).toBe(high);
    expect(styles[1][1] === low || styles[1][1] === high).toBe(false);
    // A row of zeros is the low end. Nothing there is larger than the rest
    expect(styles[2]).toEqual([low, low]);
    // A blank is not a zero, and it does not move the zero off the low end
    expect(styles[3]).toEqual([null, low, high]);
});

test("a figure with nothing to compare with is not shaded", () => {
    // One row, as a pivot without row dimensions: each figure is alone in its
    // column, and with the other of its measure in its row
    const table = {measure_count: 2, rows: [{cells: [1, 10, 9, 20]}]};

    expect(
        pivotCellStyles({...table, measure_formats: [scaled("column"), scaled("row")]})
    ).toEqual([[null, low, null, high]]);
});

test("a categorical palette is a scale from its first colour to its last", () => {
    const colors = ["#e69f00", "#56b4e9", "#cc79a7"];
    const categorical = {sequential: false, colors, dark_colors: colors, keys: [1, 2, 3]};
    const styles = pivotCellStyles({
        measure_count: 1,
        measure_formats: [scaled("table", categorical)],
        rows: [{cells: [0, 10]}],
    });

    expect(styles[0][0]).toBe(shade("#e69f00", "#1f1f1f"));
    expect(styles[0][1]).toBe(shade("#cc79a7", "#1f1f1f"));
});
