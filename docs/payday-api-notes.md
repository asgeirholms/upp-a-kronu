# Payday API notes

Working notes on the Payday (payday.is) API, in our own words. Unofficial: not written,
checked or endorsed by Payday. The official reference is https://apidoc.payday.is/.

Last checked: 2026-12-23. Each fact is marked with how we know it:

| Mark | Meaning |
|---|---|
| **D** documented | It is in Payday's official API reference. We have not necessarily tried it. |
| **O** observed | We have seen the API do it. |
| **U** unconfirmed | A guess, or only reported by someone else. Test before relying on it. |

## Login

- `POST /auth/token` with JSON `clientId` and `clientSecret` returns `accessToken`,
  `tokenType`, `expiresIn` (86400 seconds, i.e. 24 hours) and `createdAt`. **D, O**
- No refresh token, scopes or read-only keys are documented. **Treat the secret as full
  write access to the books.** **D**
- A bad token gives `401` with an empty body. A *missing* token gives `500`, also empty,
  so a 500 can be a login problem. **O**
- Production is `https://api.payday.is`. The sandbox is `https://api.test.payday.is`; it
  needs its own sign-up and its data is wiped regularly. **D**

Headers we send on every call:

```
Content-Type: application/json
Api-Version: alpha
Authorization: Bearer <token>
```

`Api-Version` is barely mentioned in the reference, but other projects report that it is
required (**U**), so keep sending it.

## How our client behaves

`scripts/payday_client.py` is the only code here that talks to Payday.

- It talks only to the two servers above, only over HTTPS, and never follows redirects.
- The token is cached in `data/.token-cache.json`, tied to the server and to a hash of the
  client id, so switching company in `.env` never reuses the other company's token. On
  macOS and Linux only your own user can read the file. On Windows it has the normal
  permissions of the folder it is in. The file is a working key for up to 24 hours: do not
  send `data/` to anyone.
- After a `401` it logs in again once, then gives up.
- Reads are tried up to 5 times after connection errors, `429` and `5xx`. `Retry-After` is
  respected, up to 60 seconds.
- **Writes are never repeated automatically.** After a timeout or a `5xx` the entry may or
  may not exist. The client raises `OutcomeUnknown`; look in Payday before trying again.
  No idempotency key is documented. **D**
