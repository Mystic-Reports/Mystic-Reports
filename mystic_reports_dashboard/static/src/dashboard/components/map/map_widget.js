/** @odoo-module **/

import {Component, onWillStart, useEffect, useRef, useState} from "@odoo/owl";
import {useService} from "@web/core/utils/hooks";

const LEAFLET_VERSION = "1.9.4";
const LEAFLET_CSS = `https://unpkg.com/leaflet@${LEAFLET_VERSION}/dist/leaflet.css`;
const LEAFLET_JS = `https://unpkg.com/leaflet@${LEAFLET_VERSION}/dist/leaflet.js`;

let leafletLoadPromise = null;

async function loadLeaflet() {
    if (window.L) return window.L;
    if (leafletLoadPromise) return leafletLoadPromise;

    leafletLoadPromise = new Promise((resolve, reject) => {
        const link = document.createElement("link");
        link.rel = "stylesheet";
        link.href = LEAFLET_CSS;
        document.head.appendChild(link);

        const script = document.createElement("script");
        script.src = LEAFLET_JS;
        script.onload = () => resolve(window.L);
        script.onerror = () => reject(new Error("Failed to load Leaflet"));
        document.head.appendChild(script);
    });

    return leafletLoadPromise;
}

export class MapWidget extends Component {
    static template = "mystic_reports_dashboard.MapWidget";
    static props = {
        widget: Object,
        data: Object,
        dashboardConfig: {type: Object, optional: true},
    };

    setup() {
        this.mapRef = useRef("mapContainer");
        this.map = null;
        this.markersLayer = null;
        this.state = useState({leafletReady: false});
        this.actionService = useService("action");

        onWillStart(async () => {
            await loadLeaflet();
            this.state.leafletReady = true;
        });

        useEffect(
            () => {
                if (this.state.leafletReady && this.props.data) {
                    this.renderMap();
                }
                return () => {
                    if (this.map) {
                        this.map.remove();
                        this.map = null;
                    }
                };
            },
            () => [this.state.leafletReady, this.props.data]
        );
    }

    renderMap() {
        if (this.map) this.map.remove();
        if (!this.mapRef.el || !this.props.data) return;

        const {markers, bounds, model} = this.props.data;
        const L = window.L;

        this.map = L.map(this.mapRef.el, {zoomControl: true, attributionControl: true});

        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
            maxZoom: 19,
        }).addTo(this.map);

        this.markersLayer = L.layerGroup().addTo(this.map);

        if (markers?.length > 0) {
            markers.forEach((m) => {
                L.marker([m.lat, m.lng])
                    .addTo(this.markersLayer)
                    .bindPopup(this.createPopup(m, model));
            });

            if (bounds) {
                this.map.fitBounds(
                    L.latLngBounds([bounds.min_lat, bounds.min_lng], [bounds.max_lat, bounds.max_lng]),
                    {padding: [20, 20]}
                );
            }
        } else {
            this.map.setView([48.5, 44.5], 6);
        }

        setTimeout(() => this.map?.invalidateSize(), 100);
    }

    createPopup(marker, model) {
        const container = document.createElement("div");
        container.innerHTML = `
            <div class="fw-bold mb-1">${marker.label}</div>
            <div class="text-muted small mb-2">${marker.coordinate}</div>
        `;
        const link = document.createElement("a");
        link.href = "#";
        link.className = "btn btn-sm btn-primary";
        link.textContent = "Open Record";
        link.onclick = (e) => {
            e.preventDefault();
            this.openRecord(model, marker.id);
        };
        container.appendChild(link);
        return container;
    }

    async openRecord(model, resId) {
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: model,
            res_id: resId,
            views: [[false, "form"]],
            view_mode: "form",
            target: "current",
        });
    }
}
