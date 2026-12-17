import { useCallback, useEffect, useRef, useState } from 'react';

import type { AccountResponse, AccountType } from '../types/account';
import type { AuthenticatedUser } from '../types/auth';
import type {
    InternalTransferRequest,
    TransactionResponse,
} from '../types/transaction';
import AdminManagement from '../components/AdminManagement';
import {
    createAccount,
    getAccountById,
    getAllAccounts,
    getMyAccounts,
    updateAccountStatus,
} from '../services/accountService';
import {
    createInternalTransfer,
    getTransactionDetails,
    getTransactions,
    reverseTransaction,
    TransactionRequestError,
} from '../services/transactionService';
import './Dashboard.css';

const TRANSACTION_PAGE_SIZE = 20;

interface DashboardProps {
    currentUser: AuthenticatedUser;
    logoutError: string;
    onLogout: () => Promise<void>;
}

function formatBalance(balance: string): string {
    const value = Number(balance);
    if (!Number.isFinite(value)) {
        return 'PKR unavailable';
    }

    return new Intl.NumberFormat('en-PK', {
        style: 'currency',
        currency: 'PKR',
        maximumFractionDigits: 2,
    }).format(value);
}

function Dashboard({
    currentUser,
    logoutError,
    onLogout,
}: DashboardProps) {
    const [accounts, setAccounts] = useState<AccountResponse[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [loadError, setLoadError] = useState('');
    const [isLoggingOut, setIsLoggingOut] = useState(false);
    const [transactions, setTransactions] = useState<TransactionResponse[]>([]);
    const [transactionPage, setTransactionPage] = useState(0);
    const [hasMoreTransactions, setHasMoreTransactions] = useState(false);
    const [transactionError, setTransactionError] = useState('');
    const [isLoadingTransactions, setIsLoadingTransactions] = useState(true);
    const [sourceAccountId, setSourceAccountId] = useState('');
    const [recipientAccountNumber, setRecipientAccountNumber] = useState('');
    const [transferAmount, setTransferAmount] = useState('');
    const [isTransferring, setIsTransferring] = useState(false);
    const [transferMessage, setTransferMessage] = useState('');
    const [transferError, setTransferError] = useState('');
    const [selectedTransaction, setSelectedTransaction] =
        useState<TransactionResponse | null>(null);
    const [isLoadingDetails, setIsLoadingDetails] = useState(false);
    const [detailsError, setDetailsError] = useState('');
    const [updatingAccountId, setUpdatingAccountId] = useState<number | null>(null);
    const [accountActionError, setAccountActionError] = useState('');
    const [accountActionNotice, setAccountActionNotice] = useState('');
    const [adminAuditRefreshKey, setAdminAuditRefreshKey] = useState(0);
    const [newAccountType, setNewAccountType] = useState<AccountType>('savings');
    const [isCreatingAccount, setIsCreatingAccount] = useState(false);
    const [accountCreateError, setAccountCreateError] = useState('');
    const [accountCreateNotice, setAccountCreateNotice] = useState('');
    const [selectedAccount, setSelectedAccount] = useState<AccountResponse | null>(null);
    const [isLoadingAccountDetails, setIsLoadingAccountDetails] = useState(false);
    const [accountDetailsError, setAccountDetailsError] = useState('');
    const [isReversing, setIsReversing] = useState(false);
    const [reversalError, setReversalError] = useState('');
    const [reversalNotice, setReversalNotice] = useState('');
    const transferAttempt = useRef<{
        fingerprint: string;
        key: string;
    } | null>(null);

    const loadAccounts = useCallback(async () => {
        setIsLoading(true);
        setLoadError('');
        try {
            const result = currentUser.role === 'admin'
                ? await getAllAccounts()
                : await getMyAccounts();
            setAccounts(result);
        } catch (error) {
            setLoadError(
                error instanceof Error
                    ? error.message
                    : 'Unable to load accounts'
            );
        } finally {
            setIsLoading(false);
        }
    }, [currentUser.role]);

    const loadTransactions = useCallback(async (page = 0) => {
        setIsLoadingTransactions(true);
        setTransactionError('');
        try {
            const result = await getTransactions(
                currentUser.role === 'admin',
                TRANSACTION_PAGE_SIZE,
                page * TRANSACTION_PAGE_SIZE,
            );
            setTransactions(result);
            setTransactionPage(page);
            setHasMoreTransactions(result.length === TRANSACTION_PAGE_SIZE);
        } catch (error) {
            setTransactionError(
                error instanceof Error
                    ? error.message
                    : 'Unable to load transactions'
            );
        } finally {
            setIsLoadingTransactions(false);
        }
    }, [currentUser.role]);

    useEffect(() => {
        void loadAccounts();
        void loadTransactions(0);
    }, [loadAccounts, loadTransactions]);

    function getIdempotencyKey(request: InternalTransferRequest): string {
        const fingerprint = [
            request.from_account_id,
            request.to_account_number,
            request.amount,
        ].join('|');
        if (transferAttempt.current?.fingerprint === fingerprint) {
            return transferAttempt.current.key;
        }

        const key = crypto.randomUUID();
        transferAttempt.current = { fingerprint, key };
        return key;
    }

    async function handleTransfer(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();
        setTransferMessage('');
        setTransferError('');

        const request: InternalTransferRequest = {
            from_account_id: Number(sourceAccountId),
            to_account_number: recipientAccountNumber.replace(/\s/g, ''),
            amount: transferAmount,
        };
        if (!request.from_account_id || !/^\d{12}$/.test(request.to_account_number)) {
            setTransferError('Select a source account and enter a valid 12-digit recipient account number.');
            return;
        }

        setIsTransferring(true);
        try {
            const transaction = await createInternalTransfer(
                request,
                getIdempotencyKey(request),
            );
            transferAttempt.current = null;
            setTransferMessage(
                `Transfer completed. Reference: ${transaction.id}`
            );
            setRecipientAccountNumber('');
            setTransferAmount('');
            await Promise.all([loadAccounts(), loadTransactions(0)]);
        } catch (error) {
            if (
                error instanceof TransactionRequestError &&
                error.status >= 400 &&
                error.status < 500
            ) {
                transferAttempt.current = null;
            }
            setTransferError(
                error instanceof Error
                    ? error.message
                    : 'Unable to complete the transfer'
            );
        } finally {
            setIsTransferring(false);
        }
    }

    async function handleViewTransaction(transactionId: number) {
        setSelectedAccount(null);
        setAccountDetailsError('');
        setSelectedTransaction(null);
        setDetailsError('');
        setReversalError('');
        setReversalNotice('');
        setIsLoadingDetails(true);
        try {
            setSelectedTransaction(await getTransactionDetails(transactionId));
        } catch (error) {
            setDetailsError(
                error instanceof Error
                    ? error.message
                    : 'Unable to load transaction details'
            );
        } finally {
            setIsLoadingDetails(false);
        }
    }

    async function handleReverseTransaction() {
        if (
            selectedTransaction === null ||
            selectedTransaction.transaction_type !== 'transfer' ||
            selectedTransaction.status !== 'success'
        ) {
            return;
        }

        const confirmed = window.confirm(
            `Reverse transfer ${selectedTransaction.id} for ${formatBalance(selectedTransaction.amount)}? This creates a compensating transaction.`,
        );
        if (!confirmed) {
            return;
        }

        setIsReversing(true);
        setReversalError('');
        setReversalNotice('');
        try {
            const reversal = await reverseTransaction(selectedTransaction.id);
            setSelectedTransaction((current) =>
                current === null ? current : { ...current, status: 'reversed' }
            );
            setReversalNotice(`Reversal completed. Reference: ${reversal.id}`);
            await Promise.all([loadAccounts(), loadTransactions(0)]);
        } catch (error) {
            setReversalError(
                error instanceof Error
                    ? error.message
                    : 'Unable to reverse this transfer'
            );
        } finally {
            setIsReversing(false);
        }
    }

    async function handleAccountFreezeToggle(account: AccountResponse) {
        const nextFrozenState = !account.is_frozen;
        setUpdatingAccountId(account.id);
        setAccountActionError('');
        setAccountActionNotice('');
        try {
            const updatedAccount = await updateAccountStatus(
                account.id,
                nextFrozenState,
            );
            setAccounts((previous) =>
                previous.map((item) =>
                    item.id === updatedAccount.id ? updatedAccount : item
                )
            );
            setAccountActionNotice(
                `Account ending ${account.account_number.slice(-4)} ${
                    nextFrozenState ? 'frozen' : 'unfrozen'
                }.`
            );
            setAdminAuditRefreshKey((key) => key + 1);
        } catch (error) {
            setAccountActionError(
                error instanceof Error
                    ? error.message
                    : 'Unable to update account status'
            );
        } finally {
            setUpdatingAccountId(null);
        }
    }

    async function handleCreateAccount(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();
        setIsCreatingAccount(true);
        setAccountCreateError('');
        setAccountCreateNotice('');
        try {
            const account = await createAccount({
                account_type: newAccountType,
            });
            setAccounts((previous) => [account, ...previous]);
            setAccountCreateNotice('Your new account is ready.');
        } catch (error) {
            setAccountCreateError(
                error instanceof Error
                    ? error.message
                    : 'Unable to create account'
            );
        } finally {
            setIsCreatingAccount(false);
        }
    }

    async function handleViewAccount(accountId: number) {
        setSelectedTransaction(null);
        setDetailsError('');
        setSelectedAccount(null);
        setAccountDetailsError('');
        setIsLoadingAccountDetails(true);
        try {
            setSelectedAccount(await getAccountById(accountId));
        } catch (error) {
            setAccountDetailsError(
                error instanceof Error
                    ? error.message
                    : 'Unable to load account details'
            );
        } finally {
            setIsLoadingAccountDetails(false);
        }
    }

    async function handleLogout() {
        setIsLoggingOut(true);
        try {
            await onLogout();
        } finally {
            setIsLoggingOut(false);
        }
    }

    const totalBalance = accounts.reduce(
        (total, account) => total + Number(account.balance),
        0,
    );
    const frozenAccounts = accounts.filter(
        (account) => account.is_frozen,
    ).length;
    const isAdmin = currentUser.role === 'admin';

    return (
        <div className="bank-dashboard">
            <header className="dashboard-header">
                <a className="dashboard-brand" href="/" aria-label="Orvian Bank home">
                    <span className="dashboard-brand-icon">O</span>
                    <span>ORVIAN BANK</span>
                </a>
                <div className="dashboard-user">
                    <div className="dashboard-user-copy">
                        <strong>{currentUser.name}</strong>
                        <span>{isAdmin ? 'Tenant administrator' : 'Personal banking'}</span>
                    </div>
                    <button
                        type="button"
                        className="dashboard-logout"
                        onClick={handleLogout}
                        disabled={isLoggingOut}
                    >
                        {isLoggingOut ? 'Signing out...' : 'Sign out'}
                    </button>
                </div>
            </header>

            <main className="dashboard-main">
                <section className="dashboard-welcome">
                    <div>
                        <p className="dashboard-eyebrow">
                            {isAdmin ? 'ADMIN OVERVIEW' : 'YOUR BANKING'}
                        </p>
                        <h1>{isAdmin ? 'Tenant accounts' : `Welcome, ${currentUser.name}`}</h1>
                        <p>
                            {isAdmin
                                ? 'Review account balances and account status across your tenant.'
                                : 'A clear view of your accounts and balances.'}
                        </p>
                    </div>
                    <button
                        type="button"
                        className="dashboard-refresh"
                        onClick={() => {
                            void loadAccounts();
                            void loadTransactions(transactionPage);
                        }}
                        disabled={isLoading}
                    >
                        Refresh
                    </button>
                </section>

                {logoutError && (
                    <p className="dashboard-alert" role="alert">{logoutError}</p>
                )}
                {loadError && (
                    <p className="dashboard-alert" role="alert">{loadError}</p>
                )}
                {accountActionError && (
                    <p className="dashboard-alert" role="alert">{accountActionError}</p>
                )}
                {accountActionNotice && (
                    <p className="dashboard-success" role="status">{accountActionNotice}</p>
                )}

                <section className="dashboard-summary" aria-label="Account summary">
                    <article className="dashboard-summary-card dashboard-balance-card">
                        <span>{isAdmin ? 'TENANT ACCOUNT BALANCE' : 'TOTAL BALANCE'}</span>
                        <strong>{formatBalance(totalBalance.toFixed(2))}</strong>
                        <small>Across {accounts.length} {accounts.length === 1 ? 'account' : 'accounts'}</small>
                    </article>
                    <article className="dashboard-summary-card">
                        <span>{isAdmin ? 'TENANT ACCOUNTS' : 'YOUR ACCOUNTS'}</span>
                        <strong>{isLoading ? '—' : accounts.length}</strong>
                        <small>{isAdmin ? 'Across all tenant branches' : 'Linked to your profile'}</small>
                    </article>
                    <article className="dashboard-summary-card">
                        <span>FROZEN ACCOUNTS</span>
                        <strong>{isLoading ? '—' : frozenAccounts}</strong>
                        <small>{isAdmin ? 'Accounts requiring review' : 'Contact support if you need help'}</small>
                    </article>
                </section>

                <section className="dashboard-profile" aria-labelledby="profile-title">
                    <div className="dashboard-section-heading">
                        <div>
                            <h2 id="profile-title">Your profile</h2>
                            <p>Account identity and access details.</p>
                        </div>
                    </div>
                    <dl className="dashboard-profile-details">
                        <div><dt>Name</dt><dd>{currentUser.name}</dd></div>
                        <div><dt>Email</dt><dd>{currentUser.email}</dd></div>
                        <div><dt>Access</dt><dd>{isAdmin ? 'Tenant administrator' : 'Personal banking'}</dd></div>
                        <div><dt>Tenant</dt><dd>{currentUser.tenant_id ?? 'Not assigned'}</dd></div>
                        <div><dt>Branch</dt><dd>{currentUser.branch_id ?? 'Not assigned'}</dd></div>
                    </dl>
                </section>

                {!isAdmin && (
                    <section className="dashboard-transfer">
                        <div className="dashboard-section-heading">
                            <div>
                                <h2>Internal transfer</h2>
                                <p>Transfer to another ORVIAN account in your tenant. No transfer fee.</p>
                            </div>
                        </div>
                        {transferMessage && (
                            <p className="dashboard-success" role="status">{transferMessage}</p>
                        )}
                        {transferError && (
                            <p className="dashboard-alert" role="alert">{transferError}</p>
                        )}
                        <form className="dashboard-transfer-form" onSubmit={handleTransfer}>
                            <label>
                                From account
                                <select
                                    value={sourceAccountId}
                                    onChange={(event) => setSourceAccountId(event.target.value)}
                                    required
                                    disabled={isTransferring || isLoading}
                                >
                                    <option value="">Select an account</option>
                                    {accounts
                                        .filter((account) => !account.is_frozen)
                                        .map((account) => (
                                            <option key={account.id} value={account.id}>
                                                {account.account_type} •••• {account.account_number.slice(-4)} — {formatBalance(account.balance)}
                                            </option>
                                        ))}
                                </select>
                            </label>
                            <label>
                                Recipient account number
                                <input
                                    type="text"
                                    inputMode="numeric"
                                    autoComplete="off"
                                    maxLength={14}
                                    placeholder="12-digit account number"
                                    value={recipientAccountNumber}
                                    onChange={(event) =>
                                        setRecipientAccountNumber(
                                            event.target.value.replace(/[^\d ]/g, ''),
                                        )
                                    }
                                    required
                                    disabled={isTransferring}
                                />
                            </label>
                            <label>
                                Amount (PKR)
                                <input
                                    type="number"
                                    min="0.01"
                                    max="500000.00"
                                    step="0.01"
                                    placeholder="0.00"
                                    value={transferAmount}
                                    onChange={(event) => setTransferAmount(event.target.value)}
                                    required
                                    disabled={isTransferring}
                                />
                            </label>
                            <button
                                type="submit"
                                disabled={
                                    isTransferring ||
                                    isLoading ||
                                    accounts.every((account) => account.is_frozen)
                                }
                            >
                                {isTransferring ? 'Processing transfer...' : 'Send transfer'}
                            </button>
                        </form>
                        <p className="dashboard-transfer-note">
                            No transfer fee. Limits: PKR 500,000 per transfer, PKR 500,000 total and 20 successful transfers per day. Available balance is checked by the bank.
                        </p>
                    </section>
                )}

                <section className="dashboard-transactions">
                    <div className="dashboard-section-heading">
                        <div>
                            <h2>{isAdmin ? 'Tenant transactions' : 'Recent transactions'}</h2>
                            <p>{isAdmin ? 'Latest activity across your tenant.' : 'Latest activity involving your accounts.'}</p>
                        </div>
                    </div>
                    {transactionError && (
                        <p className="dashboard-alert" role="alert">{transactionError}</p>
                    )}
                    {isLoadingTransactions ? (
                        <p className="dashboard-empty">Loading transactions...</p>
                    ) : transactionError ? (
                        <p className="dashboard-empty">Transactions could not be loaded. Refresh to try again.</p>
                    ) : transactions.length === 0 ? (
                        <p className="dashboard-empty">No transactions yet.</p>
                    ) : (
                        <div className="dashboard-transaction-list">
                            {transactions.map((transaction) => (
                                <article className="dashboard-transaction-row" key={transaction.id}>
                                    <div className="dashboard-transaction-icon">
                                        {transaction.transaction_type === 'reversal' ? '↶' : '↗'}
                                    </div>
                                    <div className="dashboard-transaction-copy">
                                        <strong>{transaction.transaction_type.replaceAll('_', ' ')}</strong>
                                        <span>
                                            {new Date(transaction.created_at).toLocaleString()} · Ref {transaction.id}
                                        </span>
                                    </div>
                                    <span className={`dashboard-transaction-status status-${transaction.status}`}>
                                        {transaction.status}
                                    </span>
                                    <strong className="dashboard-transaction-amount">
                                        {formatBalance(transaction.amount)}
                                    </strong>
                                    <button
                                        type="button"
                                        className="dashboard-detail-button"
                                        onClick={() => void handleViewTransaction(transaction.id)}
                                    >
                                        Details
                                    </button>
                                </article>
                            ))}
                        </div>
                    )}
                    {!isLoadingTransactions && !transactionError && (
                        <nav className="dashboard-pagination" aria-label="Transaction pages">
                            <button
                                type="button"
                                onClick={() => void loadTransactions(transactionPage - 1)}
                                disabled={transactionPage === 0}
                            >
                                Previous
                            </button>
                            <span>Page {transactionPage + 1}</span>
                            <button
                                type="button"
                                onClick={() => void loadTransactions(transactionPage + 1)}
                                disabled={!hasMoreTransactions}
                            >
                                Next
                            </button>
                        </nav>
                    )}
                </section>

                <section className="dashboard-accounts">
                    <div className="dashboard-section-heading">
                        <div>
                            <h2>{isAdmin ? 'Tenant accounts' : 'Your accounts'}</h2>
                            <p>
                                {isAdmin
                                    ? 'Account status and balances are limited to your tenant.'
                                    : 'Account balances and status, updated from your banking profile.'}
                            </p>
                        </div>
                        {!isAdmin && (
                            <form
                                className="dashboard-create-account"
                                onSubmit={handleCreateAccount}
                            >
                                <label>
                                    <span className="visually-hidden">New account type</span>
                                    <select
                                        value={newAccountType}
                                        onChange={(event) => {
                                            const value = event.target.value;
                                            if (value === 'savings' || value === 'current') {
                                                setNewAccountType(value);
                                            }
                                        }}
                                        disabled={isCreatingAccount}
                                    >
                                        <option value="savings">Savings</option>
                                        <option value="current">Current</option>
                                    </select>
                                </label>
                                <button type="submit" disabled={isCreatingAccount}>
                                    {isCreatingAccount ? 'Opening...' : 'Open account'}
                                </button>
                            </form>
                        )}
                    </div>

                    {accountCreateError && (
                        <p className="dashboard-alert" role="alert">{accountCreateError}</p>
                    )}
                    {accountCreateNotice && (
                        <p className="dashboard-success" role="status">{accountCreateNotice}</p>
                    )}

                    {isLoading ? (
                        <p className="dashboard-empty">Loading accounts...</p>
                    ) : loadError ? (
                        <p className="dashboard-empty">
                            Accounts could not be loaded. Refresh to try again.
                        </p>
                    ) : accounts.length === 0 ? (
                        <p className="dashboard-empty">
                            {isAdmin
                                ? 'No accounts are available in this tenant yet.'
                                : 'You do not have an account yet.'}
                        </p>
                    ) : (
                        <div className="dashboard-account-grid">
                            {accounts.map((account) => (
                                <article className="dashboard-account-card" key={account.id}>
                                    <div className="dashboard-account-top">
                                        <span className="dashboard-account-icon">O</span>
                                        <span className={`dashboard-status ${account.is_frozen ? 'is-frozen' : ''}`}>
                                            {account.is_frozen ? 'Frozen' : 'Active'}
                                        </span>
                                    </div>
                                    <p className="dashboard-account-type">
                                        {account.account_type} account
                                    </p>
                                    <strong className="dashboard-account-balance">
                                        {formatBalance(account.balance)}
                                    </strong>
                                    <div className="dashboard-account-details">
                                        <span>Account ending</span>
                                        <strong>•••• {account.account_number.slice(-4)}</strong>
                                    </div>
                                    <div className="dashboard-account-actions">
                                        <button
                                            type="button"
                                            className="dashboard-detail-button"
                                            onClick={() => void handleViewAccount(account.id)}
                                        >
                                            Account details
                                        </button>
                                    </div>
                                    {isAdmin && (
                                        <div className="dashboard-account-details">
                                            <span>Customer ID</span>
                                            <strong>{account.user_id}</strong>
                                        </div>
                                    )}
                                    {isAdmin && (
                                        <div className="dashboard-account-actions">
                                            <button
                                                type="button"
                                                className="dashboard-detail-button"
                                                onClick={() => void handleAccountFreezeToggle(account)}
                                                disabled={updatingAccountId !== null}
                                            >
                                                {updatingAccountId === account.id
                                                    ? 'Saving...'
                                                    : account.is_frozen
                                                        ? 'Unfreeze account'
                                                        : 'Freeze account'}
                                            </button>
                                        </div>
                                    )}
                                </article>
                            ))}
                        </div>
                    )}
                </section>
                {isAdmin && (
                    <AdminManagement
                        currentUserId={currentUser.id}
                        auditRefreshKey={adminAuditRefreshKey}
                    />
                )}
            </main>

            {(selectedAccount || isLoadingAccountDetails || accountDetailsError) && (
                <div
                    className="dashboard-modal-backdrop"
                    onMouseDown={(event) => {
                        if (event.target === event.currentTarget) {
                            setSelectedAccount(null);
                            setAccountDetailsError('');
                        }
                    }}
                >
                    <section
                        className="dashboard-detail-modal"
                        role="dialog"
                        aria-modal="true"
                        aria-labelledby="account-detail-title"
                    >
                        <div className="dashboard-detail-heading">
                            <h2 id="account-detail-title">Account details</h2>
                            <button
                                type="button"
                                className="dashboard-modal-close"
                                aria-label="Close account details"
                                onClick={() => {
                                    setSelectedAccount(null);
                                    setAccountDetailsError('');
                                }}
                            >
                                ×
                            </button>
                        </div>
                        {isLoadingAccountDetails ? (
                            <p className="dashboard-empty">Loading account...</p>
                        ) : accountDetailsError ? (
                            <p className="dashboard-alert" role="alert">{accountDetailsError}</p>
                        ) : selectedAccount ? (
                            <dl className="dashboard-detail-list">
                                <div><dt>Account number</dt><dd>{selectedAccount.account_number}</dd></div>
                                <div><dt>Account type</dt><dd>{selectedAccount.account_type}</dd></div>
                                <div><dt>Balance</dt><dd>{formatBalance(selectedAccount.balance)}</dd></div>
                                <div><dt>Status</dt><dd>{selectedAccount.is_frozen ? 'Frozen' : 'Active'}</dd></div>
                                <div><dt>Branch</dt><dd>{selectedAccount.branch_id ?? 'Not assigned'}</dd></div>
                                {isAdmin && (
                                    <div><dt>Customer ID</dt><dd>{selectedAccount.user_id}</dd></div>
                                )}
                            </dl>
                        ) : null}
                    </section>
                </div>
            )}

            {(selectedTransaction || isLoadingDetails || detailsError) && (
                <div
                    className="dashboard-modal-backdrop"
                    onMouseDown={(event) => {
                        if (event.target === event.currentTarget) {
                            setSelectedTransaction(null);
                            setDetailsError('');
                        }
                    }}
                >
                    <section
                        className="dashboard-detail-modal"
                        role="dialog"
                        aria-modal="true"
                        aria-labelledby="transaction-detail-title"
                    >
                        <div className="dashboard-detail-heading">
                            <h2 id="transaction-detail-title">Transaction details</h2>
                            <button
                                type="button"
                                className="dashboard-modal-close"
                                aria-label="Close transaction details"
                                onClick={() => {
                                    setSelectedTransaction(null);
                                    setDetailsError('');
                                }}
                            >
                                ×
                            </button>
                        </div>
                        {isLoadingDetails ? (
                            <p className="dashboard-empty">Loading transaction...</p>
                        ) : detailsError ? (
                            <p className="dashboard-alert" role="alert">{detailsError}</p>
                        ) : selectedTransaction ? (
                            <>
                                <dl className="dashboard-detail-list">
                                    <div><dt>Reference</dt><dd>{selectedTransaction.id}</dd></div>
                                    <div><dt>Type</dt><dd>{selectedTransaction.transaction_type.replaceAll('_', ' ')}</dd></div>
                                    <div><dt>Status</dt><dd>{selectedTransaction.status}</dd></div>
                                    <div><dt>Amount</dt><dd>{formatBalance(selectedTransaction.amount)}</dd></div>
                                    <div><dt>Fee</dt><dd>{formatBalance(selectedTransaction.fee)}</dd></div>
                                    <div><dt>Currency</dt><dd>{selectedTransaction.currency}</dd></div>
                                    <div><dt>Source account ID</dt><dd>{selectedTransaction.from_account_id ?? 'External / system'}</dd></div>
                                    <div><dt>Destination account ID</dt><dd>{selectedTransaction.to_account_id ?? 'External / system'}</dd></div>
                                    <div><dt>Payment channel</dt><dd>{selectedTransaction.payment_channel ?? 'Not specified'}</dd></div>
                                    {selectedTransaction.reversal_of_transaction_id !== null && (
                                        <div><dt>Reverses transaction</dt><dd>{selectedTransaction.reversal_of_transaction_id}</dd></div>
                                    )}
                                    <div><dt>Created</dt><dd>{new Date(selectedTransaction.created_at).toLocaleString()}</dd></div>
                                </dl>
                                {reversalError && (
                                    <p className="dashboard-alert" role="alert">{reversalError}</p>
                                )}
                                {reversalNotice && (
                                    <p className="dashboard-success" role="status">{reversalNotice}</p>
                                )}
                                {selectedTransaction.transaction_type === 'transfer' &&
                                    selectedTransaction.status === 'success' &&
                                    (isAdmin ||
                                        accounts.some(
                                            (account) =>
                                                account.id === selectedTransaction.from_account_id &&
                                                account.user_id === currentUser.id,
                                        )) && (
                                        <button
                                            type="button"
                                            className="dashboard-reverse-button"
                                            onClick={() => void handleReverseTransaction()}
                                            disabled={isReversing}
                                        >
                                            {isReversing ? 'Processing reversal...' : 'Reverse transfer'}
                                        </button>
                                    )}
                            </>
                        ) : null}
                    </section>
                </div>
            )}
        </div>
    );
}

export default Dashboard;
