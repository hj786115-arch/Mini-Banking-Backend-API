import type {
    AccountCreateRequest,
    AccountResponse,
} from '../types/account';

import { authorizedFetch } from './apiClient';


// API response handle karna
async function handleResponse<T>(
    response: Response
): Promise<T> {
    let data: unknown = null;

    const contentType = response.headers.get('content-type');

    if (contentType?.includes('application/json')) {
        try {
            data = await response.json();
        } catch {
            data = null;
        }
    } else {
        data = await response.text();
    }

    if (!response.ok) {
        let message = 'Something went wrong';

        if (typeof data === 'object' && data !== null) {
            const errorData = data as {
                detail?: unknown;
                message?: unknown;
            };

            if (typeof errorData.detail === 'string') {
                message = errorData.detail;
            } else if (typeof errorData.message === 'string') {
                message = errorData.message;
            }
        } else if (typeof data === 'string' && data) {
            message = data;
        }

        throw new Error(message);
    }

    return data as T;
}


// CREATE ACCOUNT
export async function createAccount(
    accountData: AccountCreateRequest = {}
): Promise<AccountResponse> {
    const response = await authorizedFetch('/accounts/create', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(accountData),
    });

    return handleResponse<AccountResponse>(response);
}


// GET MY ACCOUNTS
export async function getMyAccounts(): Promise<AccountResponse[]> {
    const response = await authorizedFetch('/accounts/me', {
        method: 'GET',
    });

    return handleResponse<AccountResponse[]>(response);
}


// GET ALL ACCOUNTS
export async function getAllAccounts(): Promise<AccountResponse[]> {
    const response = await authorizedFetch('/accounts/all', {
        method: 'GET',
    });

    return handleResponse<AccountResponse[]>(response);
}

export async function updateAccountStatus(
    accountId: number,
    isFrozen: boolean,
): Promise<AccountResponse> {
    const response = await authorizedFetch(
        `/accounts/${encodeURIComponent(String(accountId))}/status`,
        {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ is_frozen: isFrozen }),
        },
    );
    return handleResponse<AccountResponse>(response);
}


// GET ACCOUNT BY ID
export async function getAccountById(
    accountId: number | string
): Promise<AccountResponse> {
    const response = await authorizedFetch(
        `/accounts/${encodeURIComponent(String(accountId))}`,
        {
            method: 'GET',
        }
    );

    return handleResponse<AccountResponse>(response);
}
