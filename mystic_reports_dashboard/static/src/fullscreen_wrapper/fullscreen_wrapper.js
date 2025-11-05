/** @odoo-module **/

import {Component, useRef, useState} from "@odoo/owl";

export class FullscreenWrapper extends Component {
    static template = "mystic_reports_dashboard.FullscreenWrapper";
    static props = {
        showPresentationMode: {type: Boolean, optional: true},
        showNavbar: {type: Boolean, optional: true},
        buttonPosition: {type: String, optional: true},
        fullscreenScope: {type: String, optional: true},
        slots: {type: Object},
    };

    setup() {
        this.wrapperRef = useRef("wrapper");

        this.state = useState({
            isFullscreen: false,
            presentationMode: false,
        });

        document.addEventListener('fullscreenchange', () => {
            this.state.isFullscreen = Boolean(document.fullscreenElement);
        });

        document.addEventListener('keydown', (ev) => {
            if (!ev.target.matches('input, textarea, select')) {
                if (ev.key === 'f' || ev.key === 'F') {
                    ev.preventDefault();
                    this.toggleFullscreen();
                }
                if ((ev.key === 'p' || ev.key === 'P') && this.props.showPresentationMode !== false) {
                    ev.preventDefault();
                    this.togglePresentationMode();
                }
            }
        });
    }

    async toggleFullscreen() {
        const scope = this.props.fullscreenScope || 'component';
        const target = scope === 'page' ? document.documentElement : this.wrapperRef.el;

        if (!document.fullscreenElement) {
            try {
                await target.requestFullscreen();
            } catch (err) {
                console.error('Failed to enter fullscreen:', err);
            }
        } else {
            try {
                await document.exitFullscreen();
            } catch (err) {
                console.error('Failed to exit fullscreen:', err);
            }
        }
    }

    togglePresentationMode() {
        this.state.presentationMode = !this.state.presentationMode;
    }
}
