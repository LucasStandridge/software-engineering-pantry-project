/**
 * Send an API request using the explicitly supplied session token.
 * Never silently switch identities during an operation.
 */
export async function authenticatedFetch(token, url, options = {}) {
    if (!token) {
        throw new Error("Authentication required");
    }

    const headers = new Headers(options.headers);
    headers.set("Authorization", `Bearer ${token}`);

    return fetch(url, {
        ...options,
        headers,
    });
}
