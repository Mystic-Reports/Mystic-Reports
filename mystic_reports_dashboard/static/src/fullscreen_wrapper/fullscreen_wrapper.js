/** @odoo-module **/

import {Component, onWillUnmount, useRef, useState} from "@odoo/owl";
import {isTyping} from "../components/toggle_fullscreen_button/toggle_fullscreen_button";

export class FullscreenWrapper extends Component {
    static template = "mystic_reports_dashboard.FullscreenWrapper";
    static props = {
        showPresentationMode: {type: Boolean, optional: true},
        showNavbar: {type: Boolean, optional: true},
        buttonPosition: {type: String, optional: true},
        fullscreenScope: {type: String, optional: true},
        mainWrapper: {type: Boolean, optional: true},
        slots: {type: Object},
    };

    setup() {
        this.wrapperRef = useRef("wrapper");

        this.state = useState({
            isFullscreen: false,
            presentationMode: false,
        });

        this.fullscreenChangeHandler = () => {
            this.state.isFullscreen = Boolean(document.fullscreenElement);
        };

        this.keydownHandler = (ev) => {
            if (!isTyping(ev.target)) {
                if (ev.key === 'f' || ev.key === 'F') {
                    ev.preventDefault();
                    this.toggleFullscreen();
                }
                if ((ev.key === 'p' || ev.key === 'P') && this.props.showPresentationMode !== false) {
                    ev.preventDefault();
                    this.togglePresentationMode();
                }
            }
        };

        document.addEventListener('fullscreenchange', this.fullscreenChangeHandler);
        document.addEventListener('keydown', this.keydownHandler);

        onWillUnmount(() => {
            document.removeEventListener('fullscreenchange', this.fullscreenChangeHandler);
            document.removeEventListener('keydown', this.keydownHandler);
        });
    }

    async toggleFullscreen() {
        const scope = this.props.fullscreenScope || 'component';
        const target = scope === 'page' ? document.documentElement : this.wrapperRef.el;

        if (document.fullscreenElement) {
            try {
                await document.exitFullscreen();
            } catch (err) {
                console.error('Failed to exit fullscreen:', err);
            }
        } else {
            try {
                await target.requestFullscreen();
            } catch (err) {
                console.error('Failed to enter fullscreen:', err);
            }
        }
    }

    togglePresentationMode() {
        this.state.presentationMode = !this.state.presentationMode;
    }
}
