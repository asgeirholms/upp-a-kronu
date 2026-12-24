# Company profile — EXAMPLE

Type `/setup` in Claude Code to get help with this, or copy this file to `company.md` and fill
it in yourself.
The skills read `company.md` and ask instead of guessing when something is missing.

**Git ignores `company.md`, but Claude reads it**, so its contents are sent to Anthropic. Leave
out what the skills do not need. Never put passwords or API keys here. See `PRIVACY.md`.

Keep the section numbers. The skills refer to them. If your `company.md` is from an older version
it still works; copy over the lines marked *(new)* when you need them.

The values below are placeholders from a fictional company. Replace all of them.

**Where to find the values:** fill in `.env` and run `python3 scripts/pull_data.py`. Then look
in `data/pull/accounts.json`, `data/pull/paymenttypes-expenses.json` and
`data/pull/creditors.json`.

---

## 1. Company

- **Name:** Example Company ehf.
- **Short name (used in report titles):** Example Co
- **Registration no. / kennitala:** 000000-0000
- **Base currency:** ISK
- **Fiscal year:** calendar year (1 Jan – 31 Dec)
- **VAT registered:** yes *(filing period and rates are in §9)*
- **Accountant:** who owns the judgment calls — name/role only, no contact details needed here

## 2. Bank accounts → GL map

One row per bank account you reconcile. `GL code` is the chart-of-accounts code in
Payday (`data/pull/accounts.json`). Mark accounts that are open but dormant so the
skills don't flag silence on them as drift.

| GL code | Account name in Payday | Bank account no. | Role | Status |
|---------|------------------------|------------------|------|--------|
| 0000 | Main operating account | 0000-00-000000 | primary current account | active |
| 0001 | Savings account | 0000-00-000000 | reserve | dormant since YYYY-MM-DD |

## 3. Payment cards → GL map

`Card` ends with the last four digits only. Never write the full card number. The card reader uses
the digits as `--card-id`.

| GL code | Account name in Payday | Card | Role |
|---------|------------------------|------|------|
| 0002 | Credit card sub-ledger | Business card *0000 | mirrors the card statement 1:1 |
| 0003 | Card settlement clearing | — | should net to 0; residue means an unpaired settlement |

If a clearing account carries a known legacy balance the accountant has not yet cleaned
up, record the amount and date here so the skills don't re-report it every run:

- Known residue on the clearing account: none

## 4. Bank export formats

What you download from your bank and drop into a period folder. Delete the rows that
don't apply and add your own.

| File pattern | Format | Notes |
|--------------|--------|-------|
| `AccountTransactions_<acct>_*.xml` | XML, iso-8859-1 | authoritative source; read by `parse_bank_xml.py` |
| `AccountTransactions_<acct>_*.txt` | fixed-width | twin of the XML; if both exist, cross-check `multiset(date, abs(amount))` then rely on the XML |
| `CreditCardTransactions*.xlsx` | Excel | read by `parse_card_xlsx.py`; sheet and columns below |
| `statement*.csv` | CSV or Excel | read by `parse_table.py`; needs a bank profile, see below |

**Card statement sheet:** sheet `SheetName`, header on row 1, columns:
`Date, Description, FX rate, Foreign amount, Domestic amount (signed; purchases negative),
Authorisation no., Transaction description`.

- **Column letters** *(new)*: `date=A,description=B,rate=C,foreign_amount=D,amount=E,auth_no=F,text=G`
- **Purchases are shown as** *(new)*: minus *(if plus, use a bank profile with `negate_amount`)*

**Locale:** dates `DD.MM.YYYY`, decimal separator `,`, thousands separator `.`

This describes the bank's files: `-1.234,50` is minus one thousand two hundred thirty-four and a
half. A file that does not fit stops with an error.

**Bank profile** *(new, optional)*: only for files read by `parse_table.py`. Name of the file in
`banks/`, without `.json`. See `banks/README.md`.

| File pattern | Profile | Account label | Compared with the online bank on |
|--------------|---------|---------------|----------------------------------|
| — | — | — | — |

## 5. Payment type IDs

GUIDs from `data/pull/paymenttypes-expenses.json`. The booking script needs these to
create an expense against the right payment method.

