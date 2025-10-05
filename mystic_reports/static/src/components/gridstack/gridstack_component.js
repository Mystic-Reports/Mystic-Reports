/** @odoo-module **/

import { registry } from "@web/core/registry"
import {loadCSS, loadJS} from "@web/core/assets"
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { session } from "@web/session";
import { makeContext } from "@web/core/context";

const { Component, onWillStart, useState, onMounted, useEffect } = owl

const TypeMapping = {
    header: {
        inner:'<h3 class="p-3">Lorem ipsum dolor sit amet consectetur adipiscing elit.</h3>',
        width: 12,
        height: 1
    },
    text: {
        inner: '<div class="py-2 px-3"><p class="text-start" style="text-indent: 30px;">' +
            'Lorem ipsum dolor sit amet consectetur adipiscing elit. Quisque faucibus ex sapien vitae pellentesque sem placerat. ' +
            'In id cursus mi pretium tellus duis convallis. Tempus leo eu aenean sed diam urna tempor. Pulvinar vivamus fringilla lacus nec metus ' +
            'bibendum egestas. Iaculis massa nisl malesuada lacinia integer nunc posuere. Ut hendrerit semper vel class aptent taciti sociosqu. ' +
            '</p>' +
            '<p class="text-start" style="text-indent: 30px;">' +
            'Lorem ipsum dolor sit amet consectetur adipiscing elit. Quisque faucibus ex sapien vitae pellentesque sem placerat. ' +
            'In id cursus mi pretium tellus duis convallis. Tempus leo eu aenean sed diam urna tempor. Pulvinar vivamus fringilla lacus nec metus ' +
            'bibendum egestas. Iaculis massa nisl malesuada lacinia integer nunc posuere. Ut hendrerit semper vel class aptent taciti sociosqu. ' +
            '</p></div>'
        ,
        width: 6,
        height: 2
    },
    table: {
        width: 6,
        height: 2,
        inner: '<table  class="table-sm w-100 h-100 p-3">\n' +
            '  <thead>\n' +
            '    <tr>\n' +
            '      <th>Lorem</th>\n' +
            '      <th>Ipsum</th>\n' +
            '      <th>Dolor</th>\n' +
            '      <th>Sit</th>\n' +
            '      <th>Amet</th>\n' +
            '    </tr>\n' +
            '  </thead>\n' +
            '  <tbody>\n' +
            '    <tr>\n' +
            '      <td>201</td>\n' +
            '      <td>Consectetur</td>\n' +
            '      <td>Adipiscing</td>\n' +
            '      <td>7</td>\n' +
            '      <td>1234</td>\n' +
            '    </tr>\n' +
            '    <tr>\n' +
            '      <td>202</td>\n' +
            '      <td>Elit</td>\n' +
            '      <td>Sed do</td>\n' +
            '      <td>15</td>\n' +
            '      <td>567</td>\n' +
            '    </tr>\n' +
            '    <tr>\n' +
            '      <td>203</td>\n' +
            '      <td>Eiusmod</td>\n' +
            '      <td>Tempor</td>\n' +
            '      <td>42</td>\n' +
            '      <td>8999</td>\n' +
            '    </tr>\n' +
            '    <tr>\n' +
            '      <td>204</td>\n' +
            '      <td>Incididunt</td>\n' +
            '      <td>Labore</td>\n' +
            '      <td>3</td>\n' +
            '      <td>450</td>\n' +
            '    </tr>\n' +
            '  </tbody>\n' +
            '</table>\n',
    },
    chart: {
        width: 6,
        height: 2,
        inner: '<img src="/mystic_reports/static/src/img/chart.png" class="p-3" height="100%"/>'
    }
}

export class GridstackComponent extends Component {
    setup() {
        this.state = useState({ grid: null });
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
        newDiv.setAttribute('class', 'fa fa-close position-absolute cursor-pointer')
        newDiv.onclick = function(ev) {
            ev.stopPropagation()
            self.state.grid.removeWidget(target)
        }
        return newDiv
    }
    getItemContentDiv(content) {
        var item_content = document.createElement('div')
        item_content.setAttribute('class', 'h-100 d-flex justify-content-center align-items-center')

        item_content.innerHTML += content

        return item_content
    }

    actionEditItem(item) {
        this.action.doAction({
                type: "ir.actions.act_window",
                name: _t("Configure item"),
                res_model: "gridstack.item.wizard",
                views: [[false, "form"]],
                view_mode: "form",
                target: "new",
                context: {
                    default_res_id: this.resId,
                    default_res_model: this.resModel,
                    default_gridstack_item_id: item.gridstackNode.id,
                    default_gridstack_type: item.gridstackNode.type,
                    default_width: item.gridstackNode.w,
                    default_height: item.gridstackNode.h,
                    default_x_position: item.gridstackNode.x,
                    default_y_position: item.gridstackNode.y
                },
            },
            // {
            //     onClose: async () => {
            //         await component.model.load();
            //     },
            // }
        )
    }

    getEditDiv(item) {
        var self = this
        var edit_div = document.createElement('div')
        edit_div.setAttribute('class', 'float-end fa fa-edit cursor-pointer m-1')
        edit_div.setAttribute('title', 'Configure item')
        edit_div.onclick = function(ev) {
            ev.stopPropagation()
            self.actionEditItem(item)
            console.log(item.gridstackNode)
        }
        return edit_div
    }

    addNewWidget(ev) {
        if (this.state.grid) {
            var type = document.getElementById(ev.target.id).dataset.type
            const el = document.createElement('div');
            var res = this.state.grid.addWidget({
                x: 0, y: 0,
                w: TypeMapping[type]['width'],
                h: TypeMapping[type]['height'],
                type: type,
                id: window.crypto.randomUUID(),
            });

            console.log(res)
            var item_content = this.getItemContentDiv(TypeMapping[type]['inner'])
            var newDiv = this.getItemRemoveButton(res, this)
            res.appendChild(newDiv)
            res.appendChild(item_content)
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
            var self = this
            var newDiv, item_content, content, edit_div
            this.state.grid.el.childNodes.forEach((item) => {
                if (this.props.options && this.props.options.config) {
                    edit_div = self.getEditDiv(item)
                    item.appendChild(edit_div)
                }
                item_content = self.getItemContentDiv()
                if (!this.props.readonly) {
                    content = TypeMapping[item.gridstackNode.type]['inner']
                    newDiv = self.getItemRemoveButton(item, self)
                    item.appendChild(newDiv)
                }
                else {
                    content = '<h3 class="">' + item.gridstackNode.type + '</h3>'
                }
                item_content = self.getItemContentDiv(content)
                item.appendChild(item_content)
            })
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
    options: {type: Object, optional: false}
};
GridstackComponent.extractProps = ({ attrs }) => ({
    readonly: attrs.readonly,
    options: attrs.options
});
