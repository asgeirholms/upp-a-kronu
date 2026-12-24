# Changelog

Notable changes for people who use this workspace. Versions follow
[Semantic Versioning](https://semver.org/).

## Unreleased

First public version, under the name "Upp á krónu".

### Added

- `/report` builds interactive reports as one local HTML file, and `/setup` guides the first run.
  `scripts/report.py demo` shows both reports with an invented company and needs no login.
- Tax figures and due dates for 2026 and 2027 in `rules/`. The changes for 2027 are explained in
  `docs/skattar-2027.md` and `docs/tax-2027.md`.
  `scripts/deadlines.py` makes a calendar file of the due dates.
- `scripts/doctor.py` checks the setup, and `scripts/parse_table.py` reads CSV and Excel statements
  described by a profile in `banks/`.
- Icelandic README and a step-by-step guide.
- `scripts/check_private.py` looks for kennitölur, account and card numbers, secrets and e-mail
  addresses before you publish. `--install-hook` runs it before each commit.
- `.claude/settings.json` stops Claude's file tools from reading `.env`, turns artifacts off, and
  makes Claude ask before it books expenses.
- `PRIVACY.md` in Icelandic and English, `SECURITY.md`, `CONTRIBUTING.md` and issue forms.
- Automatic tests on Windows, macOS and Linux.

### Changed

- Booking expenses now needs the approval code printed with the plan. Refunds, unclear creditors and
  possible duplicates are never booked automatically. Plans made by older versions are refused.
- `pull_data.py` starts at 1 January of last year, fetches again when dates or company change, and
  stops if rows are missing. Old folders are fetched again once.
- Bank and card files with unreadable rows are refused instead of imported with wrong figures.
- Booking also stops at an unpaid bill or draft for the same amount, a payment type that is not in
  Payday, and a date in the future. The plan shows the rows your keywords left out.
- Two statement files can no longer replace each other's result, and an Excel file with several
  sheets needs a sheet name.
- The report uses the VAT rate of each invoice line, pairs cancelled invoices with their credit notes
  and refuses an audit without accounts.
- `scripts/deadlines.py --dividends` adds the due dates for withholding tax on dividends.
- `.gitignore` now hides bank exports, reports and API data of every common file type, in any
  folder, in upper or lower case. If you keep your own file in the repository and git no longer
  sees it, add an exception at the end of the "Public files" section.
