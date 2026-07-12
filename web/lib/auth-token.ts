/**
 * In-memory access-token holder (SEC-2: the JWT never touches localStorage;
 * a page reload restores the session via the refresh cookie instead).
 */
let accessToken: string | null = null;

export function getAccessToken(): string | null {
  return accessToken;
}

export function setAccessToken(token: string | null): void {
  accessToken = token;
}
