/** @odoo-module **/

import {ImageField, imageField} from "@web/views/fields/image/image_field";
import {registry} from "@web/core/registry";

export const DASHBOARD_PLACEHOLDER =
    "/mystic_reports_dashboard/static/img/dashboard_placeholder.svg";

/** The image field with a dashboard, not a grey square, where there is none yet. */
export class DashboardImageField extends ImageField {
    getUrl(imageFieldName) {
        const url = super.getUrl(imageFieldName);
        return url === "/web/static/img/placeholder.png" ? DASHBOARD_PLACEHOLDER : url;
    }
}

registry.category("fields").add("dashboard_image", {
    ...imageField,
    component: DashboardImageField,
});