| Label | Payment type ID |
|-------|-----------------|
| Business card *0000 | 00000000-0000-0000-0000-000000000000 |
| Main operating account | 00000000-0000-0000-0000-000000000000 |

## 6. Vendor aliases and creditor gotchas

Maps what appears on a bank or card statement to the creditor name in Payday. The
booking script and the receipt matcher both use this. Add a row every time a match is
ambiguous — that's how this file earns its keep.

| Statement text contains | Creditor in Payday | Note |
|-------------------------|--------------------|------|
| `EXAMPLESAAS` | Example SaaS Inc. | card, monthly, USD |
| `Bank fee` | Example Bank hf. | statement fees and collection fees book to the bank as creditor |

**Same-vendor-multiple-accounts:** if you run two ad accounts with one vendor, match on
the account number in the statement text, not just the vendor name. List them:

- (none)

**Deposit surcharges that are normal, not mismatches:** e.g. a flat claim fee or
interest added above an invoice's face value on incoming payments.

- (none)

## 7. Recurring vendors

Vendors that should appear every month. `/pulse` flags any of these missing from the
last full calendar month.

- Example SaaS Inc. (monthly, card)
- Example Telecom (monthly, bank)

## 8. Pairing rules in the Payday reconciliation UI

How each kind of bank row gets paired. Adjust to your setup.

- **Payroll, withholding tax, pension debits** → pair via **Salary** against payroll-run
  liabilities. Never create expenses for these.
- **Card settlements** → pair via **Other** as a transfer (bank −X twins the card
  statement's +X payment row).
- **Customer payments** → **Invoices**. **Supplier payments** → **Expenses**.

## 9. VAT / VSK setup

GL accounts from `data/pull/accounts.json` (search names for your VAT terms).

| GL code | Account | Role |
|---------|---------|------|
| 0000 | Sales, standard rate | output base |
| 0000 | Output VAT, standard rate | output VAT |
| 0000 | Input VAT, standard rate | input VAT |
| 0000 | VAT settlement account | period close sweeps into this |

- **Rates in use:** standard 24%, reduced 11%
- **Sales with 0% VAT** *(new)*: none. Payday shows two different things as 0%, so say which
  applies:
  - *Zero-rated turnover* (undanþegin velta), such as exports: goes on the return, and input VAT
    can be deducted.
  - *Exempt activity* (undanþegin starfsemi), such as health care or teaching: does not go in the
    box for zero-rated turnover, and input VAT for it generally cannot be deducted.
- **Return period:** bi-monthly (jan–feb, mar–apr, may–jun, jul–aug, sep–oct, nov–dec)
  *(or `annual`, if Skatturinn has approved it for you)*
- **Filing deadline:** 5th of the second month after the period; for annual filing, 5 February the
  following year. Moves to the next working day. `python3 scripts/deadlines.py` lists the dates
- **Period close journal description:** the wording your close journal uses, so the skill
  can exclude those lines from period accruals

### Reverse charge on services from abroad *(new)*

Whether you owe Icelandic VAT on foreign services, such as software and advertising. Your
accountant decides, not Claude. Until this is confirmed, `/vsk` lists every such purchase as a
question.

- **Confirmed by accountant on:** not confirmed *(YYYY-MM-DD)*
- **What was confirmed:** — *(for example: "full deduction right for software and advertising,
  nothing to pay")*
- **Always ask about:** purchases where VAT may not be deductible, such as entertainment and staff
  benefits

### Filed history anchors

One line per filed period so `/vsk` can tie out and spot unfiled corrections. Add a line
each time you file.

| Period | Filed amount | Paid on | Notes |
|--------|--------------|---------|-------|
| — | — | — | — |

## 10. Audit anchors

The verified end state from your most recent `/audit`. This is what makes the SUM TEST
work: each account's gap between GL cumulative and bank balance must decompose to zero
against these. Update after every audit.

| As of date | GL code | GL cumulative | Bank/card statement balance | Verified by |
|------------|---------|---------------|------------------------------|-------------|
| — | — | — | — | — |

**Carryover items** still open from the last audit (also listed in that audit's
`output/remaining-actions.md`):

- (none yet — first run)
