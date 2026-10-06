/* License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {registry} from "@web/core/registry";

registry.category("web_tour.tours").add("dashboard_render_tour", {
    test: true,
    url: "/web",
    steps: () => [
        {
            content: "Open apps menu dropdown",
            trigger: ".o_navbar_apps_menu button",
            run: "click",
        },
        {
            content: "Click Mystic Dashboards app",
            trigger: '.o_app[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_root"]',
            run: "click",
        },
        {
            content: "Click on Dashboards submenu",
            trigger: '[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_dashboards"]',
            run: "click",
        },
        {
            content: "Switch to the cards",
            trigger: ".o_cp_switch_buttons .o_switch_view.o_kanban",
            run: "click",
        },
        {
            content: "The dashboards are cards, drawn with their layout's outline",
            trigger: '.o_kanban_record:contains("Tour Test Dashboard") .o_dashboard_sketch rect',
            async run() {
                // The outline fills its box, whatever the layout's proportions
                const svg = this.anchor.closest(".o_dashboard_sketch");
                const box = svg.closest(".o_mystic_dashboard_card_thumb").getBoundingClientRect();
                const drawn = svg.getBoundingClientRect();
                if (Math.abs(drawn.height - box.height) > 1 || Math.abs(drawn.width - box.width) > 1) {
                    throw new Error(
                        `the outline is ${Math.round(drawn.width)}x${Math.round(drawn.height)} ` +
                            `in a ${Math.round(box.width)}x${Math.round(box.height)} box`
                    );
                }
            },
        },
        {
            content: "and a dashboard with nothing on it with the placeholder",
            trigger: '.o_kanban_record:contains("Empty Tour Dashboard") img.o_dashboard_sketch_empty',
        },
        {
            content: "Click View button for Tour Test Dashboard",
            trigger: '.o_kanban_record:contains("Tour Test Dashboard") button[name="action_view_dashboard"]',
            run: "click",
        },
        {
            content: "Wait for dashboard action to load",
            trigger: ".o_mystic_dashboard",
        },
        {
            content: "Verify dashboard header is present",
            trigger: '.o_mystic_dashboard_header h2:contains("Tour Test Dashboard")',
        },
        {
            content: "Verify dashboard content area exists",
            trigger: ".o_mystic_dashboard_content",
        },
        {
            content: "Verify chart widget is rendered",
            trigger: '.o_dashboard_widget:contains("Partners by Country (Bar)")',
        },
        {
            content: "Verify table widget is rendered",
            trigger: '.o_dashboard_widget:contains("Partner Contact List")',
        },
        {
            content: "Verify pivot widget is rendered",
            trigger: '.o_dashboard_widget:contains("Partners by Country × Quarter")',
        },
        {
            content: "Verify static text widget is rendered",
            trigger: 'h1:contains("Dashboard Analytics")',
        },
        {
            content: "Verify multi-widget is rendered",
            trigger: '.o_dashboard_widget:contains("Growth Metrics Over Time")',
        },
        {
            content: "Verify config panel button exists",
            trigger: ".o_mystic_dashboard_header button:has(i.fa-calendar)",
        },
        {
            content: "Verify print button exists",
            trigger: '.o_mystic_dashboard_header button:contains("Print Dashboard")',
        },
        {
            content: "Verify fullscreen button exists",
            trigger: ".o_mystic_dashboard_header button:has(i.fa-expand)",
        },

        // Custom range: the DateTimeInputs must receive raw Luxon values, not
        // OWL reactive proxies
        {
            content: "Open config panel dropdown",
            trigger: ".o_dashboard_period_button",
            run: "click",
        },
        {
            content: "Enable custom period mode",
            trigger: ".o_dashboard_period_dropdown #customPeriodCheck",
            run: "click",
        },
        {
            content: "Verify custom period section rendered (DateTimeInputs mounted)",
            trigger: ".o_dashboard_period_dropdown .o_custom_period_section",
        },
        {
            content: "Switch to Date Only for simpler picker interaction",
            trigger: '.o_dashboard_period_dropdown label[for="filterTypeDate"]',
            run: "click",
        },
        {
            content: "Click start date input to open picker",
            trigger: ".o_custom_period_section > :nth-child(2) .o_datetime_input",
            run: "click",
        },
        {
            content: "Select day 10 as start date",
            trigger: ".o_datetime_picker .o_date_item_cell:not(.o_out_of_range):contains('10')",
            run: "click",
        },
        {
            content: "Click end date input to open picker",
            trigger: ".o_custom_period_section > :nth-child(3) .o_datetime_input",
            run: "click",
        },
        {
            content: "Select day 20 as end date",
            trigger: ".o_datetime_picker .o_date_item_cell:not(.o_out_of_range):contains('20')",
            run: "click",
        },
        {
            content: "Apply the custom period",
            trigger: ".o_custom_period_section button.btn-primary",
            run: "click",
        },
        {
            content: "Verify config panel shows Custom Period label after apply",
            trigger: '.o_dashboard_period_button:contains("Custom Period")',
        },

        // A predefined period: picked from its own list, applied at once
        {
            content: "Open config panel dropdown again",
            trigger: ".o_dashboard_period_button",
            run: "click",
        },
        {
            content: "Switch to the predefined periods",
            trigger: ".o_dashboard_period_dropdown #predefinedPeriodCheck",
            run: "click",
        },
        {
            content: "Pick the period a manager defined",
            trigger: ".o_dashboard_period_dropdown .o_predefined_period_select",
            run: "selectByLabel Tour Week",
        },
        {
            content: "The dashboard is viewed for it",
            trigger: '.o_dashboard_period_button:contains("Tour Week")',
        },
        {
            content: "and its widgets loaded for it",
            trigger: '.o_dashboard_widget:contains("Partners by Country (Bar)") canvas',
        },
    ],
});

registry.category("web_tour.tours").add("dashboard_widget_type_switch_tour", {
    test: true,
    url: "/odoo",
    steps: () => [
        {
            content: "Open apps menu dropdown",
            trigger: ".o_navbar_apps_menu button",
            run: "click",
        },
        {
            content: "Click Mystic Dashboards app",
            trigger: '.o_app[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_root"]',
            run: "click",
        },
        {
            content: "Click on Dashboards submenu",
            trigger: '[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_dashboards"]',
            run: "click",
        },
        {
            content: "Open the dashboard",
            trigger: '.o_list_view .o_data_row:contains("Tour Test Dashboard") button[name="action_view_dashboard"]',
            run: "click",
        },
        {
            content: "Open the layout editor",
            trigger: ".o_dashboard_layout_toggle",
            run: "click",
        },
        {
            content: "Open the pivot widget's form from its cell",
            trigger: ".o_dashboard_placement:has(h6:contains('Quarter')) .o_dashboard_edit_widget",
            run: "click",
        },
        {
            content: "The preview shows the pivot",
            trigger: ".modal .o_widget_preview .o_dashboard_widget_table table",
        },
        {
            content: "Draw the preview for another period",
            trigger: ".modal .o_preview_period:not(:disabled)",
            run: "select this_year",
        },
        {
            content: "It is drawn again",
            trigger: ".modal .o_widget_preview .o_dashboard_widget_table table",
        },
        {
            content: "Turn the widget into a chart",
            trigger: '.modal .o_field_radio[name="widget_type"] input[data-value="chart"]',
            run: "click",
        },
        {
            content: "A chart has no axis yet, so the preview asks for settings",
            trigger: ".modal .o_widget_preview .o_preview_placeholder",
        },
        {
            content: "Turn it back into a table",
            trigger: '.modal .o_field_radio[name="widget_type"] input[data-value="table"]',
            run: "click",
        },
        {
            content: "The pivot comes back as it was",
            trigger: ".modal .o_widget_preview .o_dashboard_widget_table table",
        },
        {
            content: "Leave the widget as it was",
            trigger: ".modal .o_form_button_cancel",
            run: "click",
        },
        {
            content: "The dialog is closed, the editor still open",
            trigger: "body:not(.modal-open) .o_dashboard_layout_editing",
        },
    ],
});

registry.category("web_tour.tours").add("dashboard_empty_tour", {
    test: true,
    url: "/odoo",
    steps: () => [
        {
            content: "Open apps menu dropdown",
            trigger: ".o_navbar_apps_menu button",
            run: "click",
        },
        {
            content: "Click Mystic Dashboards app",
            trigger: '.o_app[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_root"]',
            run: "click",
        },
        {
            content: "Click on Dashboards submenu",
            trigger: '[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_dashboards"]',
            run: "click",
        },
        {
            content: "Open the empty dashboard",
            trigger: '.o_list_view .o_data_row:contains("Empty Tour Dashboard") button[name="action_view_dashboard"]',
            run: "click",
        },
        {
            content: "It says it has no widgets, and offers the editor",
            trigger: ".o_dashboard_empty:contains('no widgets') .o_dashboard_empty_edit",
            run: "click",
        },
        {
            content: "The editor says where widgets come from, and the panel has the button",
            trigger: ".o_dashboard_layout_editing:has(.o_dashboard_action_add_widget) .o_dashboard_empty:contains('Manage')",
        },
        {
            content: "Leave the editor",
            trigger: ".o_dashboard_layout_save",
            run: "click",
        },
        {
            content: "The message is back, without the editor",
            trigger: ".o_mystic_dashboard_widgets:not(.o_dashboard_layout_editing) .o_dashboard_empty",
        },
    ],
});
