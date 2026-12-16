
import { useState, useEffect } from 'react';
import { verifyOTP, resendOTP } from '../services/authService';

interface VerifyOTPProps {
    email: string;
    onVerified: () => void;
}

function VerifyOTP({ email, onVerified }: VerifyOTPProps) {
    const [otpCode, setOtpCode] = useState('');
    const [loading, setLoading] = useState(false);
    const [resending, setResending] = useState(false);
    const [countdown, setCountdown] = useState(60);
    const [error, setError] = useState('');
    const [success, setSuccess] = useState('');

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
        <div className="auth-container">
            <div className="auth-card">
                <h1>Verify Your Email</h1>

                <p>
                    Enter the 6-digit OTP sent to:
                    <strong> {email}</strong>
                </p>

                <form onSubmit={handleVerify}>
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
                        inputMode="numeric"
                    />

                    {error && (
                        <p className="auth-error">{error}</p>
                    )}

                    {success && (
                        <p className="auth-success">{success}</p>
                    )}

                    <button
                        type="submit"
                        disabled={loading || otpCode.length !== 6}
                    >
                        {loading ? 'Verifying...' : 'Verify OTP'}
                    </button>
                </form>

                <div className="resend-section">
                    <p>Didn't receive the OTP?</p>

                    <button
                        type="button"
                        onClick={handleResendOTP}
                        disabled={resending || countdown > 0}
                    >
                        {resending
                            ? 'Sending OTP...'
                            : countdown > 0
                                ? `Resend OTP in ${countdown}s`
                                : 'Resend OTP'}
                    </button>
                </div>
            </div>
        </div>
    );
}

export default VerifyOTP;
