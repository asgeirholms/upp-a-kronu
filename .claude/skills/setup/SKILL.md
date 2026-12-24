---
name: setup
description: Guided first run in Icelandic or English. Shows the demo, checks the computer, helps the user connect Payday, fills in company.md from Payday data with the user's confirmation, and finishes with /pulse. Usage - /setup. Safe to run again; it continues where it stopped. Nothing is written to Payday.
---

# First-time setup

The user may never have used a terminal. Run the commands yourself, explain in plain words, and
avoid jargon. **Ask one question at a time and wait for the answer.** CLAUDE.md rules apply.

## 1. Language and starting point

Continue in the user's language. If you cannot tell which it is, ask: "Íslenska eða English?"

Run `python3 scripts/doctor.py` (on Windows `py scripts/doctor.py` if `python3` is not found). It
changes nothing and prints `OK` and `FIX` lines. On a first run, `FIX` for `.env` and `company.md`
is expected. If both are `OK`, this is not a first run: skip to the first step that is not done.

## 2. Demo

Offer to show the finished result first, with an invented company and no login. Give the user the
paths to `docs/demo/overview.html` and `docs/demo/audit.html` to open in a browser. For English:

```
python3 scripts/report.py demo --out-dir output/demo --lang en
```

Ask if they want to connect their own company.

## 3. Privacy, before any real data

Say this in short form, point to `PRIVACY.md`, and ask if they want to go on:

- The files stay on this computer, but what Claude reads from them is sent to the AI provider. That
  can include names and kennitölur of other people.
- Which terms apply depends on their Claude plan. `PRIVACY.md` has a table.
- If they keep books for someone else, they probably need that client's permission.
- A good rule: assume that anything shared with an AI may one day be public, and do not share what must stay private. The overview
  report can be made without Claude; `README.md` shows how.

Then say plainly: this is a tool, not an accountant. The user is responsible for their own books,
filings and payments, and should go over the figures with their accountant. Ask if they accept that.

Stop here if they say no. The demo still works.

## 4. Fix what doctor found

Fix one `FIX` line at a time and run doctor again. If `pip` refuses because the system Python is
managed, make a virtual environment with `python3 -m venv .venv`, install with
`.venv/bin/python -m pip install -r requirements.txt` (Windows: `.venv\Scripts\python`), and use that
Python for every command from then on.

## 5. Payday login

1. If `.env` does not exist, copy `.env.example` to `.env`. Never overwrite an existing `.env`.
2. Tell the user to create an application in Payday: Stillingar, then Vefþjónustur / API. Menu names
   may have changed.
3. **The user opens `.env` in an editor, pastes the client id and secret there, and saves.** Never
   ask for them in chat and never open `.env` yourself. Explain that the secret gives full access to
   the books, like a password.
4. If a secret is pasted into the chat anyway, do not use it. Ask the user to delete that
   application in Payday and create a new one.
5. When the user says it is saved, run `python3 scripts/doctor.py --online`. Read the company name
   back and ask if it is the right company. If the login fails, explain the `FIX` line.

## 6. First pull

```
python3 scripts/pull_data.py
```

The message that no account statements were pulled is expected here. If the script says the folder
holds another company's data, stop and ask. Do not delete anything.

## 7. company.md

If `company.md` exists, keep it and only fill gaps. Otherwise copy `company.example.md` to
`company.md`. Go through the sections in order. For each one, look up candidates with a small script
that prints only the fields you need, **propose values, and write them only after the user confirms**.
What nobody knows is marked `unknown`, never made up. Remove the example rows.

| Section | Propose from | Ask |
|---|---|---|
| 1 Company | `company.json`. Write the kennitala to the file without printing it | Fiscal year, VAT registered or not, who the accountant is (role is enough) |
| 2, 3 Accounts and cards | Names and codes in `accounts.json` that look like bank or card accounts | Which are in use, which are dormant, and the last four digits of each card |
| 4 Bank files | The bank's name | What they can download. With a file at hand, find the script that reads it (`banks/README.md`) and check the first rows together |
| 5 Payment types | `paymenttypes-expenses.json` | Which one belongs to which account or card |
| 6 Aliases | Leave empty | Nothing now. `/audit` adds to it |
| 7 Recurring vendors | Creditors with an expense in at least 5 of the last 6 full months in `expenses.json` | Which should be there every month |
| 8 Pairing rules | The template text | Whether payroll and card settlement work that way |
| 9 VSK | VAT accounts in `accounts.json` | Filing period (two months or annual), whether 0% sales are zero-rated or exempt, and whether the accountant has confirmed the position on foreign services, with the date |
| 10 Anchors | Leave empty | Nothing. The first `/audit` fills it in |

Sections 6, 8 and 10 can wait. If the user is tired, save and say that `/setup` continues later.

## 8. Finish

1. Pull again with the confirmed codes from sections 2 and 3:

   ```
   python3 scripts/pull_data.py --accounts 0000,0001
   ```
2. Run `python3 scripts/doctor.py`. Every line should be `OK`.
3. Only if the user plans to commit or share changes to the toolkit, offer the check that blocks
   private data: `python3 scripts/check_private.py --install-hook`.
4. Run `/pulse` and explain the result. Then say in one line each what `/report`, `/audit`,
   `/receipts` and `/vsk` do, and suggest one next step.
