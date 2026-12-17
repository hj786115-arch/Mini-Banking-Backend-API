import type { AuthenticatedUser } from '../types/auth';
import { authorizedFetch } from './apiClient';

export async function getAuthenticatedUser(): Promise<AuthenticatedUser> {
    const response = await authorizedFetch('/auth/me', {
        method: 'GET',
    });
    const data: unknown = await response.json();

    if (!response.ok) {
        const detail =
            typeof data === 'object' &&
            data !== null &&
            'detail' in data &&
            typeof data.detail === 'string'
                ? data.detail
                : 'Unable to load your profile';
        throw new Error(detail);
    }

    return data as AuthenticatedUser;
}
