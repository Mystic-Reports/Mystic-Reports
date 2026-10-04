/** @odoo-module **/

import {_t} from "@web/core/l10n/translation";

/** The periods a dashboard, or a widget's preview, can be viewed for. */
export const PERIOD_OPTIONS = [
    {id: "today", label: _t("Today")},
    {id: "yesterday", label: _t("Yesterday")},
    {id: "this_week", label: _t("This Week")},
    {id: "last_week", label: _t("Last Week")},
    {id: "last_2_weeks", label: _t("Last 2 Weeks")},
    {id: "this_month", label: _t("This Month")},
    {id: "last_month", label: _t("Last Month")},
    {id: "this_quarter", label: _t("This Quarter")},
    {id: "last_quarter", label: _t("Last Quarter")},
    {id: "this_year", label: _t("This Year")},
];
