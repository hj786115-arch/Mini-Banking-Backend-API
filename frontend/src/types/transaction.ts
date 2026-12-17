export interface TransactionResponse {
    id: number;
    from_account_id: number | null;
    to_account_id: number | null;
    amount: string;
    transaction_type: string;
    status: string;
    reversal_of_transaction_id: number | null;
    tenant_id: number;
    from_branch_id: number | null;
    to_branch_id: number | null;
    payment_channel: string | null;
    currency: string;
    external_reference: string | null;
    fee: string;
    exchange_rate: string | null;
    created_at: string;
}

export interface InternalTransferRequest {
    from_account_id: number;
    to_account_number: string;
    amount: string;
}
