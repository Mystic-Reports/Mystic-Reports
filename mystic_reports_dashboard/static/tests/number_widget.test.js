import {Component, xml} from "@odoo/owl";
import {expect, test} from "@odoo/hoot";
import {isVisible, queryOne, queryRect} from "@odoo/hoot-dom";
import {contains, mountWithCleanup, onRpc} from "@web/../tests/web_test_helpers";
import {DashboardWidgetFrame} from "@mystic_reports_dashboard/dashboard/dashboard_widget_frame";
import {NumberWidget} from "@mystic_reports_dashboard/dashboard/components/number_widget";
import {defineMailModels} from "@mail/../tests/mail_test_helpers";

defineMailModels();

class Box extends Component {
    static components = {NumberWidget};
    static template = xml`
        <div t-attf-style="width: {{props.width || 260}}px; height: {{props.height || 110}}px;">
            <NumberWidget widget="props.widget || {}" data="props.data" widgetContext="{period: null}"/>
        </div>`;
    static props = ["*"];
}

const LONG_TITLE = "Orders waiting for a confirmation of their delivery date";

/** A big number in its frame, in a box of a dashboard's cells */
class FramedBox extends Component {
    static components = {DashboardWidgetFrame, NumberWidget};
    static template = xml`
        <div t-attf-style="width: {{props.width}}px; height: {{props.height}}px;">
            <DashboardWidgetFrame widget="widget" widgetContext="widgetContext" untitled="''">
                <NumberWidget widget="widget" data="props.data" widgetContext="widgetContext"/>
            </DashboardWidgetFrame>
        </div>`;
    static props = ["*"];

    setup() {
        this.widget = {
            id: 7,
            _model: "mystic.dashboard.widget",
            name: LONG_TITLE,
            note: this.props.note,
            can_edit: true,
        };
        this.widgetContext = {period: null, edit: () => null, copy: () => null};
    }
}

/**
 * What the server answers for a count, with the test's own values over it.
 *
 * @param {Object} values
 * @returns {Object}
 */
function answer(values) {
    return {
        value: 1284,
        unit: "",
        format: {aggregation: "count", decimals: null, format_as_time: false},
        comparison: "none",
        compared: null,
        change: null,
        status: null,
        highlight_style: "figure",
        ...values,
    };
}

const compared = (value) => ({
    value,
    name: "",
    dates: "11/01/2026 – 11/10/2026",
    days: "Nov 1 – 10",
});

test("a rise and a fall are told by an arrow, and say what they are from", async () => {
    await mountWithCleanup(Box, {
        props: {
            data: answer({
                comparison: "change",
                compared: compared(1142),
                change: {value: 12.43, trend: "good"},
            }),
        },
    });
    expect(".o_number_figure").toHaveText("1,284");
    expect(".o_number_change").toHaveText("▲ 12%");
    expect(".o_number_compared").toHaveText("from 1,142, Nov 1 – 10");
    expect(".o_number_compared").toHaveAttribute(
        "title",
        "from 1,142, previous period (11/01/2026 – 11/10/2026)"
    );
});

test("a change too small to print is no change", async () => {
    await mountWithCleanup(Box, {
        props: {
            data: answer({
                value: 7.331,
                comparison: "difference",
                compared: compared(7.33),
                change: {value: 0.001, trend: "good"},
            }),
        },
    });
    expect(".o_number_change").toHaveText("= 0.00");
    expect(".o_number_change").not.toHaveAttribute("data-trend");
});

test("two percentages differ in points", async () => {
    await mountWithCleanup(Box, {
        props: {
            data: answer({
                value: 78,
                format: {aggregation: "share", decimals: null, format_as_time: false},
                comparison: "difference",
                compared: compared(81),
                change: {value: -3, trend: "bad"},
            }),
        },
    });
    expect(".o_number_figure").toHaveText("78%");
    expect(".o_number_change").toHaveText("▼ 3.0 pp");
});

test("without a figure there is a dash, and without a period no comparison", async () => {
    await mountWithCleanup(Box, {
        props: {data: answer({value: null, unit: "h", comparison: "change"})},
    });
    expect(".o_number_figure").toHaveText("—");
    expect(".o_number_details").toHaveText("No period to compare with");
});

test("a period without records is said to have none", async () => {
    await mountWithCleanup(Box, {
        props: {data: answer({value: 5, comparison: "change", compared: compared(null)})},
    });
    expect(".o_number_compared").toHaveText("no records, Nov 1 – 10");
    expect(".o_number_change").toHaveCount(0);
});

test("a status colours the figure or the background, and is the figure's tooltip", async () => {
    const colours = () => ({
        figure: getComputedStyle(queryOne(".o_number_figure")).color,
        text: getComputedStyle(queryOne(".o_dashboard_widget_number")).color,
        box: getComputedStyle(queryOne(".o_dashboard_widget_number")).backgroundColor,
    });
    await mountWithCleanup(Box, {props: {data: answer({status: "critical"})}});
    expect(".o_number_figure").toHaveAttribute("title", "Critical");
    expect(".o_dashboard_widget_number i").toHaveCount(0);
    let drawn = colours();
    expect(drawn.figure).not.toBe(drawn.text);
    expect(drawn.box).toBe("rgba(0, 0, 0, 0)");
    queryOne(".o_dashboard_widget_number").closest("div[style*=width]").remove();

    await mountWithCleanup(Box, {
        props: {data: answer({status: "critical", highlight_style: "background"})},
    });
    drawn = colours();
    expect(drawn.figure).toBe(drawn.text);
    expect(drawn.box).not.toBe("rgba(0, 0, 0, 0)");
});

