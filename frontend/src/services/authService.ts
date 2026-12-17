
import type {
    UserRegisterRequest,
    OTPVerifyRequest,
    ApiMessageResponse,
    TokenResponse,
} from '../types/auth';

import {
    setAccessToken,
    clearAccessToken,
} from './tokenManager';
import { authorizedFetch } from './apiClient';


const API_URL = import.meta.env.VITE_API_URL;

export class AuthRequestError extends Error {
    readonly status: number;

    constructor(message: string, status: number) {
        super(message);
        this.name = 'AuthRequestError';
        this.status = status;
    }
}


// Reusable response handler
async function handleResponse<T>(response: Response): Promise<T> {
    const data = await response.json();

    if (!response.ok) {
        throw new AuthRequestError(
            data.detail || data.message || 'Something went wrong',
            response.status,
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


// LOGIN API
export async function loginUser(
    email: string,
    password: string
): Promise<TokenResponse> {
    if (!API_URL) {
        throw new Error('API URL is missing in .env');
    }

    const formData = new URLSearchParams();

    formData.append('username', email);
    formData.append('password', password);

    const response = await fetch(`${API_URL}/auth/login`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: formData.toString(),
        credentials: 'include',
    });

    const tokens = await handleResponse<TokenResponse>(response);

    setAccessToken(tokens.access_token);

    return tokens;
}


// REFRESH API
// Multiple simultaneous requests ko combine karna
let refreshPromise: Promise<string> | null = null;


export function refreshAccessToken(): Promise<string> {
    if (!API_URL) {
        return Promise.reject(
            new Error('API URL is missing in .env')
        );
    }

    if (refreshPromise) {
        return refreshPromise;
    }

    const request = (async (): Promise<string> => {
        const response = await fetch(`${API_URL}/auth/refresh`, {
            method: 'POST',
            credentials: 'include',
        });

        const tokens = await handleResponse<TokenResponse>(response);

        setAccessToken(tokens.access_token);

        return tokens.access_token;
    })();

    refreshPromise = request;

    return request.finally(() => {
        if (refreshPromise === request) {
            refreshPromise = null;
        }
    });
}


// LOGOUT API
export async function logoutUser(): Promise<ApiMessageResponse> {
    if (!API_URL) {
        clearAccessToken();

        throw new Error('API URL is missing in .env');
    }

    try {
        const response = await fetch(`${API_URL}/auth/logout`, {
            method: 'POST',
            credentials: 'include',
        });

        return await handleResponse<ApiMessageResponse>(response);

    } finally {
        clearAccessToken();
    }
}


// Forgot Password API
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


// Reset Password API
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

// ==========================================================
// PROFILE UPDATE
// ==========================================================
export async function updateName(newName: string): Promise<void> {
    const response = await authorizedFetch('/auth/me/name', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ new_name: newName }),
    });

    if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || 'Unable to update name');
    }
}

export async function updateEmail(newEmail: string): Promise<void> {
    const response = await authorizedFetch('/auth/me/email', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ new_email: newEmail }),
    });

    if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || 'Unable to update email');
    }
}

export async function updatePassword(
    currentPassword: string,
    newPassword: string,
): Promise<void> {
    const response = await authorizedFetch('/auth/me/password', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            current_password: currentPassword,
            new_password: newPassword,
        }),
    });

    if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || 'Unable to update password');
    }
}
