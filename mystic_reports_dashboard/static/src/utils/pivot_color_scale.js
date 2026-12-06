/** @odoo-module **/

import {scaleColor} from "@mystic_reports_dashboard/utils/chart_colors";

/**
 * Background of a pivot figure on a colour scale, as a spreadsheet colours
 * a block of numbers.
 *
 * A figure takes its colour from where it sits between the smallest and the
 * largest value of its scale: its row, its column, or every figure of its
 * measure. The first palette colour is the smallest, the last is the
 * largest, and the colours between are spread evenly across that range. A
 * categorical palette is only its first and last colour, so the scale stays
 * one gradient. Measures never share a scale, because a count and an amount
 * are not one range. Totals, subtotals and blanks stay unshaded: a total is
 * usually the extreme and would flatten every other figure, and a blank is
 * not a value. A zero is a value: it takes its place between the smallest
 * and the largest. A group with no spread takes the first colour, the low
 * end; nothing in it is larger than the rest. Blank when zero is what
 * drops a zero before it reaches the scale.
 */

// The stored name of the dataset-wide scale
const DATASET_MODES = new Set(["dataset", "table"]);

/**
 * Black or white text, whichever reads on ``hex``.
 *
 * @param {String} hex `#rrggbb`
 * @returns {String}
 */
function inkOn(hex) {
    const linear = (start) => {
        const channel = parseInt(hex.slice(start, start + 2), 16) / 255;
        return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
    };
    const luminance = 0.2126 * linear(1) + 0.7152 * linear(3) + 0.0722 * linear(5);
    // Where black and white text are equally readable
    return luminance > 0.179 ? "#1f1f1f" : "#ffffff";
}

/**
 * The fill of one shaded figure, as a page and a spreadsheet both read it.
 *
 * @param {String} color
 * @param {String} ink
 * @returns {String}
 */
function cellShade(color, ink) {
    // The hover wash of a table row is a solid grey; a transparent hover
    // leaves the scale fill in place, as a spreadsheet does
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

/**
 * Fill of every figure, aligned with ``tableData.rows[].cells``: the
 * background and the text colour that reads on it. A cell without a shade
 * is null. Null when the table asks for no scale or the palette has no
 * colour.
 *
 * @param {Object} tableData
 * @param {String[]} stops Palette colours. A sheet is a light page, so the
 *     light colours, not the dark-mode ones
 * @param {Boolean} [sequential] A sequential palette is a gradient through
 *     every colour; any other palette is a scale from its first to its last
 * @returns {Array<Array<{bg: String, ink: String}|null>>|null}
 */
export function pivotCellFills(tableData, stops, sequential = true) {
    const mode = tableData.color_scale;
    const known = mode === "row" || mode === "column" || DATASET_MODES.has(mode);
    if (!known || !stops?.length) {
        return null;
    }
    // A long list of unrelated hues is not a colour scale
    const scaleStops =
        !sequential && stops.length > 2 ? [stops[0], stops[stops.length - 1]] : stops;
    const measureCount = tableData.measure_count || 1;
    const rows = tableData.rows || [];
    const groups = new Map();
    rows.forEach((row, rowIndex) => {
        if (row.hierarchy_meta?.is_subtotal) {
            return;
        }
        (row.cells || []).forEach((value, colIndex) => {
            // Zero is finite, so it counts. A blank is null, not 0.
            if (!Number.isFinite(value)) {
                return;
            }
            const measure = colIndex % measureCount;
            let key = `m${measure}`;
            if (mode === "row") {
                key = `r${rowIndex}m${measure}`;
            } else if (mode === "column") {
                key = `c${colIndex}`;
            }
            const group = groups.get(key) || {min: Infinity, max: -Infinity, cells: []};
            group.min = Math.min(group.min, value);
            group.max = Math.max(group.max, value);
            group.cells.push({rowIndex, colIndex, value});
            groups.set(key, group);
        });
    });

    const fills = rows.map((row) => (row.cells || []).map(() => null));
    for (const group of groups.values()) {
        for (const cell of group.cells) {
            // No spread: nothing is the large end of the scale, so the
            // first colour. A column of zeros is the low end, not the high.
            const ratio =
                group.max === group.min ? 0 : (cell.value - group.min) / (group.max - group.min);
            const bg = scaleColor(scaleStops, ratio);
            fills[cell.rowIndex][cell.colIndex] = {bg, ink: inkOn(bg)};
        }
    }
    return fills;
}

/**
 * Inline style of every figure, aligned with ``tableData.rows[].cells``.
 * A cell without a shade is null. Null when the table asks for no scale or
 * the palette has no colour.
 *
 * @param {Object} tableData
 * @param {String[]} stops
 * @param {Boolean} [sequential]
 * @returns {Array<Array<String|null>>|null}
 */
export function pivotCellStyles(tableData, stops, sequential = true) {
    const fills = pivotCellFills(tableData, stops, sequential);
    if (!fills) {
        return null;
    }
    return fills.map((row) => row.map((fill) => (fill ? cellShade(fill.bg, fill.ink) : null)));
}
