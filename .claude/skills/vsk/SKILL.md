---
name: vsk
description: Prepare the figures for an Icelandic VSK (VAT) return from Payday data, for two-month or annual filing. Usage - /vsk <period>, e.g. /vsk 2026-05_06, /vsk maí-jún 2026 or /vsk 2026 for annual filing. Computes output VAT from invoices and input VAT from expenses, ties both to the general ledger, and flags questions for the accountant. Read-only; it does not file anything.
---

# VSK return preparation

Read-only. Produces the numbers; the user files on skattur.is and the accountant owns judgment
calls.

## Step 0: before anything else

1. **Read `references/icelandic-vsk.md`** (same folder): rates, periods, deadlines, input-VAT
   restrictions, reverse charge, corrections. If the file is over a year old, check rates and dates
   at skatturinn.is.
2. **Rates come from `rules/`.** `rules/is-<year>.json` holds `{"entries": [...]}`; look up
   `vat-standard` and `vat-reduced`, and read every entry with topic `vat`. Use the
   file for the year of the VAT period, not the year of filing. Do not calculate with an entry whose status is `unconfirmed`
   or `proposed`: say that it is unconfirmed and ask. On 23 December 2026 this applied to the 24%
   rate on bathing lagoons and spas.
3. **Read `company.md`**: §1 Company and §9 VAT/VSK setup (GL accounts and their roles, filing
   period, zero-rated or exempt sales, the accountant's confirmation on foreign services, the
   period-close journal's text, and the Filed history anchors). If the file doesn't exist, point the
   user to `/setup` and **STOP**. Account codes and prior filings come from that file, never from
   guessing or a previous run. If the filing period is not there, ask. Do not assume two months.

## Process

1. **Resolve the period** to dateFrom/dateTo.
   - **Two months:** jan–feb, mar–apr, maí–jún, júl–ágú, sep–okt, nóv–des.
   - **Annual (ársskil):** the calendar year. Also check that taxable turnover is under the
     `vat-annual-limit` entry in `rules/`. If not, stop: the filing period may have changed.
   - Anything else (monthly, half-year): use the reference file and confirm the dates with the user.

   **Due date:** `python3 scripts/deadlines.py --year <year it is due> --vat bimonthly` (or
   `annual`). If there is no rules file for that year, work the date out from the reference file and
   say so.
2. **Pull fresh data.**

   ```
   python3 scripts/pull_data.py --refresh --accounts <codes from §9>
   ```

   The default dates cover this year and last year. Add `--from` for older periods. If an audit is in
   progress (`data/bank/` exists), add `--out data/vsk-pull` and use that folder below. All invoices
   are always pulled, because a later credit note or cancellation can change an earlier period.
   Check in `_meta.json` that `count` equals `total` wherever `total` is given.
3. **Compute** with the same code as the overview report. It prints totals, no names:

   ```
   python3 -c "import sys, json; sys.path.insert(0, 'scripts'); import report; d = report.build_overview(report.load_pull('data/pull'), '2026-05-01', '2026-06-30'); print(json.dumps({k: d[k] for k in ('period', 'vat', 'checks')}, indent=1))"
   ```

   `vat` has one entry per two-month period: turnover per rate (`base24`, `base11`, `base0`,
   `base_other`), `output`, `input` and `net`. For annual filing give the whole year and add the six
   entries together. `partial: true` means the dates do not cover a whole period: fix the dates.
4. **Check the sales side.** These rules are built in; verify that they fit the data:
   - `DRAFT` and `DELETED` invoices are left out.
   - A `CREDIT` note is negative on its own date. A `CANCELLED` invoice counts on its invoice date
     and its credit note takes it back. Never drop one side and keep the other. The two are paired on
     customer, amount and `creditDate`.
   - How Payday signs credit notes is not confirmed. Look at each invoice behind
     `credit_positive`, `credit_not_matched`, `cancelled_without_credit`, `skipped_invoices` or `invoice_lines_differ` in
     `checks`, and explain it in the report.
   - `base_other` must be 0. If not, find the invoices.
   - **0% sales:** `base0` mixes zero-rated turnover (goes in box C, keeps input VAT) and exempt
     activity (not on the return, no input VAT). Payday does not tell them apart. Use company.md §9
     or ask. Never report them as one figure.
   - Sorting is by invoice date, but delivery decides the period. List invoices dated early in the
     next period that may belong to this one, and prepayments, as questions.
5. **Check the purchase side.** Only `deductible: true` counts, and `DRAFT` expenses are left out;
   list drafts dated in the period, since their VAT is missing. List every expense where VAT was
   deducted in a commonly restricted category (food, entertainment/risna, gifts, passenger cars; see
   the reference) as a FLAG-ONLY question, even if Payday marked it deductible.
6. **Reverse charge (FLAG-ONLY).** List foreign-vendor expenses (no Icelandic kennitala, amountVat=0)
   with totals. If company.md §9 has the accountant's dated confirmation, give the total, refer to
   it, and raise only what is new or could be non-deductible. Otherwise flag all of them. The
   accountant decides; never compute a filing amount for these on your own.
7. **GL tie-out.** Use the VSK ledger accounts from company.md §9; if a role is missing there, search
   `accounts.json` names for 'virðisauka'/'VSK' and read all three VAT keys on the expense accounts
   (`taxkey`, `taxkeyStandardVat`, `taxkeyReducedVat`), then ask the user to confirm. Reconcile
   computed output − input with the GL VSK movement in the period, leaving out the period-close
   journal, and with any VSK payment on the bank. Itemize every difference to the króna, as in the
   audit's SUM TEST; an unexplained residual means stop and investigate, not round away.
8. **Earlier periods.** Compare with the Filed history anchors in §9. Entries added to a period after
   it was filed need a corrected return for that period: list them for the accountant.
9. **Deliverable.** Write `vsk-report.md` in `vsk/<year>-<months>/`, e.g. `vsk/2026-05_06/`, or
   `vsk/2026-annual/`. No slashes in the folder name itself. Contents: the figures for skattur.is
   (24% base and VAT, 11% base and VAT, zero-rated turnover, input VAT, net to pay or receive), the
   due date, the GL tie-out, exempt turnover separately as information, the flag lists, and the
   status of any figure that is not confirmed. Mask kennitölur and account numbers
   (`common.mask_text`). End with a clear instruction to compare with Payday's own VSK report before
   filing: the two must agree.

After the user has filed, offer to add a line to Filed history anchors in company.md §9.