test("a long figure fits a narrow box, a short one is larger", async () => {
    await mountWithCleanup(Box, {
        props: {data: answer({value: 123456789012, unit: "km"}), width: 160},
    });
    const box = queryRect(".o_dashboard_widget_number");
    const long = queryOne(".o_number_figure");
    expect(long.scrollWidth).toBeLessThan(long.clientWidth + 1);
    expect(queryRect(long).right).toBeLessThan(box.right + 1);
    expect(parseFloat(getComputedStyle(long).fontSize)).toBeLessThan(25);
    queryOne(".o_dashboard_widget_number").closest("div[style*=width]").remove();

    await mountWithCleanup(Box, {props: {data: answer({value: 37}), width: 160}});
    expect(
        parseFloat(getComputedStyle(queryOne(".o_number_figure")).fontSize)
    ).toBeGreaterThan(45);
});

test("each figure opens its own records", async () => {
    onRpc("dashboard_drilldown", ({args}) => {
        expect.step(args[1].figure);
        return {error: "Not opened in a test"};
    });
    await mountWithCleanup(Box, {
        props: {
            widget: {id: 7, _model: "mystic.dashboard.widget"},
            data: answer({comparison: "difference", compared: compared(0)}),
        },
    });
    await contains(".o_number_figure").click();
    await contains(".o_number_compared").click();
    expect.verifySteps(["shown", "compared"]);
});

const judged = () =>
    answer({
        status: "warning",
        comparison: "change",
        compared: compared(1142),
        change: {value: 12.43, trend: "good"},
    });

test("one row high, a title and its figure share a line", async () => {
    await mountWithCleanup(FramedBox, {props: {data: judged(), note: "<p>A note</p>", width: 222, height: 44}});
    const box = queryRect(".o_dashboard_widget");
    const title = queryRect(".o_dashboard_widget_header h6");
    const change = queryRect(".o_number_change");
    const figure = queryRect(".o_number_figure");

    // Side by side in this order, inside the box
    expect(title.width).toBeGreaterThan(40);
    expect(title.right).toBeLessThan(change.left);
    expect(change.right).toBeLessThan(figure.left);
    expect(figure.right).toBeLessThan(box.right + 1);
    for (const part of [title, change, figure]) {
        expect(part.top).toBeGreaterThan(box.top - 1);
        expect(part.bottom).toBeLessThan(box.bottom + 1);
    }
    expect(figure.height).toBeGreaterThan(20);

    // What has no room is said by the tooltips
    expect(isVisible(".o_number_compared")).toBe(false);
    expect(isVisible(".o_dashboard_widget_note")).toBe(false);
    expect(".o_number_change").toHaveAttribute(
        "title",
        "from 1,142, previous period (11/01/2026 – 11/10/2026)"
    );

    // The buttons shown on hover leave the figure to be clicked
    const buttons = queryRect(".o_widget_actions_panel");
    expect(buttons.left).toBeGreaterThan(box.left - 1);
    expect(buttons.right).toBeLessThan(figure.left + 1);
});

test("one row high and narrow, the figure is whole and its change is left out", async () => {
    await mountWithCleanup(FramedBox, {props: {data: judged(), width: 110, height: 38}});
    const box = queryRect(".o_dashboard_widget");
    const figure = queryOne(".o_number_figure");
    expect(isVisible(".o_number_change")).toBe(false);
    expect(figure.scrollWidth).toBeLessThan(figure.clientWidth + 1);
    expect(queryRect(figure).right).toBeLessThan(box.right + 1);
    expect(queryRect(".o_dashboard_widget_header h6").width).toBeGreaterThan(10);
});

test("two rows high, the title stands over the figure", async () => {
    await mountWithCleanup(FramedBox, {props: {data: judged(), width: 340, height: 100}});
    expect(queryRect(".o_number_figure").top).toBeGreaterThan(
        queryRect(".o_dashboard_widget_header h6").bottom
    );
    expect(isVisible(".o_number_compared")).toBe(true);
});

test("two rows high and narrow, the details keep to one line inside the box", async () => {
    await mountWithCleanup(FramedBox, {props: {data: judged(), width: 222, height: 100}});
    const box = queryRect(".o_dashboard_widget");
    const details = queryRect(".o_number_details");
    expect(details.bottom).toBeLessThan(box.bottom + 1);
    expect(details.right).toBeLessThan(box.right + 1);
    expect(queryRect(".o_number_compared").top).toBeLessThan(
        queryRect(".o_number_change").bottom
    );
    expect(queryRect(".o_number_compared").width).toBeGreaterThan(30);
});

test("two rows high, neither a note nor a narrow box cuts a number", async () => {
    await mountWithCleanup(FramedBox, {
        props: {data: judged(), note: "<p>A note</p>", width: 110, height: 87},
    });
    const box = queryRect(".o_dashboard_widget");
    const title = queryRect(".o_dashboard_widget_header");
    expect(queryRect(".o_number_figure").top).toBeGreaterThan(title.bottom - 1);
    expect(queryRect(".o_number_details").bottom).toBeLessThan(box.bottom + 1);
    expect(queryRect(".o_number_change").right).toBeLessThan(box.right + 1);
    expect(getComputedStyle(queryOne(".o_dashboard_widget_number")).overflowY).toBe(
        "hidden"
    );
});
