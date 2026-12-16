
import { useState } from 'react';
import { resetPassword } from '../services/authService';

interface ResetPasswordProps {
    email: string;
    onSuccess: () => void;
}

function ResetPassword({
    email,
    onSuccess,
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
        <div className="auth-container">
            <div className="auth-card">
                <h1>Reset Password</h1>

                <p>
                    Enter the OTP sent to your email and create
                    a new password.
                </p>

                <form onSubmit={handleResetPassword}>
                    <label>Email Address</label>

                    <input
                        type="email"
                        value={email}
                        disabled
                    />

                    <label>OTP Code</label>

                    <input
                        type="text"
                        placeholder="Enter 6-digit OTP"
                        value={otpCode}
                        onChange={(event) =>
                            setOtpCode(
                                event.target.value
                                    .replace(/\D/g, '')
                                    .slice(0, 6)
                            )
                        }
                        required
                        minLength={6}
                        maxLength={6}
                    />

                    <label>New Password</label>

                    <input
                        type="password"
                        placeholder="Enter new password"
                        value={newPassword}
                        onChange={(event) =>
                            setNewPassword(event.target.value)
                        }
                        required
                        minLength={8}
                    />

                    <label>Confirm New Password</label>

                    <input
                        type="password"
                        placeholder="Confirm new password"
                        value={confirmPassword}
                        onChange={(event) =>
                            setConfirmPassword(event.target.value)
                        }
                        required
                        minLength={8}
                    />

                    {error && (
                        <p className="auth-error">{error}</p>
                    )}

                    <button type="submit" disabled={loading}>
                        {loading
                            ? 'Resetting Password...'
                            : 'Reset Password'}
                    </button>
                </form>
            </div>
        </div>
    );
}

export default ResetPassword;
