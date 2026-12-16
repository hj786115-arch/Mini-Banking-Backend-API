
import type {
    UserRegisterRequest,
    OTPVerifyRequest,
    ApiMessageResponse,
    TokenResponse,
} from '../types/auth';

const API_URL = import.meta.env.VITE_API_URL;

// Reusable response handler
async function handleResponse<T>(response: Response): Promise<T> {
    const data = await response.json();

    if (!response.ok) {
        throw new Error(
            data.detail || data.message || 'Something went wrong'
        );
    }

    return data as T;
}

// Signup API
export async function registerUser(
    userData: UserRegisterRequest
): Promise<ApiMessageResponse> {
    if (!API_URL) {
        throw new Error('API URL is missing in .env');
    }

    const response = await fetch(`${API_URL}/auth/register`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(userData),
    });

    return handleResponse<ApiMessageResponse>(response);
}

// OTP verification API
export async function verifyOTP(
    otpData: OTPVerifyRequest
): Promise<ApiMessageResponse> {
    if (!API_URL) {
        throw new Error('API URL is missing in .env');
    }

    const response = await fetch(`${API_URL}/auth/verify-otp`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(otpData),
    });

    return handleResponse<ApiMessageResponse>(response);
}

// Resend OTP API
export async function resendOTP(
    email: string
): Promise<ApiMessageResponse> {
    if (!API_URL) {
        throw new Error('API URL is missing in .env');
    }

    const response = await fetch(`${API_URL}/auth/resend-otp`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ email }),
    });

    return handleResponse<ApiMessageResponse>(response);
}

// Login API
export async function loginUser(
    email: string,
    password: string
): Promise<TokenResponse> {
    if (!API_URL) {
        throw new Error('API URL is missing in .env');
    }

    const formData = new URLSearchParams();

    // Backend OAuth2PasswordRequestForm email ko username ke naam se leta hai
    formData.append('username', email);
    formData.append('password', password);

    const response = await fetch(`${API_URL}/auth/login`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: formData.toString(),
    });

    return handleResponse<TokenResponse>(response);
}

// ADDED: Forgot Password API
export async function forgotPassword(
    email: string
): Promise<ApiMessageResponse> {
    if (!API_URL) {
        throw new Error('API URL is missing in .env');
    }

    const response = await fetch(`${API_URL}/auth/forgot-password`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ email }),
    });

    return handleResponse<ApiMessageResponse>(response);
}

// ADDED: Reset Password API
export async function resetPassword(
    email: string,
    otp_code: string,
    new_password: string
): Promise<ApiMessageResponse> {
    if (!API_URL) {
        throw new Error('API URL is missing in .env');
    }

    const response = await fetch(`${API_URL}/auth/reset-password`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            email,
            otp_code,
            new_password,
        }),
    });

    return handleResponse<ApiMessageResponse>(response);
}
