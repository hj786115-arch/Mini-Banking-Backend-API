
import { useState } from 'react';
import { registerUser } from '../services/authService';

interface SignupProps {
    onSignupSuccess: (email: string) => void;
    onLoginClick: () => void;
}

function Signup({ onSignupSuccess, onLoginClick }: SignupProps) {
    const [name, setName] = useState('');
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');

    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    async function handleSignup(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();

        setError('');
        setLoading(true);

        try {
            await registerUser({
                name,
                email,
                password,
            });

            onSignupSuccess(email);
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : 'Registration failed'
            );
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className="orvian-auth-page">
            <div className="orvian-auth-layout">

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
                            YOUR FINANCIAL JOURNEY STARTS HERE
                        </span>

                        <h1>
                            Your Future.
                            <span> Your Finance.</span>
                        </h1>

                        <p>
                            Join ORVIAN BANK and experience a smarter,
                            simpler and more secure way to manage
                            your banking activities.
                        </p>

                        {/* BANKING VISUAL */}
                        <div className="orvian-visual">

                            <div className="orvian-visual-glow"></div>

                            <div className="orvian-phone">

                                <div className="orvian-phone-top">
                                    <span>ORVIAN BANK</span>
                                    <span className="orvian-status-dot"></span>
                                </div>

                                <div className="orvian-balance-label">
                                    YOUR BANKING
                                </div>

                                <div className="orvian-balance">
                                    Made Simple.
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
                                        <span>YOUR ACCOUNT</span>
                                        <span>SECURE</span>
                                    </div>

                                </div>

                                <div className="orvian-phone-bottom">
                                    <span>Simple Banking</span>
                                    <span>Smart Future</span>
                                </div>

                            </div>

                            <div className="orvian-floating-card">
                                <span className="orvian-floating-icon">✓</span>

                                <div>
                                    <strong>Secure & Simple</strong>
                                    <small>Banking made better.</small>
                                </div>
                            </div>

                        </div>
                    </div>

                    <div className="orvian-brand-footer">
                        Secure Banking. Smarter Future.
                    </div>

                </section>

                {/* RIGHT: SIGNUP FORM */}
                <section className="orvian-form-panel">

                    <div className="orvian-login-card">

                        {/* Mobile branding */}
                        <div className="orvian-mobile-brand">
                            <div className="orvian-brand-icon">
                                <span>O</span>
                            </div>

                            <span>ORVIAN BANK</span>
                        </div>

                        <div className="orvian-form-heading">

                            <span className="orvian-eyebrow">
                                GET STARTED WITH ORVIAN
                            </span>

                            <h2>Create Account</h2>

                            <p>
                                Create your account and start your
                                smarter banking journey with us.
                            </p>

                        </div>

                        <form onSubmit={handleSignup}>

                            <div className="orvian-field">
                                <label htmlFor="signup-name">
                                    Full Name
                                </label>

                                <input
                                    id="signup-name"
                                    type="text"
                                    placeholder="Enter your full name"
                                    value={name}
                                    onChange={(event) =>
                                        setName(event.target.value)
                                    }
                                    autoComplete="name"
                                    minLength={2}
                                    required
                                />
                            </div>

                            <div className="orvian-field">
                                <label htmlFor="signup-email">
                                    Email Address
                                </label>

                                <input
                                    id="signup-email"
                                    type="email"
                                    placeholder="Enter your email address"
                                    value={email}
                                    onChange={(event) =>
                                        setEmail(event.target.value)
                                    }
                                    autoComplete="email"
                                    required
                                />
                            </div>

                            <div className="orvian-field">
                                <label htmlFor="signup-password">
                                    Password
                                </label>

                                <input
                                    id="signup-password"
                                    type="password"
                                    placeholder="Create your password"
                                    value={password}
                                    onChange={(event) =>
                                        setPassword(event.target.value)
                                    }
                                    autoComplete="new-password"
                                    minLength={6}
                                    required
                                />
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
                                {loading
                                    ? 'Creating Account...'
                                    : 'Create Account'}

                                {!loading && <span>→</span>}
                            </button>

                        </form>

                        <div className="orvian-signup-option">
                            <span>Already have an account?</span>

                            <button
                                type="button"
                                onClick={onLoginClick}
                                className="orvian-text-link"
                            >
                                Sign In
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

export default Signup;
