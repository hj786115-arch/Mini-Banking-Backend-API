
import { useEffect, useState } from 'react';

import { registerUser } from '../services/authService';
import { getBranches } from '../services/branchService';
import MobileAuthHero from '../components/MobileAuthHero';

import type { ApiMessageResponse } from '../types/auth';
import type { BranchResponse } from '../types/branch';


interface SignupProps {
    onSignupSuccess: (email: string, response: ApiMessageResponse) => void;
    onLoginClick: () => void;
}


function Signup({ onSignupSuccess, onLoginClick }: SignupProps) {
    const [name, setName] = useState('');
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');

    // ADDED: Available branches
    const [branches, setBranches] = useState<BranchResponse[]>([]);

    // ADDED: Selected branch ID
    const [branchId, setBranchId] = useState('');

    // ADDED: Branch loading state
    const [branchLoading, setBranchLoading] = useState(true);
    const [branchError, setBranchError] = useState('');

    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');


    // ADDED: Load branches from backend
    useEffect(() => {
        let isMounted = true;

        async function loadBranches() {
            try {
                setBranchLoading(true);
                setBranchError('');

                const branchData = await getBranches();

                if (isMounted) {
                    setBranches(branchData);
                }
            } catch (err) {
                if (isMounted) {
                    setBranchError(
                        err instanceof Error
                            ? err.message
                            : 'Unable to load bank branches'
                    );
                }
            } finally {
                if (isMounted) {
                    setBranchLoading(false);
                }
            }
        }

        loadBranches();

        return () => {
            isMounted = false;
        };
    }, []);


    async function handleSignup(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();

        setError('');

        // ADDED: Validate selected branch
        if (!branchId) {
            setError('Please select your bank branch.');
            return;
        }

        setLoading(true);

        try {
            const response = await registerUser({
                name,
                email,
                password,
                branch_id: Number(branchId),
            });

            onSignupSuccess(email, response);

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


                            {/* ADDED: BRANCH SELECTION */}
                            <div className="orvian-field">
                                <label htmlFor="signup-branch">
                                    Select Bank Branch
                                </label>

                                <select
                                    id="signup-branch"
                                    value={branchId}
                                    onChange={(event) =>
                                        setBranchId(event.target.value)
                                    }
                                    required
                                    disabled={
                                        branchLoading ||
                                        branches.length === 0
                                    }
                                >
                                    <option value="">
                                        {branchLoading
                                            ? 'Loading branches...'
                                            : 'Select your branch'}
                                    </option>

                                    {branches.map((branch) => (
                                        <option
                                            key={branch.id}
                                            value={branch.id}
                                        >
                                            {branch.name} — {branch.city}
                                        </option>
                                    ))}
                                </select>

                                {branchError && (
                                    <p
                                        className="orvian-error"
                                        role="alert"
                                    >
                                        {branchError}
                                    </p>
                                )}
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
                                    minLength={8}
                                    required
                                />
                            </div>


                            {error && (
                                <p
                                    className="orvian-error"
                                    role="alert"
                                >
                                    {error}
                                </p>
                            )}


                            <button
                                type="submit"
                                className="orvian-submit-button"
                                disabled={
                                    loading ||
                                    branchLoading ||
                                    branches.length === 0 ||
                                    Boolean(branchError)
                                }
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
