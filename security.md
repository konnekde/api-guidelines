# konnek API guide: security page (draft for review, 2026-12-22)

Companion to the [API guide](outline.md), for the same audience. Levels: **must**, **should**, **don't**. Each rule lives in one place only: security rules here, everything else in the guide.

Sources: [RFC](https://www.rfc-editor.org) = document of the internet standards body IETF, [OWASP API1 to API10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) = OWASP API Security Top 10 (2023), [OWASP ASVS](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en) = OWASP Application Security Verification Standard 5.0.0, [Standard Webhooks](https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md) = open industry specification for webhooks, version 1.0.0, [konnek](https://konnek.de) = our own rule, from our integration work. Where a source only allows or recommends something and we go further, the rule says so.

## 1. Access to records
- must: check on every request that the caller may access this exact record and this customer's data, including IDs in the body, in filters and in page tokens [OWASP API1, OWASP ASVS 8.2.2, OWASP ASVS 8.4.1]
- must: answer 404 for another customer's record, exactly as if it did not exist [RFC 9110 §15.5.4 allows it, konnek requires it]
- must: use 403 only when the credential is valid but lacks a permission, and name the missing permission (`insufficient_scope`) [RFC 6750 §3.1 recommends it, konnek requires it]
- must: return only fields you have deliberately released, never the whole internal record [OWASP API3, OWASP ASVS 15.3.1]

## 2. Missing or bad tokens
- must: answer every bad token or API key with 401, a `WWW-Authenticate` header with `error="invalid_token"`, and a request ID [RFC 9110 §15.5.2; RFC 6750 §3 recommends the error code, konnek requires it]
- don't: tell the caller whether it is unknown, expired or revoked; write the exact reason to your log under the request ID [konnek]
- must: if no credential was sent, answer 401 with a `WWW-Authenticate` header but no error code [RFC 9110 §15.5.2; RFC 6750 §3.1 recommends leaving out the code, konnek requires it]

Example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Request-Id: req_7f3a
```

The OAuth token endpoint is different: it uses the error codes of RFC 6749 §5.2, such as `invalid_grant`. This is how clients find out what to do: on `invalid_token` they refresh once, and on `invalid_grant` they ask the customer to connect again.

## 3. Login, tokens, API keys
- must: HTTPS only, with TLS 1.2 or newer [RFC 6750 §5.3, RFC 9325]
- don't: redirect API calls from HTTP to HTTPS; refuse them, because the token has already been sent unencrypted [RFC 10095, OWASP ASVS 4.1.2]
- must: if you do answer over plain HTTP, send 403 to every request with a credential, with the same response whether it is valid or not [RFC 10095 §2.4 recommends the 403, konnek requires it]
- don't: put access tokens, refresh tokens, API keys or secrets in the URL [RFC 9700 §4.3.2, OWASP ASVS 14.2.1]
- should: use the OAuth 2.0 authorization code flow for access on a user's behalf [RFC 9700 §2.1]
- must: support and enforce PKCE (S256) in that flow [RFC 9700 §2.1.1]
- must: match redirect URIs exactly; the only exception is the port of localhost addresses for native apps [RFC 9700 §2.1]
- must: rotate or bind the refresh tokens of public clients [RFC 9700 §2.2.2]
- don't: use the password grant [RFC 9700 §2.4] or the implicit grant [RFC 9700 §2.1.2 advises against it, konnek rules it out]
- don't: rename OAuth parameters or invent your own token renewal [konnek]
- should: use OAuth client credentials for server to server [konnek]
- must: if you offer API keys as a fallback, follow all of these rules:
  - random, at least 128 bits [RFC 6819 §5.1.4.2.2]
  - limited in scope and revocable [konnek]
  - shown only once and stored only as a hash [RFC 6819 §5.1.4.1.3, konnek]
  - two keys can be active at once, so they can be changed without downtime [konnek]
  - for client systems, never for signing in users [OWASP API2]
- should: keep access tokens short-lived (one hour or less) and return `expires_in` [RFC 6750 §5.3, RFC 6749 §5.1]
- should: let unused refresh tokens expire, and document when they do [RFC 9700 §4.14.2; konnek for documenting it]
- should: offer narrow permissions (scopes), at least separate ones for reading and writing [RFC 9700 §2.3, konnek]
- should: let customers and clients revoke access at any time [RFC 7009, OWASP ASVS 10.4.9]

## 4. Webhooks
- must: sign every delivery (event ID, timestamp, body) [Standard Webhooks]
- should: allow two secrets during rotation [Standard Webhooks]
- must: document how receivers check the signature: use the raw body, compare in constant time, reject old timestamps [Standard Webhooks, konnek for documenting it]
- don't: put credentials in the payload [konnek]
- must: deliver only to public HTTPS addresses, check the resolved IP address on every delivery, and don't follow redirects [OWASP API7 and Standard Webhooks recommend it, konnek requires it]

## 5. Limits, errors, logs
- must: limit requests per credential, and limit the size of requests and uploads [OWASP API4]
- don't: put stack traces, database queries or other internals in error responses [OWASP ASVS 16.5.1]
- don't: put keys, tokens or secrets in error responses or logs [OWASP ASVS 16.5.1, OWASP ASVS 16.2.5]

## Licence
The texts of this guide are licensed under the Apache License 2.0. The design of the rendered page, the logo and the name are proprietary to [konnek](https://konnek.de) and not covered by that licence.

OWASP texts are CC BY-SA 4.0: adapted or translated passages must carry the same licence. We therefore write these rules in our own words and cite OWASP. RFC text may be quoted unchanged with credit.

## Links
- OWASP API Security Top 10 (2023): https://owasp.org/API-Security/editions/2023/en/0x11-t10/
- OWASP ASVS 5.0.0: https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en
- RFC 10095, Protecting Credentials with HTTP APIs: https://www.rfc-editor.org/rfc/rfc10095.html
- RFC 9325, Recommendations for Secure Use of TLS: https://www.rfc-editor.org/rfc/rfc9325.html
- RFC 9700, Best Current Practice for OAuth 2.0 Security: https://www.rfc-editor.org/rfc/rfc9700.html
- Standard Webhooks: https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md
