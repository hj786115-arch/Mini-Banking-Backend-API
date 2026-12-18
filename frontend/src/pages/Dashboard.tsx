import { useCallback, useEffect, useRef, useState } from 'react';

import type { AccountResponse, AccountType } from '../types/account';
import type { AuthenticatedUser } from '../types/auth';
import type { BranchResponse } from '../types/branch';
import type {
    InternalTransferRequest,
    TransactionResponse,
} from '../types/transaction';
import AdminManagement from '../components/AdminManagement';
import SettingsMenu from './SettingMenu';//ignore
import {
    createAccount,
    getAccountById,
    getAllAccounts,
    getMyAccounts,
    updateAccountStatus,
} from '../services/accountService';
import { getBranches } from '../services/branchService';
import {
    createInternalTransfer,
    getTransactionDetails,
    getTransactions,
    reverseTransaction,
    TransactionRequestError,
} from '../services/transactionService';
import ProfilePage from './ProfilePage';
import SecurityPage from './SecurityPage';
import './Dashboard.css';

const TRANSACTION_PAGE_SIZE = 20;

type DashboardTab =
    | 'dashboard'
    | 'accounts'
    | 'transfer'
    | 'transactions'
    | 'tenant-management'
    | 'profile'
    | 'security';

type TransactionFilter = 'all' | 'transfer' | 'deposit' | 'reversal';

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

function formatTransactionAmount(amount: string, isOutgoing: boolean): string {
    const value = Number(amount);
    const formattedAmount = Number.isFinite(value)
        ? new Intl.NumberFormat('en-PK', {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
        }).format(Math.abs(value))
        : 'unavailable';

    return `${isOutgoing ? '-' : '+'} Rs ${formattedAmount}`;
}

function formatTransactionReference(id: number): string {
    return `REF-${String(id).padStart(4, '0')}`;
}

function resolveBranchName(
    branchId: number | null,
    branches: BranchResponse[],
): string {
    if (branchId === null || branchId === undefined) {
        return 'Not assigned';
    }
    return (
        branches.find((branch) => branch.id === branchId)?.name ??
        `Branch ${branchId}`
    );
}

