import { useEffect, useRef } from 'react';
import type { RefObject } from 'react';

import './SettingMenu.css';

interface SettingsMenuProps {
    darkMode: boolean;
    triggerRef: RefObject<HTMLElement | null>;
    onClose: () => void;
    onOpenProfile: () => void;
    onOpenSecurity: () => void;
    onToggleDarkMode: () => void;
}

function SettingsMenu({
    darkMode,
    triggerRef,
    onClose,
    onOpenProfile,
    onOpenSecurity,
    onToggleDarkMode,
}: SettingsMenuProps) {
    const menuRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        function handlePointerDown(event: MouseEvent) {
            const target = event.target as Node;
            if (
                menuRef.current?.contains(target) ||
                triggerRef.current?.contains(target)
            ) {
                return;
            }
            onClose();
        }

        function handleKeyDown(event: KeyboardEvent) {
            if (event.key === 'Escape') {
                onClose();
                triggerRef.current?.focus();
            }
        }

        document.addEventListener('mousedown', handlePointerDown);
        document.addEventListener('keydown', handleKeyDown);
        return () => {
            document.removeEventListener('mousedown', handlePointerDown);
            document.removeEventListener('keydown', handleKeyDown);
        };
    }, [onClose, triggerRef]);

    return (
        <div
            ref={menuRef}
            className="settings-popup"
            role="menu"
            aria-label="Settings"
        >
            <p className="settings-popup-title">Settings</p>

            <button
                type="button"
                role="menuitem"
                className="settings-popup-item"
                onClick={onOpenProfile}
            >
                <span className="settings-popup-icon" aria-hidden="true">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <circle cx="12" cy="8" r="4" />
                        <path d="M4 21c0-4 4-6 8-6s8 2 8 6" />
                    </svg>
                </span>
                <span className="settings-popup-label">
                    <strong>Profile</strong>
                    <small>Your account details</small>
                </span>
                <svg className="settings-popup-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M9 6l6 6-6 6" />
                </svg>
            </button>

            <button
                type="button"
                role="menuitem"
                className="settings-popup-item"
                onClick={onOpenSecurity}
            >
                <span className="settings-popup-icon" aria-hidden="true">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M12 3l8 3v6c0 4.5-3.2 8.2-8 9-4.8-.8-8-4.5-8-9V6l8-3z" />
                        <path d="M9 12l2 2 4-4" />
                    </svg>
                </span>
                <span className="settings-popup-label">
                    <strong>Security</strong>
                    <small>Name, email and password</small>
                </span>
                <svg className="settings-popup-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M9 6l6 6-6 6" />
                </svg>
            </button>

            <div className="settings-popup-divider" />

            <button
                type="button"
                role="menuitemcheckbox"
                aria-checked={darkMode}
                className="settings-popup-item"
                onClick={onToggleDarkMode}
            >
                <span
                    className={`settings-popup-icon settings-theme-icon${darkMode ? ' is-dark' : ''}`}
                    aria-hidden="true"
                >
                    <svg className="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <circle cx="12" cy="12" r="4" />
                        <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
                    </svg>
                    <svg className="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M21 12.8A9 9 0 1111.2 3a7 7 0 009.8 9.8z" />
                    </svg>
                </span>
                <span className="settings-popup-label">
                    <strong>Dark mode</strong>
                    <small>{darkMode ? 'On' : 'Off'}</small>
                </span>
                <span className={`settings-switch${darkMode ? ' is-on' : ''}`} aria-hidden="true">
                    <span className="settings-switch-thumb" />
                </span>
            </button>
        </div>
    );
}

export default SettingsMenu;
