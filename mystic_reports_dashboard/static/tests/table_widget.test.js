import {Component, useState, xml} from "@odoo/owl";
import {click, queryAll, queryFirst, queryOne, queryRect, waitUntil} from "@odoo/hoot-dom";
import {expect, test} from "@odoo/hoot";
import {mountWithCleanup, onRpc} from "@web/../tests/web_test_helpers";
import {TableWidget} from "@mystic_reports_dashboard/dashboard/components/table_widget";
import {animationFrame} from "@odoo/hoot-mock";
import {defineMailModels} from "@mail/../tests/mail_test_helpers";

defineMailModels();

/** A table in a box far smaller than it, as a widget on a dashboard is. */
class Box extends Component {
    static components = {TableWidget};
    static template = xml`
        <div t-attf-style="width: {{props.width || 300}}px; height: 200px;">
            <TableWidget widget="props.widget || {}" data="state.data" widgetContext="{period: null}"/>
        </div>`;
    static props = ["*"];

    setup() {
        this.state = useState({data: this.props.data});
    }
}

/** A pivot of two label columns, far wider and longer than a box. */
const WIDE_PIVOT = {
    type: "pivot_table",
    row_headers: ["Unit", "Team"],
    col_headers: Array.from({length: 12}, (_, i) => [`Month ${i + 1}`]),
    measure_count: 1,
    measure_labels: ["Count"],
    rows: Array.from({length: 30}, (_, id) => ({
        id,
        row_labels: ["North", `Team ${id}`],
        cells: Array.from({length: 12}, (__, i) => i * id),
    })),
};

/**
 * Scroll the widget's box both ways and give the boxes the test compares.
 *
 * @returns {{box: DOMRect, labels: DOMRect[], cells: DOMRect[], head: DOMRect, figure: DOMRect}}
 *     the box; the label headers and a row's labels; the head; the first
 *     figure's header
 */
function scrollBox() {
    const scroller = queryOne(".o_dashboard_widget_table");
    scroller.scrollLeft = 300;
    scroller.scrollTop = 100;
    expect(scroller.scrollLeft).toBe(300);
    expect(scroller.scrollTop).toBe(100);
    const rect = (el) => el.getBoundingClientRect();
    return {
        box: rect(scroller),
        labels: queryAll("thead th.mystic-table-row-header").map(rect),
        cells: queryAll("tbody tr:nth-child(10) .mystic-table-row-cell").map(rect),
        head: rect(queryOne("thead")),
        figure: rect(queryFirst("thead th.mystic-table-col-header")),
    };
}

test("a wide pivot keeps its header at the top and its labels at the left of its box", async () => {
    await mountWithCleanup(Box, {props: {data: WIDE_PIVOT, width: 600}});
    await waitUntil(() => queryOne(".mystic-table-pinned-labels"));

    const {box, labels, cells, head, figure} = scrollBox();
    expect(head.top).toBeCloseTo(box.top, {margin: 1});
    // Side by side at the left, a row's labels under their headers
    expect(labels[0].left).toBeCloseTo(box.left, {margin: 1});
    expect(labels[1].left).toBeCloseTo(labels[0].right, {margin: 1});
    expect(cells[0].left).toBeCloseTo(labels[0].left, {margin: 1});
    expect(cells[1].left).toBeCloseTo(labels[1].left, {margin: 1});
    // The figures went under them, hidden by a label's own background
    expect(figure.left).toBeLessThan(labels[1].right);
    const label = queryFirst("tbody tr:nth-child(10) .mystic-table-row-cell");
    expect(getComputedStyle(label).backgroundColor).not.toBe("rgba(0, 0, 0, 0)");
});

test("pinned labels stay side by side when a refresh narrows their columns", async () => {
    const withUnit = (unit) => ({
        ...WIDE_PIVOT,
        rows: WIDE_PIVOT.rows.map((row) => ({...row, row_labels: [unit, row.row_labels[1]]})),
    });
    const box = await mountWithCleanup(Box, {
        props: {data: withUnit("Reconnaissanceheadquarters"), width: 800},
    });
    await waitUntil(() => queryOne(".mystic-table-pinned-labels"));
    const [wide] = queryAll("thead th.mystic-table-row-header").map((el) => queryRect(el));

    box.state.data = withUnit("North");
    await animationFrame();
    await animationFrame();

    const [unit, team] = queryAll("thead th.mystic-table-row-header").map((el) => queryRect(el));
    expect(unit.width).toBeLessThan(wide.width - 10);
    expect(team.left).toBeCloseTo(unit.right, {margin: 1});
});

test("a pivot whose labels would take most of its box scrolls them away", async () => {
    await mountWithCleanup(Box, {props: {data: WIDE_PIVOT}});
    await animationFrame();
    await animationFrame();

    expect(".mystic-table-pinned-labels").toHaveCount(0);
    const {box, labels, head} = scrollBox();
    expect(labels[0].left).toBeLessThan(box.left - 100);
    // The header stays all the same
    expect(head.top).toBeCloseTo(box.top, {margin: 1});
});

