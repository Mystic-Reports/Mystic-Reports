import {expect, test} from "@odoo/hoot";
import {pivotCellStyles} from "@mystic_reports_dashboard/utils/pivot_color_scale";

const LIGHT = "#a4c2f4";
const DARK = "#1c4587";
const STOPS = [LIGHT, DARK];

function shade(color, ink) {
    return [
        `--mystic-scale-bg: ${color}`,
        `--mystic-scale-ink: ${ink}`,
        `--bs-table-bg: ${color}`,
        `--bs-table-hover-bg: transparent`,
        `--bs-table-accent-bg: transparent`,
        `background-color: ${color}`,
        `color: ${ink}`,
    ].join("; ");
}

const low = shade(LIGHT, "#1f1f1f");
const high = shade(DARK, "#ffffff");

test("a row's smallest figure takes the first colour and its largest the last", () => {
    const styles = pivotCellStyles(
        {
            color_scale: "row",
            measure_count: 1,
            rows: [
                {cells: [1, 5, 9]},
                {cells: [0, 100], hierarchy_meta: {is_subtotal: true}},
            ],
        },
        STOPS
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
            color_scale: "column",
            measure_count: 1,
            rows: [{cells: [1, null]}, {cells: [5, 2]}, {cells: [3, 10]}],
        },
        STOPS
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
            color_scale: "table",
            measure_count: 2,
            rows: [
                {cells: [1, 100, 3, 50]},
                {cells: [3, 50, 1, 100]},
            ],
        },
        STOPS
    );

    // Counts run from 1 to 3, amounts from 50 to 100
    expect(styles[0]).toEqual([low, high, high, low]);
    expect(styles[1]).toEqual([high, low, low, high]);
});

test("without a scale, or without a colour, nothing is shaded", () => {
    const table = {color_scale: "row", measure_count: 1, rows: [{cells: [1, 2]}]};

    expect(pivotCellStyles({...table, color_scale: "none"}, STOPS)).toBe(null);
    expect(pivotCellStyles(table, [])).toBe(null);
});

test("zero is a number on the scale, and a flat scale takes its first colour", () => {
    const styles = pivotCellStyles(
        {
            color_scale: "row",
            measure_count: 1,
            rows: [
                {cells: [0, 5, 10]},
                {cells: [-10, 0, 10]},
                {cells: [0, 0]},
                {cells: [null, 0]},
            ],
        },
        STOPS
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
    expect(styles[3]).toEqual([null, low]);
});

test("a categorical palette is a scale from its first colour to its last", () => {
    const styles = pivotCellStyles(
        {color_scale: "dataset", measure_count: 1, rows: [{cells: [0, 10]}]},
        ["#e69f00", "#56b4e9", "#cc79a7"],
        false
    );

    expect(styles[0][0]).toBe(shade("#e69f00", "#1f1f1f"));
    expect(styles[0][1]).toBe(shade("#cc79a7", "#1f1f1f"));
});
