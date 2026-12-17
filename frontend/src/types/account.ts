// Allowed account types from backend
export type AccountType = 'savings' | 'current';

// Request body for creating an account
export interface AccountCreateRequest {
    account_type?: AccountType;
}

// Account data returned by backend
export interface AccountResponse {
    id: number;
    account_number: string;
    balance: string;
    account_type: string;
    is_frozen: boolean;
    user_id: number;
    tenant_id: number;
    branch_id: number | null;
}
