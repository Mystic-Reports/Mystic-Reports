/** @odoo-module **/

import { registry } from "@web/core/registry"
import {loadCSS, loadJS} from "@web/core/assets"
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { session } from "@web/session";
import { makeContext } from "@web/core/context";

const { Component, onWillStart, useState, onMounted, useEffect } = owl

export class GridstackComponent extends Component {
    setup() {
        this.state = useState({ grid: null, counter: 0 });
        this.orm = useService('orm')
        this.action = useService('action')
        if (this.props.readonly) {
            this.opts = {
                staticGrid: true
            };
        }
        else {
            this.opts = {
                resizable: {
                    handles: 'e, se, s, sw, w, n, ne, nw'
                }
            }
        }
        if (this.env.params) {
            this.resId = this.env.params.active_id
            this.resModel = this.env.params.active_model
            this.serializedData = this.env.params.data
            this.field_name = this.env.params.field_name
        }
        else {
            this.resId = this.env.model.config.resId
            this.resModel = this.env.model.config.resModel
            this.serializedData = this.env.data
            this.field_name = this.env.field_name
        }


        onWillStart(async () => {
            if (!window.GridStack) {
                await loadJS("https://cdnjs.cloudflare.com/ajax/libs/gridstack.js/12.3.3/gridstack-all.min.js")
                await loadCSS("https://cdnjs.cloudflare.com/ajax/libs/gridstack.js/12.3.3/gridstack.min.css");
            }
            this.GridStack = window.GridStack

        })
        onMounted(async () => {
            this.state.grid = this.GridStack.init(this.opts);
            await this.load()
        })
    }

    getItemRemoveButton(target) {
        var self = this
        var newDiv = document.createElement('div')
        newDiv.setAttribute('class', 'fa fa-close m-5 position-absolute cursor-pointer')
        newDiv.onclick = function(ev) {
            ev.stopPropagation()
            self.state.grid.removeWidget(target)
        }
        return newDiv
    }

    addNewWidget(ev) {
        if (this.state.grid) {
            this.state.counter++;
            var type = document.getElementById(ev.target.id).dataset.type
            var res = this.state.grid.addWidget({
                x: 0, y: 0, w: 4, h: 1,
                content: type + this.state.counter,
                type: type
            });
            var newDiv = this.getItemRemoveButton(res, this)
            res.appendChild(newDiv)
        }
    }

    async load() {
        if (this.serializedData) {
            this.loadLayout()
        }
    }

    async save() {
        this.saveLayout()
        await this.saveData()
    }

    loadLayout() {
        if (this.state.grid && this.serializedData) {
            var res = this.state.grid.load(this.serializedData);
            if (!this.props.readonly) {
                var self = this
                var newDiv
                this.state.grid.el.childNodes.forEach((item) => {
                    newDiv = self.getItemRemoveButton(item, self)
                    item.appendChild(newDiv)
                })
            }
        }
    }

    async saveData() {
        var res = await this.orm.call(this.resModel, 'write', [[this.resId],{[this.field_name]: this.serializedData}], )
    }

    saveLayout() {
        if (this.state.grid) {
            this.serializedData = this.state.grid.save();
        }
    }

}
GridstackComponent.template = "mystic_reports.gridstack";
GridstackComponent.props = {
    readonly: Boolean,
};
GridstackComponent.extractProps = ({ attrs }) => ({
    readonly: attrs.readonly,
});