test("a table wider and longer than its box scrolls both ways in the box", async () => {
    const columns = Array.from({length: 20}, (_, i) => `A column with a long name ${i}`);
    const data = {
        type: "simple_table",
        col_headers: columns,
        rows: Array.from({length: 40}, (_, id) => ({id, cells: columns})),
    };
    await mountWithCleanup(Box, {props: {data}});
    await animationFrame();

    // One scroller, the size of the box: the bar to scroll sideways with is
    // at the box's foot, not under the table's last row
    const scroller = queryOne(".o_dashboard_widget_table");
    expect(scroller.clientHeight).toBeLessThan(201);
    expect(scroller.scrollHeight).toBeGreaterThan(scroller.clientHeight);
    expect(scroller.scrollWidth).toBeGreaterThan(scroller.clientWidth);
});

test("a pivot's measure labels under its total wrap within their columns", async () => {
    const labels = ["Flights flown", "Minings made on the ground", "Mines installed by the unit"];
    const data = {
        type: "pivot_table",
        row_headers: ["Unit"],
        col_headers: labels.map((label) => ["Anti-tank", label]),
        measure_count: 3,
        measure_labels: labels,
        show_row_totals: true,
        rows: [{id: 1, row_labels: ["North"], cells: [1, 2, 3]}],
        row_totals: [[1, 2, 3]],
    };
    await mountWithCleanup(Box, {props: {data}});
    await animationFrame();

    // A label spilling out of its cell covers the next one's, and past the
    // table's edge it scrolls the table sideways
    const headers = queryAll(".mystic-table-total-header");
    expect(headers).toHaveLength(4);
    for (const header of headers) {
        expect(header.scrollWidth).toBeLessThan(header.clientWidth + 1);
    }
});

test("a click on a pivot's figure asks its widget for the records behind it", async () => {
    const data = {
        type: "pivot_table",
        row_headers: ["Country"],
        col_headers: [["May"], ["June"]],
        col_raw_values: ["2026-05-01", "2026-06-01"],
        measure_count: 1,
        measure_labels: ["Count"],
        measure_formats: [{aggregation: "count"}],
        rows: [
            {id: 1, row_labels: ["Ukraine"], raw_values: [7], cells: [3, 4]},
            {
                id: 2,
                row_labels: ["All"],
                raw_values: [],
                cells: [3, 4],
                hierarchy_meta: {is_subtotal: true},
            },
        ],
    };
    onRpc("dashboard_drilldown", ({model, args}) => {
        expect.step(`${model} ${args[0]}: ${JSON.stringify(args[1])}`);
        return {error: "Nothing opened in a test"};
    });
    await mountWithCleanup(Box, {
        props: {data, widget: {id: 5, _kind: "data", _model: "mystic.dashboard.widget"}},
    });
    await animationFrame();

    const cells = queryAll(".mystic-table-value-cell");
    // June's figure for Ukraine, then a subtotal's, which is no cell's records
    await click(cells[1]);
    await animationFrame();
    await click(cells[3]);
    await animationFrame();

    expect.verifySteps([
        'mystic.dashboard.widget 5: {"row_values":[7],"col_value":"2026-06-01","measure_idx":0}',
    ]);
});

/** A pivot of two measures over two months, its measures in rows. */
const MEASURES_IN_ROWS = {
    type: "pivot_table",
    row_headers: ["Country"],
    col_headers: [
        ["May", "Count"],
        ["May", "Share"],
        ["June", "Count"],
        ["June", "Share"],
    ],
    col_raw_values: ["2026-05-01", "2026-06-01"],
    measures_in: "rows",
    measure_count: 2,
    measure_labels: ["Count", "Share"],
    measure_formats: [
        {aggregation: "count"},
        {aggregation: "count", show_values_as: "pct_col"},
    ],
    rows: [
        {id: 1, row_labels: ["Ukraine"], raw_values: [7], cells: [3, 75, 4, 40]},
        {id: 2, row_labels: ["Poland"], raw_values: [8], cells: [1, 25, 6, 60]},
    ],
    show_row_totals: true,
    row_totals: [
        [7, null],
        [7, null],
    ],
    show_col_totals: true,
    col_totals: [4, 100, 10, 100],
    grand_total: [14, 100],
};

/**
 * The table as read: each line's cells, from the first it has.
 *
 * @returns {Array<String[]>}
 */
const tableText = () =>
    queryAll("tr").map((line) => [...line.children].map((cell) => cell.textContent.trim()));

test("a pivot's measures in rows take a line each, under one label", async () => {
    onRpc("dashboard_drilldown", ({args}) => {
        expect.step(JSON.stringify(args[1]));
        return {error: "Nothing opened in a test"};
    });
    await mountWithCleanup(Box, {
        props: {
            data: MEASURES_IN_ROWS,
            widget: {id: 5, _kind: "data", _model: "mystic.dashboard.widget"},
        },
    });
    await animationFrame();

    expect(tableText()).toEqual([
        ["Country", "Measure", "May", "June", "Total"],
        ["Ukraine", "Count", "3", "4", "7"],
        ["Share", "75%", "40%", ""],
        ["Poland", "Count", "1", "6", "7"],
        ["Share", "25%", "60%", ""],
        ["Total", "Count", "4", "10", "14"],
        ["Share", "100%", "100%", "100%"],
    ]);

    // June's share for Ukraine: the figure's own column and measure
    await click(queryAll(".mystic-table-value-cell")[3]);
    await animationFrame();
    expect.verifySteps(['{"row_values":[7],"col_value":"2026-06-01","measure_idx":1}']);
});

