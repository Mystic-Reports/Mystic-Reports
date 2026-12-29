/** @odoo-module **/

import {formatFloatTime, formatPercentage} from "@web/views/fields/formatters";
import {Component} from "@odoo/owl";
import {_t} from "@web/core/l10n/translation";
import {formatNumber} from "@mystic_reports_dashboard/utils/format_number";
import {formatShare} from "@mystic_reports_dashboard/utils/format_share";
import {useDrilldown} from "@mystic_reports_dashboard/composables/use_drilldown";

// Shown by colour alone, and named by the figure's tooltip
const STATUSES = {
    good: _t("Good"),
    warning: _t("Warning"),
    critical: _t("Critical"),
};

/**
 * One figure, sized to its box, with how it differs from another period's
 * and the status the server judged it to have.
 */
export class NumberWidget extends Component {
    static template = "mystic_reports_dashboard.NumberWidget";
    static props = {
        widget: Object,
        data: Object,
        // See `WidgetContext`
        widgetContext: Object,
    };

    setup() {
        this.drilldownService = useDrilldown();
    }

    /**
     * @param {"shown"|"compared"} figure the one whose records to open
     * @returns {Promise}
     */
    onFigureClick(figure) {
        return this.drilldownService.drilldown({figure});
    }

    get isShare() {
        return this.props.data.format.aggregation === "share";
    }

    /**
     * @param {Number|null} value null without a record to read it from
     * @returns {String}
     */
    formatFigure(value) {
        const {decimals, format_as_time} = this.props.data.format;
        if (value === null) {
            return "—";
        }
        if (this.isShare) {
            return decimals
                ? formatPercentage(value / 100, {digits: [false, Number(decimals)]})
                : formatShare(value);
        }
        return format_as_time ? formatFloatTime(value) : formatNumber(value, decimals);
    }

    get figure() {
        return this.formatFigure(this.props.data.value);
    }

    get unit() {
        return this.props.data.value === null ? "" : this.props.data.unit;
    }

    // The figure's type is as large as its characters fit the box; a unit's
    // are set at half the size
    get style() {
        return `--mystic-number-chars: ${Math.max(this.figure.length + this.unit.length / 2, 3)}`;
    }

    get status() {
        return STATUSES[this.props.data.status];
    }

    // By how much the figure differs: its sign is the arrow beside it
    get change() {
        const {change, comparison, format} = this.props.data;
        const size = Math.abs(change.value);
        if (comparison === "change") {
            return formatShare(size);
        }
        // Between two percentages the difference is in points: "3%" would read
        // as a % change
        return this.isShare
            ? _t("%s pp", formatNumber(size, format.decimals || "1"))
            : this.formatFigure(size);
    }

    // A change printed as zero is shown as none: "▲ 0.00" would contradict
    // itself
    get hasMoved() {
        return /[1-9]/.test(this.change);
    }

    get arrow() {
        if (!this.hasMoved) {
            return "=";
        }
        return this.props.data.change.value > 0 ? "▲" : "▼";
    }

    get trend() {
        return this.hasMoved && this.props.data.change.trend;
    }

    get compared() {
        return this.formatCompared(this.props.data.compared.days);
    }

    // In full, for a box without the room, and with the period's name
    get comparedTitle() {
        const {name, dates} = this.props.data.compared;
        return `${this.formatCompared(name || _t("previous period"))} (${dates})`;
    }

    /**
     * @param {String} period the period compared with, as it is to be called
     * @returns {String} its figure, and the period
     */
    formatCompared(period) {
        const {compared, unit} = this.props.data;
        if (compared.value === null) {
            return _t("no records, %s", period);
        }
        const figure = this.formatFigure(compared.value);
        return _t("from %(figure)s, %(period)s", {
            figure: unit ? `${figure} ${unit}` : figure,
            period,
        });
    }
}
