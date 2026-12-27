/** @odoo-module **/

import {resolveChartPalette, scaleColor} from "@mystic_reports_dashboard/utils/chart_colors";

/**
 * Background of a pivot figure on a colour scale, as a spreadsheet colours
 * a block of numbers.
 *
 * Each measure chooses its scale and its palette, or no scale. A figure takes
 * its colour from where it sits between the smallest and the largest of its
 * measure's figures in its row, in its column, or in the whole dataset. The
 * first palette colour is the smallest, the last is the largest, and the
 * colours between are spread evenly across that range. A categorical palette
 * is only its first and last colour, so the scale stays one gradient.
 * Measures never share a scale, because a count and an amount are not one
 * range. Totals, subtotals and blanks stay unshaded: a total is
 * usually the extreme and would flatten every other figure, and a blank is
 * not a value. A zero is a value: it takes its place between the smallest
 * and the largest. A group with no spread takes the first colour, the low
 * end; nothing in it is larger than the rest. A figure alone in its group has
 * nothing to be compared with, and stays unshaded. Blank when zero is what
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
        `--table-bg: ${color}`,
        `--table-hover-bg: transparent`,
        `--table-accent-bg: transparent`,
        `background-color: ${color}`,
        `color: ${ink}`,
    ].join("; ");
}

/**
 * The scale of each measure: what its figures are compared with and the
 * colours they run through; null for a measure without one.
 *
 * @param {Object} tableData
 * @param {HTMLElement|null} el The element whose theme the colours are read
 *     in; without one, the light colours
 * @returns {Array<{mode: String, stops: String[]}|null>}
 */
function measureScales(tableData, el) {
    return (tableData.measure_formats || []).map((format) => {
        const mode = format?.color_scale;
        const known = mode === "row" || mode === "column" || DATASET_MODES.has(mode);
        if (!known || !format.palette) {
            return null;
        }
        const {series, sequential} = resolveChartPalette(el, format.palette);
        if (!series?.length) {
            return null;
        }
        // A long list of unrelated hues is not a colour scale
        const stops =
            !sequential && series.length > 2 ? [series[0], series[series.length - 1]] : series;
        return {mode, stops};
    });
}

/**
 * Fill of every figure, aligned with ``tableData.rows[].cells``: the
 * background and the text colour that reads on it. A cell without a shade
 * is null. Null when no measure has a scale with a colour.
 *
 * @param {Object} tableData
 * @param {HTMLElement|null} [el] The element whose theme the colours are
 *     read in. A sheet is a light page: without one, the light colours
 * @returns {Array<Array<{bg: String, ink: String}|null>>|null}
 */
export function pivotCellFills(tableData, el = null) {
    const scales = measureScales(tableData, el);
    if (!scales.some(Boolean)) {
        return null;
    }
    const measureCount = tableData.measure_count || 1;
    const rows = tableData.rows || [];
    const groups = new Map();
    rows.forEach((row, rowIndex) => {
        if (row.hierarchy_meta?.is_subtotal) {
            return;
        }
        (row.cells || []).forEach((value, colIndex) => {
            const measure = colIndex % measureCount;
            const scale = scales[measure];
            // Zero is finite, so it counts. A blank is null, not 0.
            if (!scale || !Number.isFinite(value)) {
                return;
            }
            let key = `m${measure}`;
            if (scale.mode === "row") {
                key = `r${rowIndex}m${measure}`;
            } else if (scale.mode === "column") {
                key = `c${colIndex}`;
            }
            const group = groups.get(key) || {
                stops: scale.stops,
                min: Infinity,
                max: -Infinity,
                cells: [],
            };
            group.min = Math.min(group.min, value);
            group.max = Math.max(group.max, value);
            group.cells.push({rowIndex, colIndex, value});
            groups.set(key, group);
        });
    });

    const fills = rows.map((row) => (row.cells || []).map(() => null));
    for (const group of groups.values()) {
        if (group.cells.length < 2) {
            continue;
        }
        for (const cell of group.cells) {
            // No spread: nothing is the large end of the scale, so the
            // first colour. A column of zeros is the low end, not the high.
            const ratio =
                group.max === group.min ? 0 : (cell.value - group.min) / (group.max - group.min);
            const bg = scaleColor(group.stops, ratio);
            fills[cell.rowIndex][cell.colIndex] = {bg, ink: inkOn(bg)};
        }
    }
    return fills;
}

/**
 * Inline style of every figure, aligned with ``tableData.rows[].cells``.
 * A cell without a shade is null. Null when no measure has a scale with a
 * colour.
 *
 * @param {Object} tableData
 * @param {HTMLElement|null} [el] As ``pivotCellFills`` takes it
 * @returns {Array<Array<String|null>>|null}
 */
export function pivotCellStyles(tableData, el = null) {
    const fills = pivotCellFills(tableData, el);
    if (!fills) {
        return null;
    }
    return fills.map((row) => row.map((fill) => (fill ? cellShade(fill.bg, fill.ink) : null)));
}
