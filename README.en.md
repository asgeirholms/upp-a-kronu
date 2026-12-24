# Upp á krónu

**Unofficial bookkeeping tools for Payday**

*"Upp á krónu" is Icelandic for "to the last króna".*

[Íslenska](README.md)

Free tools that help you compare your books in [Payday](https://payday.is) with your bank, find
what is missing or does not add up, and prepare your VAT return (VSK). You run them on your own
computer with Claude Code, and nothing is booked in Payday unless you approve it.

![Overview report with invented data: revenue, expenses, unpaid invoices and estimated VAT](docs/images/report-overview.png)

*The company and every figure in the picture are invented.*

> **You are responsible for your own books.** We are not accountants, auditors or tax advisers. This
> is a tool we use to help us, and we have an accountant ourselves. If you use it, you do so at your
> own responsibility: review every figure, compare it with Payday and your bank, and ask your
> accountant before you file anything.

## Who are we?

[Mánahöll ehf.](https://manaholl.is) helps people solve problems with AI. We built these tools for
our own books in Payday and share them for free with others who use Payday.

The project is unofficial and not affiliated with Payday. It is also new. We have tested the reading,
the reconciliation and the VAT figures on our own books on Linux, but not on Windows or macOS.

## Try it in 2 minutes, without credentials

You need neither a Payday login nor Claude to look at the demo.

1. Open the project page, `https://github.com/asgeirholms/upp-a-kronu`. Click **Code**, then
   **Download ZIP**.
2. Unpack the file. On Windows: right-click it and choose **Extract All**.
3. Open the folder `docs/demo` and double-click `overview.html` or `audit.html`.

The reports open in your browser and work offline. `overview.html` shows how the business is
doing. `audit.html` is a reconciliation with a list of findings to approve or reject. It contains
one deliberate difference of ISK 4,990, so that you can see what one looks like.

The ready-made reports are in Icelandic. If you have Python 3.10 or newer, you can build them in
English:

```
python3 scripts/report.py demo --lang en --out-dir output/demo-en
```

The headings and labels are then in English. The invented bookkeeping text, such as descriptions and
notes, stays in Icelandic.

On Windows, write `py` instead of `python3`.

## What happens to your data?

> **Our front-page rule:** assume that anything you share online, also with an AI, may one day end
> up on the front page. Only share what you can answer for.
>
> Remember that your books also hold information about other people, such as customers and
> employees. They need to be able to trust you too.

This matters here, because some of the commands let Claude read real data:

| What you use | What Claude sees |
|---|---|
| The demo and the due dates | No real data |
| `pull_data.py` and `report.py overview`, run in a terminal **without Claude** | Nothing. The data goes from Payday to your computer and no further |
| `/report` | Totals and counts |
| `/setup`, `/pulse`, `/vsk`, `/audit` and `/receipts` | Transactions, receipts and `company.md`. They can contain names, kennitölur and amounts |

If you want to share nothing, stay with the first two rows. This builds the overview without Claude,
once you have finished the setup below:

```
python scripts/pull_data.py
python scripts/report.py overview
```

- **The project collects nothing.** It has no server, and the maintainers never see your data.
- **What Claude reads goes to Anthropic**, the company behind Claude. This includes bank
  transactions, invoices, receipts and `company.md`. They can contain other people's names and
  kennitölur (Icelandic ID numbers).
- **Choose the right plan.** As we read the terms on 23 December 2026, consumer plans (Pro, Max
  and Ultra) exclude commercial use in the EEA. The commercial terms cover Team, Enterprise and
  the API. Read the current terms before you use real data.
- **Reports are ordinary files on your computer.** They are not encrypted.

More in [PRIVACY.md](PRIVACY.md#english).

## What does it do to your books?

| | |
|---|---|
| **Reads** | Invoices, expenses, chart of accounts, creditors and account movements. |
| **Writes, if you approve** | New expenses that follow an earlier booking for the same creditor. You see the list first and approve it with a code. Also journal entries, but only as **drafts** that you post in Payday. |
| **Never does** | It does not change, delete or cancel anything. It does not create invoices or payments, and it does not file VAT. |

- If an unpaid bill or a nearby booking has the same amount, nothing is booked. You decide in Payday.
- If there is no earlier booking, or it is unclear, the item goes on a list for you to do in Payday.
- VAT and tax questions are flagged for your accountant. Claude does not decide them.
- **The API key itself is not restricted.** We know of no read-only key in Payday, so treat the
  key as full write access. The limits above are in these tools, not at Payday. Keep the key as
  safe as a password.

## Setup

You need:

- Python 3.10 or newer
- [Claude Code](https://code.claude.com/docs/en/setup) and a suitable plan (the free plan does not
  include it)
- a Payday login that lets you create API access

The [step-by-step guide](docs/getting-started.md) for people who have never used a terminal is in
Icelandic. If a terminal is new to you, Anthropic has a
[terminal guide in English](https://code.claude.com/docs/en/terminal-guide).

**1. Get the project** as a ZIP as above, or with git:

```
git clone https://github.com/asgeirholms/upp-a-kronu
cd upp-a-kronu
```

**2. Set up Python** in the folder.

macOS and Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

If Windows says that running scripts is disabled, run
`Set-ExecutionPolicy -Scope Process RemoteSigned` and try the second line again. It applies only
to that window.

**3. Put your Payday key in `.env`.** You create it in Payday under Stillingar → Vefþjónustur /
API. Open `.env` in a text editor and paste in both values. Do not paste the key into the chat
with Claude.

**4. Check the setup:**

```
python scripts/doctor.py
```

Each line starts with `OK` or `FIX`. It is normal that `company.md` is still missing. This command does not contact Payday. Add `--online` to test
the login as well.

**5. Start Claude Code** in the same window with `claude`, and type `/setup`. Claude then helps
you create `company.md`, which holds your account codes, bank accounts and other facts about your
company.

## The commands

You type these in Claude Code.

| Command | What it does | Writes to Payday? |
|---|---|---|
| `/setup` | Helps you set everything up and fill in `company.md` | No |
| `/pulse` | Checks the state of the books: expenses that are no longer being booked, overdue invoices and stuck drafts | No |
| `/audit 2026-09-01` | Reconciles bank and cards for a period and shows what needs fixing | Only what you approve |
| `/receipts 2026-01` | Matches a month's receipts to expenses and puts them in a folder. You drag them into Payday yourself | No |
| `/vsk maí-jún 2026` | Works out the figures for a VAT return and compares them with the ledger. You file it yourself on skattur.is | No |
| `/report` | Builds an interactive report that opens in your browser | No |

Start with `/pulse`.

For `/audit`, make a folder named after the period, for example `2026-09-01`, and put your bank
statements in it. Claude stops and shows you the result before anything is booked.

## Tax and due dates 2027

- [Icelandic tax and filing 2027](docs/tax-2027.md): what changes at new year, and what is still
  unconfirmed.
- The year's due dates, including payroll, in your calendar:

  ```
  python3 scripts/deadlines.py --payroll --ics deadlines-2027.ics
  ```

  Then open the `.ics` file in a calendar app. Add `--vat annual` if you file VAT once a year, and
  `--company-type sole` if you are a sole trader, and `--dividends` if your company pays dividends.

Compare the dates with the tax authority's own calendar.

## Which bank files work?

The tools do not fetch anything from your bank. You download the statement yourself.

| File | Status |
|---|---|
| XML statements with `Faerslur` records | Read directly. A public plugin for Arion reads the same names. |
| Card statements in `.xlsx` | Read directly. You can choose the sheet, heading row and columns. |
| Other statements in CSV or `.xlsx` | Work if you describe the columns in a small settings file. |
| PDF and the old `.xls` format | Do not work. |

**No bank is confirmed.** We have tried the first two readers on our own statements, but the
two settings files included are untested examples. We do not know the formats of Landsbankinn,
Íslandsbanki, indó or the savings banks. [banks/README.md](banks/README.md) shows how to add yours.

## Good to know

- Payday's API does not say which bank transactions are matched. That is why the tools compare
  against files from the bank.
- A receipt cannot be attached to an expense that already exists. That is why you drag them in.
- The rules and formats are for Iceland and for books kept in ISK.

To go deeper: [scripts/README.md](scripts/README.md) describes every command, and
[docs/payday-api-notes.md](docs/payday-api-notes.md) what we know about Payday's API.

## Contributing

Reports are welcome in Icelandic or English. Bank formats and review by bookkeepers are needed
most. **Never send real data**, in reports or screenshots. See [CONTRIBUTING.md](CONTRIBUTING.md).
Report security problems as described in [SECURITY.md](SECURITY.md).

## Licence and disclaimer

[MIT licence](LICENSE), © Mánahöll ehf. You use the tools at your own risk, and they come without any
warranty. Mánahöll is not liable for errors, wrong filings, penalties or any other loss that may
result from using them. Nothing here is accounting, tax or legal advice.

Payday is a trademark of its owner, and Claude is a trademark of Anthropic. The names are used only
to say what the tools work with. Neither company is behind this project or has endorsed it.
