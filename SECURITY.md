# Security

## Report a problem privately

Use GitHub's private reporting: open the repository's **Security** tab and choose
**Report a vulnerability**. If that button is missing, open an issue that says only that you
have a security report, with no details, and wait for a private channel.

Never include real bookkeeping data, kennitölur, account numbers, credentials or transcripts,
not even in a private report. Reproduce the problem with invented data.

Please report:

- a way to make the scripts write to Payday without an approved plan, or change or delete
  anything there
- credentials or tokens that end up in output, logs, reports or git
- text in a receipt, statement or API response that makes Claude or a report run something
- private data that `scripts/check_private.py` or `.gitignore` should have stopped

Only the latest version on the main branch is supported. This is a volunteer project with no
promised response time.

## If you published private data by mistake

1. **Credentials:** delete the application in Payday first, then create a new one. Removing
   the text from git is not enough.
2. Make the repository private if you can.
3. Remove the data from the git history and ask GitHub Support to clear cached copies. Assume
   that someone may have copied it.
4. If personal data was exposed, check whether you must notify Persónuvernd. The deadline is
   72 hours where feasible.

## What protects you, and what does not

- `.gitignore` hides the file types that bookkeeping data comes in.
- `scripts/check_private.py` looks for kennitölur, account and card numbers, secrets and
  e-mail addresses. It cannot recognise names, or read images and PDF files.
- `.claude/settings.json` stops Claude's file tools from reading `.env` and the saved login, and
  makes Claude ask before booking. It is not a sandbox. `data/.token-cache.json` holds a
  Payday login token that is valid for about 24 hours. Delete that file if you think someone has
  seen it, and delete the application in Payday.
- Receipts and statements come from outsiders and may contain text aimed at an AI. Read each
  plan before you approve it.
