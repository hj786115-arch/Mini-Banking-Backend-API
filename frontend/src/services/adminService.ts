import type {
    AdminAuditLogResponse,
    AdminRoleChangeResponse,
    AdminUserResponse,
} from '../types/admin';
import type { BranchResponse } from '../types/branch';
import { authorizedFetch } from './apiClient';

async function handleAdminResponse<T>(response: Response): Promise<T> {
    const data: unknown = await response.json();

    if (!response.ok) {
        const detail =
            typeof data === 'object' &&
            data !== null &&
            'detail' in data &&
            typeof data.detail === 'string'
                ? data.detail
                : 'Unable to complete the admin request';
        throw new Error(detail);
    }

    return data as T;
}

export async function getTenantUsers(
    offset: number,
): Promise<AdminUserResponse[]> {
    const response = await authorizedFetch(
        `/admin/users?limit=100&offset=${offset}`,
    );
    return handleAdminResponse<AdminUserResponse[]>(response);
}

export async function getTenantBranches(
    offset: number,
): Promise<BranchResponse[]> {
    const response = await authorizedFetch(
        `/admin/branches?limit=100&offset=${offset}`,
    );
    return handleAdminResponse<BranchResponse[]>(response);
}

export async function getTenantAuditLogs(
    offset: number,
): Promise<AdminAuditLogResponse[]> {
    const response = await authorizedFetch(
        `/admin/audit-logs?limit=50&offset=${offset}`,
    );
    return handleAdminResponse<AdminAuditLogResponse[]>(response);
}

export async function changeUserRole(
    userId: number,
    newRole: AdminUserResponse['role'],
    currentPassword: string,
): Promise<AdminRoleChangeResponse> {
    const response = await authorizedFetch(`/admin/users/${userId}/role`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            new_role: newRole,
            current_password: currentPassword,
        }),
    });
    return handleAdminResponse<AdminRoleChangeResponse>(response);
}

export async function createTenantBranch(
    branch: Pick<BranchResponse, 'name' | 'code' | 'city'>,
): Promise<BranchResponse> {
    const response = await authorizedFetch('/admin/branches', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(branch),
    });
    return handleAdminResponse<BranchResponse>(response);
}

export async function updateTenantBranch(
    branchId: number,
    branch: Partial<Pick<BranchResponse, 'name' | 'code' | 'city'>>,
): Promise<BranchResponse> {
    const response = await authorizedFetch(`/admin/branches/${branchId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(branch),
    });
    return handleAdminResponse<BranchResponse>(response);
}
