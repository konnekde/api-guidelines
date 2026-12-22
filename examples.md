# Examples for the konnek API guide

One example per rule in [outline.md](outline.md) and [security.md](security.md). `render/render.py` shows each one under its rule. Every heading is the number of the rule and its first words; if they no longer match, for example after a rule was inserted, the renderer stops and says which one. All names, IDs, tokens and secrets are invented.

## G1.1 name resources as plural nouns
The URL names a thing, the HTTP method says what happens to it. Someone who knows one resource can then guess the others.

```http
GET    /v1/contacts          list contacts
POST   /v1/contacts          create a contact
GET    /v1/contacts/c_8f2k   get one contact

Avoid:
GET    /v1/getContact?id=c_8f2k
POST   /v1/contact/create
```

## G1.2 send IDs as strings
JavaScript and some other languages lose precision when they read large JSON numbers: `9007199254740993` becomes `9007199254740992`, and the integrator asks for the wrong record. Strings also let you change the format of your IDs later.

```json
{ "id": "9007199254740993", "company_id": "42" }
```

## G1.3 offer get and list
With list, an integrator can do a first full import. With get, they can check a single record after a change. If either one is missing, they have to build a detour.

```http
GET /v1/contacts?page_size=100   many contacts, page by page
GET /v1/contacts/c_8f2k          exactly one contact
```

A resource that exists only once, such as the account settings, needs no list.

## G1.4 offer create, update and delete
Use the same pattern for every resource, so that integrators write the code only once.

```http
POST   /v1/contacts          201 Created, with the new record
PATCH  /v1/contacts/c_8f2k   200 OK, with the changed record
DELETE /v1/contacts/c_8f2k   204 No Content
```

If a resource can't be changed, for example a sent invoice, say so in the documentation and answer 405.

## G1.5 update partially with PATCH
The integrator sends only what changed. With PUT they would have to send the whole record, and would delete fields they don't know about.

```http
PATCH /v1/contacts/c_8f2k
Content-Type: application/merge-patch+json

{ "phone": "+49 30 1234567" }
```

The name, the address and everything else stay as they are.

## G1.6 define what PATCH does
Stored so far:

```json
{ "name": "Ada Beispiel", "phone": "+49 30 1234567", "tags": ["customer", "berlin"] }
```

The integrator sends:

```json
{ "phone": null, "tags": ["customer"] }
```

Result: `name` was missing and stays. `phone` was `null` and is cleared. `tags` is replaced as a whole, so "berlin" is gone.

```json
{ "name": "Ada Beispiel", "tags": ["customer"] }
```

## G1.7 change data with GET
Browsers, proxies, link previews and crawlers call GET addresses on their own and repeat them. A link like the first one can delete a record just because someone pasted it into a chat.

```http
Avoid:
GET /v1/contacts/c_8f2k/delete

Better:
DELETE /v1/contacts/c_8f2k
```

## G1.8 call the same thing differently
If the URL says `contacts`, the fields and the documentation should not say "person" or "client". Otherwise integrators can't tell whether these are one thing or three.

```http
Avoid:
GET /v1/contacts/c_8f2k
{ "person_id": "c_8f2k", "client_type": "lead" }

Better:
GET /v1/contacts/c_8f2k
{ "id": "c_8f2k", "contact_type": "lead" }
```

## G2.1 paginate every list
A list with 20 entries today can have 200,000 in two years. Adding pages later breaks every integration that expects the full list.

```http
GET /v1/contacts?page_size=100

{
  "contacts": [ { "id": "c_8f2k" }, { "id": "c_8f2m" } ],
  "next_page_token": "b3BhcXVlLXRva2Vu"
}
```

Document it like this: "Default 50, maximum 200. Larger values are reduced to 200."

## G2.2 use opaque page tokens
Integrators pass the token back unchanged and don't look inside. That way you can change how paging works without breaking anyone. The loop on their side:

