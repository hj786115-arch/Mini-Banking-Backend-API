export interface AdminUserResponse {
    id: number;
    name: string;
    email: string;
    role: 'user' | 'admin';
    is_verified: boolean;
    tenant_id: number;
    branch_id: number | null;
}

export interface AdminRoleChangeResponse {
    message: string;
    user_id: number;
    role: 'user' | 'admin';
}

export interface AdminAuditLogResponse {
    id: number;
    actor_user_id: number;
    target_user_id: number | null;
    target_account_id: number | null;
    target_transaction_id: number | null;
    target_branch_id: number | null;
    tenant_id: number;
    action: string;
    old_role: string | null;
    new_role: string | null;
    old_is_frozen: boolean | null;
    new_is_frozen: boolean | null;
    created_at: string;
}
