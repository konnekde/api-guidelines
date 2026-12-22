# konnek API guide: outline and key rules (draft for review, 2026-12-22)

Audience: small SaaS developers. English first, then German. To be published by konnek. Levels: **must**, **should**, **don't**.

**Security has its own page: [security.md](security.md).** Login, tokens, API keys, access checks, webhook signing and rate limits are covered there and not repeated here. An API that follows only this guide is not secure.

Sources: [AIP](https://google.aip.dev) = Google API Improvement Proposals, [RFC](https://www.rfc-editor.org) = document of the internet standards body IETF, [Standard Webhooks](https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md) = open industry specification for webhooks, version 1.0.0, [konnek](https://konnek.de) = our own rule, from our integration work. Where a source only allows or recommends something and we go further, the rule says so.

## 1. Resources, URLs, methods
- must: name resources as plural nouns (`/contacts/{id}`) [AIP-122]
- must: send IDs as strings [AIP-122 recommends it, konnek requires it]
- must: offer get and list for each resource [AIP-121]
- should: offer create, update and delete for each resource [AIP-133 to 135]
- should: update partially with PATCH [AIP-134]
- must: define what PATCH does: a missing field stays unchanged, `null` clears it, arrays are replaced as a whole [RFC 7396]
- don't: change data with GET [RFC 9110 §9.2.1]
- don't: call the same thing differently in the schema and in the URL [konnek]

## 2. Data, lists, sync
- must: paginate every list from the start, with a default and maximum page size [AIP-158]
- must: use opaque page tokens; only an empty next token means the end, not a short or empty page [AIP-158]
- must: give every list a fixed order with a unique tie-breaker, for example change time, then ID [konnek]
- must: set the change time on the server and update it on every visible change [AIP-148]
- should: filter by "changed since" [konnek]
- must: document how integrators can detect deleted records [konnek]
- should: accept the caller's own external ID and filter by it [konnek]
- should: keep the external ID unique per customer; answer a duplicate create with 409 and the ID of the existing record [RFC 9110 §15.5.10, AIP-133, konnek]
- should: return an `ETag` and honour `If-Match`; answer 412 if the record has changed since [RFC 9110 §13.1.1, §15.5.13]
- should: send times in UTC, ending in `Z`; names like `create_time` [RFC 3339, AIP-142]
- don't: accept a wrong value or an unknown field and carry on silently; answer with 400 [konnek]

## 3. Errors, limits, retries
- must: use correct status codes [RFC 9110]; for 401, 403 and 404 see [security.md](security.md)
- should: return errors as `application/problem+json` with a stable `type` [RFC 9457]
- should: name every invalid field in a validation error, with the reason [RFC 9457 §3]
- should: send a request ID in every response, errors included, that integrators can quote to support [konnek]
- should: on 429 and 503, send `Retry-After` [RFC 9110 §10.2.3; for 429, RFC 6585 only allows it and konnek recommends it]
- should: publish the rate limits as numbers [konnek]
- should: accept an idempotency key so a repeated create does not create twice [AIP-155 allows it, konnek recommends it]

## 4. Webhooks
Signing, signature checks, credentials in payloads and safe target addresses: see [security.md](security.md).

- should: retry with growing delays over days; same event ID on every retry [Standard Webhooks]
- must: document that events can arrive twice or out of order, and that receivers recognise duplicates by the event ID [Standard Webhooks for duplicates, konnek for order]
- must: publish the timeout (15 to 30 seconds recommended), accept any 2xx as success, and tell receivers to answer first and process later [Standard Webhooks recommends it, konnek requires it]
- should: show failed deliveries and let integrators resend them by hand [Standard Webhooks]
- should: offer a way to fetch what was missed, since subscriptions can be disabled [konnek]
- don't: send short-lived download links without documenting their lifetime [konnek]

## 5. Versioning, documentation, test access
- must: major version in the path (`/v1`); breaking changes only in a new version [AIP-185, AIP-180]
- must: publish what counts as a breaking change; use the list below [AIP-180, konnek]
- must: announce shutdowns and publish your own transition period for old versions [AIP-185]
- should: publish an OpenAPI description; documentation readable without login [konnek]
- should: offer free test access without a review process [konnek]
- should: publish a dated changelog, a status page and a technical contact [konnek]

**Breaking:**
- removing or renaming an endpoint, a field or an enum value
- changing the type or format of a field, or a default value
- adding a required field, or making an optional one required
- adding stricter validation, so reject wrong values and unknown fields from day one
- adding pagination to a list that used to return everything

**Not breaking:**
- new endpoints and new optional fields
- new enum values in responses, if the documentation has said from the start that they can appear [AIP-126, AIP-180]

## 6. One-page checklist
To be written last, from the rules above and those in [security.md](security.md).

## Where we differ from Google
- Errors: Google has its own error format [AIP-193]; we use the IETF one (RFC 9457).
- PATCH: Google uses field masks [AIP-134]; we use JSON Merge Patch (RFC 7396).
- Records of other customers: Google answers 403 [AIP-211]; we answer 404, see [security.md](security.md).
- Authentication and webhooks: taken from other standards, not from the Google guide.
- gRPC and protobuf specifics are left out.

## Licence
The texts of this guide are licensed under the Apache License 2.0. The design of the rendered page, the logo and the name are proprietary to [konnek](https://konnek.de) and not covered by that licence.

AIP content is CC BY 4.0, code samples Apache 2.0. We credit Google, link the source and say that we changed it. For the OWASP sources, see the licence note in [security.md](security.md).

## Left out on purpose (decided 2026-12-22)
- Notice by email before a failing webhook is disabled
- Which errors can be retried
- Money amounts and dates without a time
- EU Data Act information box
