import {beforeEach, expect, test} from "@odoo/hoot";
import {buildExcelExportPayload} from "@mystic_reports_dashboard/dashboard/data_widget";
import {patchTranslations} from "@web/../tests/web_test_helpers";

// The totals are named in the user's language
beforeEach(() => patchTranslations());

/**
 * The sheet the pivot export writes from a payload, row by row from
 * column A, bold cells starred: header rows first, each header as wide as it
 * says, then a row title and its values.
 *
 * @param {Object} payload
 * @returns {Array<Array<String>>}
 */
function sheet(payload) {
    const text = (item) => {
        const shown = String(item.title ?? item.value);
        return item.is_bold ? `*${shown}*` : shown;
    };
    const headerRows = [
        ...payload.col_group_headers,
        payload.measure_headers,
        payload.origin_headers,
    ].filter((row) => row.length);
    return [
        ...headerRows.map((row) => [
            "",
            ...row.flatMap((header) => [text(header), ...Array(header.width - 1).fill("")]),
        ]),
        ...payload.rows.map((row) => [
            " ".repeat(5 * row.indent) + row.title,
            ...row.values.map(text),
        ]),
    ];
}

test("a pivot exports under its column groups, with a total per measure", () => {
    const payload = buildExcelExportPayload(
        {
            type: "pivot_table",
            model_name: "res.partner",
            row_headers: ["Unit", "Battalion"],
            col_headers: [
                ["Kyiv", "Count"],
                ["Kyiv", "Sum: Hits"],
                ["Lviv", "Count"],
                ["Lviv", "Sum: Hits"],
            ],
            measure_labels: ["Count", "Sum: Hits"],
            measure_count: 2,
            rows: [
                {
                    row_labels: ["1st brigade", ""],
                    cells: [3, 5, 1, 2],
                    hierarchy_meta: {level: 0, is_subtotal: true},
                },
                {
                    row_labels: ["", "2nd battalion"],
                    cells: [3, 5, 1, 2],
                    hierarchy_meta: {level: 1, is_subtotal: false},
                },
            ],
            row_totals: [
                [4, 7],
                [4, 7],
            ],
            col_totals: [3, 5, 1, 2],
            grand_total: [4, 7],
            show_row_totals: true,
            show_col_totals: true,
        },
        "Hits by city"
    );

    expect(sheet(payload)).toEqual([
        ["", "Kyiv", "", "Lviv", ""],
        ["", "Count", "Sum: Hits", "Count", "Sum: Hits", "*Total: Count*", "*Total: Sum: Hits*"],
        ["Unit / Battalion", "", "", "", "", "", ""],
        ["1st brigade", "*3*", "*5*", "*1*", "*2*", "*4*", "*7*"],
        ["     2nd battalion", "3", "5", "1", "2", "*4*", "*7*"],
        ["Total", "*3*", "*5*", "*1*", "*2*", "*4*", "*7*"],
    ]);
});

test("a pivot of one measure exports one header row and a plain Total column", () => {
    const payload = buildExcelExportPayload(
        {
            type: "pivot_table",
            row_headers: ["Unit"],
            col_headers: [["Kyiv"], ["Lviv"]],
            measure_labels: ["Count"],
            rows: [
                {row_labels: ["1st brigade"], cells: [3, 1], hierarchy_meta: {level: 0}},
                {row_labels: ["2nd brigade"], cells: [0, 2], hierarchy_meta: {level: 0}},
            ],
            row_totals: [[4], [2]],
            show_row_totals: true,
            show_col_totals: false,
        },
        "Hits by city"
    );

    expect(sheet(payload)).toEqual([
        ["", "Kyiv", "Lviv", "*Total*"],
        ["Unit", "", "", ""],
        ["1st brigade", "3", "1", "*4*"],
        ["2nd brigade", "0", "2", "*2*"],
    ]);
});

