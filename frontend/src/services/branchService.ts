import type { BranchResponse } from '../types/branch';

const API_URL = import.meta.env.VITE_API_URL;

// GET ALL BANK BRANCHES
export async function getBranches(): Promise<BranchResponse[]> {
    if (!API_URL) {
        throw new Error('API URL is missing in .env');
    }

    const response = await fetch(`${API_URL}/branches`, {
        method: 'GET',
        headers: {
            'Accept': 'application/json',
        },
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(
            data.detail || data.message || 'Unable to load branches'
        );
    }

    return data as BranchResponse[];
}