```python
token = ""
while True:
    page = get("/v1/contacts", page_size=100, page_token=token)
    save(page["contacts"])          # may be empty, that is not the end
    token = page["next_page_token"]
    if not token:
        break                       # only this is the end
```

## G2.3 give every list a fixed order
Three contacts have the same change time, and a page ends in the middle of them. Without a tie-breaker the database may return them in a different order next time, and one of them never appears.

```sql
SELECT * FROM contacts
WHERE customer_id = :customer
  AND (update_time, id) > (:last_update_time, :last_id)
ORDER BY update_time, id
LIMIT 100;
```

The page token holds the last `update_time` and `id`. If a record changes during paging, it moves to the end and appears a second time, but it isn't lost.

## G2.4 set the change time on the server
Clocks on other systems can be wrong, so ignore a change time sent by the caller. Update it for every change that is visible through the API, including those made in your user interface, by an import or by a background job.

```http
09:00  Contact created through the API     update_time 09:00
09:30  Phone changed in the user interface update_time 09:30
10:00  Tag added by an import              update_time 10:00
```

If the import forgets the change time, "changed since 09:45" doesn't return the contact, and the other system never learns about the tag.

## G2.5 filter by "changed since"
The integrator remembers when the last sync started and asks only for newer changes. Instead of 50,000 contacts, they fetch the 12 that changed.

```http
GET /v1/contacts?changed_since=2026-12-22T09:00:00Z&page_size=100
```

Recommend going back a few minutes further than the last sync, so that changes saved at the same moment aren't missed. Receiving a record twice does no harm.

## G2.6 document how integrators can detect deleted records
A deleted contact simply disappears from "changed since", so the other system keeps it forever. Describe the way that works in your API, for example:

- "Deleted contacts appear in the changes list for 90 days with `delete_time`."
- "We send the event `contact.deleted`. Missed events can be fetched for 30 days."
- "Deletions are not reported. Compare the full list of IDs once a day."

If deleted records stay in the list, one looks like this:

```json
{ "id": "c_8f2k", "delete_time": "2026-12-22T09:30:00Z" }
```

## G2.7 accept the caller's own external ID
The shop knows the contact as "shop-1001", your system as "c_8f2k". If you store both, the integrator doesn't need a mapping table of their own.

```http
POST /v1/contacts
{ "external_id": "shop-1001", "name": "Ada Beispiel" }

GET /v1/contacts?external_id=shop-1001
```

## G2.8 keep the external ID unique per customer
The integrator creates a contact, but the connection breaks before the answer arrives. They try again and learn that the contact already exists, and under which ID.

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/errors/duplicate-external-id",
  "title": "A contact with this external ID already exists",
  "status": 409,
  "existing_id": "c_8f2k"
}
```

Check only within the same customer. Two customers may both use "shop-1001", and neither may learn about the other's records.

## G2.9 return an `ETag`
Two systems read the same contact. The first one saves, and the second one would overwrite that change without noticing. The version tag prevents this:

```http
GET /v1/contacts/c_8f2k
200 OK
ETag: "v7"

PATCH /v1/contacts/c_8f2k
If-Match: "v7"
{ "phone": "+49 30 7654321" }

412 Precondition Failed      someone else saved v8 in the meantime
```

The integrator then loads the record again, merges the changes and saves with `"v8"`. Without `If-Match`, saving works as usual.

## G2.10 send times in UTC
`2026-10-25T02:30:00` exists twice in Germany, because the clocks go back that night. With UTC there is no doubt.

```json
{
  "create_time": "2026-10-25T00:30:00Z",
  "update_time": "2026-12-22T09:30:00Z"
}
```

Avoid `"22.12.2026 10:30"` and times without a `Z`. Converting to local time is the job of the user interface.

## G2.11 accept a wrong value or an unknown field
The integrator mistypes `phone` as `phnoe`. If the API answers 200, everyone believes the number was saved. The gap shows up weeks later.

```http
PATCH /v1/contacts/c_8f2k
{ "phnoe": "+49 30 1234567" }

HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.com/errors/validation",
  "title": "The request contains invalid fields",
  "status": 400,
  "errors": [ { "pointer": "#/phnoe", "detail": "unknown field" } ]
}
```

## G3.1 use correct status codes
Integrations decide by the status code whether to go on, try again or stop. An error sent with 200 looks like a success to them.

```http
Avoid:
HTTP/1.1 200 OK
{ "success": false, "message": "not found" }
```

The ones you need most often:

- `200`, `201`, `204`: worked; created; worked, with nothing to return
- `400`: the request is wrong, and repeating it won't help
- `409`, `412`: conflict with the current state of the record
- `429`, `503`: try again later
- `500`: a fault on your side

## G3.2 return errors as `application/problem+json`
Programs read `type`, people read `title` and `detail`. You can reword the texts at any time, but `type` never changes.

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/errors/contact-locked",
  "title": "The contact is locked",
  "status": 409,
  "detail": "An import is running. Try again when it has finished."
}
```

It helps if the address in `type` leads to a page that explains the error.

## G3.3 name every invalid field
Report all errors at once. Otherwise the user corrects one field, sends the form again and only then hears about the next one.

```json
{
  "type": "https://api.example.com/errors/validation",
  "title": "The request contains invalid fields",
  "status": 400,
  "errors": [
    { "pointer": "#/email", "detail": "is not a valid email address" },
    { "pointer": "#/address/country", "detail": "must be a two-letter country code such as DE" }
  ]
}
```

`pointer` shows where the field is, even in nested data.

## G3.4 send a request ID in every response
```http
HTTP/1.1 500 Internal Server Error
Request-Id: req_7f3a
```

The integrator writes to support: "req_7f3a failed." You search your log for exactly this ID and find the cause, without asking for the time, the customer or the data that was sent. Create the ID yourself for every request.

## G3.5 on 429 and 503, send `Retry-After`
Without this header, integrations guess: some wait too long, others keep trying every second and add to the load.

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
```

This means: try again in 30 seconds. For planned maintenance, send the same header with 503.

## G3.6 publish the rate limits as numbers
"Please use the API responsibly" doesn't help anyone plan. With numbers, an integrator can work out whether a first import of 50,000 contacts takes ten minutes or two days.

- 100 requests per minute for each access token
- at most 200 records per page
- at most 1 MB per request

At 200 records per page, 50,000 contacts need 250 requests, so at least two and a half minutes.

## G3.7 accept an idempotency key
The integrator creates an invoice, and the connection breaks. Did it work? They send the same request again with the same key. You recognise the key and return the first answer instead of creating a second invoice.

```http
POST /v1/invoices
Idempotency-Key: 5f0c2f6e-6c0b-4b7e-9a53-0d6c1f1f8a11

{ "contact_id": "c_8f2k", "amount": "119.00", "currency": "EUR" }
```

Document how long you remember a key, for example 24 hours. Store it separately for each customer.

## G4.1 retry with growing delays
The receiver is down for a weekend. With delays that grow, the events still arrive on Monday, and the server isn't flooded when it comes back.

```http
Attempt   Delay         Event ID
1         immediately   evt_51x
2         5 seconds     evt_51x
3         5 minutes     evt_51x
4         30 minutes    evt_51x
5         2 hours       evt_51x
6         5 hours       evt_51x
7         10 hours      evt_51x
8         14 hours      evt_51x
9         20 hours      evt_51x
10        24 hours      evt_51x
```

This is the example schedule from [Standard Webhooks](https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md), about three days in total. Vary the delays a little at random, so that not all retries start at the same moment.

## G4.2 document that events can arrive twice or out of order
Twice: the receiver processed the event, but its answer got lost, so you send it again. Out of order: the first attempt of event 1 failed, and event 2 overtook it.

```python
def handle(event):
    if already_processed(event["id"]):
        return                                  # seen before, nothing to do
    contact = get("/v1/contacts/" + event["data"]["id"])
    save(contact)                               # the current state, not the state in the event
    mark_processed(event["id"])
