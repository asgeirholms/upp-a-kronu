---
name: pulse
description: Quick read-only health check of the Payday books. Catches bookkeeping drift early, lists overdue invoices, unposted journals, aging drafts, and recurring vendors gone missing. Usage - /pulse. Fetches fresh data; nothing is written to Payday.
---

# Books pulse

## Step 0: company config and fresh data

Read `company.md` at the repo root. If it doesn't exist, point the user to `/setup` and stop. Don't
guess at GL codes, account names, or vendor lists to make this check run anyway.

Then pull. **`--refresh` is required**: without it the script reuses old files, and this check would
report on old books as if they were today's.

```
python3 scripts/pull_data.py --refresh --from <first day of the books> --accounts <codes from §2 and §3>
```

- `--from` must reach back to the first entry on the accounts, or check 5 cannot be done. Without
  it the script starts on 1 January of last year.
- If an audit is in progress (`data/bank/` exists), add `--out data/pulse`, so its data is not
  replaced, and read from that folder below.
- If the pull stops with an error, report that. Never fall back to older files silently.

Read-only early-warning check. The single most important signal: **has expense-side
posting stopped?** Books can quietly stop booking expenses and payroll for months
without anyone noticing. This check exists so that never happens.

## Checks

Work from the pulled files with a short script that prints only the findings, masked with
`common.mask_text`. Do not read the files into the conversation.

1. **Posting freshness.** For each account in company.md §2 and §3 (`statements/<code>.json`): date
   of the most recent expense-side/negative posting. Card accounts bill monthly subscriptions, so a
   last-posting age over ~40 days is a red flag by default; ~45 days for non-invoice postings on
   bank accounts. These are defaults, not hard rules. Accounts marked dormant in §2 are expected to
   be silent; don't flag them.
2. **Recurring-vendor gaps.** Build the set of monthly vendors from the last 6 months of
   `expenses.json`, cross-checked against company.md §7. Flag any vendor in that combined set with
   no expense in the last full calendar month.
3. **Overdue invoices.** Only status `SENT` with `finalDueDate` (eindagi) in the past, with amounts
   and days overdue. Never count `CANCELLED`, `CREDIT`, `DELETED` or `DRAFT`. A `SENT` invoice may be
   partly paid, so call the amount "invoiced", not "owed", unless you checked that invoice with
   `include=payments`.
4. **Stuck records.** `DRAFT`/`UNPAID` expenses older than 30 days, from `expenses.json`, plus
   unposted journals, which are not in the pull:

   ```
   python3 -c "import sys; sys.path.insert(0, 'scripts'); from common import mask_text, setup_stdout; from payday_client import PaydayClient; setup_stdout(); rows, _ = PaydayClient().get_all('accounting/journal'); print(len(rows), 'unposted'); [print(str(j.get('date'))[:10], j.get('voucherPrefixAndNumber'), mask_text(j.get('description'))) for j in rows]"
   ```

   If a particular vendor's entries keep sticking in DRAFT run over run, call that pattern out by
   name.
5. **Anchor drift.** Compare GL cumulative sums (sum of the statement lines) up to the date in
   company.md §10 with the anchor. They should be equal: a difference means someone changed a period
   that was already audited. Then give the movement since the anchor and whether it looks like normal
   activity. A settlement/clearing account should hover at its known residue (§3); movement there is
   worth a mention. With no anchors yet, say so and skip.

## Output

A short summary in chat, in the user's language: 🟢/🟡/🔴 per check, then one line per finding with
date, amount, counterparty. Say when the data was fetched. No report file unless the user asks; then
use `/report`. If anything is 🔴, suggest the fix path (usually: run the relevant part of `/audit`,
or a specific pairing/booking in the Payday UI).

To run this on a schedule, ask Claude to set up a recurring run (e.g. weekly). It requires this
machine to be on.
