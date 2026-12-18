import { useCallback, useEffect, useState } from 'react';

import type {
    AdminAuditLogResponse,
    AdminUserResponse,
} from '../types/admin';
import type { BranchResponse } from '../types/branch';
import {
    changeUserRole,
    createTenantBranch,
    getTenantBranches,
    getTenantAuditLogs,
    getTenantUsers,
    updateTenantBranch,
} from '../services/adminService';
import './AdminManagement.css';

interface AdminManagementProps {
    currentUserId: number;
    auditRefreshKey: number;
}

interface BranchDraft {
    name: string;
    code: string;
    city: string;
}

const EMPTY_BRANCH: BranchDraft = {
    name: '',
    code: '',
    city: '',
};

type ManagementTab = 'users' | 'branches' | 'audit';

function AdminManagement({
    currentUserId,
    auditRefreshKey,
}: AdminManagementProps) {
    const [activeTab, setActiveTab] = useState<ManagementTab>('users');
    const [users, setUsers] = useState<AdminUserResponse[]>([]);
    const [branches, setBranches] = useState<BranchResponse[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState('');
    const [notice, setNotice] = useState('');
    const [branchDraft, setBranchDraft] = useState<BranchDraft>(EMPTY_BRANCH);
    const [editingBranchId, setEditingBranchId] = useState<number | null>(null);
    const [roleTarget, setRoleTarget] = useState<AdminUserResponse | null>(null);
    const [currentPassword, setCurrentPassword] = useState('');
    const [busyAction, setBusyAction] = useState('');
    const [userOffset, setUserOffset] = useState(0);
    const [branchOffset, setBranchOffset] = useState(0);
    const [auditLogs, setAuditLogs] = useState<AdminAuditLogResponse[]>([]);
    const [auditOffset, setAuditOffset] = useState(0);
    const [isLoadingAudit, setIsLoadingAudit] = useState(true);
    const [auditError, setAuditError] = useState('');

    const loadTenantData = useCallback(async () => {
        setIsLoading(true);
        setError('');
        try {
            const [tenantUsers, tenantBranches] = await Promise.all([
                getTenantUsers(userOffset),
                getTenantBranches(branchOffset),
            ]);
            setUsers(tenantUsers);
            setBranches(tenantBranches);
        } catch (loadError) {
            setError(
                loadError instanceof Error
                    ? loadError.message
                    : 'Unable to load tenant management data'
            );
        } finally {
            setIsLoading(false);
        }
    }, [branchOffset, userOffset]);

    useEffect(() => {
        void loadTenantData();
    }, [loadTenantData]);

    const loadAuditLogs = useCallback(async () => {
        setIsLoadingAudit(true);
        setAuditError('');
        try {
            setAuditLogs(await getTenantAuditLogs(auditOffset));
        } catch (loadError) {
            setAuditError(
                loadError instanceof Error
                    ? loadError.message
                    : 'Unable to load admin audit logs'
            );
        } finally {
            setIsLoadingAudit(false);
        }
    }, [auditOffset]);

    useEffect(() => {
        void loadAuditLogs();
    }, [auditRefreshKey, loadAuditLogs]);

    useEffect(() => {
        if (!notice) {
            return;
        }

        const timeoutId = window.setTimeout(() => {
            setNotice('');
        }, 4000);

        return () => window.clearTimeout(timeoutId);
    }, [notice]);

    function startBranchEdit(branch: BranchResponse) {
        setEditingBranchId(branch.id);
        setBranchDraft({
            name: branch.name,
            code: branch.code,
            city: branch.city,
        });
        setError('');
        setNotice('');
    }

    function cancelBranchEdit() {
        setEditingBranchId(null);
        setBranchDraft(EMPTY_BRANCH);
    }

    async function handleBranchSubmit(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();
        setBusyAction('branch');
        setError('');
        setNotice('');
        try {
            if (editingBranchId === null) {
                await createTenantBranch(branchDraft);
                setNotice('Branch created.');
            } else {
                await updateTenantBranch(editingBranchId, branchDraft);
                setNotice('Branch updated.');
            }
            cancelBranchEdit();
            await loadTenantData();
            void loadAuditLogs();
        } catch (saveError) {
            setError(
                saveError instanceof Error
                    ? saveError.message
                    : 'Unable to save branch'
            );
        } finally {
            setBusyAction('');
        }
    }

    async function handleRoleChange(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();
        if (roleTarget === null || !currentPassword) {
            return;
        }

        setBusyAction(`user-${roleTarget.id}`);
        setError('');
        setNotice('');
        try {
            const newRole = roleTarget.role === 'admin' ? 'user' : 'admin';
            const result = await changeUserRole(
                roleTarget.id,
                newRole,
                currentPassword,
            );
            setNotice(result.message);
            setRoleTarget(null);
            await loadTenantData();
            void loadAuditLogs();
        } catch (saveError) {
            setError(
                saveError instanceof Error
                    ? saveError.message
                    : 'Unable to change user role'
            );
        } finally {
            setCurrentPassword('');
            setBusyAction('');
        }
    }

    return (
        <section className="admin-management">
            <div className="dashboard-section-heading">
                <div>
                    <h2>Tenant management</h2>
                    <p>Manage users and branches within your tenant.</p>
                </div>
                <button
                    type="button"
                    className="dashboard-refresh"
                    onClick={() => {
                        void loadTenantData();
                        void loadAuditLogs();
                    }}
                    disabled={isLoading || Boolean(busyAction)}
                >
                    Refresh
                </button>
            </div>

            {error && <p className="dashboard-alert" role="alert">{error}</p>}
            {notice && (
                <div className="dashboard-success admin-status-message" role="status">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                        <path d="M20 6 9 17l-5-5" />
                        <circle cx="12" cy="12" r="10" />
                    </svg>
                    <span>{notice}</span>
                </div>
            )}

            <nav className="admin-management-tabs" role="tablist" aria-label="Tenant management sections">
                {([
                    ['users', 'Users', users.length],
                    ['branches', 'Branches', branches.length],
                    ['audit', 'Audit Logs', auditLogs.length],
                ] as const).map(([tab, label, count]) => (
                    <button
                        key={tab}
                        type="button"
                        role="tab"
                        id={`tenant-tab-${tab}`}
                        aria-controls={`tenant-panel-${tab}`}
                        aria-selected={activeTab === tab}
                        className={`admin-management-tab${activeTab === tab ? ' is-active' : ''}`}
                        onClick={() => setActiveTab(tab)}
                    >
                        {label} <span>({count})</span>
                    </button>
                ))}
            </nav>

            {activeTab === 'branches' && (
                <section
                    className="admin-panel"
                    role="tabpanel"
                    id="tenant-panel-branches"
                    aria-labelledby="tenant-tab-branches"
                >
                    <div className="admin-panel-heading">
                        <div>
                            <h3>Branches</h3>
                            <span>{branches.length} shown · up to 100</span>
                        </div>
                    </div>

                    <form className="admin-branch-form" onSubmit={handleBranchSubmit}>
                        <label>
                            Branch name
                            <input
                                value={branchDraft.name}
                                onChange={(event) =>
                                    setBranchDraft({ ...branchDraft, name: event.target.value })
                                }
                                minLength={1}
                                maxLength={100}
                                required
                                disabled={Boolean(busyAction) || isLoading}
                            />
                        </label>
                        <label>
                            Branch code
                            <input
                                value={branchDraft.code}
                                onChange={(event) =>
                                    setBranchDraft({ ...branchDraft, code: event.target.value })
                                }
                                minLength={1}
                                maxLength={50}
                                required
                                disabled={Boolean(busyAction) || isLoading}
                            />
                        </label>
                        <label>
                            City
                            <input
                                value={branchDraft.city}
                                onChange={(event) =>
                                    setBranchDraft({ ...branchDraft, city: event.target.value })
                                }
                                minLength={1}
                                maxLength={100}
                                required
                                disabled={Boolean(busyAction) || isLoading}
                            />
                        </label>
                        <div className="admin-form-actions">
                            <button type="submit" disabled={Boolean(busyAction)}>
                                {busyAction === 'branch'
                                    ? 'Saving...'
                                    : editingBranchId === null
                                        ? 'Add branch'
                                        : 'Save branch'}
                            </button>
                            {editingBranchId !== null && (
                                <button
                                    type="button"
                                    className="admin-secondary-button"
                                    onClick={cancelBranchEdit}
                                    disabled={Boolean(busyAction)}
                                >
                                    Cancel
                                </button>
                            )}
                        </div>
                    </form>

                    {isLoading ? (
                        <p className="admin-empty">Loading branches...</p>
                    ) : branches.length === 0 ? (
                        <p className="admin-empty">No branches found.</p>
                    ) : (
                        <div className="admin-branch-list">
                            {branches.map((branch) => (
                                <article className="admin-branch-row" key={branch.id}>
                                    <div>
                                        <strong>{branch.name}</strong>
                                        <span>{branch.city} · {branch.code}</span>
                                    </div>
                                    <button
                                        type="button"
                                        className="admin-secondary-button"
                                        onClick={() => startBranchEdit(branch)}
                                        disabled={Boolean(busyAction)}
                                    >
                                        Edit
                                    </button>
                                </article>
                            ))}
                        </div>
                    )}
                    <div className="admin-page-controls">
                        <button
                            type="button"
                            className="admin-secondary-button"
                            onClick={() => setBranchOffset((offset) => Math.max(0, offset - 100))}
                            disabled={branchOffset === 0 || isLoading}
                        >
                            Previous
                        </button>
                        <span>
                            {branches.length === 0
                                ? 'No branches on this page'
                                : `Showing ${branchOffset + 1}–${branchOffset + branches.length}`}
                        </span>
                        <button
                            type="button"
                            className="admin-secondary-button"
                            onClick={() => setBranchOffset((offset) => offset + 100)}
                            disabled={branches.length < 100 || isLoading}
                        >
                            Next
                        </button>
                    </div>
                </section>
            )}

            {activeTab === 'users' && (
                <section
                    className="admin-panel admin-users-panel"
                    role="tabpanel"
                    id="tenant-panel-users"
                    aria-labelledby="tenant-tab-users"
                >
                    <div className="admin-panel-heading">
                        <div>
                            <h3>Users</h3>
                            <span>{users.length} shown · up to 100</span>
                        </div>
                    </div>

                    {isLoading ? (
                        <p className="admin-empty">Loading users...</p>
                    ) : users.length === 0 ? (
                        <p className="admin-empty">No users found.</p>
                    ) : (
                        <div className="admin-user-list">
                            {users.map((user) => {
                                const isChangingRole = roleTarget?.id === user.id;
                                const nextRole = user.role === 'admin' ? 'user' : 'admin';
                                return (
                                    <article className="admin-user-row" key={user.id}>
                                        <div className="admin-user-info">
                                            <strong>{user.name}</strong>
                                            <span>{user.email}</span>
                                            <small>
                                                {user.role} · {user.is_verified ? 'Verified' : 'Unverified'}
                                                {user.branch_id === null
                                                    ? ' · No branch'
                                                    : ` · ${branches.find((branch) => branch.id === user.branch_id)?.name ?? `Branch ${user.branch_id}`}`}
                                            </small>
                                        </div>
                                        {user.id === currentUserId ? (
                                            <span className="admin-self-label">You</span>
                                        ) : isChangingRole ? (
                                            <form
                                                className="admin-role-form"
                                                onSubmit={handleRoleChange}
                                            >
                                                <label>
                                                    Your password
                                                    <input
                                                        type="password"
                                                        autoComplete="current-password"
                                                        value={currentPassword}
                                                        onChange={(event) =>
                                                            setCurrentPassword(event.target.value)
                                                        }
                                                        required
                                                        disabled={Boolean(busyAction)}
                                                    />
                                                </label>
                                                <div className="admin-form-actions">
                                                    <button
                                                        type="submit"
                                                        disabled={
                                                            Boolean(busyAction) ||
                                                            (nextRole === 'admin' && !user.is_verified)
                                                        }
                                                    >
                                                        {busyAction === `user-${user.id}`
                                                            ? 'Saving...'
                                                            : `${nextRole === 'admin' ? 'Promote' : 'Demote'} user`}
                                                    </button>
                                                    <button
                                                        type="button"
                                                        className="admin-secondary-button"
                                                        onClick={() => {
                                                            setRoleTarget(null);
                                                            setCurrentPassword('');
                                                        }}
                                                        disabled={Boolean(busyAction)}
                                                    >
                                                        Cancel
                                                    </button>
                                                </div>
                                                {nextRole === 'admin' && !user.is_verified && (
                                                    <small className="admin-inline-warning">
                                                        Only verified users can become admins.
                                                    </small>
                                                )}
                                            </form>
                                        ) : (
                                            <button
                                                type="button"
                                                className="admin-secondary-button"
                                                onClick={() => {
                                                    setRoleTarget(user);
                                                    setCurrentPassword('');
                                                    setError('');
                                                }}
                                                disabled={Boolean(busyAction)}
                                            >
                                                {nextRole === 'admin' ? 'Promote' : 'Demote'}
                                            </button>
                                        )}
                                    </article>
                                );
                            })}
                        </div>
                    )}
                    <div className="admin-page-controls">
                        <button
                            type="button"
                            className="admin-secondary-button"
                            onClick={() => setUserOffset((offset) => Math.max(0, offset - 100))}
                            disabled={userOffset === 0 || isLoading}
                        >
                            Previous
                        </button>
                        <span>
                            {users.length === 0
                                ? 'No users on this page'
                                : `Showing ${userOffset + 1}–${userOffset + users.length}`}
                        </span>
                        <button
                            type="button"
                            className="admin-secondary-button"
                            onClick={() => setUserOffset((offset) => offset + 100)}
                            disabled={users.length < 100 || isLoading}
                        >
                            Next
                        </button>
                    </div>
                </section>
            )}

            {activeTab === 'audit' && (
            <section
                className="admin-panel admin-audit-panel"
                role="tabpanel"
                id="tenant-panel-audit"
                aria-labelledby="tenant-tab-audit"
            >
                <div className="admin-panel-heading">
                    <div>
                        <h3>Admin audit logs</h3>
                        <span>Tenant actions · newest first</span>
                    </div>
                    <button
                        type="button"
                        className="admin-secondary-button"
                        onClick={() => void loadAuditLogs()}
                        disabled={isLoadingAudit}
                    >
                        Refresh
                    </button>
                </div>

                {auditError && (
                    <p className="dashboard-alert" role="alert">{auditError}</p>
                )}
                {isLoadingAudit ? (
                    <p className="admin-empty">Loading audit logs...</p>
                ) : auditError ? (
                    <p className="admin-empty">Audit logs could not be loaded.</p>
                ) : auditLogs.length === 0 ? (
                    <p className="admin-empty">No admin actions recorded yet.</p>
                ) : (
                    <div className="admin-audit-list">
                        {auditLogs.map((entry) => {
                            const target = entry.target_user_id !== null
                                ? `User #${entry.target_user_id}`
                                : entry.target_account_id !== null
                                    ? `Account #${entry.target_account_id}`
                                    : entry.target_branch_id !== null
                                        ? `Branch #${entry.target_branch_id}`
                                        : entry.target_transaction_id !== null
                                        ? `Transaction REF-${String(entry.target_transaction_id).padStart(4, '0')}`
                                            : 'Unknown target';
                            const roleChange =
                                entry.old_role !== null && entry.new_role !== null;
                            const freezeChange =
                                entry.old_is_frozen !== null &&
                                entry.new_is_frozen !== null;

                            return (
                                <article className="admin-audit-row" key={entry.id}>
                                    <div className="admin-audit-main">
                                        <strong>{entry.action.replaceAll('_', ' ')}</strong>
                                        <span>{target} · Admin #{entry.actor_user_id}</span>
                                        {roleChange && (
                                            <small>Role: {entry.old_role} → {entry.new_role}</small>
                                        )}
                                        {freezeChange && (
                                            <small>
                                                Status: {entry.old_is_frozen ? 'Frozen' : 'Active'} → {entry.new_is_frozen ? 'Frozen' : 'Active'}
                                            </small>
                                        )}
                                    </div>
                                    <time dateTime={entry.created_at}>
                                        {new Date(entry.created_at).toLocaleString()}
                                    </time>
                                </article>
                            );
                        })}
                    </div>
                )}

                <div className="admin-page-controls">
                    <button
                        type="button"
                        className="admin-secondary-button"
                        onClick={() => setAuditOffset((offset) => Math.max(0, offset - 50))}
                        disabled={auditOffset === 0 || isLoadingAudit}
                    >
                        Previous
                    </button>
                    <span>
                        {auditLogs.length === 0
                            ? 'No actions on this page'
                            : `Showing ${auditOffset + 1}–${auditOffset + auditLogs.length}`}
                    </span>
                    <button
                        type="button"
                        className="admin-secondary-button"
                        onClick={() => setAuditOffset((offset) => offset + 50)}
                        disabled={auditLogs.length < 50 || isLoadingAudit}
                    >
                        Next
                    </button>
                </div>
            </section>
            )}
        </section>
    );
}

export default AdminManagement;
