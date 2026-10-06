/** @odoo-module **/

import {_t} from "@web/core/l10n/translation";
import {serializeDateTime} from "@web/core/l10n/dates";

/** The period id a dashboard carries when it is viewed for a predefined period. */
export const PREDEFINED_PERIOD = "mystic_period";

/**
 * The dashboard period as the server's routes take it.
 *
 * @param {Object|null} config the dashboard config
 * @param {String} [prefix] put before each key, as the widget routes expect
 * @returns {Object}
 */
export function periodParams(config, prefix = "dashboard_") {
    if (!config) {
        return {};
    }
    const params = {
        [`${prefix}period`]: config.period,
        [`${prefix}filter_type`]: config.filterType || "datetime",
    };
    if (config.period === "custom") {
        params[`${prefix}custom_start`] = config.customStart
            ? serializeDateTime(config.customStart)
            : null;
        params[`${prefix}custom_end`] = config.customEnd
            ? serializeDateTime(config.customEnd)
            : null;
    }
    if (config.period === PREDEFINED_PERIOD) {
        params[`${prefix}period_id`] = config.periodId || null;
    }
    return params;
}

/**
 * The predefined periods a dashboard can be viewed for: those anchored on
 * today. A period relative to the dashboard period has nothing to stand on
 * when it is the dashboard period.
 *
 * @param {Object} orm the orm service
 * @returns {Promise<Array<{id: Number, name: String}>>}
 */
export function loadPredefinedPeriods(orm) {
    return orm.searchRead("mystic.period", [["kind", "=", "to_date"]], ["id", "name"]);
}

/** The periods a dashboard, or a widget's preview, can be viewed for. */
export const PERIOD_OPTIONS = [
    {id: "today", label: _t("Today")},
    {id: "yesterday", label: _t("Yesterday")},
    {id: "last_7_days", label: _t("Last 7 Days")},
    {id: "last_14_days", label: _t("Last 14 Days")},
    {id: "this_week", label: _t("This Week")},
    {id: "last_week", label: _t("Last Week")},
    {id: "last_2_weeks", label: _t("Last 2 Weeks")},
    {id: "this_month", label: _t("This Month")},
    {id: "last_month", label: _t("Last Month")},
    {id: "this_quarter", label: _t("This Quarter")},
    {id: "last_quarter", label: _t("Last Quarter")},
    {id: "this_year", label: _t("This Year")},
];
