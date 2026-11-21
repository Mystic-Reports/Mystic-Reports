/** @odoo-module **/

import {DataWidgetButtons, DataWidgetView} from "./data_widget";
import {ChartWidget} from "./components/chart_widget";
import {DashboardStaticWidget} from "./dashboard_static_widget";
import {_t} from "@web/core/l10n/translation";
import {dataWidgetPreview} from "./preview/data_widget_preview";
import {multiWidgetPreview} from "./preview/multi_widget_preview";
import {widgetKinds} from "./widget_kinds";

// The dashboard's own kinds of widget: registered as another module's are
// (see `widget_kinds.js`)

widgetKinds
    .add("data", {
        view: DataWidgetView,
        buttons: DataWidgetButtons,
        // A table has a height of its own; a chart scales to its box
        canFitContent: (widget) => widget.widget_type === "table",
        model: "mystic.dashboard.widget",
        preview: dataWidgetPreview,
        add: {label: _t("Add widget"), icon: "fa-plus", sequence: 10},
    })
    .add("multi", {
        view: ChartWidget,
        untitled: _t("Untitled Multi-Widget"),
        model: "mystic.dashboard.multi.widget",
        preview: multiWidgetPreview,
        add: {label: _t("Add multi-source widget"), icon: "fa-random", sequence: 30},
    })
    .add("static", {
        component: DashboardStaticWidget,
        // A text has a height of its own; a page break is a line
        canFitContent: (widget) => widget.static_type !== "page_break",
        add: {label: _t("Add static widget"), icon: "fa-code", sequence: 20},
    });
