/** @odoo-module **/

import {Component, onMounted, useState} from "@odoo/owl";
import {Dashboard} from "../dashboard/dashboard";
import {fitPaperTables} from "../dashboard/fit_tables";

/** The flag the printer waits for before it draws the page. */
export const READY_FLAG = "printReady";

/**
 * The dashboard on a page of its own.
 *
 * Nothing here belongs to the web client: no navigation, no action, no editing
 * chrome. The page is what a reader previews and what the printer draws from,
 * so the two can never disagree.
 *
 * Its data arrives with it, printed into the page: one moment for every
 * widget, and nothing to ask the server for once it is open.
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

    /**
     * The paper this page prints on, for the preview to draw a sheet of it.
     *
     * Printed, the paper is the paper and these do nothing; on screen they are
     * the difference between a document and a wall of table.
     */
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
     * Say the page is drawn, so the printer stops waiting.
     *
     * Printing on `load` alone catches the charts before they are drawn; a
     * fixed wait catches them at whatever they happen to be doing.
     */
    _announceWhenDrawn() {
        requestAnimationFrame(() =>
            requestAnimationFrame(() => {
                fitPaperTables(document.body);
                document.body.dataset[READY_FLAG] = "1";
            })
        );
    }
}
