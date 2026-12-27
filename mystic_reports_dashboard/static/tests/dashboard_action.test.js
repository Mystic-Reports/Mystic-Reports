import {Deferred, advanceTime, animationFrame} from "@odoo/hoot-mock";
import {after, expect, queryOne, queryRect, test, waitFor, waitUntil} from "@odoo/hoot";
import {
    contains,
    getService,
    mountWithCleanup,
    onRpc,
    patchWithCleanup,
} from "@web/../tests/web_test_helpers";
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
 * What the dashboard's `get_view_data` answers: one table, last week by default.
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
                _kind: "data",
                _model: "mystic.dashboard.widget",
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
 * Answer what the dashboard asks of the server, each step logged.
 *
 * @param {Function} answerWidget gives the table's data, or a promise of it
 */
function serveDashboard(answerWidget) {
    onRpc("get_view_data", () => {
        expect.step("load dashboard");
        return dashboardData();
    });
    onRpc("get_placeholders", () => ({dashboard: {}, widgets: {}}));
    onRpc("dashboard_data", ({kwargs}) => {
        expect.step(`load table for ${kwargs.period.period}`);
        return answerWidget();
    });
    onRpc("mystic.period", "search_read", () => []);
}

/**
 * A placement of half the grid's width, on the first rows.
 *
 * @param {Number} itemId
 * @param {Number} x
 * @returns {Object}
 */
function placement(itemId, x) {
    return {id: itemId, item_id: itemId, x, y: 0, w: 6, h: 6, allow_page_break: true};
}

/**
 * What the dashboard's `get_view_data` answers for a dashboard with both layouts: the
 * Partners table on both, the Countries table on paper only.
 *
 * @param {String} kind the layout asked for
 * @returns {Object}
 */
function twoLayoutsData(kind) {
    const data = dashboardData();
    data.dashboard.has_print_layout = true;
    data.widgets.push({...data.widgets[0], id: 8, item_id: 4, name: "Countries", sequence: 20});
    if (kind === "print") {
        data.layout = {
            id: 5,
            kind: "print",
            columns: 12,
            row_height: 44,
            page: {width_mm: 210, height_mm: 297, margin_mm: 12, rows_per_page: 21},
            placements: [placement(3, 0), placement(4, 6)],
        };
    }
    return data;
}

/**
 * Serve a dashboard with both layouts, each load logged with the layout it
 * asks for.
 *
 * @param {Object} [held] by layout kind, a promise its loads wait for
 */
function serveTwoLayouts(held = {}) {
    onRpc("get_view_data", async ({kwargs}) => {
        const kind = kwargs.layout_kind || "default";
        expect.step(`load ${kind} layout`);
        await held[kind];
        return twoLayoutsData(kind);
    });
    onRpc("get_placeholders", () => ({dashboard: {}, widgets: {}}));
    onRpc("dashboard_data", () => TABLE);
    onRpc("mystic.period", "search_read", () => []);
}

/**
 * Put the page in fullscreen as far as the dashboard can tell: a browser
 * refuses the real one without a user's gesture.
 */
