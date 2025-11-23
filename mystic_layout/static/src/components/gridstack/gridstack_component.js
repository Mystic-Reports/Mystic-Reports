/** @odoo-module **/

import {loadCSS, loadJS} from "@web/core/assets"
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { rpc } from "@web/core/network/rpc";
import { FormViewDialog } from "@web/views/view_dialogs/form_view_dialog";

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
        inner: '<img src="/mystic_layout/static/src/img/chart.png" class="p-3" height="100%"/>'
    }
}

export class GridstackComponent extends Component {
    setup() {
        this.state = useState({ grid: null });
        this.orm = useService('orm')
        this.action = useService('action')
        this.dialog = useService("dialog");
        if (this.props.readonly) {
            this.opts = {
                staticGrid: true
            };
        }
        else {
            this.opts = {
                resizable: {
                    handles: 'e, w' //'e, se, s, sw, w, n, ne, nw'
                }
            }
        }

        useEffect(
            () => {
                this.getConfig()
            },
            () => [this.env.params, this.env.model?.config]
        );


        onWillStart(async () => {
            if (!window.GridStack) {
                await loadJS("https://cdnjs.cloudflare.com/ajax/libs/gridstack.js/12.3.3/gridstack-all.min.js")
                await loadCSS("https://cdnjs.cloudflare.com/ajax/libs/gridstack.js/12.3.3/gridstack.min.css");
            }
            this.GridStack = window.GridStack
            window.GridStack.loadLayout = this.loadLayout.bind(this)
            window.GridStack.isItemConfigured = this.isItemConfigured.bind(this)

        })

        onMounted(async () => {
            this.state.grid = this.GridStack.init(this.opts);
            await this.load()
        })
    }

    getConfig() {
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

    async actionEditItem(item, index) {
        var self = this
        var res_id = false
        var layout_id = this.env.model.root.data.layout_id[0]
        var widget_ids = item.gridstackNode.widget_ids
        var widgets = await this.isItemConfigured(item)
        var context = {
            default_name: item.gridstackNode.type,
            default_res_id: this.resId,
            default_res_model: this.resModel,
            default_layout_id: layout_id,
            default_gridstack_item_id: item.gridstackNode.id,
            default_widget_type: item.gridstackNode.type,
            default_sequence: index,
        }
        if (widgets.length > 0) {
            res_id = widgets[0]['id']
        }
        this.dialog.add(FormViewDialog, {
            resModel: "mystic.layout.widget",
            resId: res_id,
            title: _t("Configure Item"),
            context: context,
            onRecordSaved: async (res) => {
                if (!widget_ids.includes(res._config.resId)) {
                    widget_ids.push(res._config.resId)
                    self.state.grid.update(item, {widget_ids: widget_ids});
                    self.serializedData = self.state.grid.save();
                    await self.orm.call( // todo improve
                        'mystic.layout',
                        'write',
                        [[layout_id], {'layout': self.serializedData}],)
                    item.appendChild(self.getConfigLabel())
                }
            },

        });
    }

    getEditDiv(item, index) {
        var self = this
        var edit_div = document.createElement('div')
        edit_div.setAttribute('class', 'float-end fa fa-edit cursor-pointer m-1')
        edit_div.setAttribute('title', 'Configure item')
        edit_div.onclick = function(ev) {
            ev.stopPropagation()
            self.actionEditItem(item, index)
        }
        return edit_div
    }

    getConfigLabel() {
        var config_label = document.createElement('div')
        config_label.setAttribute('class', 'gridstack-config-label badge badge-pill text-bg-success m-1')
        config_label.innerHTML = 'Configured'
        return config_label
    }

    async isItemConfigured(item) {
        this.getConfig()
        var result = await rpc("/web/dataset/call_kw/mystic.layout.widget/search_read", {
            model: 'mystic.layout.widget',
            method: 'search_read',
            args: [],
            kwargs: {
                domain: [
                    ['id', 'in', item.gridstackNode.widget_ids],
                    ['gridstack_item_id', '=', item.gridstackNode.id],
                    ['res_id', '=', this.resId],
                    ['res_model', '=', this.resModel]
                ],
                fields: ["id", "gridstack_item_id", "res_id", "res_model"],
            },
        })
        return result
    }

    addNewWidget(ev) {
        if (this.state.grid) {
            var type = document.getElementById(ev.target.id).dataset.type
            var res = this.state.grid.addWidget({
                x: 0, y: 0,
                w: TypeMapping[type].width,
                h: TypeMapping[type].height,
                type: type,
                id: window.crypto.randomUUID(),
                widget_ids: []
            });

            var item_content = this.getItemContentDiv(TypeMapping[type].inner)
            var newDiv = this.getItemRemoveButton(res, this)
            res.appendChild(newDiv)
            res.appendChild(item_content)
        }
    }

    async load() {
        if (this.serializedData) {
            this.loadLayout(this.serializedData)
        }
    }

    async save() {
        this.saveLayout()
        await this.saveData()
    }

    loadLayout(serializedData) {
        if (this.state.grid && serializedData) {
            this.state.grid.load(serializedData);
            var self = this
            var newDiv=null, item_content=null, content = null, edit_div=null;
            this.state.grid.el.childNodes.forEach((item, index) => {
                if (this.props.options && this.props.options.config) {
                    edit_div = self.getEditDiv(item, index)
                    item.appendChild(edit_div)
                    this.isItemConfigured(item).then((widgets) => {
                        if (widgets.length > 0) {
                            item.appendChild(self.getConfigLabel())
                        }
                    })
                }
                item_content = self.getItemContentDiv()
                if (this.props.readonly) {
                    content = '<h3 class="">' + item.gridstackNode.type + '</h3>'
                }
                else {
                    content = TypeMapping[item.gridstackNode.type].inner
                    newDiv = self.getItemRemoveButton(item, self)
                    item.appendChild(newDiv)
                }
                item_content = self.getItemContentDiv(content)
                item.appendChild(item_content)
            })
        }
    }

    async saveData() {
        await this.orm.call(this.resModel, 'write', [[this.resId],{[this.field_name]: this.serializedData}], )
    }

    saveLayout() {
        if (this.state.grid) {
            this.serializedData = this.state.grid.save();
        }
    }

}

GridstackComponent.template = "mystic_layout.gridstack";
GridstackComponent.props = {
    readonly: Boolean,
    options: {type: Object, optional: true},
};
GridstackComponent.extractProps = ({ attrs }) => ({
    readonly: attrs.readonly,
    options: attrs.options,
});
