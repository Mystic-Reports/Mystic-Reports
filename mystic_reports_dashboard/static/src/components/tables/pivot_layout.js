/** @odoo-module **/

import {_t} from "@web/core/l10n/translation";

/**
 * How a pivot's figures are laid out, for whatever draws them: the table on a
 * page and its Excel sheet. The figures come in one order (`cells`, each
 * column's measures side by side), whichever way the measures are shown, so
 * what goes by a figure's index (its format, its shade, its drill-down) needs
 * no layout.
 *
 * Every row, and the Total row, takes the same lines: one holding every
 * figure, or with the measures in rows one per measure. A lone measure takes
 * one line either way, so the setting says nothing to it. Without row
 * dimensions the measures are the rows, a lone one too: nothing else names
 * the table's lines.
 *
 * @typedef {Object} PivotLine
 * @property {String|null} measure the measure the line shows; null when it
 *     shows them all
 * @property {Number[]} cells the figures it shows, by their index in `cells`
 * @property {Number[]} totals the row's totals it shows, by measure
 *
 * @param {Object} tableData
 * @returns {{inRows: Boolean, grouped: Boolean, rowHeaders: String[], colHeaders: Array<String[]>,
 *     totalLabels: String[], lines: PivotLine[]}} `inRows`: a line shows one
 *     measure; `grouped`: a row's lines stand beside its labels;
 *     `totalLabels`: a label per Total column, none when they are not shown
 */
export function pivotLayout(tableData) {
    const rowHeaders = tableData.row_headers || [];
    const colHeaders = tableData.col_headers || [];
    const measures = tableData.measure_labels || [];
    const count = tableData.measure_count || 1;

    if (rowHeaders.length && (tableData.measures_in !== "rows" || count < 2)) {
        const totalLabels = tableData.show_row_totals ? measures : [];
        return {
            inRows: false,
            grouped: false,
            rowHeaders,
            colHeaders,
            totalLabels,
            lines: [
                {
                    measure: null,
                    cells: [...colHeaders.keys()],
                    totals: [...totalLabels.keys()],
                },
            ],
        };
    }

    // Without a column the headers name the measures, and a line's only figure
    // is its total already
    const hasColumn = !colHeaders.length || Boolean(tableData.col_raw_values?.length);
    const columns = hasColumn
        ? colHeaders.filter((_header, index) => index % count === 0).map(([value]) => [value])
        : [[_t("Value")]];
    const totalLabels = tableData.show_row_totals && hasColumn ? [_t("Total")] : [];
    return {
        inRows: true,
        grouped: Boolean(rowHeaders.length),
        rowHeaders: [...rowHeaders, _t("Measure")],
        colHeaders: columns,
        totalLabels,
        lines: measures.map((measure, index) => ({
            measure,
            cells: columns.map((_header, column) => column * count + index),
            totals: totalLabels.map(() => index),
        })),
    };
}
