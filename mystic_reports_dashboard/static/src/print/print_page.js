/** @odoo-module **/

import {Component, onMounted, useState} from "@odoo/owl";
import {Dashboard} from "../dashboard/dashboard";
import {fitPaperTables} from "../dashboard/fit_tables";

/**
 * The dashboard alone on a page, without the web client: what Print Preview
 * shows and what the PDF is printed from. Its data is embedded in the page,
 * so every widget shows the same moment and nothing is fetched.
 */
export class DashboardPrintPage extends Component {
    static template = "mystic_reports_dashboard.PrintPage";
    static components = {Dashboard};
    static props = {};

    setup() {
        this.info = odoo.__mystic_print__ || {};
        const payload = this.info.payload || {};
        this.state = useState({
            dashboard: payload.dashboard || null,
            widgets: payload.widgets || [],
            layout: payload.layout || null,
            error: payload.error || null,
        });
        this.dashboardConfig = useState({
            period: this.info.period || "this_month",
            customStart: this.info.custom_start || null,
            customEnd: this.info.custom_end || null,
            filterType: this.info.filter_type || "datetime",
            refreshKey: 0,
            snapshot: this.info.snapshot || {},
        });

        onMounted(() => this._announceWhenDrawn());
    }

    /** The paper's measures, for the on-screen preview to draw a sheet */
    get sheetStyle() {
        const page = this.info.page;
        if (!page) {
            return "";
        }
        return [
            `--mystic-paper-width: ${page.width_mm}mm`,
            `--mystic-paper-margin: ${page.margin_mm}mm`,
            `--mystic-page-content: ${page.height_mm - 2 * page.margin_mm}mm`,
        ].join("; ");
    }

    /**
     * Set the flag the server waits for before printing: `load` alone fires
     * before the charts are drawn.
     */
    _announceWhenDrawn() {
        requestAnimationFrame(() =>
            requestAnimationFrame(() => {
                fitPaperTables(document.body);
                document.body.dataset.printReady = "1";
            })
        );
    }
}
