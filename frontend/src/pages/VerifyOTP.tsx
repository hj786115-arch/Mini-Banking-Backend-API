
import { useState, useEffect } from 'react';
import { verifyOTP, resendOTP } from '../services/authService';
import AuthSplitLayout from '../components/AuthSplitLayout';

interface VerifyOTPProps {
    email: string;
    initialNotice: string;
    emailDeliveryPending: boolean;
    onVerified: () => void;
    onBackToSignIn: () => void;
}

function VerifyOTP({
    email,
    initialNotice,
    emailDeliveryPending: initialEmailDeliveryPending,
    onVerified,
    onBackToSignIn,
}: VerifyOTPProps) {
    const [otpCode, setOtpCode] = useState('');
    const [loading, setLoading] = useState(false);
    const [resending, setResending] = useState(false);
    const [countdown, setCountdown] = useState(60);
    const [error, setError] = useState('');
    const [success, setSuccess] = useState(initialNotice);
    const [emailDeliveryPending, setEmailDeliveryPending] = useState(
        initialEmailDeliveryPending
    );

    // 60-second countdown
    useEffect(() => {
        if (countdown <= 0) return;

        const timer = setTimeout(() => {
            setCountdown((previous) => previous - 1);
        }, 1000);

        return () => clearTimeout(timer);
    }, [countdown]);

    // OTP verification
    async function handleVerify(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();

        setError('');
        setSuccess('');
        setLoading(true);

        try {
            await verifyOTP({
                email,
                otp_code: otpCode,
            });

            onVerified();
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : 'OTP verification failed'
            );
        } finally {
            setLoading(false);
        }
    }

    // Resend OTP
    async function handleResendOTP() {
        setError('');
        setSuccess('');
        setResending(true);

        try {
            const response = await resendOTP(email);

            setSuccess(response.message);
            setEmailDeliveryPending(
                response.email_delivery_pending ?? false
            );
            setOtpCode('');
            setCountdown(60);
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : 'Unable to resend OTP'
            );
        } finally {
            setResending(false);
        }
    }

    return (
        <AuthSplitLayout
            brandEyebrow="ONE MORE STEP"
            brandTitle="Your security."
            brandHighlight=" Always."
            brandDescription="Verify your email address to activate your ORVIAN BANK account and keep your banking protected."
            formEyebrow="EMAIL VERIFICATION"
            formTitle="Verify your email"
            formDescription={
                emailDeliveryPending
                    ? 'Your account is created. Wait for the queued verification email before entering a code.'
                    : `Enter the 6-digit code sent to ${email}.`
            }
        >
            <form onSubmit={handleVerify}>
                <div className="orvian-field">
                    <label htmlFor="otp-code">6-digit verification code</label>
                    <input
                        id="otp-code"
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

                {error && <p className="orvian-error" role="alert">{error}</p>}
                {success && <p className="auth-success" role="status">{success}</p>}

                <button
                    className="orvian-submit-button"
                    type="submit"
                    disabled={loading || otpCode.length !== 6}
                >
                    {loading ? 'Verifying...' : 'Verify email'}
                    {!loading && <span>→</span>}
                </button>
            </form>

            <div className="orvian-signup-option">
                <span>Didn't receive the code?</span>
                <button
                    className="orvian-text-link"
                    type="button"
                    onClick={handleResendOTP}
                    disabled={resending || countdown > 0}
                >
                    {resending
                        ? 'Sending...'
                        : countdown > 0
                            ? `Resend in ${countdown}s`
                            : 'Resend code'}
                </button>
            </div>

            <div className="orvian-signup-option verify-back-to-sign-in">
                <button
                    className="orvian-text-link"
                    type="button"
                    onClick={onBackToSignIn}
                >
                    ← Back to Sign In
                </button>
            </div>
        </AuthSplitLayout>
    );
}

export default VerifyOTP;
