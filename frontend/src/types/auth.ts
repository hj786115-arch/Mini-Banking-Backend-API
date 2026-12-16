
// Signup request ka data
export interface UserRegisterRequest {
    name: string;
    email: string;
    password: string;
}

// OTP verification request ka data
export interface OTPVerifyRequest {
    email: string;
    otp_code: string;
}

// Backend ke simple message response ka format
export interface ApiMessageResponse {
    message: string;
}

// Login response - ADDED
export interface TokenResponse {
    access_token: string;
    refresh_token: string;
    token_type: string;
}
