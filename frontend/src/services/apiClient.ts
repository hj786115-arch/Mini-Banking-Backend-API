import {
    getAccessToken,
    clearAccessToken,
} from './tokenManager';

import { refreshAccessToken } from './authService';

const API_URL = import.meta.env.VITE_API_URL;

// Session expire hone par consistent error dene ke liye
export class SessionExpiredError extends Error {
    constructor() {
        super('Your session has expired. Please log in again.');
        this.name = 'SessionExpiredError';
    }
}

// ADDED: Session expire hone par App.tsx ko notify karna
function expireSession(): never {
    clearAccessToken();

    // App.tsx ko inform karna ke session expire ho gaya hai
    window.dispatchEvent(new Event('auth:session-expired'));

    throw new SessionExpiredError();
}

// Protected API request
export async function authorizedFetch(
    endpoint: string,
    options: RequestInit = {}
): Promise<Response> {

    if (!API_URL) {
        throw new Error('API URL is missing in .env');
    }

    // API URL ke end aur endpoint ke start par extra slash remove karna
    const requestUrl =
        `${API_URL.replace(/\/+$/, '')}/${endpoint.replace(/^\/+/, '')}`;

    // Memory se access token lena
    let token = getAccessToken();

    // Track karna ke request se pehle refresh already hua tha ya nahi
    let tokenWasRefreshed = false;

    // Agar memory mein token nahi hai to refresh cookie se naya token lena
    if (!token) {
        try {
            token = await refreshAccessToken();
            tokenWasRefreshed = true;
        } catch {
            expireSession(); // CHANGED
        }
    }

    // Har request mein Authorization header attach karna
    const sendRequest = (accessToken: string): Promise<Response> => {
        const headers = new Headers(options.headers);

        headers.set('Authorization', `Bearer ${accessToken}`);

        return fetch(requestUrl, {
            ...options,
            headers,
        });
    };

    // Pehli API request
    let response = await sendRequest(token);

    // Agar response 401 nahi hai to wahi return kar do
    if (response.status !== 401) {
        return response;
    }

    // Agar initial request se pehle hi refresh ho chuka tha,
    // to dobara refresh karne ke bajaye session expired samjho.
    if (tokenWasRefreshed) {
        expireSession(); // CHANGED
    }

    // Access token expire hone par ek baar refresh try karna
    let newToken: string;

    try {
        newToken = await refreshAccessToken();
    } catch {
        expireSession(); // CHANGED
    }

    // Naye access token ke saath request dobara bhejna
    response = await sendRequest(newToken);

    // Retry ke baad bhi 401 aaye to session invalid hai
    if (response.status === 401) {
        expireSession(); // CHANGED
    }

    return response;
}