```

Fetching the current record makes the order unimportant. Put a receiver like this in your documentation.

## G4.3 publish the timeout
If the receiver first creates the invoice and then answers, that may take 40 seconds. You have given up by then and send the event again, although everything worked.

```http
1. Receive the event and check the signature
2. Store it in a queue
3. Answer 204 straight away, within the 15 seconds you published
4. Process the event afterwards
```

Count every status from 200 to 299 as success. Some frameworks answer 200, others 202 or 204.

## G4.4 show failed deliveries
A list in your user interface or in the API answers most support questions before they are asked:

```http
Time    Event     Type              Answer         Action
09:30   evt_51x   contact.updated   500            Resend
09:31   evt_51y   contact.created   Timeout, 15 s  Resend
09:45   evt_51z   contact.deleted   204
```

After fixing a fault, the integrator can resend a whole period, for example everything since 09:00.

## G4.5 offer a way to fetch what was missed
The receiver was down for four days, and all retries are used up. Without a second way, those changes are lost.

```http
GET /v1/events?after=evt_51x&page_size=100
```

If you don't store events, a reliable "changed since" filter does the same job. In that case say in the documentation: "After an outage, fetch the changes since the last event you received."

## G4.6 send short-lived download links
The event contains a link to a PDF that works for ten minutes. The receiver processes its queue an hour later and gets an error that nobody understands.

```json
{
  "type": "document.created",
  "data": {
    "id": "d_77a",
    "download_url": "https://files.example.com/d_77a?sig=example",
    "download_url_expire_time": "2026-12-22T10:30:00Z"
  }
}
```

Better still, send only the ID. The receiver then fetches a fresh link with its own token when it needs the file.

## G5.1 major version in the path
```http
https://api.example.com/v1/contacts   stays as it is
https://api.example.com/v2/contacts   may be different
```

Integrators switch when they are ready, one call at a time if they like. New optional fields go into `v1` and don't need a new version, so don't use numbers such as `/v1.3`.

## G5.2 publish what counts as a breaking change
Integrators then know what they have to be prepared for, and your own team knows when it needs a new version. A small change can have large effects:

```http
Before:  { "phone": "+49 30 1234567" }
After:   { "phones": ["+49 30 1234567"] }     breaking: the field was renamed

After:   { "phone": "+49 30 1234567",
           "phones": ["+49 30 1234567"] }     not breaking: a new field was added
```

## G5.3 announce shutdowns
For example: "Every version keeps running for at least 12 months after its successor is released." Choose a period that you can keep, then announce every shutdown by email and in the changelog. You can also announce it in every response of the old version:

```http
HTTP/1.1 200 OK
Deprecation: @1801440000
Sunset: Tue, 01 Feb 2028 00:00:00 GMT
```

This means: outdated since 1 February 2027, switched off on 1 February 2028 (RFC 9745 and RFC 8594).

## G5.4 publish an OpenAPI description
From this file, integrators can generate a client, test calls and compare versions. Offer it as a download, for example at `https://api.example.com/v1/openapi.json`.

```yaml
openapi: 3.1.0
info:
  title: Example API
  version: "1"
paths:
  /contacts/{id}:
    get:
      summary: Get one contact
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string }
      responses:
        "200":
          description: The contact
        "404":
          description: Not found
```

If the documentation is behind a login, developers can't check whether your API suits them before they buy, and search engines can't find it.

## G5.5 offer free test access
A good test: can a developer make their first successful call within ten minutes, without talking to anyone?

- Sign up with an email address and get a test account at once.
- The account contains invented sample data, never real customer data.
- Test and live access use different credentials, so nobody deletes real contacts by mistake.
- There is a way to trigger every webhook by hand.

