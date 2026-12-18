import { useEffect, useState } from 'react';

import Signup from './pages/Signup';
import VerifyOTP from './pages/VerifyOTP';
import Login from './pages/Login';
import ForgotPassword from './pages/ForgotPassword';
import ResetPassword from './pages/ResetPassword';
import Dashboard from './pages/Dashboard';

import {
    refreshAccessToken,
    logoutUser,
} from './services/authService';

import { getAuthenticatedUser } from './services/profileService';
import type { ApiMessageResponse, AuthenticatedUser } from './types/auth';
import { clearAccessToken } from './services/tokenManager';

import './pages/Auth.css';


// Authentication screens
type AuthScreen =
    | 'signup'
    | 'otp'
    | 'login'
    | 'forgot-password'
    | 'reset-password'
    | 'dashboard';


function App() {
    const [currentScreen, setCurrentScreen] = useState<AuthScreen>('login');
    const [userEmail, setUserEmail] = useState('');
    const [otpNotice, setOtpNotice] = useState('');
    const [otpEmailDeliveryPending, setOtpEmailDeliveryPending] = useState(false);
    const [currentUser, setCurrentUser] = useState<AuthenticatedUser | null>(null);

    // ADDED: Session checking state
    const [isCheckingSession, setIsCheckingSession] = useState(true);

    // ADDED: Logout error state
    const [logoutError, setLogoutError] = useState('');


    // ADDED: Listen for session expiration from apiClient.ts
    useEffect(() => {
        const handleSessionExpired = () => {
            setUserEmail('');
            setCurrentUser(null);
            setLogoutError('');
            setCurrentScreen('login');
        };

        window.addEventListener(
            'auth:session-expired',
            handleSessionExpired
        );

        return () => {
            window.removeEventListener(
                'auth:session-expired',
                handleSessionExpired
            );
        };
    }, []);


    // ADDED: Restore existing login session after page refresh
    useEffect(() => {
        let isMounted = true;

        async function restoreSession() {
            try {
                await refreshAccessToken();
                const user = await getAuthenticatedUser();

                if (isMounted) {
                    setCurrentUser(user);
                    setCurrentScreen('dashboard');
                }

            } catch {
                // No valid session found
                clearAccessToken();

                if (isMounted) {
                    setCurrentUser(null);
                    setCurrentScreen('login');
                }

            } finally {
                if (isMounted) {
                    setIsCheckingSession(false);
                }
            }
        }

        restoreSession();

        return () => {
            isMounted = false;
        };
    }, []);


    // Signup successful
    function handleSignupSuccess(
        email: string,
        response: ApiMessageResponse
    ) {
        setUserEmail(email);
        setOtpNotice(response.message);
        setOtpEmailDeliveryPending(
            response.email_delivery_pending ?? false
        );
        setCurrentScreen('otp');
    }


    // OTP verified
    function handleOTPVerified() {
        setCurrentScreen('login');
    }

    function handleOTPBackToSignIn() {
        setUserEmail('');
        setOtpNotice('');
        setOtpEmailDeliveryPending(false);
        setCurrentScreen('login');
    }

    function handleVerifyAccount(email: string) {
        setUserEmail(email);
        setOtpNotice('Enter the verification code sent to your email.');
        setOtpEmailDeliveryPending(false);
        setCurrentScreen('otp');
    }


    // Login successful
    async function handleLoginSuccess() {
        setLogoutError('');
        try {
            const user = await getAuthenticatedUser();
            setCurrentUser(user);
            setCurrentScreen('dashboard');
        } catch (error) {
            clearAccessToken();
            throw error;
        }
    }


    // Forgot password request successful
    function handleForgotPasswordSuccess(email: string) {
        setUserEmail(email);
        setCurrentScreen('reset-password');
    }


    // Password reset successful
    function handlePasswordResetSuccess() {
        setCurrentScreen('login');
    }


    // ADDED: Logout handler
    async function handleLogout() {
        setLogoutError('');

        try {
            await logoutUser();

            setCurrentUser(null);
            setCurrentScreen('login');

        } catch {
            setLogoutError(
                'Logout failed. Please check your connection and try again.'
            );
        }
    }


    // ADDED: Wait until session restoration completes
    if (isCheckingSession) {
        return (
            <div
                style={{
                    minHeight: '100vh',
                    display: 'grid',
                    placeItems: 'center',
                    background: '#08060F',
                    color: '#ffffff',
                    fontFamily: 'Inter, system-ui, sans-serif',
                }}
            >
                <style>{`
                    @keyframes orvian-session-spin {
                        to { transform: rotate(360deg); }
                    }
                `}</style>
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 24 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                        <span
                            className="orvian-brand-icon"
                            style={{
                                borderColor: 'rgba(196, 181, 253, 0.5)',
                                background: 'linear-gradient(135deg, #7c3aed, #4c1d95)',
                                boxShadow: '0 0 28px rgba(124, 58, 237, 0.35)',
                            }}
                            aria-hidden="true"
                        >
                            O
                        </span>
                        <span style={{ fontSize: 16, fontWeight: 800, letterSpacing: '0.14em' }}>
                            ORVIAN BANK
                        </span>
                    </div>
                    <div role="status" aria-live="polite" style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 14 }}>
                        <span
                            aria-hidden="true"
                            style={{
                                width: 40,
                                height: 40,
                                border: '3px solid rgba(168, 85, 247, 0.18)',
                                borderTopColor: '#a855f7',
                                borderRightColor: '#a855f7',
                                borderRadius: '50%',
                                boxShadow: '0 0 18px rgba(168, 85, 247, 0.45)',
                                animation: 'orvian-session-spin 0.8s linear infinite',
                            }}
                        />
                        <span style={{ color: '#a89bbd', fontSize: 14 }}>
                            Checking your session...
                        </span>
                    </div>
                </div>
            </div>
        );
    }


    // Keep Login and Signup mounted for smooth movement
    if (currentScreen === 'login' || currentScreen === 'signup') {
        const isSignup = currentScreen === 'signup';

        return (
            <div className="auth-flow-stage">

                {/* LOGIN SCREEN */}
                <div
                    className={`auth-flow-panel ${
                        isSignup ? 'auth-flow-left' : 'auth-flow-active'
                    }`}
                    aria-hidden={isSignup}
                    inert={isSignup}
                >
                    <Login
                        onLoginSuccess={handleLoginSuccess}
                        onSignupClick={() => setCurrentScreen('signup')}
                        onVerifyAccountClick={handleVerifyAccount}
                        onForgotPasswordClick={() =>
                            setCurrentScreen('forgot-password')
                        }
                    />
                </div>


                {/* SIGNUP SCREEN */}
                <div
                    className={`auth-flow-panel ${
                        isSignup ? 'auth-flow-active' : 'auth-flow-right'
                    }`}
                    aria-hidden={!isSignup}
                    inert={!isSignup}
                >
                    <Signup
                        onSignupSuccess={handleSignupSuccess}
                        onLoginClick={() => setCurrentScreen('login')}
                    />
                </div>

            </div>
        );
    }


    // OTP VERIFICATION SCREEN
    if (currentScreen === 'otp') {
        return (
            <VerifyOTP
                email={userEmail}
                initialNotice={otpNotice}
                emailDeliveryPending={otpEmailDeliveryPending}
                onVerified={handleOTPVerified}
                onBackToSignIn={handleOTPBackToSignIn}
            />
        );
    }


    // FORGOT PASSWORD SCREEN
    if (currentScreen === 'forgot-password') {
        return (
            <ForgotPassword
                onSuccess={handleForgotPasswordSuccess}
                onLoginClick={() => setCurrentScreen('login')}
            />
        );
    }


    // RESET PASSWORD SCREEN
    if (currentScreen === 'reset-password') {
        return (
            <ResetPassword
                email={userEmail}
                onSuccess={handlePasswordResetSuccess}
                onLoginClick={() => setCurrentScreen('login')}
            />
        );
    }


    if (currentUser === null) {
        return (
            <div className="auth-container">
                <div className="auth-card">
                    <p role="alert">Your session could not be restored.</p>
                    <button type="button" onClick={() => setCurrentScreen('login')}>
                        Return to sign in
                    </button>
                </div>
            </div>
        );
    }

    return (
        <Dashboard
            currentUser={currentUser}
            logoutError={logoutError}
            onLogout={handleLogout}
        />
    );
}


export default App;