function Dashboard({
    currentUser,
    logoutError,
    onLogout,
}: DashboardProps) {
    const [activeTab, setActiveTab] = useState<DashboardTab>('dashboard');
    const [isSettingsOpen, setIsSettingsOpen] = useState(false);
    const [displayName, setDisplayName] = useState(currentUser.name);
    const [displayEmail, setDisplayEmail] = useState(currentUser.email);
    const settingsTriggerRef = useRef<HTMLAnchorElement>(null);
    const [accounts, setAccounts] = useState<AccountResponse[]>([]);
    const [myAccounts, setMyAccounts] = useState<AccountResponse[]>([]);
    const [branches, setBranches] = useState<BranchResponse[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [loadError, setLoadError] = useState('');
    const [isLoggingOut, setIsLoggingOut] = useState(false);
    const [transactions, setTransactions] = useState<TransactionResponse[]>([]);
    const [transactionFilter, setTransactionFilter] =
        useState<TransactionFilter>('all');
    const [transactionPage, setTransactionPage] = useState(0);
    const [hasMoreTransactions, setHasMoreTransactions] = useState(false);
    const [transactionError, setTransactionError] = useState('');
    const [isLoadingTransactions, setIsLoadingTransactions] = useState(true);
    const [sourceAccountId, setSourceAccountId] = useState('');
    const [isSourceAccountOpen, setIsSourceAccountOpen] = useState(false);
    const sourceAccountDropdownRef = useRef<HTMLDivElement>(null);
    const sourceAccountTriggerRef = useRef<HTMLButtonElement>(null);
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
    const [freezeConfirmationAccount, setFreezeConfirmationAccount] =
        useState<AccountResponse | null>(null);
    const [accountActionError, setAccountActionError] = useState('');
    const [accountActionNotice, setAccountActionNotice] = useState('');
    const [adminAuditRefreshKey, setAdminAuditRefreshKey] = useState(0);
    const [newAccountType, setNewAccountType] = useState<AccountType>('savings');
    const [isAccountTypeOpen, setIsAccountTypeOpen] = useState(false);
    const accountTypeDropdownRef = useRef<HTMLDivElement>(null);
    const accountTypeTriggerRef = useRef<HTMLButtonElement>(null);
    const [isCreatingAccount, setIsCreatingAccount] = useState(false);
    const [accountCreateError, setAccountCreateError] = useState('');
    const [accountCreateNotice, setAccountCreateNotice] = useState('');
    const [selectedAccount, setSelectedAccount] = useState<AccountResponse | null>(null);
    const [isLoadingAccountDetails, setIsLoadingAccountDetails] = useState(false);
    const [accountDetailsError, setAccountDetailsError] = useState('');
    const [isReversing, setIsReversing] = useState(false);
    const [reversalError, setReversalError] = useState('');
    const [reversalNotice, setReversalNotice] = useState('');

    const [darkMode, setDarkMode] = useState<boolean>(() => {
        return localStorage.getItem('orvian_dark_mode') === 'true';
    });
    const [isMobileSecurityOpen, setIsMobileSecurityOpen] = useState(false);

    const transferAttempt = useRef<{
        fingerprint: string;
        key: string;
    } | null>(null);

    useEffect(() => {
        document.body.classList.toggle('dark-mode', darkMode);
        localStorage.setItem('orvian_dark_mode', String(darkMode));
    }, [darkMode]);

    useEffect(() => {
        if (!isMobileSecurityOpen) {
            return;
        }

        const previousOverflow = document.body.style.overflow;
        document.body.style.overflow = 'hidden';
        const handleKeyDown = (event: KeyboardEvent) => {
            if (event.key === 'Escape') {
                setIsMobileSecurityOpen(false);
            }
        };
        window.addEventListener('keydown', handleKeyDown);

        return () => {
            document.body.style.overflow = previousOverflow;
            window.removeEventListener('keydown', handleKeyDown);
        };
    }, [isMobileSecurityOpen]);

    useEffect(() => {
        if (!accountCreateNotice) {
            return;
        }

        const timeoutId = window.setTimeout(() => {
            setAccountCreateNotice('');
        }, 4000);

        return () => window.clearTimeout(timeoutId);
    }, [accountCreateNotice]);

    useEffect(() => {
        if (!accountActionNotice) {
            return;
        }

        const timeoutId = window.setTimeout(() => {
            setAccountActionNotice('');
        }, 4000);

        return () => window.clearTimeout(timeoutId);
    }, [accountActionNotice]);

    useEffect(() => {
        if (!transferMessage) {
            return;
        }

        const timeoutId = window.setTimeout(() => {
            setTransferMessage('');
        }, 4000);

        return () => window.clearTimeout(timeoutId);
    }, [transferMessage]);

    useEffect(() => {
        if (!transferError) {
            return;
        }

        const timeoutId = window.setTimeout(() => {
            setTransferError('');
        }, 4000);

        return () => window.clearTimeout(timeoutId);
    }, [transferError]);

    useEffect(() => {
        if (!reversalNotice) {
            return;
        }

        const timeoutId = window.setTimeout(() => {
            setReversalNotice('');
        }, 4000);

        return () => window.clearTimeout(timeoutId);
    }, [reversalNotice]);

    useEffect(() => {
        if (!isAccountTypeOpen) {
            return;
        }

        function handlePointerDown(event: PointerEvent) {
            if (
                event.target instanceof Node &&
                !accountTypeDropdownRef.current?.contains(event.target)
            ) {
                setIsAccountTypeOpen(false);
            }
        }

        document.addEventListener('pointerdown', handlePointerDown);
        return () => document.removeEventListener('pointerdown', handlePointerDown);
    }, [isAccountTypeOpen]);

    useEffect(() => {
        if (!isSourceAccountOpen) {
            return;
        }

        function handlePointerDown(event: PointerEvent) {
            if (
                event.target instanceof Node &&
                !sourceAccountDropdownRef.current?.contains(event.target)
            ) {
                setIsSourceAccountOpen(false);
            }
        }

        document.addEventListener('pointerdown', handlePointerDown);
        return () => document.removeEventListener('pointerdown', handlePointerDown);
    }, [isSourceAccountOpen]);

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

    const loadMyAccounts = useCallback(async () => {
        try {
            const result = await getMyAccounts();
            setMyAccounts(result);
        } catch {
            setMyAccounts([]);
        }
    }, []);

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
        void loadMyAccounts();
        void loadTransactions(0);
    }, [loadAccounts, loadMyAccounts, loadTransactions]);

    useEffect(() => {
        getBranches()
            .then(setBranches)
            .catch(() => setBranches([]));
    }, []);

    function toggleDarkMode() {
        setDarkMode((prev) => !prev);
    }

    const closeSettings = useCallback(() => setIsSettingsOpen(false), []);

    function openSettingsPage(page: 'profile' | 'security') {
        setActiveTab(page);
        setIsSettingsOpen(false);
    }

    function openProfileSecurity() {
        if (window.matchMedia('(max-width: 767.98px)').matches) {
            setIsMobileSecurityOpen(true);
            return;
        }
        setActiveTab('security');
    }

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
            setTransferMessage(`Transfer completed. Reference: ${formatTransactionReference(transaction.id)}`);
            setRecipientAccountNumber('');
            setTransferAmount('');
            await Promise.all([loadAccounts(), loadMyAccounts(), loadTransactions(0)]);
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
            `Reverse transfer ${formatTransactionReference(selectedTransaction.id)} for ${formatBalance(selectedTransaction.amount)}? This creates a compensating transaction.`,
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
            setReversalNotice(`Reversal completed. Reference: ${formatTransactionReference(reversal.id)}`);
            await Promise.all([loadAccounts(), loadMyAccounts(), loadTransactions(0)]);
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
        if (selectedAccountTypeOwned || allAccountTypesOwned) {
            return;
        }
        setIsCreatingAccount(true);
        setAccountCreateError('');
        setAccountCreateNotice('');
        try {
            const account = await createAccount({
                account_type: selectedAccountType,
            });
            setAccounts((previous) => [account, ...previous]);
            setMyAccounts((previous) => [account, ...previous]);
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
    const activeAccountCount = accounts.filter(
        (account) => !account.is_frozen,
    ).length;
    const isAdmin = currentUser.role === 'admin';
    const mobileBalanceAccounts = accounts.filter(
        (account) =>
            !account.is_frozen &&
            (!isAdmin || account.user_id === currentUser.id),
    );
    const mobileCombinedBalance = mobileBalanceAccounts.reduce(
        (total, account) => total + Number(account.balance),
        0,
    );
    const userInitial = (displayName || displayEmail || '?')
        .trim()
        .charAt(0)
        .toUpperCase();
    const activeAccounts = myAccounts.filter((account) => !account.is_frozen);
    const hasSavingsAccount = accounts.some(
        (account) => account.account_type.toLowerCase() === 'savings',
    );
    const hasCurrentAccount = accounts.some(
        (account) => account.account_type.toLowerCase() === 'current',
    );
    const allAccountTypesOwned = hasSavingsAccount && hasCurrentAccount;
    const selectedAccountType =
        newAccountType === 'savings' && hasSavingsAccount
            ? 'current'
            : newAccountType === 'current' && hasCurrentAccount
                ? 'savings'
                : newAccountType;
    const selectedAccountTypeOwned =
        selectedAccountType === 'savings'
            ? hasSavingsAccount
            : hasCurrentAccount;
    const primaryAccount = accounts.find((account) => !account.is_frozen);
    const selectedSourceAccount = activeAccounts.find(
        (account) => String(account.id) === sourceAccountId,
    );
    const visibleTransactions = transactions.filter(
        (transaction) =>
            transactionFilter === 'all' ||
            transaction.transaction_type === transactionFilter,
    );

    return (
        <div className="bank-dashboard">
            {/* ============ LEFT SIDEBAR ============ */}
            <aside className="dashboard-sidebar">
                <a className="dashboard-sidebar-brand" href="/" aria-label="Orvian Bank home">
                    <span className="dashboard-sidebar-brand-icon">O</span>
                    <span>ORVIAN BANK</span>
                </a>

                <nav className="dashboard-sidebar-nav" aria-label="Primary">
                    <a
                        href="#dashboard"
                        className={activeTab === 'dashboard' ? 'is-active' : ''}
                        onClick={(e) => { e.preventDefault(); setActiveTab('dashboard'); }}
                    >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                            <rect x="3" y="3" width="7" height="9" rx="1.5" />
                            <rect x="14" y="3" width="7" height="5" rx="1.5" />
                            <rect x="14" y="12" width="7" height="9" rx="1.5" />
                            <rect x="3" y="16" width="7" height="5" rx="1.5" />
                        </svg>
                        <span>Dashboard</span>
                    </a>
                    <a
                        href="#accounts"
                        className={activeTab === 'accounts' ? 'is-active' : ''}
                        onClick={(e) => { e.preventDefault(); setActiveTab('accounts'); }}
                    >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                            <rect x="2.5" y="6" width="19" height="13" rx="2.5" />
                            <path d="M2.5 10h19" />
                            <path d="M6.5 15h4" />
                        </svg>
                        <span>Accounts</span>
                    </a>
                    <a
                        href="#transfer"
                        className={activeTab === 'transfer' ? 'is-active' : ''}
                        onClick={(e) => { e.preventDefault(); setActiveTab('transfer'); }}
                    >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                            <path d="M4 7h15" />
                            <path d="M15 3l4 4-4 4" />
                            <path d="M20 17H5" />
                            <path d="M9 13l-4 4 4 4" />
                        </svg>
                        <span>Transfer</span>
                    </a>
                    <a
                        href="#transactions"
                        className={activeTab === 'transactions' ? 'is-active' : ''}
                        onClick={(e) => { e.preventDefault(); setActiveTab('transactions'); }}
                    >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                            <path d="M4 6h16" />
                            <path d="M4 12h16" />
                            <path d="M4 18h10" />
                        </svg>
                        <span>Transactions</span>
                    </a>
                    {isAdmin && (
                        <a
                            href="#tenant-management"
                            className={activeTab === 'tenant-management' ? 'is-active' : ''}
                            onClick={(e) => {
                                e.preventDefault();
                                setActiveTab('tenant-management');
                            }}
                        >
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                                <path d="M3 21h18M5 21V7l7-4 7 4v14M9 21v-6h6v6" />
                                <path d="M9 9h.01M15 9h.01M9 12h.01M15 12h.01" />
                            </svg>
                            <span>Tenant Management</span>
                        </a>
                    )}
                </nav>

                {/* Bottom Sidebar Controls (Settings + Logout) */}
                <div className="dashboard-sidebar-bottom">
                    {isSettingsOpen && (
                        <SettingsMenu
                            darkMode={darkMode}
                            triggerRef={settingsTriggerRef}
                            onClose={closeSettings}
                            onOpenProfile={() => openSettingsPage('profile')}
                            onOpenSecurity={() => openSettingsPage('security')}
                            onToggleDarkMode={toggleDarkMode}
                        />
                    )}
                    <a
                        ref={settingsTriggerRef}
                        href="#settings"
                        className={
                            isSettingsOpen || activeTab === 'profile' || activeTab === 'security'
                                ? 'is-active'
                                : ''
                        }
                        aria-haspopup="menu"
                        aria-expanded={isSettingsOpen}
                        onClick={(e) => { e.preventDefault(); setIsSettingsOpen((open) => !open); }}
                    >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                            <circle cx="12" cy="12" r="3" />
                            <path d="M19.4 15a1.7 1.7 0 00.3 1.9l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.9-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.9.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.9 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.9l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.9.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.9-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.9V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z" />
                        </svg>
                        <span>Settings</span>
                    </a>
                    <button
                        type="button"
                        className="sidebar-logout-button"
                        onClick={handleLogout}
                        disabled={isLoggingOut}
                    >
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                            <path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4" />
                            <polyline points="16 17 21 12 16 7" />
                            <line x1="21" y1="12" x2="9" y2="12" />
                        </svg>
                        <span>{isLoggingOut ? 'Signing out...' : 'Log out'}</span>
                    </button>
                </div>
            </aside>

            <nav className="dashboard-mobile-nav" aria-label="Mobile primary">
                <a
                    href="#dashboard"
                    className={activeTab === 'dashboard' ? 'is-active' : ''}
                    aria-current={activeTab === 'dashboard' ? 'page' : undefined}
                    onClick={(event) => { event.preventDefault(); setActiveTab('dashboard'); }}
                >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                        <rect x="3" y="3" width="7" height="9" rx="1.5" />
                        <rect x="14" y="3" width="7" height="5" rx="1.5" />
                        <rect x="14" y="12" width="7" height="9" rx="1.5" />
                        <rect x="3" y="16" width="7" height="5" rx="1.5" />
                    </svg>
                    <span>Home</span>
                </a>
                <a
                    href="#accounts"
                    className={activeTab === 'accounts' ? 'is-active' : ''}
                    aria-current={activeTab === 'accounts' ? 'page' : undefined}
                    onClick={(event) => { event.preventDefault(); setActiveTab('accounts'); }}
                >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                        <rect x="2.5" y="6" width="19" height="13" rx="2.5" />
                        <path d="M2.5 10h19M6.5 15h4" />
                    </svg>
                    <span>Accounts</span>
                </a>
                <a
                    href="#transfer"
                    className={activeTab === 'transfer' ? 'is-active' : ''}
                    aria-current={activeTab === 'transfer' ? 'page' : undefined}
                    onClick={(event) => { event.preventDefault(); setActiveTab('transfer'); }}
                >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                        <path d="M4 7h15M15 3l4 4-4 4M20 17H5m4-4-4 4 4 4" />
                    </svg>
                    <span>Send</span>
                </a>
                <a
                    href="#transactions"
                    className={activeTab === 'transactions' ? 'is-active' : ''}
                    aria-current={activeTab === 'transactions' ? 'page' : undefined}
                    onClick={(event) => { event.preventDefault(); setActiveTab('transactions'); }}
                >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                        <path d="M4 6h16M4 12h16M4 18h10" />
                    </svg>
                    <span>History</span>
                </a>
                <a
                    href="#profile"
                    className={activeTab === 'profile' || activeTab === 'security' ? 'is-active' : ''}
                    aria-current={activeTab === 'profile' || activeTab === 'security' ? 'page' : undefined}
                    onClick={(event) => { event.preventDefault(); setIsSettingsOpen(false); setActiveTab('profile'); }}
                >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                        <circle cx="12" cy="8" r="4" />
                        <path d="M4 21c0-4 3.5-6 8-6s8 2 8 6" />
                    </svg>
                    <span>Profile</span>
                </a>
            </nav>

            {/* ============ RIGHT CONTENT ============ */}
            <div className="dashboard-content">
                <header className="dashboard-header">
                    <div className="dashboard-mobile-header">
                        <div className="dashboard-mobile-header-greeting">
                            <span className="dashboard-mobile-avatar" aria-hidden="true">
                                {userInitial}
                            </span>
                            <span className="dashboard-mobile-greeting-copy">
                                <span>Welcome back,</span>
                                <strong className="dashboard-capitalize">Hi, {displayName}</strong>
                            </span>
                        </div>
                        <div className="dashboard-mobile-bank-badge" aria-label="Orvian Bank">
                            <span aria-hidden="true">O</span>
                            <strong>ORVIAN BANK</strong>
                        </div>
                    </div>
                    <div className="dashboard-header-greeting">
                        <h1>
                            {isAdmin ? 'Tenant overview' : (
                                <>Hi, <span className="dashboard-capitalize">{displayName}</span></>
                            )}
                        </h1>
                        <span>
                            {new Date().toLocaleDateString('en-PK', {
                                weekday: 'long',
                                day: 'numeric',
                                month: 'long',
                                year: 'numeric',
                            })}
                        </span>
                    </div>
                    <div className="dashboard-user">
                        <div className="dashboard-user-avatar" aria-hidden="true">
                            {userInitial}
                        </div>
                        <div className="dashboard-user-copy">
                            <strong className="dashboard-capitalize">{displayName}</strong>
                            <span>{isAdmin ? 'Tenant administrator' : 'Active Account'}</span>
                        </div>
                    </div>
                </header>

                <main className="dashboard-main" id="top">
                    {/* Dashboard tab */}
                    {activeTab === 'dashboard' && (
                        <>
                            <section className="dashboard-mobile-overview" aria-label="Banking overview">
                                <article className="dashboard-mobile-balance">
                                    <div className="dashboard-mobile-balance-heading">
                                        <span>TOTAL BALANCE</span>
                                        {isAdmin && (
                                            <button
                                                type="button"
                                                className="dashboard-mobile-tenant-action"
                                                onClick={() => setActiveTab('tenant-management')}
                                            >
                                                Tenant
                                            </button>
                                        )}
                                    </div>
                                    <strong>
                                        {isLoading
                                            ? '—'
                                            : loadError
                                                ? 'Balance unavailable'
                                                : formatBalance(mobileCombinedBalance.toFixed(2))}
                                    </strong>
                                    <small>
                                        Across {mobileBalanceAccounts.length} active {mobileBalanceAccounts.length === 1 ? 'account' : 'accounts'}
                                    </small>
                                </article>

                                <section className="dashboard-mobile-recent" aria-labelledby="mobile-recent-heading">
                                    <div className="dashboard-mobile-recent-heading">
                                        <h2 id="mobile-recent-heading">Recent Transactions</h2>
                                        <button
                                            type="button"
                                            className="dashboard-mobile-refresh"
                                            aria-label="Refresh banking activity"
                                            onClick={() => {
                                                void loadAccounts();
                                                void loadMyAccounts();
                                                void loadTransactions(transactionPage);
                                            }}
                                            disabled={isLoading}
                                        >
                                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                                                <path d="M20 11a8 8 0 0 0-14.9-4M4 4v4h4M4 13a8 8 0 0 0 14.9 4M20 20v-4h-4" />
                                            </svg>
                                        </button>
                                    </div>
                                    {isLoadingTransactions ? (
                                        <p className="dashboard-empty">Loading recent activity...</p>
                                    ) : transactionError ? (
                                        <p className="dashboard-empty">Recent activity is unavailable.</p>
                                    ) : transactions.length === 0 ? (
                                        <p className="dashboard-empty">No transactions yet.</p>
                                    ) : (
                                        <div className="dashboard-mobile-transaction-list">
                                            {transactions.slice(0, 5).map((transaction) => {
                                                const isOutgoing =
                                                    transaction.transaction_type === 'transfer' &&
                                                    myAccounts.some(
                                                        (account) => account.id === transaction.from_account_id,
                                                    );
                                                return (
                                                    <article
                                                        className="dashboard-mobile-transaction"
                                                        key={transaction.id}
                                                    >
                                                        <span className="dashboard-mobile-transaction-icon" aria-hidden="true">
                                                            {transaction.transaction_type === 'reversal' ? '↶' : '↗'}
                                                        </span>
                                                        <span className="dashboard-mobile-transaction-copy">
                                                            <strong>{transaction.transaction_type.replaceAll('_', ' ')}</strong>
                                                            <small>{new Date(transaction.created_at).toLocaleDateString()}</small>
                                                        </span>
                                                        <strong className={`dashboard-mobile-transaction-amount ${isOutgoing ? 'is-outgoing' : 'is-incoming'}`}>
                                                            {formatTransactionAmount(transaction.amount, isOutgoing)}
                                                        </strong>
                                                    </article>
                                                );
                                            })}
                                        </div>
                                    )}
                                </section>
                            </section>

                            <section className="dashboard-welcome">
                                <div>
                                    <p className="dashboard-eyebrow">
                                        {isAdmin ? 'ADMIN OVERVIEW' : 'YOUR BANKING'}
                                    </p>
                                    <h1>
                                        {isAdmin ? 'Tenant accounts' : (
                                            <>Welcome, <span className="dashboard-capitalize">{displayName}</span></>
                                        )}
                                    </h1>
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
                                        void loadMyAccounts();
                                        void loadTransactions(transactionPage);
                                    }}
                                    disabled={isLoading}
                                >
                                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                                        <path d="M20 11a8 8 0 0 0-14.9-4M4 4v4h4M4 13a8 8 0 0 0 14.9 4M20 20v-4h-4" />
                                    </svg>
                                    Refresh
                                </button>
                            </section>

                            <section className="dashboard-summary" aria-label="Account summary">
                                <article className="dashboard-summary-card dashboard-balance-card">
                                    <div className="dashboard-summary-icon" aria-hidden="true">
                                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                                            <rect x="3" y="5" width="18" height="14" rx="2" />
                                            <path d="M3 10h18M7 15h3" />
                                        </svg>
                                    </div>
                                    <span>{isAdmin ? 'TENANT BALANCE' : 'TOTAL BALANCE'}</span>
                                    <strong>{formatBalance(totalBalance.toFixed(2))}</strong>
                                    <small>Across {accounts.length} {accounts.length === 1 ? 'account' : 'accounts'}</small>
                                </article>
                                <article className="dashboard-summary-card">
                                    <div className="dashboard-summary-icon" aria-hidden="true">
                                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                                            <path d="M3 21h18M5 21V7l7-4 7 4v14M9 21v-6h6v6" />
                                            <path d="M9 9h.01M15 9h.01" />
                                        </svg>
                                    </div>
                                    <span>ACTIVE ACCOUNTS</span>
                                    <strong>{isLoading ? '—' : activeAccountCount}</strong>
                                    <small>{isAdmin ? 'Across your tenant' : 'Linked to your profile'}</small>
                                </article>
                                <article className="dashboard-summary-card">
                                    <div className="dashboard-summary-icon" aria-hidden="true">
                                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                                            <path d="M12 3 20 6v6c0 4.5-3.1 7.7-8 9-4.9-1.3-8-4.5-8-9V6l8-3z" />
                                            <path d="M12 8v5M12 16h.01" />
                                        </svg>
                                    </div>
                                    <span>FROZEN ACCOUNTS</span>
                                    <strong>{isLoading ? '—' : frozenAccounts}</strong>
                                    <small>{isAdmin ? 'Accounts requiring review' : 'Contact support if you need help'}</small>
                                </article>
                            </section>

                            <section className="dashboard-overview-grid">
                                <div className="dashboard-overview-panel dashboard-recent-activity">
                                    <div className="dashboard-overview-heading">
                                        <div>
                                            <h2>Recent activity</h2>
                                            <p>Your latest account transactions.</p>
                                        </div>
                                        <button
                                            type="button"
                                            className="dashboard-view-all"
                                            onClick={() => setActiveTab('transactions')}
                                        >
                                            View all <span aria-hidden="true">→</span>
                                        </button>
                                    </div>
                                    {isLoadingTransactions ? (
                                        <p className="dashboard-empty">Loading recent activity...</p>
                                    ) : transactionError ? (
                                        <p className="dashboard-empty">Recent activity is unavailable.</p>
                                    ) : transactions.length === 0 ? (
                                        <p className="dashboard-empty">No transactions yet.</p>
                                    ) : (
                                        <div className="dashboard-activity-table-wrap">
                                            <table className="dashboard-activity-table">
                                                <thead>
                                                    <tr>
                                                        <th>Activity</th>
                                                        <th>Reference</th>
                                                        <th>Amount</th>
                                                        <th>Status</th>
                                                    </tr>
                                                </thead>
                                                <tbody>
                                                    {transactions.slice(0, 5).map((transaction) => (
                                                        <tr key={transaction.id}>
                                                            <td>
                                                                <strong>{transaction.transaction_type.replaceAll('_', ' ')}</strong>
                                                                <small>{new Date(transaction.created_at).toLocaleDateString()}</small>
                                                            </td>
                                                            <td>{formatTransactionReference(transaction.id)}</td>
                                                            <td>{formatBalance(transaction.amount)}</td>
                                                            <td>
                                                                <span className={`dashboard-transaction-status status-${transaction.status}`}>
                                                                    {transaction.status}
                                                                </span>
                                                            </td>
                                                        </tr>
                                                    ))}
                                                </tbody>
                                            </table>
                                        </div>
                                    )}
                                </div>

                                <aside className="dashboard-overview-panel dashboard-quick-actions">
                                    <h2>Quick actions</h2>
                                    <div className="dashboard-primary-card">
                                        <span>{isAdmin ? 'TENANT ACCOUNT' : 'PRIMARY ACCOUNT'}</span>
                                        {primaryAccount ? (
                                            <>
                                                <strong>{formatBalance(primaryAccount.balance)}</strong>
                                                <small>
                                                    {primaryAccount.account_type} · •••• {primaryAccount.account_number.slice(-4)}
                                                </small>
                                            </>
                                        ) : (
                                            <p>No active account available.</p>
                                        )}
                                    </div>
                                    <div className="dashboard-quick-action-buttons">
                                        <button
                                            type="button"
                                            className="dashboard-quick-action-primary"
                                            onClick={() => setActiveTab('transfer')}
                                        >
                                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                                                <path d="M22 2 11 13" />
                                                <path d="m22 2-7 20-4-9-9-4Z" />
                                            </svg>
                                            Send Money
                                        </button>
                                        <button
                                            type="button"
                                            className="dashboard-quick-action-secondary"
                                            onClick={() => setActiveTab('accounts')}
                                        >
                                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                                                <rect x="3" y="5" width="18" height="14" rx="2" />
                                                <path d="M3 10h18M7 15h3" />
                                            </svg>
                                            {isAdmin ? 'Manage Accounts' : 'Open New Account'}
                                        </button>
                                        {isAdmin && (
                                            <button
                                                type="button"
                                                className="dashboard-quick-action-secondary"
                                                onClick={() => setActiveTab('tenant-management')}
                                            >
                                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                                                    <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
                                                    <circle cx="9" cy="7" r="4" />
                                                    <path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75" />
                                                </svg>
                                                Tenant Management
                                            </button>
                                        )}
                                    </div>
                                </aside>
                            </section>
                        </>
                    )}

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
                        <div className="dashboard-success dashboard-toast dashboard-action-notice" role="status">
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                                <path d="M20 6 9 17l-5-5" />
                                <circle cx="12" cy="12" r="10" />
                            </svg>
                            <span>{accountActionNotice}</span>
                        </div>
                    )}

                    {/* Profile page */}
                    {activeTab === 'profile' && (
                        <ProfilePage
                            name={displayName}
                            email={displayEmail}
                            accounts={myAccounts}
                            accessLabel={isAdmin ? 'Tenant administrator' : 'Personal banking'}
                            tenantId={currentUser.tenant_id}
                            branchName={resolveBranchName(currentUser.branch_id, branches)}
                            darkMode={darkMode}
                            isLoggingOut={isLoggingOut}
                            onOpenSecurity={openProfileSecurity}
                            onToggleDarkMode={toggleDarkMode}
                            onLogout={handleLogout}
                        />
                    )}

                    {/* Security page */}
                    {activeTab === 'security' && (
                        <SecurityPage
                            currentName={displayName}
                            currentEmail={displayEmail}
                            onNameUpdated={setDisplayName}
                            onEmailUpdated={setDisplayEmail}
                            onBackToProfile={() => setActiveTab('profile')}
                        />
                    )}

                    {/* Transfer tab */}
                    {activeTab === 'transfer' && (
                        <section className="dashboard-transfer" id="transfer">
                            <div className="dashboard-section-heading">
                                <div>
                                    <h2>Quick transfer</h2>
                                    <p>Transfer from your own ORVIAN account to another account in your tenant. No transfer fee.</p>
                                </div>
                            </div>
                            {transferMessage && (
                                <div className="dashboard-success transfer-success-toast" role="status">
                                    <span>{transferMessage}</span>
                                    <button
                                        type="button"
                                        className="transfer-toast-dismiss"
                                        aria-label="Dismiss transfer confirmation"
                                        onClick={() => setTransferMessage('')}
                                    >
                                        ×
                                    </button>
                                </div>
                            )}
                            {transferError && (
                                <div className="dashboard-alert transfer-error-toast" role="alert">
                                    <span>{transferError}</span>
                                    <button
                                        type="button"
                                        className="transfer-toast-dismiss"
                                        aria-label="Dismiss transfer error"
                                        onClick={() => setTransferError('')}
                                    >
                                        ×
                                    </button>
                                </div>
                            )}
                            <div className="dashboard-transfer-layout">
                                <div className="dashboard-transfer-main">
                                    {activeAccounts.length === 0 ? (
                                        <p className="dashboard-empty">
                                            You need at least one active personal bank account to make a transfer.
                                            {isAdmin ? ' Open a personal account from the Accounts tab first.' : ''}
                                        </p>
                                    ) : (
                                        <form className="dashboard-transfer-form" onSubmit={handleTransfer}>
                                            <div className="transfer-account-field">
                                                <span id="transfer-from-account-label">
                                                    From account
                                                </span>
                                                <div
                                                    className="account-type-dropdown"
                                                    ref={sourceAccountDropdownRef}
                                                    onKeyDown={(event) => {
                                                        if (event.key === 'Escape') {
                                                            setIsSourceAccountOpen(false);
                                                            sourceAccountTriggerRef.current?.focus();
                                                        }
                                                    }}
                                                >
                                                    <button
                                                        ref={sourceAccountTriggerRef}
                                                        type="button"
                                                        className="account-type-trigger transfer-account-trigger"
                                                        aria-haspopup="listbox"
                                                        aria-expanded={isSourceAccountOpen}
                                                        aria-controls="transfer-from-account-options"
                                                        aria-label={`From account: ${
                                                            selectedSourceAccount
                                                                ? `${selectedSourceAccount.account_type.charAt(0).toUpperCase()}${selectedSourceAccount.account_type.slice(1)}`
                                                                : 'Select an account'
                                                        }`}
                                                        disabled={isTransferring || isLoading}
                                                        onClick={() => setIsSourceAccountOpen((open) => !open)}
                                                    >
                                                        {selectedSourceAccount
                                                            ? `${selectedSourceAccount.account_type.charAt(0).toUpperCase()}${selectedSourceAccount.account_type.slice(1)} •••• ${selectedSourceAccount.account_number.slice(-4)}`
                                                            : 'Select an account'}
                                                        <svg viewBox="0 0 20 20" aria-hidden="true">
                                                            <path d="m5 7.5 5 5 5-5" />
                                                        </svg>
                                                    </button>
                                                    {isSourceAccountOpen && (
                                                        <div
                                                            id="transfer-from-account-options"
                                                            className="account-type-options"
                                                            role="listbox"
                                                            aria-labelledby="transfer-from-account-label"
                                                        >
                                                            {activeAccounts.map((account) => (
                                                                <button
                                                                    key={account.id}
                                                                    type="button"
                                                                    role="option"
                                                                    aria-selected={String(account.id) === sourceAccountId}
                                                                    className="account-type-option"
                                                                    disabled={isTransferring || isLoading}
                                                                    onClick={() => {
                                                                        setSourceAccountId(String(account.id));
                                                                        setIsSourceAccountOpen(false);
                                                                        sourceAccountTriggerRef.current?.focus();
                                                                    }}
                                                                >
                                                                    {account.account_type.charAt(0).toUpperCase() + account.account_type.slice(1)}
                                                                    {' •••• '}
                                                                    {account.account_number.slice(-4)}
                                                                    {' — '}
                                                                    {formatBalance(account.balance)}
                                                                </button>
                                                            ))}
                                                        </div>
                                                    )}
                                                </div>
                                                <small className="transfer-balance-preview">
                                                    {selectedSourceAccount
                                                        ? `Available balance: ${formatBalance(selectedSourceAccount.balance)}`
                                                        : 'Select an account to view its available balance.'}
                                                </small>
                                            </div>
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
                                                Amount
                                                <span className="transfer-currency-input">
                                                    <span>PKR</span>
                                                    <input
                                                        type="number"
                                                        className="transfer-amount-input"
                                                        min="0.01"
                                                        max="500000.00"
                                                        step="0.01"
                                                        placeholder="0.00"
                                                        value={transferAmount}
                                                        onChange={(event) => setTransferAmount(event.target.value)}
                                                        required
                                                        disabled={isTransferring}
                                                    />
                                                </span>
                                            </label>
                                            <button
                                                type="submit"
                                                disabled={
                                                    isTransferring ||
                                                    isLoading ||
                                                    activeAccounts.length === 0
                                                }
                                            >
                                                {isTransferring ? 'Processing...' : 'Send Money'}
                                            </button>
                                        </form>
                                    )}
                                </div>
                                <aside className="dashboard-transfer-summary">
                                    <h3>Transfer Limits &amp; Info</h3>
                                    <dl>
                                        <div>
                                            <dt>Daily limit</dt>
                                            <dd>PKR 500,000</dd>
                                        </div>
                                        <div>
                                            <dt>Transfer fee</dt>
                                            <dd>PKR 0 / Free</dd>
                                        </div>
                                    </dl>
                                    <span className="dashboard-instant-transfer-badge">
                                        Instant transfer
                                    </span>
                                </aside>
                            </div>
                        </section>
                    )}

                    {/* Transactions tab */}
                    {activeTab === 'transactions' && (
                        <section className="dashboard-transactions" id="transactions">
                            <div className="dashboard-section-heading">
                                <div>
                                    <h2>{isAdmin ? 'Tenant transactions' : 'Recent transactions'}</h2>
                                    <p>{isAdmin ? 'Latest activity across your tenant.' : 'Latest activity involving your accounts.'}</p>
                                </div>
                            </div>
                            <div className="dashboard-transaction-filters" role="group" aria-label="Filter transactions">
                                {([
                                    ['all', 'All'],
                                    ['transfer', 'Transfers'],
                                    ['deposit', 'Deposits'],
                                    ['reversal', 'Reversals'],
                                ] as const).map(([filter, label]) => (
                                    <button
                                        key={filter}
                                        type="button"
                                        className={`dashboard-transaction-filter${transactionFilter === filter ? ' is-active' : ''}`}
                                        aria-pressed={transactionFilter === filter}
                                        onClick={() => setTransactionFilter(filter)}
                                    >
                                        {label}
                                    </button>
                                ))}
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
                            ) : visibleTransactions.length === 0 ? (
                                <p className="dashboard-empty">
                                    No {transactionFilter === 'all' ? '' : `${transactionFilter} `}transactions on this page.
                                </p>
                            ) : (
                                <div className="dashboard-transaction-list">
                                    {visibleTransactions.map((transaction) => {
                                        const isOutgoing =
                                            transaction.transaction_type === 'transfer' &&
                                            myAccounts.some(
                                                (account) => account.id === transaction.from_account_id,
                                            );

                                        return (
                                            <article className="dashboard-transaction-row" key={transaction.id}>
                                                <div className="dashboard-transaction-icon">
                                                    {transaction.transaction_type === 'reversal' ? '↶' : '↗'}
                                                </div>
                                                <div className="dashboard-transaction-copy">
                                                    <strong>{transaction.transaction_type.replaceAll('_', ' ')}</strong>
                                                    <span>
                                                        {new Date(transaction.created_at).toLocaleString()} · {formatTransactionReference(transaction.id)}
                                                    </span>
                                                </div>
                                                <span className={`dashboard-transaction-status status-${transaction.status}`}>
                                                    {transaction.status}
                                                </span>
                                                <strong className={`dashboard-transaction-amount ${isOutgoing ? 'is-outgoing' : 'is-incoming'}`}>
                                                    {formatTransactionAmount(transaction.amount, isOutgoing)}
                                                </strong>
                                                <button
                                                    type="button"
                                                    className="dashboard-detail-button"
                                                    onClick={() => void handleViewTransaction(transaction.id)}
                                                >
                                                    Details
                                                </button>
                                            </article>
                                        );
                                    })}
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
                    )}

                    {/* Accounts tab */}
                    {activeTab === 'accounts' && (
                        <section className="dashboard-accounts" id="accounts">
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
                                    allAccountTypesOwned ? (
                                        <span className="account-limit-badge" role="status">
                                            Account limit reached (1 Current &amp; 1 Savings)
                                        </span>
                                    ) : (
                                        <form
                                            className="dashboard-create-account"
                                            onSubmit={handleCreateAccount}
                                        >
                                        <div
                                            className="account-type-dropdown"
                                            ref={accountTypeDropdownRef}
                                            onKeyDown={(event) => {
                                                if (event.key === 'Escape') {
                                                    setIsAccountTypeOpen(false);
                                                    accountTypeTriggerRef.current?.focus();
                                                }
                                            }}
                                        >
                                            <button
                                                ref={accountTypeTriggerRef}
                                                type="button"
                                                className="account-type-trigger"
                                                aria-label="New account type"
                                                aria-haspopup="listbox"
                                                aria-expanded={isAccountTypeOpen}
                                                aria-controls="new-account-type-options"
                                                disabled={
                                                    isCreatingAccount ||
                                                    isLoading ||
                                                    Boolean(loadError) ||
                                                    allAccountTypesOwned
                                                }
                                                onClick={() => setIsAccountTypeOpen((open) => !open)}
                                            >
                                                {selectedAccountType === 'savings' ? 'Savings' : 'Current'}
                                                <svg viewBox="0 0 20 20" aria-hidden="true">
                                                    <path d="m5 7.5 5 5 5-5" />
                                                </svg>
                                            </button>
                                            {isAccountTypeOpen && (
                                                <div
                                                    id="new-account-type-options"
                                                    className="account-type-options"
                                                    role="listbox"
                                                    aria-label="Account type"
                                                >
                                                    <button
                                                        type="button"
                                                        role="option"
                                                        aria-selected={selectedAccountType === 'savings'}
                                                        className="account-type-option"
                                                        disabled={hasSavingsAccount}
                                                        onClick={() => {
                                                            setNewAccountType('savings');
                                                            setIsAccountTypeOpen(false);
                                                            accountTypeTriggerRef.current?.focus();
                                                        }}
                                                    >
                                                        Savings
                                                    </button>
                                                    <button
                                                        type="button"
                                                        role="option"
                                                        aria-selected={selectedAccountType === 'current'}
                                                        className="account-type-option"
                                                        disabled={hasCurrentAccount}
                                                        onClick={() => {
                                                            setNewAccountType('current');
                                                            setIsAccountTypeOpen(false);
                                                            accountTypeTriggerRef.current?.focus();
                                                        }}
                                                    >
                                                        Current
                                                    </button>
                                                </div>
                                            )}
                                        </div>
                                        <button
                                            type="submit"
                                            disabled={
                                                isCreatingAccount ||
                                                isLoading ||
                                                Boolean(loadError) ||
                                                selectedAccountTypeOwned ||
                                                allAccountTypesOwned
                                            }
                                        >
                                            {isCreatingAccount ? 'Opening...' : 'Open account'}
                                        </button>
                                        </form>
                                    )
                                )}
                            </div>

                            {accountCreateError && (
                                <p className="dashboard-alert" role="alert">{accountCreateError}</p>
                            )}
                            {accountCreateNotice && (
                                <p className="dashboard-success account-create-notice" role="status">{accountCreateNotice}</p>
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
                                                        onClick={() => setFreezeConfirmationAccount(account)}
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
                    )}

                    {activeTab === 'tenant-management' && isAdmin && (
                        <AdminManagement
                            currentUserId={currentUser.id}
                            auditRefreshKey={adminAuditRefreshKey}
                        />
                    )}
                </main>
            </div>

            {/* MODALS (unchanged) */}
            {freezeConfirmationAccount && (
                <div
                    className="dashboard-modal-backdrop"
                    onMouseDown={(event) => {
                        if (
                            event.target === event.currentTarget &&
                            updatingAccountId === null
                        ) {
                            setFreezeConfirmationAccount(null);
                        }
                    }}
                >
                    <section
                        className="dashboard-confirm-modal"
                        role="alertdialog"
                        aria-modal="true"
                        aria-labelledby="freeze-confirmation-title"
                        aria-describedby="freeze-confirmation-message"
                    >
                        <h2 id="freeze-confirmation-title">Confirm account status</h2>
                        <p id="freeze-confirmation-message">
                            Are you sure you want to {freezeConfirmationAccount.is_frozen ? 'unfreeze' : 'freeze'} this account?
                        </p>
                        <div className="dashboard-confirm-actions">
                            <button
                                type="button"
                                className="dashboard-confirm-cancel"
                                onClick={() => setFreezeConfirmationAccount(null)}
                                disabled={updatingAccountId !== null}
                            >
                                Cancel
                            </button>
                            <button
                                type="button"
                                className="dashboard-confirm-submit"
                                onClick={async () => {
                                    await handleAccountFreezeToggle(freezeConfirmationAccount);
                                    setFreezeConfirmationAccount(null);
                                }}
                                disabled={updatingAccountId !== null}
                            >
                                {updatingAccountId === freezeConfirmationAccount.id
                                    ? 'Processing...'
                                    : 'Confirm'}
                            </button>
                        </div>
                    </section>
                </div>
            )}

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
                                <div><dt>Branch</dt><dd>{resolveBranchName(selectedAccount.branch_id, branches)}</dd></div>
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
                                    <div><dt>Reference</dt><dd>{formatTransactionReference(selectedTransaction.id)}</dd></div>
                                    <div><dt>Type</dt><dd>{selectedTransaction.transaction_type.replaceAll('_', ' ')}</dd></div>
                                    <div><dt>Status</dt><dd>{selectedTransaction.status}</dd></div>
                                    <div><dt>Amount</dt><dd>{formatBalance(selectedTransaction.amount)}</dd></div>
                                    <div><dt>Fee</dt><dd>{formatBalance(selectedTransaction.fee)}</dd></div>
                                    <div><dt>Currency</dt><dd>{selectedTransaction.currency}</dd></div>
                                    <div><dt>Source account ID</dt><dd>{selectedTransaction.from_account_id ?? 'External / system'}</dd></div>
                                    <div><dt>Destination account ID</dt><dd>{selectedTransaction.to_account_id ?? 'External / system'}</dd></div>
                                    <div><dt>Payment channel</dt><dd>{selectedTransaction.payment_channel ?? 'Not specified'}</dd></div>
                                    {selectedTransaction.reversal_of_transaction_id !== null && (
                                        <div><dt>Reverses transaction</dt><dd>{formatTransactionReference(selectedTransaction.reversal_of_transaction_id)}</dd></div>
                                    )}
                                    <div><dt>Created</dt><dd>{new Date(selectedTransaction.created_at).toLocaleString()}</dd></div>
                                </dl>
                                {reversalError && (
                                    <p className="dashboard-alert" role="alert">{reversalError}</p>
                                )}
                                {reversalNotice && (
                                    <p className="dashboard-success dashboard-toast" role="status">{reversalNotice}</p>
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

            {isMobileSecurityOpen && (
                <div
                    className="dashboard-mobile-security-backdrop"
                    onMouseDown={(event) => {
                        if (event.target === event.currentTarget) {
                            setIsMobileSecurityOpen(false);
                        }
                    }}
                >
                    <section
                        className="dashboard-mobile-security-dialog"
                        role="dialog"
                        aria-modal="true"
                        aria-label="Edit profile and security"
                    >
                        <button
                            type="button"
                            className="dashboard-mobile-security-close"
                            aria-label="Close profile and security"
                            autoFocus
                            onClick={() => setIsMobileSecurityOpen(false)}
                        >
                            ×
                        </button>
                        <SecurityPage
                            currentName={displayName}
                            currentEmail={displayEmail}
                            onNameUpdated={setDisplayName}
                            onEmailUpdated={setDisplayEmail}
                            onBackToProfile={() => setIsMobileSecurityOpen(false)}
                        />
                    </section>
                </div>
            )}
        </div>
    );
}

export default Dashboard;
