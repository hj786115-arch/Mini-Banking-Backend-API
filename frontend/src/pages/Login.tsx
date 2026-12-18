
import { useState } from 'react';
import { AuthRequestError, loginUser } from '../services/authService';
import MobileAuthHero from '../components/MobileAuthHero';

interface LoginProps {
    onLoginSuccess: () => void | Promise<void>;
    onSignupClick: () => void;
    onForgotPasswordClick: () => void;
    onVerifyAccountClick: (email: string) => void;
}

function Login({
    onLoginSuccess,
    onSignupClick,
    onForgotPasswordClick,
    onVerifyAccountClick,
}: LoginProps) {
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [showPassword, setShowPassword] = useState(false);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    async function handleLogin(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();

        setError('');
        setLoading(true);

        try {
            await loginUser(email, password);
            await onLoginSuccess();
        } catch (err) {
            if (
                err instanceof AuthRequestError &&
                err.status === 403 &&
                err.message === 'Please verify your account with OTP first'
            ) {
                onVerifyAccountClick(email);
                return;
            }
            setError(
                err instanceof Error
                    ? err.message
                    : 'Login failed'
            );
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className="orvian-auth-page">
            <div className="orvian-auth-layout">
                <MobileAuthHero />

                {/* LEFT: BRANDING PANEL */}
                <section className="orvian-brand-panel">

                    <div className="orvian-brand">
                        <div className="orvian-brand-icon">
                            <span>O</span>
                        </div>

                        <span>ORVIAN BANK</span>
                    </div>

                    <div className="orvian-brand-content">
                        <span className="orvian-eyebrow">
                            BANKING MADE SMARTER
                        </span>

                        <h1>
                            Banking Beyond
                            <span> Boundaries.</span>
                        </h1>

                        <p>
                            Experience secure, simple and smarter
                            banking designed around your financial life.
                        </p>

                        {/* Banking visual */}
                        <div className="orvian-visual">

                            <div className="orvian-visual-glow"></div>

                            <div className="orvian-phone">

                                <div className="orvian-phone-top">
                                    <span>ORVIAN</span>
                                    <span className="orvian-status-dot"></span>
                                </div>

                                <div className="orvian-balance-label">
                                    TOTAL BALANCE
                                </div>

                                <div className="orvian-balance">
                                    $24,680.50
                                </div>

                                <div className="orvian-card">
                                    <div className="orvian-card-top">
                                        <span>ORVIAN BANK</span>
                                        <span>••••</span>
                                    </div>

                                    <div className="orvian-card-number">
                                        •••• •••• •••• 4829
                                    </div>

                                    <div className="orvian-card-bottom">
                                        <span>ACCOUNT HOLDER</span>
                                        <span>VISA</span>
                                    </div>
                                </div>

                                <div className="orvian-phone-bottom">
                                    <span>My Account</span>
                                    <span>Transactions</span>
                                </div>

                            </div>

                            <div className="orvian-floating-card">
                                <span className="orvian-floating-icon">↗</span>
                                <div>
                                    <strong>Secure Banking</strong>
                                    <small>Your money, protected.</small>
                                </div>
                            </div>

                        </div>
                    </div>

                    <div className="orvian-brand-footer">
                        Secure Banking. Smarter Future.
                    </div>

                </section>

                {/* RIGHT: LOGIN FORM */}
                <section className="orvian-form-panel">

                    <div className="orvian-login-card">

                        <div className="orvian-mobile-brand">
                            <div className="orvian-brand-icon">
                                <span>O</span>
                            </div>
                            <span>ORVIAN BANK</span>
                        </div>

                        <div className="orvian-form-heading">
                            <span className="orvian-eyebrow">
                                WELCOME BACK
                            </span>

                            <h2>Sign In</h2>

                            <p>
                                Welcome back! Please enter your details
                                to access your account.
                            </p>
                        </div>

                        <form onSubmit={handleLogin}>

                            <div className="orvian-field">
                                <label htmlFor="login-email">
                                    Email Address
                                </label>

                                <input
                                    id="login-email"
                                    type="email"
                                    placeholder="Enter your email"
                                    value={email}
                                    onChange={(event) =>
                                        setEmail(event.target.value)
                                    }
                                    autoComplete="email"
                                    required
                                />
                            </div>

                            <div className="orvian-field">
                                <label htmlFor="login-password">
                                    Password
                                </label>

                                <div className="orvian-password-input">
                                    <input
                                        id="login-password"
                                        type={showPassword ? 'text' : 'password'}
                                        placeholder="Enter your password"
                                        value={password}
                                        onChange={(event) =>
                                            setPassword(event.target.value)
                                        }
                                        autoComplete="current-password"
                                        required
                                    />
                                    {password.length > 0 && (
                                        <button
                                            type="button"
                                            className="orvian-password-toggle"
                                            aria-label={showPassword ? 'Hide password' : 'Show password'}
                                            aria-pressed={showPassword}
                                            onClick={() => setShowPassword((visible) => !visible)}
                                        >
                                            <svg
                                                viewBox="0 0 24 24"
                                                fill="none"
                                                stroke="currentColor"
                                                strokeWidth="1.8"
                                                strokeLinecap="round"
                                                strokeLinejoin="round"
                                                aria-hidden="true"
                                            >
                                                <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z" />
                                                {showPassword
                                                    ? <path d="m3 3 18 18" />
                                                    : <circle cx="12" cy="12" r="3" />}
                                            </svg>
                                        </button>
                                    )}
                                </div>
                            </div>

                            <div className="orvian-forgot-row">
                                <button
                                    type="button"
                                    onClick={onForgotPasswordClick}
                                    className="orvian-text-link"
                                >
                                    Forgot Password?
                                </button>
                            </div>

                            {error && (
                                <p className="orvian-error">
                                    {error}
                                </p>
                            )}

                            <button
                                type="submit"
                                className="orvian-submit-button"
                                disabled={loading}
                            >
                                {loading ? 'Signing In...' : 'Sign In'}
                                {!loading && <span>→</span>}
                            </button>

                        </form>

                        <div className="orvian-signup-option">
                            <span>Don't have an account?</span>

                            <button
                                type="button"
                                onClick={onSignupClick}
                                className="orvian-text-link"
                            >
                                Sign Up
                            </button>
                        </div>

                        <div className="orvian-form-footer">
                            © 2026 ORVIAN BANK. All rights reserved.
                        </div>

                    </div>

                </section>

            </div>
        </div>
    );
}

export default Login;
