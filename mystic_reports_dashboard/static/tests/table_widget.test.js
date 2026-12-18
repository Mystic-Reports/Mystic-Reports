import {Component, xml} from "@odoo/owl";
import {click, queryAll, queryOne} from "@odoo/hoot-dom";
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
        <div style="width: 300px; height: 200px;">
            <TableWidget widget="props.widget || {}" data="props.data" widgetContext="{period: null}"/>
        </div>`;
    static props = ["*"];
}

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