## G5.6 publish a dated changelog
```http
2026-12-22  Added    contacts: new optional field "language"
2026-12-15  Fixed    changed_since now also returns contacts changed by an import
2026-12-01  Planned  v1 will be switched off on 1 February 2028
```

The status page answers "is it me or is it them?" within seconds. The technical contact should be an address that reaches someone who knows the API, not the general sales inbox.

## S1.1 check on every request
Customer A is signed in correctly and simply tries out the ID of a contact that belongs to customer B. The token is valid, so checking the token alone is not enough.

```sql
-- wrong: finds the contact of any customer
SELECT * FROM contacts WHERE id = :id;

-- right: the customer comes from the token, never from the request
SELECT * FROM contacts WHERE id = :id AND customer_id = :customer_from_token;
```

The same goes for IDs in other places, for example `{ "company_id": "co_99" }` when creating a contact. Write a test for every endpoint in which customer A asks for a record of customer B.

## S1.2 answer 404 for another customer's record
Both answers must be the same, except for the request ID. If one of them said 403, a stranger could find out which IDs exist.

```http
GET /v1/contacts/c_doesnotexist     404 Not Found
GET /v1/contacts/c_ofcustomerB      404 Not Found

{
  "type": "https://api.example.com/errors/not-found",
  "title": "Not found",
  "status": 404
}
```

Write the real reason to your log. Many such requests from one customer can be an attack.

## S1.3 use 403 only when the credential is valid
The token may read contacts but not change them. Refreshing the token doesn't help here, and the integrator has to see that.

```http
PATCH /v1/contacts/c_8f2k

HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="contacts:write"
Request-Id: req_7f3b
```

The integrator now knows which permission is missing, and can ask the customer for it.

## S1.4 return only fields you have deliberately released
If the code turns the whole database record into JSON, every new column appears in the API, including the internal note that a colleague adds next year.

```python
# wrong: returns everything, now and in the future
return contact.to_dict()

# right: a list of released fields
return {"id": contact.id, "name": contact.name, "phone": contact.phone}
```

A test that compares the fields of the response with a fixed list notices when one is added by accident.

## S2.1 answer every bad token or API key with 401
Whether the token is unknown, expired or revoked, the answer is always the same:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/problem+json
Request-Id: req_7f3a

{
  "type": "https://api.example.com/errors/invalid-token",
  "title": "The access token is not valid",
  "status": 401
}
```

An OAuth client now refreshes its token once and repeats the request. If your own token check is down, answer 503 instead: with 401, integrations would drop connections that are perfectly fine.

## S2.2 tell the caller whether it is unknown, expired or revoked
"This token was revoked" tells a thief that the stolen token was real once. The caller gets the general answer, and the details stay with you:

```http
To the caller:   401, error="invalid_token", Request-Id: req_7f3a

In your log:     req_7f3a  reason=revoked  customer=cu_12
                 token_sha256=9c1f…  (never the token itself)
```

If the integrator sends the request ID to support, you can see the reason and help.

## S2.3 if no credential was sent
Someone calls the API without a token, for example because they forgot the header. There is no token that could be invalid, so the answer names only the method you expect:

```http
GET /v1/contacts

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Request-Id: req_7f3c
```

This makes it easy to tell "header forgotten" from "token no longer valid".

## S3.1 HTTPS only
Over plain HTTP, anyone on the same network can read the token and use it. TLS 1.0 and 1.1 are outdated and must be switched off. In nginx:

```nginx
server {
    listen 443 ssl;
    server_name api.example.com;
    ssl_protocols TLSv1.2 TLSv1.3;
}
```

To check it, run `curl --tls-max 1.1 https://api.example.com/`. This has to fail.

## S3.2 redirect API calls from HTTP to HTTPS
The integrator mistypes the address as `http://`. With a redirect, everything seems to work, and the token travels unencrypted with every single request, for years.