test("a pivot without row dimensions is a line per measure, whatever its measures are in", async () => {
    const data = {
        ...MEASURES_IN_ROWS,
        measures_in: "columns",
        row_headers: [],
        rows: [{id: 0, row_labels: [], raw_values: [], cells: [4, 40, 6, 60]}],
        row_totals: [[10, 100]],
        show_col_totals: false,
    };
    const box = await mountWithCleanup(Box, {props: {data}});
    await animationFrame();

    expect(tableText()).toEqual([
        ["Measure", "May", "June", "Total"],
        ["Count", "4", "6", "10"],
        ["Share", "40%", "60%", "100%"],
    ]);

    // A lone measure is named too, though its columns are headed by their
    // value alone
    box.state.data = {
        ...data,
        measure_count: 1,
        measure_labels: ["Count"],
        col_headers: [["May"], ["June"]],
        rows: [{id: 0, row_labels: [], raw_values: [], cells: [4, 6]}],
        row_totals: [[10]],
    };
    await animationFrame();
    expect(tableText()).toEqual([
        ["Measure", "May", "June", "Total"],
        ["Count", "4", "6", "10"],
    ]);
});

test("measures in rows without a column are one column of values, their total already", async () => {
    await mountWithCleanup(Box, {
        props: {
            data: {
                ...MEASURES_IN_ROWS,
                col_headers: [["Count"], ["Share"]],
                col_raw_values: [],
                rows: [{id: 1, row_labels: ["Ukraine"], raw_values: [7], cells: [3, 100]}],
                row_totals: [[3, null]],
                show_col_totals: false,
            },
        },
    });
    await animationFrame();

    expect(tableText()).toEqual([
        ["Country", "Measure", "Value"],
        ["Ukraine", "Count", "3"],
        ["Share", "100%"],
    ]);
});

test("a pivot shades a figure from its measure's palette between the row's ends", async () => {
    const data = {
        type: "pivot_table",
        row_headers: ["Country"],
        col_headers: [["May"], ["June"]],
        measure_count: 1,
        measure_labels: ["Count"],
        measure_formats: [
            {
                color_scale: "row",
                palette: {
                    sequential: true,
                    colors: ["#a4c2f4", "#1c4587"],
                    dark_colors: ["#a4c2f4", "#1c4587"],
                    keys: [1, 2],
                },
            },
        ],
        rows: [
            {id: 1, row_labels: ["Ukraine"], cells: [1, 9]},
            {
                id: 2,
                row_labels: ["All"],
                cells: [1, 9],
                hierarchy_meta: {is_subtotal: true},
            },
        ],
    };
    await mountWithCleanup(Box, {
        props: {data},
    });
    await animationFrame();

    const cells = queryAll(".mystic-table-value-cell");
    expect(cells[0].style.backgroundColor).toBe("rgb(164, 194, 244)");
    expect(cells[0].style.color).toBe("rgb(31, 31, 31)");
    expect(cells[0].style.cursor).toBe("pointer");
    expect(cells[1].style.backgroundColor).toBe("rgb(28, 69, 135)");
    expect(cells[1].style.color).toBe("rgb(255, 255, 255)");
    // The subtotal keeps the pointer off and the shade off
    expect(cells[2].style.backgroundColor).toBe("");
    expect(cells[2].style.cursor).toBe("");
    expect(cells[3].style.backgroundColor).toBe("");
});

test("a pivot's change from another period is signed, and its tooltip shows both figures", async () => {
    const data = {
        type: "pivot_table",
        row_headers: ["Currency"],
        col_headers: [["Count (% change)"], ["Sum: Amount (difference)"]],
        measure_count: 2,
        measure_labels: ["Count (% change)", "Sum: Amount (difference)"],
        measure_formats: [
            {aggregation: "count", comparison: "change"},
            {aggregation: "sum", comparison: "difference"},
        ],
        rows: [
            {
                id: 1,
                row_labels: ["EUR"],
                cells: [20, 3],
                cells_compared: [
                    [100, 120],
                    [4, 7],
                ],
            },
            // Nothing the period before: no change to tell
            {
                id: 2,
                row_labels: ["USD"],
                cells: [null, -2],
                cells_compared: [
                    [0, 5],
                    [2, 0],
                ],
            },
        ],
    };
    await mountWithCleanup(Box, {props: {data}});
    await animationFrame();

    const cells = queryAll(".mystic-table-value-cell");
    expect(cells.map((cell) => cell.textContent.trim())).toEqual(["+20%", "+3", "", "-2"]);
    expect(cells[0].title).toBe("100 → 120");
    expect(cells[2].title).toBe("0 → 5");
});
