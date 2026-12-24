# Contributing

You are welcome to write in Icelandic or English. / Þér er velkomið að skrifa á íslensku eða
ensku.

This is an unofficial project. It is not affiliated with Payday and does not give tax advice.

## Never include real data

Issues, pull requests, tests, samples and screenshots must contain **invented data only**. Do
not "anonymise" a real statement: change a copy by hand and something is always missed. Write a
new one with the same layout instead.

- Kennitala `000000-0000`, account `0000-00-000000`, e-mail `someone@example.com`
- Company names that clearly do not belong to a real firm

## Set up

You need Python 3.10 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt pytest
python scripts/check_private.py --install-hook
python -m pytest
```

On Windows, the first two lines are `py -m venv .venv` and `.venv\Scripts\Activate.ps1`.

`--install-hook` makes git check each commit for private data. An existing pre-commit hook is
kept and runs first. Before you open a pull request, check your whole history too, because old
commits are published as well:

```bash
python3 scripts/check_private.py --history
```

If it flags something harmless, change the example. If that is not possible, say so in the pull
request.

Your commits carry your name and e-mail address. GitHub can give you a
[noreply address](https://docs.github.com/en/account-and-profile/how-tos/email-preferences/setting-your-commit-email-address)
if you do not want yours published.

## Changes

- Keep it small: one topic per pull request, with a test that fails without the change.
- Use the standard library where possible. A new dependency needs a good reason.
- Git ignores every new folder in the project root, so private data stays out. A new public folder
  needs an exception in `.gitignore`.
- Tests never use the network and never call Payday.
- Uncertain input is reported, not guessed. A wrong figure is worse than no figure.
- The only writes to Payday are new expenses from an approved plan and draft journal entries.
  Pull requests that change, cancel or delete anything in Payday are not accepted.

**A new bank format:** open an issue with the bank format form, or send a file for `banks/` with
an invented sample in `tests/fixtures/`.

**Tax figures:** every figure in `rules/` needs a link to an official source, such as
skatturinn.is, althingi.is or stjornartidindi.is. A news article is not enough. Mark a bill that
has not been passed as `proposed`.