```http
Avoid:
GET http://api.example.com/v1/contacts
Authorization: Bearer example-token        already readable by others

301 Moved Permanently
Location: https://api.example.com/v1/contacts
```

Best is not to open port 80 for the API at all. The first call then fails, and the mistake is noticed at once.

## S3.3 if you do answer over plain HTTP
Sometimes port 80 has to stay open, for example because a website runs under the same name. Then a request with a token gets a 403, without checking the token at all:

```http
GET http://api.example.com/v1/contacts
Authorization: Bearer any-token

HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type": "https://api.example.com/errors/https-required",
  "title": "Use HTTPS",
  "status": 403
}
```

If valid and invalid tokens got different answers, an attacker could test tokens this way.

## S3.4 put access tokens, refresh tokens, API keys or secrets in the URL
Addresses end up in server logs, browser histories and support tickets. Anyone who can read those has the token.

```http
Avoid:
GET /v1/contacts?api_key=example-key

Better:
GET /v1/contacts
Authorization: Bearer example-key
```

If an integrator does send a key in the URL, answer with an error, so that they notice it during development.

## S3.5 use the OAuth 2.0 authorization code flow
The customer signs in with you and never tells the integrator their password.

```http
1. The integrator sends the customer to your login page
   GET https://login.example.com/authorize?response_type=code
       &client_id=shop-sync
       &redirect_uri=https://shop.example.net/callback
       &scope=contacts:read
       &state=af0ifjsldkj
       &code_challenge=E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
       &code_challenge_method=S256

2. The customer signs in and agrees

3. You send the customer back with a code
   https://shop.example.net/callback?code=example-code&state=af0ifjsldkj

4. The integrator exchanges the code for tokens, server to server
   POST https://login.example.com/token
```

Return `state` unchanged. A maintained OAuth server is safer than one you write yourself.

## S3.6 support and enforce PKCE
PKCE makes a stolen code worthless. The integrator invents a random value and first sends only its hash. The value itself comes with the second request:

```http
In the browser:   code_challenge=E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
                  code_challenge_method=S256

Server to server: POST /token
                  grant_type=authorization_code
                  code=example-code
                  code_verifier=dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
```

You hash the `code_verifier` with SHA-256 and compare. If the two don't match, answer 400 with `invalid_grant`. Refuse a request without a `code_verifier` as well; otherwise the check can simply be skipped.

## S3.7 match redirect URIs exactly
Registered is `https://shop.example.net/callback`. Compare the whole text, without wildcards and without "starts with":

```http
https://shop.example.net/callback             allowed
https://shop.example.net/callback/            refused
https://shop.example.net/callback?next=x      refused
https://shop.example.net.evil.example/        refused
```

Otherwise an attacker can have the code sent to their own server. The exception for apps on a computer: with `http://127.0.0.1:49152/callback`, the port may be different each time.

## S3.8 rotate or bind the refresh tokens
Public clients are apps that can't keep a secret, for example in a browser or on a phone. With rotation, every refresh token works only once:

```http
1. The app sends refresh token A   and gets access token 1, refresh token B
2. The app sends refresh token B   and gets access token 2, refresh token C
3. A thief sends refresh token B   it was already used: revoke the connection
```

After step 3 the customer has to connect again, but the thief is locked out as well. Integrators that run on a server and have a client secret don't need rotation.

## S3.9 use the password grant
With the password grant, the customer types their password for your service into someone else's software. With the implicit grant, the access token appears in the browser's address bar.

```http
Avoid:
POST /token
grant_type=password&username=ada&password=example

GET /authorize?response_type=token

Better:
GET /authorize?response_type=code      see S3.5
```

For access without a user, use client credentials, see S3.11.

## S3.10 rename OAuth parameters
Ready-made OAuth libraries know only the standard names. With names of your own, every integrator has to write and maintain special code just for you.

