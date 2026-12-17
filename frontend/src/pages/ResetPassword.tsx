
import { useState } from 'react';
import { resetPassword } from '../services/authService';
import AuthSplitLayout from '../components/AuthSplitLayout';

interface ResetPasswordProps {
    email: string;
    onSuccess: () => void;
    onLoginClick: () => void;
}

function ResetPassword({
    email,
    onSuccess,
    onLoginClick,
}: ResetPasswordProps) {
    const [otpCode, setOtpCode] = useState('');
    const [newPassword, setNewPassword] = useState('');
    const [confirmPassword, setConfirmPassword] = useState('');

    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    async function handleResetPassword(
        event: React.FormEvent<HTMLFormElement>
    ) {
        event.preventDefault();

        setError('');

        // Confirm password validation
        if (newPassword !== confirmPassword) {
            setError('Passwords do not match.');
            return;
        }

        if (newPassword.length < 8) {
            setError('Password must be at least 8 characters long.');
            return;
        }

        setLoading(true);

        try {
            await resetPassword(
                email,
                otpCode,
                newPassword
            );

            // Password successfully reset
            onSuccess();
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : 'Password reset failed'
            );
        } finally {
            setLoading(false);
        }
    }

    return (
        <AuthSplitLayout
            brandEyebrow="SECURE ACCOUNT RECOVERY"
            brandTitle="Choose a new"
            brandHighlight=" password."
            brandDescription="Use the one-time code from your email to set a fresh password for your ORVIAN BANK account."
            formEyebrow="RESET PASSWORD"
            formTitle="Create a new password"
            formDescription={`Enter the code sent to ${email} and choose a new password.`}
        >
            <form onSubmit={handleResetPassword}>
                <div className="orvian-field">
                    <label htmlFor="reset-otp">6-digit verification code</label>
                    <input
                        id="reset-otp"
                        type="text"
                        placeholder="Enter your code"
                        value={otpCode}
                        onChange={(event) =>
                            setOtpCode(
                                event.target.value.replace(/\D/g, '').slice(0, 6)
                            )
                        }
                        required
                        minLength={6}
                        maxLength={6}
                        inputMode="numeric"
                        autoComplete="one-time-code"
                    />
                </div>

                <div className="orvian-field">
                    <label htmlFor="reset-password">New password</label>
                    <input
                        id="reset-password"
                        type="password"
                        placeholder="Create a new password"
                        value={newPassword}
                        onChange={(event) => setNewPassword(event.target.value)}
                        autoComplete="new-password"
                        required
                        minLength={8}
                    />
                </div>

                <div className="orvian-field">
                    <label htmlFor="confirm-password">Confirm new password</label>
                    <input
                        id="confirm-password"
                        type="password"
                        placeholder="Re-enter your new password"
                        value={confirmPassword}
                        onChange={(event) => setConfirmPassword(event.target.value)}
                        autoComplete="new-password"
                        required
                        minLength={8}
                    />
                </div>

                {error && <p className="orvian-error" role="alert">{error}</p>}

                <button
                    className="orvian-submit-button"
                    type="submit"
                    disabled={loading || otpCode.length !== 6}
                >
                    {loading ? 'Resetting password...' : 'Reset password'}
                    {!loading && <span>→</span>}
                </button>
            </form>
            <div className="orvian-signup-option">
                <span>Remembered your password?</span>
                <button
                    className="orvian-text-link"
                    type="button"
                    onClick={onLoginClick}
                >
                    Back to sign in
                </button>
            </div>
        </AuthSplitLayout>
    );
}

export default ResetPassword;