function enterPageFullscreen() {
    Object.defineProperty(document, "fullscreenElement", {
        configurable: true,
        get: () => document.documentElement,
    });
    after(() => delete document.fullscreenElement);
    document.dispatchEvent(new Event("fullscreenchange"));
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

test("a dashboard of text alone counts down from each refresh", async () => {
    // Text has no figures to wait for: each refresh starts the next countdown
    onRpc("get_view_data", () => {
        expect.step("load dashboard");
        const data = dashboardData();
        data.widgets = [
            {
                ...data.widgets[0],
                static_type: "text",
                _kind: "static",
                text_style: "paragraph",
                text_content: "<b>Read me</b>",
            },
        ];
        return data;
    });
    onRpc("get_placeholders", () => ({dashboard: {}, widgets: {}}));
    onRpc("mystic.period", "search_read", () => []);
    await openDashboard();
    expect.verifySteps(["load dashboard"]);

    await contains("#o_dashboard_auto_refresh").check();
    for (let refresh = 0; refresh < 2; refresh++) {
        await advanceTime(30_000);
        await animationFrame();
        expect.verifySteps(["load dashboard"]);
    }
});

test("a refresh that fails leaves the auto refresh running", async () => {
    let loads = 0;
    onRpc("get_view_data", () => {
        loads++;
        // The first refresh after the dashboard opened fails
        if (loads === 2) {
            expect.step("load fails");
            return {error: "Dashboard not found"};
        }
        expect.step("load dashboard");
        return dashboardData();
    });
    onRpc("get_placeholders", () => ({dashboard: {}, widgets: {}}));
    onRpc("dashboard_data", () => {
        expect.step("load table");
        return TABLE;
    });
    onRpc("mystic.period", "search_read", () => []);
    await openDashboard();
    expect.verifySteps(["load dashboard", "load table"]);

    await contains("#o_dashboard_auto_refresh").check();
    await advanceTime(30_000);
    await animationFrame();
    expect.verifySteps(["load fails"]);
    await advanceTime(30_000);
    await animationFrame();
    expect.verifySteps(["load dashboard", "load table"]);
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

test("the print layout is shown on its paper, and a refresh keeps it", async () => {
    serveTwoLayouts();
    await openDashboard();
    expect.verifySteps(["load default layout"]);
    expect(".o_dashboard_sheet").toHaveCount(0);

    await contains(".o_dashboard_show_print").click();
    await waitFor(".o_dashboard_sheet");
    expect.verifySteps(["load print layout"]);
    // The table only the print layout places loads its figures
    await waitFor(".o_dashboard_placement[data-item-id='4']:contains('YourCompany')");

    await contains("#o_dashboard_auto_refresh").check();
    await advanceTime(30_000);
    await animationFrame();
    expect.verifySteps(["load print layout"]);
    expect(".o_dashboard_sheet .o_dashboard_placement").toHaveCount(2);
});

test("a refresh under way when the print layout is chosen does not take it back", async () => {
    const held = {};
    serveTwoLayouts(held);
    await openDashboard();
    expect.verifySteps(["load default layout"]);

    await contains("#o_dashboard_auto_refresh").check();
    held.screen = new Deferred();
    await advanceTime(30_000);
    await animationFrame();
    expect.verifySteps(["load screen layout"]);

    await contains(".o_dashboard_show_print").click();
    await waitFor(".o_dashboard_sheet");
    expect.verifySteps(["load print layout"]);
    held.screen.resolve();
    await animationFrame();
    expect(".o_dashboard_sheet").toHaveCount(1);

    // The countdown goes on, for the layout shown
    await advanceTime(30_000);
    await animationFrame();
    expect.verifySteps(["load print layout"]);
});

test("a page end's label covers neither the widget ending the page nor the one starting the next", async () => {
    onRpc("get_view_data", ({kwargs}) => {
        const data = twoLayoutsData(kwargs.layout_kind);
        if (kwargs.layout_kind === "print") {
            // Both on the right, under the label: on the last rows of the
            // first page and on the first rows of the second
            data.layout.placements = [
                {...placement(3, 6), y: 15},
                {...placement(4, 6), y: 21},
            ];
        }
        return data;
    });
    onRpc("get_placeholders", () => ({dashboard: {}, widgets: {}}));
    onRpc("dashboard_data", () => TABLE);
    onRpc("mystic.period", "search_read", () => []);
    await openDashboard();
    await contains(".o_dashboard_show_print").click();
    await waitFor(".o_dashboard_placement[data-item-id='4']:contains('YourCompany')");

    const label = queryRect(".o_dashboard_page_break[data-page='1'] .o_dashboard_page_label");
    // The top of the widget starting the page is its header, with its buttons
    expect(label.bottom).toBeLessThan(queryRect(".o_dashboard_placement[data-item-id='4']").top);
    expect(label.top).toBeGreaterThan(queryRect(".o_dashboard_placement[data-item-id='3']").bottom);
});

test("in the page's fullscreen, a widget's fullscreen button enlarges its widget", async () => {
    serveDashboard(() => TABLE);
    patchWithCleanup(Element.prototype, {
        requestFullscreen() {
            const isWidget = this.classList.contains("o_dashboard_widget");
            expect.step(isWidget ? "enlarge the widget" : "enlarge something else");
        },
    });
    patchWithCleanup(Document.prototype, {
        exitFullscreen() {
            expect.step("leave fullscreen");
        },
    });
    await openDashboard();
    expect.verifySteps(["load dashboard", "load table for last_week"]);

    enterPageFullscreen();
    await animationFrame();
    const widgetButton = ".o_dashboard_widget .o_toggle_fullscreen_btn";
    expect(`${widgetButton} i`).toHaveClass("fa-expand");
    // The header's buttons show on hover, which a synthetic pointer does not give
    await contains(widgetButton, {visible: false}).click();
    expect.verifySteps(["enlarge the widget"]);
});

test("in the page's fullscreen, the header writes the period and shows its controls on demand", async () => {
    serveDashboard(() => TABLE);
    onRpc("get_placeholders", () => ({
        dashboard: {period_label: "Last Week", period: "11/09/2026 – 11/15/2026"},
        widgets: {},
    }));
    await openDashboard();
    expect.verifySteps(["load dashboard", "load table for last_week"]);
    expect(".o_mystic_dashboard_controls").toBeVisible();
    expect(".o_dashboard_fullscreen_period").not.toBeVisible();

    enterPageFullscreen();
    await animationFrame();
    expect(".o_dashboard_fullscreen_period").toBeVisible();
    expect(".o_dashboard_fullscreen_period").toHaveText("Last Week · 11/09/2026 – 11/15/2026");
    expect(".o_mystic_dashboard_controls").not.toBeVisible();

    // A synthetic pointer gives no hover: the focus shows them by the same rule
    document.querySelector(".o_dashboard_layout_toggle").focus();
    await animationFrame();
    expect(".o_mystic_dashboard_controls").toBeVisible();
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

/**
 * Open the dashboard on one table of forty partners, its box growing with
 * the table when `fitContent`.
 *
 * @param {Boolean} fitContent
 */
async function openLongTable(fitContent) {
    const rows = Array.from({length: 40}, (_, i) => ({id: i + 1, cells: [`Partner ${i + 1}`]}));
    onRpc("get_view_data", () => {
        const data = dashboardData();
        data.layout.placements[0].fit_content = fitContent;
        return data;
    });
    onRpc("get_placeholders", () => ({dashboard: {}, widgets: {}}));
    onRpc("dashboard_data", () => ({...TABLE, rows}));
    onRpc("mystic.period", "search_read", () => []);
    await openDashboard();
    await waitFor(".o_dashboard_widget_table:contains('Partner 40')");
}

test("a table scrolled in its widget keeps its header at the top of the widget", async () => {
    await openLongTable(false);
    const box = queryOne(".o_dashboard_widget_table");
    box.scrollTop = 200;
    await animationFrame();

    expect(box.scrollTop).toBe(200);
    expect(queryRect(".o_dashboard_widget_table thead").top).toBeCloseTo(queryRect(box).top, {
        margin: 1,
    });
});

test("a table growing its widget keeps its header at the top of the page scrolled past it", async () => {
    await openLongTable(true);
    const page = queryOne(".o_mystic_dashboard_content");
    const box = queryOne(".o_dashboard_widget_table");
    // The grid gives the box its rows once it has measured the table
    await waitUntil(() => queryRect(".o_dashboard_placement").bottom >= queryRect(box).bottom);
    expect(box.clientHeight).toBe(box.scrollHeight);
    page.scrollTop = queryRect(box).top - queryRect(page).top + 400;
    await animationFrame();
    await animationFrame();

    expect(queryRect(box).top).toBeLessThan(queryRect(page).top - 300);
    expect(queryRect(".o_dashboard_widget_table thead").top).toBeCloseTo(queryRect(page).top, {
        margin: 1,
    });

    // Past the table, its header goes with it
    page.scrollTop = page.scrollHeight;
    await animationFrame();
    await animationFrame();
    expect(queryRect(".o_dashboard_widget_table thead").bottom).toBeLessThan(
        queryRect(".o_dashboard_widget_table tbody tr:last-child").bottom + 1
    );
});