```http
Avoid:
{ "token": "example", "validUntil": "22.12.2026 11:30", "renewKey": "example" }

Better:
{ "access_token": "example", "token_type": "Bearer", "expires_in": 3600, "refresh_token": "example" }
```

## S3.11 use OAuth client credentials
Two servers talk to each other, and no user is involved. The integrator exchanges its ID and secret for a token that expires after an hour:

```http
POST https://login.example.com/token
Authorization: Basic c2hvcC1zeW5jOmV4YW1wbGUtc2VjcmV0
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=contacts:read

HTTP/1.1 200 OK
{ "access_token": "example", "token_type": "Bearer", "expires_in": 3600 }
```

The secret is used only here. The API itself sees only the short-lived token, so a token from a log file is soon worthless.

## S3.12 if you offer API keys as a fallback
This is how a key can be created, shown once and stored:

```python
import hashlib, secrets

key = "example_live_" + secrets.token_urlsafe(32)     # 256 random bits
show_once(key)                                        # the customer copies it now
store(key_hash=hashlib.sha256(key.encode()).hexdigest(),
      hint=key[-4:],                                  # to recognise it in the list
      scopes=["contacts:read"])
```

Changing a key without downtime: create key 2, enter it in the integration, check that key 1 is no longer used, revoke key 1. The fixed beginning `example_live_` makes it easier to find a key that was published by mistake.

## S3.13 keep access tokens short-lived
A stolen token is then useful for an hour at most. With `expires_in`, the integrator knows when to refresh it and doesn't have to wait for an error.

```json
{
  "access_token": "example",
  "token_type": "Bearer",
  "expires_in": 3600,
  "refresh_token": "example"
}
```

`expires_in` is a number of seconds, not a date.

## S3.14 let unused refresh tokens expire
A connection that nobody has used for months is only a risk. Tell integrators exactly when it ends:

"A refresh token expires if it isn't used for 90 days. It also ends when the customer removes the connection or changes their password. The token endpoint then answers:"

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{ "error": "invalid_grant" }
```

An integration that runs only once a year now knows that it has to refresh its token in between.

## S3.15 offer narrow permissions
A report needs to read contacts, but not to delete them. If there is only "full access", one leaked token is enough to destroy all data.

```http
contacts:read     read contacts
contacts:write    create, change and delete contacts
invoices:read     read invoices
```

If the customer agrees to fewer permissions than requested, name the ones they granted in the token response:

```json
{ "access_token": "example", "token_type": "Bearer", "expires_in": 3600, "scope": "contacts:read" }
```

## S3.16 let customers and clients revoke access
The customer sees a list in your settings: "Shop Sync, connected on 3 March, last used today. Remove." The integrator can end the connection too, for example when the customer uninstalls it:

```http
POST https://login.example.com/revoke
Authorization: Basic c2hvcC1zeW5jOmV4YW1wbGUtc2VjcmV0
Content-Type: application/x-www-form-urlencoded

token=example-refresh-token&token_type_hint=refresh_token

HTTP/1.1 200 OK
```

After that, the access tokens of this connection should stop working as well.

## S4.1 sign every delivery
Anyone who knows the receiver's address can send something there. Only the signature proves that the event comes from you.

```http
POST /webhooks/example
webhook-id: evt_51x
webhook-timestamp: 1797931800
webhook-signature: v1,33pMv749VXfhv6TEf2sOwubN4SdgyrP/J25ikvU2o68=

