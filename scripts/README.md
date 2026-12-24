# Scripts

What each script does and how to run it. Run them from the project folder. On Windows, write `py`
instead of `python3`, or `python` when the virtual environment is active. Every script has
`--help`.

| Script | What it does | Contacts Payday? |
|---|---|---|
| [`doctor.py`](#doctorpy) | Checks the setup | Only with `--online` |
| [`pull_data.py`](#pull_datapy) | Fetches your data to `data/pull/` | Reads |
| [`report.py`](#reportpy) | Builds HTML reports | No |
| [`deadlines.py`](#deadlinespy) | Lists tax due dates | No |
| [`parse_bank_xml.py`](#bank-and-card-files), [`parse_card_xlsx.py`](#bank-and-card-files), [`parse_table.py`](#bank-and-card-files) | Turn bank and card files into one JSON format | No |
| [`book_expenses.py`](#book_expensespy) | Plans and creates approved expenses | **Reads, and writes with `--execute`** |
| [`check_private.py`](#check_privatepy) | Looks for private data before you publish | No |

Libraries, not run on their own: [`payday_client.py`](#payday_clientpy), `common.py`,
`xlsx_writer.py` (`write_xlsx(path, headers, rows, sheet=...)`) and `demo_data.py` (the invented
company in the demo).

Only `payday_client.py` needs a package: `python3 -m pip install -r requirements.txt` installs
`requests`. The demo, reports, due dates and bank readers use only Python itself.

## doctor.py

```
python3 scripts/doctor.py [--online]
```

Prints `OK` or `FIX` lines. `--online` also logs in to Payday and shows the company name. Exit code
0 when all is OK, otherwise 1.

## pull_data.py

```
python3 scripts/pull_data.py [--refresh] [--from YYYY-MM-DD] [--to YYYY-MM-DD]
                             [--accounts 0000,0001] [--out FOLDER]
```

Fetches the company, chart of accounts, VAT rates, creditors, payment types, expense accounts,
expenses and invoices. It only reads.

- `--from` defaults to 1 January of the previous year, `--to` to today. The dates apply to expenses
  and account statements. Invoices are always fetched in full, because a later credit note can
  change an earlier period.
- `--accounts` also fetches the ledger statement for those account codes (`company.md` §2 and §3).
  Without it, no statements are fetched.
- Files are reused if the company, server and parameters match. `--refresh` fetches them again. Use
  it when the figures must be current.
- `_meta.json` in the same folder records the company, the server and how and when each file was
  fetched, with row counts.
- If the folder holds another company's data, the script stops and changes nothing. Move the folder
  away or use `--out`.

Exit code 0 OK, 1 for a Payday or setup error, 2 for wrong arguments.

## report.py

```
python3 scripts/report.py demo     [--out-dir FOLDER] [--lang is|en]
python3 scripts/report.py overview [--pull FOLDER] [--from YYYY-MM-DD] [--to YYYY-MM-DD]
                                   [--out FILE] [--shareable] [--lang is|en]
python3 scripts/report.py audit    --findings findings.json [--out FILE] [--lang is|en]
```

Each report is one HTML file that works offline.

- `demo` uses invented data and writes to `docs/demo/`.
- `overview` reads `data/pull/` (`--pull` names another folder; it does not fetch) and writes
  `output/overview.report.html`. `--shareable` leaves out names and rows and writes
  `output/overview-shareable.report.html`. Exact totals remain, so it is **not anonymous**.
- `audit` writes `audit.report.html` next to the findings file. For each account, the ledger balance
  minus the bank balance minus the listed items must be 0. A file without accounts is refused. The page can save your decisions as
  `decisions.json`. That file books nothing.

VAT figures are estimates. Lines starting with `Check` in the output point to something you should
look at.

## deadlines.py

```
python3 scripts/deadlines.py [--year 2027] [--vat bimonthly|annual|none] [--payroll]
                             [--dividends] [--company-type ehf|sole] [--ics FILE]
```

Lists what falls due within the year. `--ics` also writes a calendar file. The figures and sources
are in `rules/is-<year>.json`, for 2026 and 2027. Years without a rules file are refused.

## Bank and card files

```
python3 scripts/parse_bank_xml.py [--out FOLDER] statement1.xml [statement2.xml ...]
python3 scripts/parse_card_xlsx.py [--out PATH] [--sheet NAME] [--card-id 0000] [--header-row 1]
                                   [--columns date=A,amount=E,...] statement.xlsx
python3 scripts/parse_table.py --profile NAME_OR_PATH --account LABEL [--check] [--out PATH]
                               statement.csv
```

- `parse_bank_xml.py` reads one XML layout, with `Faerslur` records. Several files for the same
  account are merged.
- `parse_card_xlsx.py` reads card statements. Defaults: sheet `Kreditkortayfirlit`, headings on row
  1, columns `date=A,description=B,rate=C,foreign_amount=D,amount=E,auth_no=F,text=G`. It keeps the
  signs in the file, so purchases must be negative. If yours are positive, use `parse_table.py` with
  `negate_amount`.
- `parse_table.py` reads CSV or `.xlsx` using a profile from [`../banks/`](../banks/README.md). Run
  it with `--check` first: it shows the first rows and writes nothing.
- `parse_card_xlsx.py` and `parse_table.py` never replace the result of another account or statement
  file. An Excel file with more than one sheet needs a sheet name.

None of the layouts has been confirmed with a real bank file in this version. The scripts stop with
the file, row and field if a date or amount does not fit, and then write nothing. Skipped total rows
and broken running balances are printed as warnings, so read them.

In the result, money in is plus and money out is minus. `amount_currency` is the currency of
`amount`. `foreign_currency` and `foreign_amount` hold the original amount, if there was one.

Exit code 0 OK, 1 for a problem in the file or profile, 2 for wrong arguments.

## book_expenses.py

The only script that creates anything in Payday. It never changes or deletes.

```
python3 scripts/book_expenses.py --plan --config data/booking-config.json --out data/booking-plan.json
python3 scripts/book_expenses.py --execute --plan data/booking-plan.json --approve CODE
                                 [--max-total 500000] [--log FILE]
```

1. `--plan` creates nothing. It copies the account, VAT rate and deductible flag from the creditor's
   latest **paid, single-line** expense, and shows which one. The payment type comes from the config
   and must exist in Payday. It ends with the rows your keywords left out, the payment types, the
   total, count, warnings and an approval code.
2. Read every line of the plan.
3. `--execute` needs the code. It refuses a plan that has been changed, is more than 24 hours old or
   belongs to another company. `--max-total` refuses a plan with a higher total.

Anything unclear goes on the MANUAL list: no earlier booking, recent bookings that disagree or have
more than one line, more than one possible creditor, another currency, a future date, or money
coming in. You book those in Payday. The
config format is described at the top of the script.

Run `pull_data.py` first. It must be the current version, because older pulls have no `_meta.json`.

Before creating anything, the script fetches expenses again, from 180 days before the first row to 60
days after the last, and looks for duplicates. A row that matches an unpaid bill or a draft is never
created: settle the bill in Payday, or the cost and VAT are counted twice. It checks each
new expense after creating it, and stops at the first error. The log, `booking-log-<time>.jsonl`, is
written next to the plan:

| Result | Meaning |
|---|---|
| `INTENT`, `POSTED` | Steps on the way. Count only `CREATED`. |
| `CREATED` | Created and checked. |
| `SKIPPED_DUPLICATE`, `SKIPPED_ALREADY_CREATED` | Already there. Nothing was created. |
| `NEEDS_DECISION` | An unpaid bill, a draft or something similar exists, or an earlier attempt ended unclearly. Look in Payday and book it by hand if it is missing. |
| `ERROR` | Payday refused. Nothing was created. The batch stopped. |
| `CREATED_UNVERIFIED` | Created, but the check failed or showed a difference. Compare it in Payday. The batch stopped. |
| `UNKNOWN` | No clear answer from Payday. **Look in Payday before you do anything else.** The batch stopped. |

Do not run two `--execute` commands at the same time. A successful `--execute` has not yet been
tested against Payday's live or test server in this version. Start with one row.

## check_private.py

```
python3 scripts/check_private.py [--staged | --history | --install-hook] [--repo FOLDER]
```

Looks for kennitölur, account and card numbers, secrets and e-mail addresses in files that git would
publish. `--staged` checks the next commit, `--history` every old version, commit message and tag message, and `--install-hook`
checks before each commit. It cannot recognise names or read images. Exit code 0 clean, 1 found
something, 2 could not run.

## payday_client.py

The only code that talks to Payday. `PaydayClient()` reads `.env` and logs in. The token is valid for
24 hours and cached in `data/.token-cache.json`, so never send anyone the `data/` folder.

- `get(path, params)` reads one answer.
- `get_all(path, params, perpage=100, item_keys=("lines",))` reads every page and raises an error if
  the row count differs from Payday's `total`. If the list changes while it is read, it starts again
  once. `item_keys` names lists to **skip**. Pass
  `item_keys=()` for `accounting/accountStatement`, because its rows are called `lines`.
- `get_bytes(...)` reads a file, such as an invoice PDF.
- `post_expense(payload)` creates one expense.
- `post_journal_draft(date, description, lines)` creates one journal entry, always as a draft. It
  checks that the lines add up to zero before sending.

Reads are retried. Writes are never retried.

| Error | Meaning |
|---|---|
| `ConfigError` | Something is wrong in `.env` or the setup |
| `PaydayError(status, body)` | Payday refused or could not be reached |
| `OutcomeUnknown` | A write got no clear answer. It may have gone through. Catch it before `PaydayError`, which it extends |

There are no helpers to change, cancel or delete, on purpose. More about the API:
[`../docs/payday-api-notes.md`](../docs/payday-api-notes.md).
