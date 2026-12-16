
import { useState } from 'react';
import { forgotPassword } from '../services/authService';

interface ForgotPasswordProps {
    onSuccess: (email: string) => void;
    onLoginClick: () => void;
}

function ForgotPassword({
    onSuccess,
    onLoginClick,
}: ForgotPasswordProps) {
    const [email, setEmail] = useState('');
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    async function handleForgotPassword(
        event: React.FormEvent<HTMLFormElement>
    ) {
        event.preventDefault();

        setError('');
        setLoading(true);

        try {
            await forgotPassword(email);

            // Reset OTP process ke liye email App ko bhejna
            onSuccess(email);
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : 'Password reset request failed'
            );
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className="auth-container">
            <div className="auth-card">
                <h1>Forgot Password?</h1>

                <p>
                    Enter your registered email address to receive
                    a password reset code.
                </p>

                <form onSubmit={handleForgotPassword}>
                    <label>Email Address</label>

                    <input
                        type="email"
                        placeholder="Enter your registered email"
                        value={email}
                        onChange={(event) =>
                            setEmail(event.target.value)
                        }
                        required
                    />

                    {error && (
                        <p className="auth-error">{error}</p>
                    )}

                    <button type="submit" disabled={loading}>
                        {loading
                            ? 'Sending Request...'
                            : 'Send Reset Code'}
                    </button>
                </form>

                <div className="auth-switch">
                    <span>Remember your password? </span>

                    <button
                        type="button"
                        onClick={onLoginClick}
                    >
                        Back to Login
                    </button>
                </div>
            </div>
        </div>
    );
}

export default ForgotPassword;
