// The kinds, whose models the hook asks: it looks them up in their registry
import "@mystic_reports_dashboard/dashboard/builtin_widget_kinds";
import {Component, useState, xml} from "@odoo/owl";
import {Deferred, animationFrame} from "@odoo/hoot-mock";
import {expect, test} from "@odoo/hoot";
import {mountWithCleanup, onRpc, preloadBundle} from "@web/../tests/web_test_helpers";
import {WidgetContent} from "@mystic_reports_dashboard/dashboard/widget_content";
import {defineMailModels} from "@mail/../tests/mail_test_helpers";
import {makeWidgetContext} from "@mystic_reports_dashboard/dashboard/widget_context";
import {useWidgetData} from "@mystic_reports_dashboard/dashboard/hooks/use_widget_data";

defineMailModels();
preloadBundle("web.chartjs_lib");

class Figures extends Component {
    static template = xml`
        <span class="o_figures" t-esc="state.loading ? 'loading' : state.data.period"/>`;
    static props = ["*"];

    setup() {
        this.state = useWidgetData();
    }
}

/** A dashboard of one widget, whose period the test changes. */
class Board extends Component {
    static components = {Figures};
    static template = xml`<Figures widget="widget" widgetContext="widgetContext"/>`;
    static props = ["*"];

    setup() {
        this.widget = {id: 7, _kind: "data", _model: "mystic.dashboard.widget"};
        this.widgetContext = useState({period: {period: "this_month"}});
    }
}

test("a widget shows the period last asked for when an earlier answer comes after", async () => {
    const answers = {this_month: new Deferred(), last_month: new Deferred()};
    onRpc("dashboard_data", ({kwargs}) => {
        expect.step(kwargs.period.period);
        return answers[kwargs.period.period];
    });
    const board = await mountWithCleanup(Board);

    board.widgetContext.period = {period: "last_month"};
    await animationFrame();
    answers.last_month.resolve({period: "last_month"});
    await animationFrame();
    answers.this_month.resolve({period: "this_month"});
    await animationFrame();

    expect.verifySteps(["this_month", "last_month"]);
    expect(".o_figures").toHaveText("last_month");
});

test("a widget asks its own model for its data", async () => {
    onRpc("dashboard_data", ({model, args}) => {
        expect.step(`${model} ${args[0]}`);
        return {period: "this_month"};
    });
    await mountWithCleanup(Figures, {
        props: {
            widget: {id: 7, _kind: "multi", _model: "mystic.dashboard.multi.widget"},
            widgetContext: {period: {period: "this_month"}},
        },
    });
    await animationFrame();

    expect.verifySteps(["mystic.dashboard.multi.widget 7"]);
});

test("a widget that comes with its data asks for none", async () => {
    onRpc("dashboard_data", () => expect.step("asked"));
    await mountWithCleanup(Figures, {
        props: {
            widget: {
                id: 7,
                _kind: "data",
                _model: "mystic.dashboard.widget",
                _data: {period: "as printed"},
            },
            widgetContext: {period: {period: "this_month"}},
        },
    });
    await animationFrame();

    expect.verifySteps([]);
    expect(".o_figures").toHaveText("as printed");
});

const TABLE = {type: "simple_table", col_headers: ["Name"], rows: [{id: 1, cells: ["Ann"]}]};
const CHART = {labels: ["May 2026"], datasets: [{label: "Partners", type: "bar", data: [1]}]};

/**
 * A data widget as the dashboard view receives it.
 *
 * @param {String} widgetType "table" or "chart"
 * @param {String} writeDate when it was last saved
 * @returns {Object}
 */
function dataWidget(widgetType, writeDate) {
    return {
        id: 7,
        _kind: "data",
        _model: "mystic.dashboard.widget",
        widget_type: widgetType,
        chart_type: "bar",
        write_date: writeDate,
    };
}

/** A page of one data widget, which the test replaces as the dashboard does. */
class Page extends Component {
    static components = {WidgetContent};
    static template = xml`<WidgetContent widget="state.widget" widgetContext="widgetContext"/>`;
    static props = ["*"];

    setup() {
        this.state = useState({widget: dataWidget("table", "2026-12-06 10:00:00")});
        this.widgetContext = useState(makeWidgetContext());
    }

    /**
     * The widgets read again, and their data with them: after a widget's form
     * is saved, and on an auto refresh.
     *
     * @param {Object} widget
     */
    replace(widget) {
        this.state.widget = widget;
        this.widgetContext.refreshKey += 1;
    }
}

test("a widget turned from a table into a chart is not drawn with the table's data", async () => {
    const chartAnswer = new Deferred();
    const answers = [TABLE, chartAnswer];
    onRpc("dashboard_data", () => answers.shift());
    const page = await mountWithCleanup(Page);
    await animationFrame();
    expect("td").toHaveText("Ann");

    page.replace(dataWidget("chart", "2026-12-06 10:05:00"));
    await animationFrame();
    expect(".o_dashboard_widget_loading").toHaveCount(1);
    chartAnswer.resolve(CHART);
    await animationFrame();

    expect("canvas").toHaveCount(1);
});

test("a refresh keeps an unchanged widget's data on screen until the new are in", async () => {
    const answers = [TABLE, new Deferred()];
    onRpc("dashboard_data", () => answers.shift());
    const page = await mountWithCleanup(Page);
    await animationFrame();

    page.replace(dataWidget("table", "2026-12-06 10:00:00"));
    await animationFrame();

    expect(".o_dashboard_widget_loading").toHaveCount(0);
    expect("td").toHaveText("Ann");
});
