/** @odoo-module **/

import {DashboardPrintPage} from "./print_page";
import {mountComponent} from "@web/env";
import {whenReady} from "@odoo/owl";

// The page carries nothing but the dashboard, so it mounts on the body itself
whenReady(() =>
    mountComponent(DashboardPrintPage, document.body, {name: "Dashboard print"})
);
