import {expect, test} from "@odoo/hoot";
import {mountWithCleanup, onRpc, preloadBundle} from "@web/../tests/web_test_helpers";
import {Dashboard} from "@mystic_reports_dashboard/dashboard/dashboard";
import {animationFrame} from "@odoo/hoot-mock";
import {canFitContent} from "@mystic_reports_dashboard/dashboard/widget_kinds";
import {defineMailModels} from "@mail/../tests/mail_test_helpers";
import {queryOne} from "@odoo/hoot-dom";

defineMailModels();
preloadBundle("web.chartjs_lib");

// The models of the kinds, as the server names them with each widget
const MODELS = {
    data: "mystic.dashboard.widget",
    multi: "mystic.dashboard.multi.widget",
    static: "mystic.dashboard.static.widget",
};

/**
 * A widget as the dashboard view receives it, held by item `itemId`.
 *
 * @param {Number} itemId
 * @param {String} kind its `_kind`
 * @param {Object} [values]
 * @returns {Object}
 */
function widget(itemId, kind, values = {}) {
    return {
        id: itemId,
        item_id: itemId,
        name: `Widget ${itemId}`,
        title: false,
        note: false,
        _kind: kind,
        _model: MODELS[kind],
        min_w: 1,
        min_h: 1,
        default_w: 3,
        default_h: 3,
        placed_in: [],
        sequence: itemId,
        size: "1",
        ...values,
    };
}

/**
 * A screen layout putting these items side by side.
 *
 * @param {Number[]} itemIds
 * @returns {Object}
 */
function layoutOf(itemIds) {
    return {
        id: false,
        kind: "screen",
        columns: 12,
        row_height: 44,
        page: null,
        placements: itemIds.map((itemId, index) => ({
            id: false,
            item_id: itemId,
            x: index * 3,
            y: 0,
            w: 3,
            h: 3,
            allow_page_break: true,
            page_break_before: false,
            fit_content: false,
        })),
    };
}

test("a dashboard draws each kind of widget as its own", async () => {
    onRpc("dashboard_data", ({model}) => {
        return model === "mystic.dashboard.multi.widget"
            ? {labels: ["May 2026"], datasets: [{label: "Partners", type: "bar", data: [1]}]}
            : {type: "simple_table", col_headers: ["Name"], rows: [{id: 1, cells: ["Ann"]}]};
    });
    await mountWithCleanup(Dashboard, {
        props: {
            widgets: [
                widget(1, "data", {widget_type: "table"}),
                widget(2, "multi", {chart_type: "bar"}),
                widget(3, "static", {
                    static_type: "text",
                    text_style: "paragraph",
                    text_content: "<b>Read me</b>",
                }),
                widget(4, "static", {static_type: "page_break"}),
            ],
            widgetContext: {period: {period: "this_month"}, refreshKey: 0},
            layout: layoutOf([1, 2, 3, 4]),
        },
    });
    await animationFrame();

    const cell = (itemId) => `.o_dashboard_placement[data-item-id="${itemId}"]`;
    expect(`${cell(1)} .o_dashboard_widget:not(.o_dashboard_multi_widget) td`).toHaveText("Ann");
    expect(`${cell(2)} .o_dashboard_multi_widget canvas`).toHaveCount(1);
    expect(`${cell(3)} p`).toHaveText("Read me");
    expect(`${cell(4)} .o_page_break_widget`).toHaveCount(1);
});

test("a widget's frame offers what its widget context lets the user do", async () => {
    onRpc("dashboard_data", () => ({type: "simple_table", col_headers: [], rows: []}));
    const table = (id, can_edit) => widget(id, "data", {widget_type: "table", can_edit});
    // A widget context that lets a widget be edited and not copied
    await mountWithCleanup(Dashboard, {
        props: {
            widgets: [table(1, true), table(2, false)],
            widgetContext: {
                period: null,
                edit: (edited) => expect.step(`edit ${edited.name}`),
            },
            layout: layoutOf([1, 2]),
        },
    });
    await animationFrame();
    // The one the user may change has the button. Shown on hover only:
    // clicked as the page would, not as a user sees it
    queryOne(".o_widget_edit_btn").click();

    expect.verifySteps(["edit Widget 1"]);
    expect(".o_widget_copy_btn").toHaveCount(0);
});

test("only tables and texts can grow with their content", () => {
    const widgets = [
        widget(1, "data", {widget_type: "chart"}),
        widget(1, "data", {widget_type: "table"}),
        widget(2, "multi"),
        widget(3, "static", {static_type: "text"}),
        widget(4, "static", {static_type: "page_break"}),
    ];

    expect(widgets.map(canFitContent)).toEqual([false, true, false, true, false]);
});
