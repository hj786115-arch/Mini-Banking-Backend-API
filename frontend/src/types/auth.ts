// Registration request
export interface UserRegisterRequest {
    name: string;
    email: string;
    password: string;
    branch_id: number;
}

// OTP verification request
export interface OTPVerifyRequest {
    email: string;
    otp_code: string;
}

// General API message response
export interface ApiMessageResponse {
    message: string;
    email_delivery_pending?: boolean;
}

// Authentication token response
export interface TokenResponse {
    access_token: string;
    token_type: string;
}

export interface AuthenticatedUser {
    id: number;
    name: string;
    email: string;
    role: 'user' | 'admin';
    tenant_id: number | null;
    branch_id: number | null;
}