- Other failures raise `PaydayError` with `status` and `body` (Payday's explanation).
- There are no update, cancel or delete helpers, on purpose.

## Paging

List endpoints take `page` (from 1) and `perpage`. The answer is an object with one list
plus `total`, `page`, `pages` and `perPage` (note the capital P). Only the customer list
has a documented example of this. **D** Others look the same. **O**

- The name of the list differs per endpoint. Some endpoints return a bare list.
- No maximum for `perpage` is documented, and reports disagree (100 or 500). **U** We use
  100.
- A short page does not prove that it is the last one. `get_all` reads until `total` or
  `pages` is reached. Without those it reads until a page is empty or repeated. It raises
  an error if the number of rows differs from `total`. A record added between two pages moves the
  rest down, so one row comes twice and another is missed while the count still fits. `get_all`
  therefore also checks for repeated ids and a changed `total`, and starts again once.

## Reading: endpoints we use

| What | Endpoint | Notes |
|---|---|---|
| Company | `GET companies/me` | |
| Chart of accounts | `GET accounting/accounts` | Bare list. **D** |
| VAT rates | `GET general/vat` | Bare list of numbers. Works without login. **O** |
| Creditors | `GET accounting/creditors?balance=true` | Ignores paging and returns everything. **O** |
| Payment types | `GET sales/paymenttypes`, `GET expenses/paymenttypes` | Bare lists. **D** |
| Expense accounts | `GET expenses/accounts` | |
| Expenses | `GET expenses?from=&to=&include=lines` | See below |
| Invoices | `GET invoices/?include=lines` | See below |
| Account statement | `GET accounting/accountStatement` | See below |
| Unposted journals | `GET accounting/journal` | **Drafts only**, not a journal history. For posted entries use the account statement. **D** |

### Expenses

- Without `from` and `to`, Payday uses 1 January of this year until today. **D** Earlier
  years are then missing without any warning, so always send both.
- `query` searches name, kennitala, description and voucher number. **D**
- Status is `DRAFT`, `UNPAID` or `PAID`. **D**
- `deductible` says whether the VAT may be deducted. A refund from a supplier is an expense
  with a negative amount. **O**
- The reference shows no currency on expenses, but the API does return it: `currencyCode`,
  `currencyRate`, `foreignAmountIncludingVat`, `foreignAmountExcludingVat` and
  `foreignAmountVat`, and foreign unit prices on the lines. **O** They are empty when the
  expense was booked in ISK, also for a foreign purchase paid by card.

### Invoices

The list accepts these filters. **D** They are easy to miss, because the reference shows
them as switched-off parameters.

| Parameter | Filters on |
|---|---|
| `dateFrom`, `dateTo` | invoice date |
| `dueDateFrom`, `dueDateTo` | due date (gjalddagi) |
| `finalDueDateFrom`, `finalDueDateTo` | final due date (eindagi) |
| `paidDateFrom`, `paidDateTo` | payment date |
| `cancelledDateFrom`, `cancelledDateTo` | cancellation date |
| `customerId` | one customer |
| `excludeStatus` | comma-separated statuses to leave out |
| `query` | free text |
| `order`, `orderBy` | sorting |

We compared `dateFrom`/`dateTo`, `paidDate*`, `cancelledDate*` and `excludeStatus` with a full
pull of one company, and the rows were the same. **O** The other filters are untested.
**Still filter again locally**: it appears that parameters Payday does not know are ignored
without an error (**U**), and a filter that does nothing returns too many rows, not a warning.

`pull_data.py` therefore still pulls all invoices. It is also the safe choice for VSK: an
invoice from one period can be credited or cancelled in a later one, and a pull filtered on
invoice date alone would miss that. If you do filter, make a second pull on the
cancellation date.

- Status is `DRAFT`, `SENT`, `PAID`, `CANCELLED`, `CREDIT` or `DELETED`. **D** There is no
  "overdue" status: that is `SENT` with a final due date in the past.
- A `CREDIT` invoice has negative totals. The invoice it cancels becomes `CANCELLED`, keeps its
  positive totals and gets a `cancelledDate` and usually a `creditDate`. An invoice can also be
  `CANCELLED` without a `creditDate`. **O**
- Partial payments exist. Do not assume that `SENT` means the whole amount is open or that
  `PAID` means all of it was paid. Fetch the single invoice with `include=payments`; the
  list is only documented with `include=lines`. **D**
- Invoice lines do not say which ledger account they were booked to. **D**

### Account statement

- Give either `dateFrom`/`dateTo` (journal date) or `createdFrom`/`createdTo` (when the
  entry was made). **D** The second pair can show entries added to a period after its VSK
  return was filed.
- `accountCode`, `accountType` and `accountSubType` are optional. **D**
- The rows are under the key `lines`. **O** `get_all` skips `lines` by default, because in
  other answers it is not the list of rows. **Pass `item_keys=()` here**:

  ```python
  client.get_all("accounting/accountStatement", {...}, item_keys=())
  ```

### Accounts and VAT keys

- An account can have three VAT keys: `taxkey`, `taxkeyStandardVat` and
  `taxkeyReducedVat`. The last two can be empty. Read all three. **D**
- `type` and `subType` come back as Icelandic text, but the statement filters expect English
  names. Use `typeId` and `subTypeId` in code. **D**

### Other useful reads

- `GET invoices/:id/pdf`, `GET invoices/:id/attachment` and `GET expenses/:id/attachment`
  return files; attachments come as one zip. **D** Use `client.get_bytes(...)`.
- `GET general/currency` (rates) and `GET general/cpi/:date` (consumer price index) work
  without login. **O** For a future date the index returns the newest month it has, so
  check the date in the answer. **O**
- Customers, products, sales orders, recurring invoices and employees also have read
  endpoints. **D** The employee list is personal data. Do not fetch it without a reason.

## Writing

This workspace creates only expenses and draft journals, each with approval. See `CLAUDE.md`.

**Expenses.** `POST expenses`. A receipt can only be sent while the expense is being
created, as `multipart/form-data` with the expense in a `data` field and the file beside
it. **D** Our client does not do this. No way to add a file to an existing expense is
documented, so `/receipts` prepares the files for you to drag in by hand.

**Journals.** `POST accounting/journal`. `post_journal_draft` always sends status `DRAFT` and
checks these rules before sending:

- The description is at most 100 characters. **D**
- Each line names exactly one of `ledgerAccountId`, `customerId` or `creditorId`. **D**
- `vatPercentType` is `NoVAT`, `ReducedVAT` or `StandardVAT`. When it is set, the amount
  includes VAT. **D**
- Lines without `balancingLedgerAccountId` add up to zero. We take a line with that field to
  balance itself. **U**

Some accounts refuse manual journal lines, for example the VAT accounts, which Payday's own
VSK settlement controls. The answer is a `400` saying that direct posting is not allowed, and
nothing is created. **O** The voucher number can change when a draft is posted. **D**

**Errors.** The body is either an object with `errorCode` and `errorMessage`, or just a
text. **D** The client shows both kinds.

**Invoices.** We never create or change them. If you build something that does: another
project reports that changing a draft to `SENT` through the sandbox API marked it as
*paid*. **U**

## Not available or not known

- Bank and card matching inside Payday is not in the API. **D** That is why this workspace
  compares against files exported from the bank.
- Payslips and payroll runs cannot be read. **D**
- No rate limits are documented, and we saw no rate-limit headers. **O** Be polite anyway.
- The answers of the account statements, the expense and invoice lists, the creditor list and
  `expenses/accounts` have no documented example. What we say about them is observed only.

## Checking the reference yourself

The reference page is drawn with JavaScript. The data behind it is plain JSON:

```
curl 'https://apidoc.payday.is/api/collections/9138049/SVtWy82F?segregateAuth=true&versionTag=latest'
```

Look at parameters marked `disabled` too: they are supported, only switched off in the
example. Please do not commit that file here; it is Payday's text. Payday has no separate API
changelog that we know of, but its blog (https://blog.payday.is/) mentions API changes.

## Alternatives

- **Payday's own MCP server and webhooks.** Announced as coming, without a date:
  https://blog.payday.is/uppfaersla-desember-2026/. An MCP server lets an AI assistant use
  Payday directly. When it is out, it may suit you better for everyday questions.
- **clockwork-iceland/payday-mcp**, a community MCP server (MIT licence) aimed at
  invoicing, with a read-only mode: https://github.com/clockwork-iceland/payday-mcp. As of
  December 2026 it had no ledger, journal or VSK tools. We have not tested it.

This toolkit is for something else: reconciling bank and card files against the books,
preparing VSK figures, and audit reports.
