import { useState } from 'react';

import {
    updateEmail,
    updateName,
    updatePassword,
} from '../services/authService';
import './SettingPage.css';

interface SecurityPageProps {
    currentName: string;
    currentEmail: string;
    onNameUpdated: (name: string) => void;
    onEmailUpdated: (email: string) => void;
    onBackToProfile: () => void;
}

function SecurityPage({
    currentName,
    currentEmail,
    onNameUpdated,
    onEmailUpdated,
    onBackToProfile,
}: SecurityPageProps) {
    const [nameInput, setNameInput] = useState(currentName);
    const [emailInput, setEmailInput] = useState(currentEmail);
    const [currentPassword, setCurrentPassword] = useState('');
    const [newPassword, setNewPassword] = useState('');
    const [confirmPassword, setConfirmPassword] = useState('');
    const [isUpdatingName, setIsUpdatingName] = useState(false);
    const [isUpdatingEmail, setIsUpdatingEmail] = useState(false);
    const [isUpdatingPassword, setIsUpdatingPassword] = useState(false);
    const [nameMessage, setNameMessage] = useState('');
    const [emailMessage, setEmailMessage] = useState('');
    const [passwordMessage, setPasswordMessage] = useState('');
    const [nameError, setNameError] = useState('');
    const [emailError, setEmailError] = useState('');
    const [passwordError, setPasswordError] = useState('');

    async function handleUpdateName(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();
        setNameError('');
        setNameMessage('');
        setIsUpdatingName(true);
        try {
            await updateName(nameInput);
            onNameUpdated(nameInput.trim());
            setNameMessage('Name updated successfully.');
        } catch (err) {
            setNameError(err instanceof Error ? err.message : 'Unable to update name');
        } finally {
            setIsUpdatingName(false);
        }
    }

    async function handleUpdateEmail(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();
        setEmailError('');
        setEmailMessage('');
        setIsUpdatingEmail(true);
        try {
            await updateEmail(emailInput);
            onEmailUpdated(emailInput.trim());
            setEmailMessage('Email updated successfully.');
        } catch (err) {
            setEmailError(err instanceof Error ? err.message : 'Unable to update email');
        } finally {
            setIsUpdatingEmail(false);
        }
    }

    async function handleUpdatePassword(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();
        setPasswordError('');
        setPasswordMessage('');
        if (newPassword !== confirmPassword) {
            setPasswordError('New passwords do not match.');
            return;
        }
        if (newPassword.length < 8) {
            setPasswordError('New password must be at least 8 characters.');
            return;
        }
        setIsUpdatingPassword(true);
        try {
            await updatePassword(currentPassword, newPassword);
            setPasswordMessage('Password updated successfully. Please login again.');
            setCurrentPassword('');
            setNewPassword('');
            setConfirmPassword('');
        } catch (err) {
            setPasswordError(err instanceof Error ? err.message : 'Unable to update password');
        } finally {
            setIsUpdatingPassword(false);
        }
    }

    return (
        <section className="settings-page" aria-labelledby="security-heading">
            <button
                type="button"
                className="settings-back-button"
                onClick={onBackToProfile}
            >
                ← Back to Profile
            </button>
            <div className="settings-page-heading">
                <h2 id="security-heading">Security</h2>
                <p>Update your name, email or change your password.</p>
            </div>

            <div className="settings-forms-grid">
                <div className="settings-page-card">
                    <h3>Update Name</h3>
                    <form onSubmit={handleUpdateName}>
                        <div className="settings-field">
                            <label htmlFor="security-name">Full name</label>
                            <input
                                id="security-name"
                                type="text"
                                value={nameInput}
                                onChange={(e) => setNameInput(e.target.value)}
                                minLength={2}
                                maxLength={50}
                                required
                                disabled={isUpdatingName}
                            />
                        </div>
                        {nameError && <p className="dashboard-alert" role="alert">{nameError}</p>}
                        {nameMessage && <p className="dashboard-success" role="status">{nameMessage}</p>}
                        <button type="submit" className="settings-primary-button" disabled={isUpdatingName}>
                            {isUpdatingName ? 'Updating...' : 'Save name'}
                        </button>
                    </form>
                </div>

                <div className="settings-page-card">
                    <h3>Update Email</h3>
                    <form onSubmit={handleUpdateEmail}>
                        <div className="settings-field">
                            <label htmlFor="security-email">Email address</label>
                            <input
                                id="security-email"
                                type="email"
                                value={emailInput}
                                onChange={(e) => setEmailInput(e.target.value)}
                                required
                                disabled={isUpdatingEmail}
                            />
                        </div>
                        {emailError && <p className="dashboard-alert" role="alert">{emailError}</p>}
                        {emailMessage && <p className="dashboard-success" role="status">{emailMessage}</p>}
                        <button type="submit" className="settings-primary-button" disabled={isUpdatingEmail}>
                            {isUpdatingEmail ? 'Updating...' : 'Save email'}
                        </button>
                    </form>
                </div>

                <div className="settings-page-card">
                    <h3>Change Password</h3>
                    <form onSubmit={handleUpdatePassword}>
                        <div className="settings-field">
                            <label htmlFor="security-current-password">Current password</label>
                            <input
                                id="security-current-password"
                                type="password"
                                autoComplete="current-password"
                                value={currentPassword}
                                onChange={(e) => setCurrentPassword(e.target.value)}
                                required
                                disabled={isUpdatingPassword}
                            />
                        </div>
                        <div className="settings-field">
                            <label htmlFor="security-new-password">New password</label>
                            <input
                                id="security-new-password"
                                type="password"
                                autoComplete="new-password"
                                value={newPassword}
                                onChange={(e) => setNewPassword(e.target.value)}
                                minLength={8}
                                required
                                disabled={isUpdatingPassword}
                            />
                        </div>
                        <div className="settings-field">
                            <label htmlFor="security-confirm-password">Confirm new password</label>
                            <input
                                id="security-confirm-password"
                                type="password"
                                autoComplete="new-password"
                                value={confirmPassword}
                                onChange={(e) => setConfirmPassword(e.target.value)}
                                minLength={8}
                                required
                                disabled={isUpdatingPassword}
                            />
                        </div>
                        {passwordError && <p className="dashboard-alert" role="alert">{passwordError}</p>}
                        {passwordMessage && <p className="dashboard-success" role="status">{passwordMessage}</p>}
                        <button type="submit" className="settings-primary-button" disabled={isUpdatingPassword}>
                            {isUpdatingPassword ? 'Updating...' : 'Save password'}
                        </button>
                    </form>
                </div>
            </div>
        </section>
    );
}

export default SecurityPage;