test("a pivot with its measures in rows exports them indented under each row", () => {
    const payload = buildExcelExportPayload(
        {
            type: "pivot_table",
            row_headers: ["Unit"],
            col_headers: [
                ["Kyiv", "Count"],
                ["Kyiv", "Sum: Hits"],
                ["Lviv", "Count"],
                ["Lviv", "Sum: Hits"],
            ],
            measure_labels: ["Count", "Sum: Hits"],
            measure_count: 2,
            measures_in: "rows",
            col_raw_values: [1, 2],
            rows: [{row_labels: ["1st brigade"], cells: [3, 5, 1, 2], hierarchy_meta: {level: 0}}],
            row_totals: [[4, 7]],
            col_totals: [3, 5, 1, 2],
            grand_total: [4, 7],
            show_row_totals: true,
            show_col_totals: true,
        },
        "Hits by city"
    );

    expect(sheet(payload)).toEqual([
        ["", "Kyiv", "Lviv", "*Total*"],
        ["Unit / Measure", "", "", ""],
        ["1st brigade", "", "", ""],
        ["     Count", "3", "1", "*4*"],
        ["     Sum: Hits", "5", "2", "*7*"],
        ["Total", "", "", ""],
        ["     Count", "*3*", "*1*", "*4*"],
        ["     Sum: Hits", "*5*", "*2*", "*7*"],
    ]);
});

test("a pivot without row dimensions exports a row per measure", () => {
    const payload = buildExcelExportPayload(
        {
            type: "pivot_table",
            row_headers: [],
            col_headers: [
                ["Kyiv", "Count"],
                ["Kyiv", "Sum: Hits"],
            ],
            col_raw_values: [1],
            measure_labels: ["Count", "Sum: Hits"],
            measure_count: 2,
            rows: [{row_labels: [], cells: [3, 5], hierarchy_meta: {level: 0}}],
            show_row_totals: false,
            show_col_totals: false,
        },
        "Hits by city"
    );

    expect(sheet(payload)).toEqual([
        ["", "Kyiv"],
        ["Measure", ""],
        ["Count", "3"],
        ["Sum: Hits", "5"],
    ]);
});

test("a coloured pivot exports each figure's fill, and nothing else's", () => {
    const table = {
        type: "pivot_table",
        row_headers: ["Unit"],
        col_headers: [["Kyiv"], ["Lviv"]],
        measure_labels: ["Count"],
        measure_count: 1,
        measure_formats: [
            {
                color_scale: "row",
                // A sheet is a light page: the dark colours never reach it
                palette: {
                    sequential: true,
                    colors: ["#a4c2f4", "#1c4587"],
                    dark_colors: ["#111111", "#222222"],
                    keys: [1, 2],
                },
            },
        ],
        rows: [
            {row_labels: ["1st brigade"], cells: [1, 9], hierarchy_meta: {level: 0}},
            {
                row_labels: ["All"],
                cells: [1, 9],
                hierarchy_meta: {level: 0, is_subtotal: true},
            },
        ],
        row_totals: [[10], [10]],
        show_row_totals: true,
        show_col_totals: false,
    };
    const payload = buildExcelExportPayload(table, "Hits by city");
    // The first row only names the row dimension
    const [low, high, total] = payload.rows[1].values;
    expect(low).toEqual({
        value: 1,
        is_bold: false,
        bg_color: "#a4c2f4",
        font_color: "#1f1f1f",
    });
    expect(high.bg_color).toBe("#1c4587");
    expect(high.font_color).toBe("#ffffff");
    // The total and a subtotal are not figures of the scale
    expect(total.bg_color).toBe(undefined);
    expect(payload.rows[2].values[0].bg_color).toBe(undefined);

    const plain = buildExcelExportPayload(
        {...table, measure_formats: [{color_scale: "none", palette: null}]},
        "Hits by city"
    );
    expect(plain.rows[1].values[0].bg_color).toBe(undefined);
});

test("a simple table exports its header and rows as they are, anything else nothing", () => {
    const table = {
        type: "simple_table",
        col_headers: ["Name", "Flights"],
        rows: [{cells: ["1st brigade", 12]}, {cells: ["2nd brigade", null]}],
    };

    expect(sheet(buildExcelExportPayload(table, "Units"))).toEqual([
        ["", "*Name*", "*Flights*"],
        ["", "1st brigade", "12"],
        ["", "2nd brigade", ""],
    ]);
    expect(buildExcelExportPayload({error: "Failed to load widget data"}, "Units")).toBe(null);
    expect(buildExcelExportPayload({type: "bar", labels: [], datasets: []}, "Units")).toBe(null);
});
