import {Deferred, advanceTime, animationFrame} from "@odoo/hoot-mock";
import {contains, getService, mountWithCleanup, onRpc} from "@web/../tests/web_test_helpers";
import {expect, test} from "@odoo/hoot";
import {WebClient} from "@web/webclient/webclient";
import {defineMailModels} from "@mail/../tests/mail_test_helpers";

defineMailModels();

/** Where the viewer's own choice of period for dashboard 1 is kept. */
const STORED_CONFIG = "dashboard_config_1";

const TABLE = {
    type: "simple_table",
    col_headers: ["Name"],
    rows: [{id: 1, cells: ["YourCompany"]}],
    header_orientation: "horizontal",
};

/**
 * What /mystic_dashboard/load answers: one table, last week by default.
 *
 * @returns {Object}
 */
function dashboardData() {
    return {
        dashboard: {
            id: 1,
            name: "Flights",
            default_config: {period: "last_week", filterType: "datetime"},
        },
        widgets: [
            {
                id: 7,
                item_id: 3,
                name: "Partners",
                title: false,
                note: false,
                widget_type: "table",
                _widget_model: "data",
                palette: null,
                min_w: 4,
                min_h: 2,
                default_w: 6,
                default_h: 6,
                placed_in: [],
                sequence: 10,
                size: "2",
            },
        ],
        layout: {
            id: false,
            kind: "screen",
            columns: 12,
            row_height: 44,
            page: null,
            placements: [
                {
                    id: false,
                    item_id: 3,
                    x: 0,
                    y: 0,
                    w: 6,
                    h: 6,
                    allow_page_break: true,
                    page_break_before: false,
                },
            ],
        },
        can_edit: true,
        can_edit_layout: true,
    };
}

/**
 * Serve the dashboard's routes, each step logged.
 *
 * @param {Function} answerWidget gives the table's data, or a promise of it
 */
function serveDashboard(answerWidget) {
    onRpc("/mystic_dashboard/load", () => {
        expect.step("load dashboard");
        return dashboardData();
    });
    onRpc("/mystic_dashboard/placeholders", () => ({dashboard: {}, widgets: {}}));
    onRpc("/mystic_dashboard/widget_data", async (request) => {
        const {params} = await request.json();
        expect.step(`load table for ${params.dashboard_period}`);
        return answerWidget();
    });
    onRpc("mystic.period", "search_read", () => []);
}

async function openDashboard() {
    await mountWithCleanup(WebClient);
    await getService("action").doAction({
        type: "ir.actions.client",
        tag: "mystic_dashboard.dashboard_action",
        context: {active_id: 1},
    });
    await animationFrame();
}

test("auto refresh counts down from the moment every widget has its figures", async () => {
    let answer = new Deferred();
    serveDashboard(() => answer);
    await openDashboard();
    expect.verifySteps(["load dashboard", "load table for last_week"]);

    await contains("#o_dashboard_auto_refresh").check();
    await advanceTime(60_000);
    expect.verifySteps([]);

    answer.resolve(TABLE);
    answer = new Deferred();
    await animationFrame();
    await advanceTime(29_000);
    expect.verifySteps([]);
    await advanceTime(1_000);
    await animationFrame();
    expect.verifySteps(["load dashboard", "load table for last_week"]);

    // The table loads again: the next countdown waits for it
    await advanceTime(60_000);
    expect.verifySteps([]);
});

test("a widget is copied to another dashboard its viewer may edit", async () => {
    serveDashboard(() => TABLE);
    onRpc("mystic.dashboard", "search_read", () => [
        {id: 1, name: "Flights", can_edit: true},
        {id: 2, name: "Weekly", can_edit: true},
        {id: 4, name: "Theirs", can_edit: false},
    ]);
    onRpc("mystic.dashboard.item", "clone_widget", ({args, kwargs}) => {
        expect.step(`copy item ${args[0]} to ${kwargs.dashboard_id} as ${kwargs.name}`);
        return true;
    });
    await openDashboard();
    expect.verifySteps(["load dashboard", "load table for last_week"]);

    // The header's buttons show on hover, which a synthetic pointer does not give
    await contains(".o_widget_copy_btn", {visible: false}).click();
    // Neither the dashboard it is on nor one the viewer only sees
    expect(".o_mystic_dashboard_picker option").toHaveCount(1);
    expect(".o_mystic_dashboard_picker option").toHaveText("Weekly");
    await contains(".o_mystic_copy_widget_name").edit("Partners, weekly");
    await contains(".o_mystic_copy_to_dashboard_confirm").click();

    expect.verifySteps(["copy item 3 to 2 as Partners, weekly"]);
    expect(".o_notification").toHaveText(/Copied to Weekly/);
});

test("a stored period that does not read gives way to the dashboard's own, and is dropped", async () => {
    localStorage.setItem(STORED_CONFIG, "{not json");
    serveDashboard(() => TABLE);
    await openDashboard();

    expect.verifySteps(["load dashboard", "load table for last_week"]);
    expect(localStorage.getItem(STORED_CONFIG)).toBe(null);
});

test("a stored custom range that does not read falls back to this month, and is dropped", async () => {
    localStorage.setItem(
        STORED_CONFIG,
        JSON.stringify({
            period: "custom",
            customStart: "the fifth",
            customEnd: "2026-10-10 00:00:00",
            filterType: "datetime",
        })
    );
    serveDashboard(() => TABLE);
    await openDashboard();

    expect.verifySteps(["load dashboard", "load table for this_month"]);
    expect(localStorage.getItem(STORED_CONFIG)).toBe(null);
});