{"type":"contact.updated","data":{"id":"c_8f2k"}}
```

You sign the ID, the timestamp and the body, joined by dots, with HMAC-SHA256:

```http
evt_51x.1797931800.{"type":"contact.updated","data":{"id":"c_8f2k"}}
```

The signature above is real. The secret for it is `whsec_ZXhhbXBsZS1zZWNyZXQtZG8tbm90LXVzZS1tZSEhISE=`, so you can check your own code against it.

## S4.2 allow two secrets during rotation
The secret has to be replaced, but the receiver can't switch at the very same second. For a while, you sign with both:

```http
webhook-signature: v1,<signature with the new secret> v1,<signature with the old secret>
```

The receiver accepts the event if one of them matches. It enters the new secret when it suits them, and after 24 hours, for example, you stop using the old one. No event is lost.

## S4.3 document how receivers check the signature
Put code that is ready to copy in your documentation, because small mistakes here are common:

```python
import base64, hashlib, hmac, time

def is_genuine(secret, headers, raw_body, tolerance=300):
    timestamp = headers["webhook-timestamp"]
    if abs(time.time() - int(timestamp)) > tolerance:      # older than 5 minutes
        return False
    key = base64.b64decode(secret.removeprefix("whsec_"))
    signed = f'{headers["webhook-id"]}.{timestamp}.'.encode() + raw_body
    expected = base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest())
    return any(
        hmac.compare_digest(expected, value.encode())      # constant time
        for version, _, value in (s.partition(",") for s in headers["webhook-signature"].split())
        if version == "v1"
    )
```

`raw_body` is the body exactly as it arrived, as bytes. If it is first read as JSON and then written again, a single space can make the signature wrong.

## S4.4 put credentials in the payload
Events are stored in queues, logs and error reports. A token in an event is therefore soon in many places.

```http
Avoid:
{ "type": "contact.updated", "data": { "id": "c_8f2k", "access_token": "example" } }

Better:
{ "type": "contact.updated", "data": { "id": "c_8f2k" } }
```

If the receiver needs more, it fetches the contact with its own token.

## S4.5 deliver only to public HTTPS addresses
A customer enters `https://hooks.example.net` as the target. That name points to `169.254.169.254`, an address that can reveal secret access data at many cloud providers. Your server would call it from the inside.

```python
import ipaddress, socket

def safe_addresses(host):
    found = {info[4][0] for info in socket.getaddrinfo(host, 443)}
    for address in found:
        ip = ipaddress.ip_address(address)
        if not ip.is_global or ip.is_multicast:
            raise ValueError(f"{host} does not point to a public address")
    return found
```

Check again before every delivery, because the name can point somewhere else tomorrow. Then connect to exactly the address you checked, and count a redirect as a failure. Even safer is to send webhooks from a separate network that can't reach your internal systems.

## S5.1 limit requests per credential
One integration with a bug sends 500 requests per second. If the limit applies to each token, only this integration is slowed down and all other customers can go on working.

```http
Too many requests:       429 Too Many Requests, with Retry-After
Request too large:       413 Content Too Large
page_size=1000000:       reduced to 200
File larger than 25 MB:  413 Content Too Large
```

Limit failed sign-ins per IP address as well. The numbers integrators need belong in the documentation, see G3.6.

## S5.2 put stack traces, database queries or other internals
Such details show an attacker which software you use and what your tables are called. They don't help the integrator.

```http
Avoid:
HTTP/1.1 500 Internal Server Error
{ "error": "SQLSTATE[42S22]: Unknown column 'contacts.vat' in /srv/app/Db.php:214" }

Better:
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Request-Id: req_7f3d

{ "type": "about:blank", "title": "Internal Server Error", "status": 500 }
```

The full message belongs in your log, under `req_7f3d`.

## S5.3 put keys, tokens or secrets
Error messages like to repeat what was sent, and logs like to store all headers. In both cases, the token ends up where many people can read it.

```http
Avoid, in the response:
{ "title": "Token example-token-123 is not valid" }

Avoid, in the log:
GET /v1/contacts  Authorization: Bearer example-token-123

Better, in the log:
GET /v1/contacts  Authorization: [removed]  token_sha256=9c1f…
```

Set this up once in a central place, not in every single log call, and check that error reports sent to other services are cleaned too.
