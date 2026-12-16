
import { useState } from 'react';

import Signup from './pages/Signup';
import VerifyOTP from './pages/VerifyOTP';
import Login from './pages/Login';
import ForgotPassword from './pages/ForgotPassword';
import ResetPassword from './pages/ResetPassword';

import './App.css';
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

    // Signup successful
    function handleSignupSuccess(email: string) {
        setUserEmail(email);
        setCurrentScreen('otp');
    }

    // OTP verified
    function handleOTPVerified() {
        setCurrentScreen('login');
    }

    // Login successful
    function handleLoginSuccess() {
        setCurrentScreen('dashboard');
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

    // ADDED: Keep Login and Signup mounted for smooth movement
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
                >
                    <Login
                        onLoginSuccess={handleLoginSuccess}
                        onSignupClick={() => setCurrentScreen('signup')}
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
                onVerified={handleOTPVerified}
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
            />
        );
    }

    // DASHBOARD SCREEN
    return (
        <div className="auth-container">
            <div className="auth-card">
                <h1>Welcome to Orvian Bank Dashboard</h1>
                <p>You have successfully logged in.</p>
            </div>
        </div>
    );
}

export default App;
