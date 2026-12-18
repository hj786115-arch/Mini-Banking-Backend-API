import { useEffect, useState } from 'react';

import type { AccountResponse } from '../types/account';
import './SettingPage.css';

interface ProfilePageProps {
    name: string;
    email: string;
    accounts: AccountResponse[];
    accessLabel: string;
    tenantId: number | null;
    branchName: string;
    darkMode: boolean;
    isLoggingOut: boolean;
    onOpenSecurity: () => void;
    onToggleDarkMode: () => void;
    onLogout: () => Promise<void>;
}

function ProfilePage({
    name,
    email,
    accounts,
    accessLabel,
    tenantId,
    branchName,
    darkMode,
    isLoggingOut,
    onOpenSecurity,
    onToggleDarkMode,
    onLogout,
}: ProfilePageProps) {
    const initial = (name || email || '?').trim().charAt(0).toUpperCase();
    const [copiedAccountId, setCopiedAccountId] = useState<number | null>(null);
    const [copyError, setCopyError] = useState('');

    useEffect(() => {
        if (copiedAccountId === null) {
            return;
        }

        const timeoutId = window.setTimeout(() => {
            setCopiedAccountId(null);
        }, 1600);

        return () => window.clearTimeout(timeoutId);
    }, [copiedAccountId]);

    async function copyAccountNumber(account: AccountResponse) {
        setCopyError('');
        try {
            await navigator.clipboard.writeText(account.account_number);
            setCopiedAccountId(account.id);
        } catch {
            setCopyError('Unable to copy account number. Please try again.');
        }
    }

    return (
        <section className="settings-page settings-profile-page" aria-labelledby="profile-heading">
            <div className="settings-page-heading">
                <h2 id="profile-heading">Profile</h2>
                <p>Your personal account details and identity.</p>
            </div>

            <div className="settings-profile-grid">
                <div className="settings-page-card settings-profile-card">
                    <div className="settings-profile-identity">
                        <div className="settings-profile-avatar" aria-hidden="true">
                            {initial}
                        </div>
                        <h3 className="settings-capitalize">{name}</h3>
                        <span className="settings-profile-email">{email}</span>
                        <span className="settings-verified-badge">
                            <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
                                <path d="m5 10 3.2 3.2L15.5 6" />
                            </svg>
                            Verified Account
                        </span>
                    </div>

                    <div className="settings-profile-divider" />

                    <dl className="settings-profile-metadata">
                        <div>
                            <dt>
                                <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                                    <path d="M3 21h18M5 21V7l7-4 7 4v14M9 10h1m4 0h1m-6 4h1m4 0h1m-5 7v-4h4v4" />
                                </svg>
                                Branch
                            </dt>
                            <dd>{branchName}</dd>
                        </div>
                        <div>
                            <dt>
                                <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                                    <circle cx="12" cy="8" r="4" />
                                    <path d="M4 21c0-4 3.5-6 8-6s8 2 8 6" />
                                </svg>
                                Access
                            </dt>
                            <dd>{accessLabel}</dd>
                        </div>
                        <div>
                            <dt>
                                <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                                    <path d="M4 7h16M4 12h16M4 17h16" />
                                    <circle cx="7" cy="7" r="1" />
                                    <circle cx="7" cy="12" r="1" />
                                    <circle cx="7" cy="17" r="1" />
                                </svg>
                                Tenant ID
                            </dt>
                            <dd>{tenantId ?? 'Not assigned'}</dd>
                        </div>
                    </dl>

                    <button
                        type="button"
                        className="settings-primary-button settings-profile-edit-button"
                        onClick={onOpenSecurity}
                    >
                        Edit Profile &amp; Security
                    </button>
                </div>

                <div className="settings-page-card settings-profile-accounts-card">
                    <div className="settings-profile-accounts-header">
                        <div>
                            <h3>Linked Bank Accounts</h3>
                            <p>Accounts connected to your profile.</p>
                        </div>
                        <span className="settings-account-count">
                            {accounts.length} {accounts.length === 1 ? 'Account' : 'Accounts'}
                        </span>
                    </div>

                    {accounts.length === 0 ? (
                        <p className="settings-profile-empty">No linked bank accounts yet.</p>
                    ) : (
                        <ul className="settings-profile-account-list">
                            {accounts.map((account) => {
                                const isCopied = copiedAccountId === account.id;
                                const accountType =
                                    account.account_type.charAt(0).toUpperCase() +
                                    account.account_type.slice(1);

                                return (
                                    <li key={account.id} className="settings-profile-account">
                                        <div className="settings-profile-account-info">
                                            <span
                                                className={`settings-profile-account-type ${
                                                    account.account_type === 'current'
                                                        ? 'is-current'
                                                        : 'is-savings'
                                                }`}
                                            >
                                                {accountType}
                                            </span>
                                            <code className="settings-profile-account-number">
                                                {account.account_number}
                                            </code>
                                        </div>
                                        <button
                                            type="button"
                                            className={`settings-copy-button${isCopied ? ' is-copied' : ''}`}
                                            aria-label={
                                                isCopied
                                                    ? `${accountType} account number copied`
                                                    : `Copy ${accountType} account number`
                                            }
                                            onClick={() => void copyAccountNumber(account)}
                                        >
                                            <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
                                                {isCopied ? (
                                                    <path d="m4 10 4 4 8-8" />
                                                ) : (
                                                    <>
                                                        <rect x="7" y="6" width="9" height="11" rx="1.5" />
                                                        <path d="M13 6V4.5A1.5 1.5 0 0 0 11.5 3h-7A1.5 1.5 0 0 0 3 4.5v9A1.5 1.5 0 0 0 4.5 15H7" />
                                                    </>
                                                )}
                                            </svg>
                                            {isCopied ? 'Copied!' : 'Copy'}
                                        </button>
                                    </li>
                                );
                            })}
                        </ul>
                    )}
                    {copyError && <p className="settings-copy-error" role="alert">{copyError}</p>}
                </div>

                <section className="settings-page-card settings-profile-mobile-settings" aria-labelledby="account-settings-heading">
                    <h3 id="account-settings-heading">Account &amp; App Settings</h3>
                    <button
                        type="button"
                        className="settings-profile-mobile-setting"
                        onClick={onOpenSecurity}
                    >
                        <span>
                            <strong>Edit Profile &amp; Security</strong>
                            <small>Update your details or password</small>
                        </span>
                        <span className="settings-profile-mobile-chevron" aria-hidden="true">›</span>
                    </button>
                    <div className="settings-profile-mobile-setting">
                        <span>
                            <strong>Appearance</strong>
                            <small>{darkMode ? 'Dark mode' : 'Light mode'}</small>
                        </span>
                        <button
                            type="button"
                            className="settings-profile-theme-toggle"
                            role="switch"
                            aria-checked={darkMode}
                            aria-label="Toggle dark mode"
                            onClick={onToggleDarkMode}
                        >
                            <span />
                        </button>
                    </div>
                    <button
                        type="button"
                        className="settings-profile-mobile-setting settings-profile-mobile-logout"
                        onClick={() => void onLogout()}
                        disabled={isLoggingOut}
                    >
                        <span>
                            <strong>{isLoggingOut ? 'Signing out…' : 'Log Out'}</strong>
                            <small>Sign out of your account</small>
                        </span>
                        <span className="settings-profile-mobile-chevron" aria-hidden="true">›</span>
                    </button>
                </section>
            </div>
        </section>
    );
}

export default ProfilePage;
