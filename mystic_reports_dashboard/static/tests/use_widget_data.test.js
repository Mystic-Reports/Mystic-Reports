// The kinds, whose models the hook asks: it looks them up in their registry
import "@mystic_reports_dashboard/dashboard/builtin_widget_kinds";
import {Component, useState, xml} from "@odoo/owl";
import {Deferred, animationFrame} from "@odoo/hoot-mock";
import {expect, test} from "@odoo/hoot";
import {mountWithCleanup, onRpc} from "@web/../tests/web_test_helpers";
import {defineMailModels} from "@mail/../tests/mail_test_helpers";
import {useWidgetData} from "@mystic_reports_dashboard/dashboard/hooks/use_widget_data";

defineMailModels();

class Figures extends Component {
    static template = xml`
        <span class="o_figures" t-esc="state.loading ? 'loading' : state.data.period"/>`;
    static props = ["*"];

    setup() {
        this.state = useWidgetData(7);
    }
}

/** A dashboard of one widget, whose period the test changes. */
class Board extends Component {
    static components = {Figures};
    static template = xml`<Figures widget="widget" dashboardConfig="state.config"/>`;
    static props = ["*"];

    setup() {
        this.widget = {_kind: "data", _model: "mystic.dashboard.widget"};
        this.state = useState({config: {period: "this_month"}});
    }
}

test("a widget shows the period last asked for when an earlier answer comes after", async () => {
    const answers = {this_month: new Deferred(), last_month: new Deferred()};
    onRpc("dashboard_data", ({kwargs}) => {
        expect.step(kwargs.period.period);
        return answers[kwargs.period.period];
    });
    const board = await mountWithCleanup(Board);

    board.state.config = {period: "last_month"};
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
            widget: {_kind: "multi", _model: "mystic.dashboard.multi.widget"},
            dashboardConfig: {period: "this_month"},
        },
    });
    await animationFrame();

    expect.verifySteps(["mystic.dashboard.multi.widget 7"]);
});
