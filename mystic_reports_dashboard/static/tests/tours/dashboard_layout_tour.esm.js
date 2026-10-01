/* License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {registry} from "@web/core/registry";

registry.category("web_tour.tours").add("dashboard_layout_tour", {
    test: true,
    url: "/odoo",
    steps: () => [
        {
            content: "Open the dashboards list",
            trigger: ".o_navbar_apps_menu button",
            run: "click",
        },
        {
            content: "Mystic Dashboards",
            trigger: '.o_app[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_root"]',
            run: "click",
        },
        {
            content: "Dashboards submenu",
            trigger: '[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_dashboards"]',
            run: "click",
        },
        {
            content: "Open the tour dashboard",
            trigger: '.o_list_view .o_data_row:contains("Layout Tour Dashboard") button[name="action_view_dashboard"]',
            run: "click",
        },
        {
            content: "Widgets flow until a layout exists",
            trigger: ".o_mystic_dashboard_widgets:not(.o_mystic_dashboard_laid_out)",
        },
        {
            content: "Switch to layout mode",
            trigger: ".o_dashboard_layout_toggle",
            run: "click",
        },
        {
            content: "The grid is empty and every widget waits in the palette",
            trigger: ".o_dashboard_layout_editing .o_dashboard_palette_item",
        },
        {
            content: "Drag the first widget onto the top-left cell",
            trigger: ".o_dashboard_palette_item:first",
            async run(helpers) {
                await helpers.drag_and_drop("[data-cell-x='0'][data-cell-y='0']", {
                    position: {left: 10, top: 10},
                    relative: true,
                });
            },
        },
        {
            content: "It lands where it was dropped",
            trigger: ".o_dashboard_placement[data-x='0'][data-y='0'][data-w='6'][data-h='4']",
        },
        {
            content: "Drag the second widget well below it, leaving a gap",
            trigger: ".o_dashboard_palette_item:first",
            async run(helpers) {
                await helpers.drag_and_drop("[data-cell-x='0'][data-cell-y='6']", {
                    position: {left: 10, top: 10},
                    relative: true,
                });
            },
        },
        {
            content: "The empty rows between them are kept",
            trigger: ".o_dashboard_placement[data-x='0'][data-y='6'][data-h='6']",
        },
        {
            content: "Drag it onto the first widget",
            trigger: ".o_dashboard_placement[data-y='6']",
            run: "drag_and_drop [data-cell-x='0'][data-cell-y='0']",
        },
        {
            content: "It took the spot",
            trigger: ".o_dashboard_placement[data-x='0'][data-y='0'][data-h='6']",
        },
        {
            content: "and pushed the widget that was there below it",
            trigger: ".o_dashboard_placement[data-x='0'][data-y='6'][data-h='4']",
        },
        {
            content: "Send the pushed widget back to the palette",
            trigger: ".o_dashboard_placement[data-y='6'] .o_dashboard_unplace",
            run: "click",
        },
        {
            content: "It waits in the palette again",
            trigger: ".o_dashboard_palette_item:contains('Partners by Country')",
        },
        {
            content: "Place it once more, beside the other one",
            trigger: ".o_dashboard_palette_item:first",
            async run(helpers) {
                await helpers.drag_and_drop("[data-cell-x='6'][data-cell-y='0']", {
                    position: {left: 10, top: 10},
                    relative: true,
                });
            },
        },
        {
            content: "Placing a widget that was removed works",
            trigger: ".o_dashboard_placement[data-x='6'][data-y='0'][data-h='4']",
        },
        {
            content: "Leave layout mode",
            trigger: ".o_dashboard_layout_toggle",
            run: "click",
        },
        {
            content: "The dashboard is laid out now",
            trigger: ".o_mystic_dashboard_laid_out:not(.o_dashboard_layout_editing)",
        },
    ],
});

registry.category("web_tour.tours").add("dashboard_layout_scroll_tour", {
    test: true,
    url: "/odoo",
    steps: () => [
        {
            content: "Open the dashboards list",
            trigger: ".o_navbar_apps_menu button",
            run: "click",
        },
        {
            content: "Mystic Dashboards",
            trigger: '.o_app[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_root"]',
            run: "click",
        },
        {
            content: "Dashboards submenu",
            trigger: '[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_dashboards"]',
            run: "click",
        },
        {
            content: "Open the tall dashboard",
            trigger: '.o_list_view .o_data_row:contains("Layout Tour Dashboard") button[name="action_view_dashboard"]',
            run: "click",
        },
        {
            content: "The bottom widget is on the grid",
            trigger: ".o_dashboard_placement[data-y='35']",
        },
        {
            content: "and the whole grid can be scrolled to",
            trigger: ".o_mystic_dashboard_content",
            async run() {
                const content = document.querySelector(".o_mystic_dashboard_content");
                const last = document.querySelector(
                    ".o_dashboard_placement[data-y='35']"
                );
                const bottom =
                    last.getBoundingClientRect().bottom -
                    content.getBoundingClientRect().top +
                    content.scrollTop;
                if (content.scrollHeight + 1 < bottom) {
                    throw new Error(
                        `content stops at ${content.scrollHeight}px but the last ` +
                            `widget ends at ${Math.round(bottom)}px`
                    );
                }
                for (const placement of document.querySelectorAll(
                    ".o_dashboard_placement"
                )) {
                    const widget = placement.firstElementChild;
                    if (widget.offsetHeight > placement.clientHeight + 1) {
                        throw new Error(
                            `a widget is ${widget.offsetHeight}px tall in a ` +
                                `${placement.clientHeight}px cell`
                        );
                    }
                }
            },
        },
        {
            content: "A wheel over a widget scrolls the dashboard, not the widget",
            trigger: ".o_dashboard_placement",
            async run() {
                const content = document.querySelector(".o_mystic_dashboard_content");
                content.scrollTop = 0;
                document
                    .querySelector(".o_dashboard_placement .o_dashboard_widget")
                    .dispatchEvent(
                        new WheelEvent("wheel", {
                            deltaY: 240,
                            bubbles: true,
                            cancelable: true,
                        })
                    );
                if (content.scrollTop < 1) {
                    throw new Error(
                        "the wheel was swallowed by the widget under the pointer"
                    );
                }
            },
        },
    ],
});

registry.category("web_tour.tours").add("dashboard_multi_widget_fit_tour", {
    test: true,
    url: "/odoo",
    steps: () => [
        {
            content: "Open the dashboards list",
            trigger: ".o_navbar_apps_menu button",
            run: "click",
        },
        {
            content: "Mystic Dashboards",
            trigger: '.o_app[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_root"]',
            run: "click",
        },
        {
            content: "Dashboards submenu",
            trigger: '[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_dashboards"]',
            run: "click",
        },
        {
            content: "Open the dashboard",
            trigger: '.o_list_view .o_data_row:contains("Layout Tour Dashboard") button[name="action_view_dashboard"]',
            run: "click",
        },
        {
            content: "The multi-source widget is on the grid",
            trigger: ".o_dashboard_placement .o_dashboard_widget.card",
        },
        {
            content: "and it fits the cell it was given",
            trigger: ".o_dashboard_placement .o_dashboard_widget.card",
            async run() {
                const card = document.querySelector(
                    ".o_dashboard_placement .o_dashboard_widget.card"
                );
                const cell = card.closest(".o_dashboard_placement");
                if (card.offsetHeight > cell.clientHeight + 1) {
                    const body = card.querySelector(".card-body");
                    throw new Error(
                        `card=${card.offsetHeight} cell=${cell.clientHeight} ` +
                            `body=${body.offsetHeight}/${body.scrollHeight} ` +
                            `view=${body.firstElementChild?.offsetHeight}`
                    );
                }
            },
        },
    ],
});
