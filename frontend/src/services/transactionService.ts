import type {
    InternalTransferRequest,
    TransactionResponse,
} from '../types/transaction';
import { authorizedFetch } from './apiClient';

export class TransactionRequestError extends Error {
    readonly status: number;

    constructor(message: string, status: number) {
        super(message);
        this.name = 'TransactionRequestError';
        this.status = status;
    }
}

async function handleTransactionResponse<T>(
    response: Response,
): Promise<T> {
    const data: unknown = await response.json();

    if (!response.ok) {
        const detail =
            typeof data === 'object' &&
            data !== null &&
            'detail' in data &&
            typeof data.detail === 'string'
                ? data.detail
                : 'Unable to process the transaction';
        throw new TransactionRequestError(detail, response.status);
    }

    return data as T;
}

export async function getTransactions(
    isAdmin: boolean,
    limit = 20,
    offset = 0,
): Promise<TransactionResponse[]> {
    const endpoint = isAdmin
        ? `/transactions/all?limit=${limit}&offset=${offset}`
        : `/transactions/me?limit=${limit}&offset=${offset}`;
    const response = await authorizedFetch(endpoint, { method: 'GET' });
    return handleTransactionResponse<TransactionResponse[]>(response);
}

export async function getTransactionDetails(
    transactionId: number,
): Promise<TransactionResponse> {
    const response = await authorizedFetch(
        `/transactions/${encodeURIComponent(String(transactionId))}`,
        { method: 'GET' },
    );
    return handleTransactionResponse<TransactionResponse>(response);
}

export async function createInternalTransfer(
    request: InternalTransferRequest,
    idempotencyKey: string,
): Promise<TransactionResponse> {
    const response = await authorizedFetch('/transactions/transfer', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Idempotency-Key': idempotencyKey,
        },
        body: JSON.stringify(request),
    });

    return handleTransactionResponse<TransactionResponse>(response);
}

export async function reverseTransaction(
    transactionId: number,
): Promise<TransactionResponse> {
    const response = await authorizedFetch(
        `/transactions/${encodeURIComponent(String(transactionId))}/reverse`,
        { method: 'POST' },
    );
    return handleTransactionResponse<TransactionResponse>(response);
}
