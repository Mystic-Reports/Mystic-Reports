import {Component, xml} from "@odoo/owl";
import {expect, test} from "@odoo/hoot";
import {TableWidget} from "@mystic_reports_dashboard/dashboard/components/table_widget";
import {animationFrame} from "@odoo/hoot-mock";
import {defineMailModels} from "@mail/../tests/mail_test_helpers";
import {mountWithCleanup} from "@web/../tests/web_test_helpers";
import {queryOne} from "@odoo/hoot-dom";

defineMailModels();

/** A table in a box far smaller than it, as a widget on a dashboard is. */
class Box extends Component {
    static components = {TableWidget};
    static template = xml`
        <div style="width: 300px; height: 200px;">
            <TableWidget widget="{}" data="props.data"/>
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
