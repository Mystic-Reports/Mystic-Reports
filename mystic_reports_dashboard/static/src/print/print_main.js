/** @odoo-module **/

import {DashboardPrintPage} from "./print_page";
import {mountComponent} from "@web/env";
import {whenReady} from "@odoo/owl";

whenReady(() =>
    mountComponent(DashboardPrintPage, document.body, {name: "Dashboard print"})
);
