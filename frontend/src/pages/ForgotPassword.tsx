
import { useState } from 'react';
import { forgotPassword } from '../services/authService';
import AuthSplitLayout from '../components/AuthSplitLayout';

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
        <AuthSplitLayout
            brandEyebrow="ACCOUNT RECOVERY"
            brandTitle="A secure way"
            brandHighlight=" back in."
            brandDescription="We will help you regain access with a one-time code sent to your registered email."
            formEyebrow="PASSWORD HELP"
            formTitle="Forgot password?"
            formDescription="Enter your registered email address to receive a reset code."
        >
            <form onSubmit={handleForgotPassword}>
                <div className="orvian-field">
                    <label htmlFor="forgot-email">Email address</label>
                    <input
                        id="forgot-email"
                        type="email"
                        placeholder="Enter your registered email"
                        value={email}
                        onChange={(event) => setEmail(event.target.value)}
                        autoComplete="email"
                        required
                    />
                </div>

                {error && <p className="orvian-error" role="alert">{error}</p>}

                <button
                    className="orvian-submit-button"
                    type="submit"
                    disabled={loading}
                >
                    {loading ? 'Sending code...' : 'Send reset code'}
                    {!loading && <span>→</span>}
                </button>
            </form>

            <div className="orvian-signup-option">
                <span>Remember your password?</span>
                <button
                    type="button"
                    onClick={onLoginClick}
                    className="orvian-text-link"
                >
                    Back to sign in
                </button>
            </div>
        </AuthSplitLayout>
    );
}

export default ForgotPassword;
