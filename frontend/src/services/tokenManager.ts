// Access token memory mein store hoga.
// Browser refresh hone par ye automatically clear ho jayega.

let accessToken: string | null = null;


// Access token save karna
export function setAccessToken(token: string): void {
    accessToken = token;
}


// Access token read karna
export function getAccessToken(): string | null {
    return accessToken;
}


// Access token clear karna
export function clearAccessToken(): void {
    accessToken = null;
}
