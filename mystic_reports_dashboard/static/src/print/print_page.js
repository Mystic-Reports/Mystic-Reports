/** @odoo-module **/

import {Component, onMounted, onWillStart, useState} from "@odoo/owl";
import {Dashboard} from "../dashboard/dashboard";
import {deserializeDateTime} from "@web/core/l10n/dates";
import {fitPaperTables} from "../dashboard/fit_tables";
import {loadBundle} from "@web/core/assets";
import {loadPaperFonts} from "../dashboard/paper_fonts";

// Frames to wait for the boxes that fit their content to settle before
// printing as they are: their measures would have to keep changing
const FIT_SETTLE_ATTEMPTS = 30;

/**
 * The dashboard alone on a page, without the web client: what Print Preview
 * shows and what the PDF is printed from. Its data is embedded in the page,
 * so every widget shows the same moment; a widget the snapshot could not
 * read fetches its own, and the page is not ready until it has.
 */
export class DashboardPrintPage extends Component {
    static template = "mystic_reports_dashboard.PrintPage";
    static components = {Dashboard};
    static props = {};

    setup() {
        this.info = odoo.__mystic_print__ || {};
        this.payload = this.info.payload || {};
        // The custom range comes as the URL carried it; a widget fetching
        // its own data serializes it again
        const custom = (value) => (value ? deserializeDateTime(value) : null);
        this.dashboardConfig = useState({
            period: this.info.period || "this_month",
            periodId: Number(this.info.period_id) || null,
            customStart: custom(this.info.custom_start),
            customEnd: custom(this.info.custom_end),
            filterType: this.info.filter_type || "datetime",
            refreshKey: 0,
            snapshot: this.info.snapshot || {},
            placeholders: this.info.placeholders || {},
        });
        // The widgets' data hooks report the fetches the snapshot did not
        // spare them; the page is drawn once the last one is back
        this._pendingLoads = new Map();
        this.dashboardConfig.registerWidgetLoad = (key) =>
            this._pendingLoads.set(key, (this._pendingLoads.get(key) || 0) + 1);
        this.dashboardConfig.unregisterWidgetLoad = (key) => {
            const count = (this._pendingLoads.get(key) || 0) - 1;
            if (count > 0) {
                this._pendingLoads.set(key, count);
            } else {
                this._pendingLoads.delete(key);
            }
            if (!this._pendingLoads.size) {
                this._announceWhenDrawn();
            }
        };

        // A chart drawn once its data is in would load Chart.js then, and
        // keep its skeleton on screen until the bundle is in; the paper's
        // font is in before the tables are fitted and the charts drawn
        onWillStart(() => Promise.all([loadBundle("web.chartjs_lib"), loadPaperFonts()]));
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
            `--mystic-rows-per-page: ${page.rows_per_page}`,
        ].join("; ");
    }

    /**
     * Set the flag the server waits for before printing: `load` alone fires
     * before the charts are drawn, and a widget's data lands a frame before
     * its chart does.
     */
    _announceWhenDrawn() {
        requestAnimationFrame(() =>
            requestAnimationFrame(() => {
                // A fetch may have started since: its return announces again
                if (this._pendingLoads.size) {
                    return;
                }
                // Data in hand is not data drawn: a widget's new content is
                // not shown until everything it needs is in
                if (document.querySelector(".o_dashboard_widget_loading")) {
                    this._announceWhenDrawn();
                    return;
                }
                fitPaperTables(document.body);
                this._announceWhenSettled();
            })
        );
    }

    /**
     * Raise the flag once the boxes that fit their content are drawn from
     * what it measures, the tables set at their paper size.
     *
     * @param {Number} attempt
     */
    _announceWhenSettled(attempt = 0) {
        requestAnimationFrame(() =>
            requestAnimationFrame(() => {
                const pending = document.querySelector(
                    ".o_dashboard_canvas[data-fit-pending]"
                );
                if (pending && attempt < FIT_SETTLE_ATTEMPTS) {
                    this._announceWhenSettled(attempt + 1);
                    return;
                }
                if (pending) {
                    console.warn("Printing before the boxes that fit their content settled");
                }
                document.body.dataset.printReady = "1";
            })
        );
    }
}
