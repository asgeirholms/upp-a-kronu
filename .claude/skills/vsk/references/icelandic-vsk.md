# Icelandic VSK rules: working reference for the /vsk skill

Checked on 2026-12-23 against regulation 667/1995 (consolidated text), Skatturinn's own pages
(read as archived copies from September to November 2026, because skatturinn.is did not respond)
and Skatturinn's VAT guide RSK 11.19 (2022 edition). The VAT Act itself (50/1988) could not be
opened, so article numbers are as quoted by Skatturinn. Items marked UNVERIFIED must be checked
before anyone relies on them. Check rates and dates again if this file is more than a year old.

Rates and limits with sources and status: `rules/is-2026.json` and `rules/is-2027.json`. The
changes for 2027 are explained in `docs/tax-2027.md`.

## Rates
- **24%** standard: most goods and services.
- **11%** reduced: accommodation, passenger transport, books and newspapers, hot water and
  electricity for heating, food for human consumption, and more. This matters on the input side
  too, e.g. groceries.
- VAT inside a gross price is 24/124 (19.35%) or 11/111 (9.91%). Use the fractions in
  calculations.
- **Fuel, 1 May to 31 August 2026:** 11% on the fuel types listed in act 34/2026, 24% before and
  after. Petrol and diesel receipts from those months can correctly show 11%.
- **Not settled on 2026-12-23:** entry to bathing lagoons, saunas and spas moves from 11% to 24%
  in an act Alþingi passed on 2026-12-22. Its final text and start date were not published. Read
  the act before using 24%.

## Zero-rated and exempt are two different things
Never add them together or report them on one line.

- **Zero-rated turnover** (undanþegin velta, art. 12): exports of goods, services sold to foreign
  buyers under the conditions in art. 12, international transport, and more. The seller is on the
  VAT register, charges 0%, **reports the turnover on the return** (box C) and **keeps the right to
  deduct input VAT**. Proof of export must be kept with the invoice.
- **Exempt activity** (undanþegin starfsemi, art. 2): e.g. health care, teaching, and
  financial and insurance services. The seller is not on the VAT register for this activity and
  **cannot deduct input VAT** on purchases for it. It does not go in box C.
- **Mixed business:** VAT on shared costs is deductible in part only. Flag for the accountant.
- Payday shows both as 0% VAT, so the rate alone does not tell you which one it is. If it is not
  recorded in `company.md`, ask.

Source: skatturinn.is, "Munurinn á undanþeginni starfsemi og undanþeginni veltu".

## Periods and deadlines

| Filing | Period | Due |
|---|---|---|
| Standard | Two months: jan–feb, mar–apr, maí–jún, júl–ágú, sep–okt, nóv–des | 5th of the second month after the period |
| Annual (ársskil) | Calendar year | 5 February the following year |
| Farming and small forestry | Half year | 1 September and 1 March |
| Monthly, with permission | One month | One month and 5 days after the period |
| Monthly, required after re-registration or a recent bankruptcy | One month | 15 days after the period |

- Filing **and** payment are due the same day. A due date on a weekend or public holiday moves to
  the next working day. Skatturinn's 2026 calendar confirms this for Saturdays too: 5 December
  2026 was a Saturday and the due date was 7 December.
- **Annual filing** is for sales of taxable goods and services under ISK 4,000,000 in a calendar
  year. To qualify, the business must have been VAT-registered the year before, with taxable sales
  under the limit in that year, and apply **before 15 February** of the year it is for. Newly
  registered businesses file every two months. If turnover reaches
  4,000,000, it settles on the next standard due date and files every two months from then on. A
  business that misses an annual return is moved to two-month periods. Some are excluded, e.g.
  voluntary registration for property rental, and agents for foreign parties.
- Always read the filing period from `company.md`. Do not assume two months.
- A return is due for every period, even with no turnover.
- Businesses selling for ISK 2,000,000 or less in 12 months are exempt from registration and may
  not charge VAT on invoices.
- Which period a sale belongs to: the **delivery** date decides. If the invoice is issued before
  delivery, the invoice date decides. A prepayment counts when it is received. Paying late does not
  move the sale. The /vsk skill sorts by invoice date, so flag invoices issued in a later period
  than the delivery. (RSK 11.19, "Hvenær reiknast útskattur?")
- List the year's dates with `python3 scripts/deadlines.py --vat bimonthly` (or `annual`).

Sources: regulation 667/1995, art. 1–5 and 8, https://files.reglugerd.is/pdf/0667-1995/current, and
skatturinn.is, "Uppgjör og skil" (archived copy, 1 November 2026):
https://web.archive.org/web/20261101110107/https://www.skatturinn.is/atvinnurekstur/virdisaukaskattur/uppgjor-og-skil/

## Input VAT that cannot be deducted
From RSK 11.19, "Frádráttur óheimill":
- **Food and staff canteen**: all food the business buys, even with a clear business purpose.
  Exception: food resold to staff with output VAT.
- **Entertainment (risna) and gifts.** Exception: low-value promotional items.
- **Benefits** to owners or staff, and housing or holiday homes for them.
- **Passenger cars**, including estates and jeeps: purchase, running costs and lease. Exceptions:
  businesses that sell or rent out such cars, and licensed passenger transport in tourism.
- **Vans and trucks up to 5,000 kg** that do not meet the "vsk-bifreið" conditions. One that does
  can deduct, so flag fuel and repairs for review. Do not mark them as errors.

## Reverse charge on foreign services
- A VAT-registered business must pay Icelandic VAT on taxable services bought from abroad (online
  services, advertising, specialist services) **to the extent it could not deduct that VAT as
  input tax**. With full deduction rights for the purchase there is nothing to pay.
- That depends on the **purchase**, not only on the company. A fully taxable company still owes
  VAT on a foreign service that falls under the list above, e.g. staff benefits or entertainment.
- A business in exempt activity must pay the VAT on such services.
- This is **flag-only**. The accountant decides. When the accountant has confirmed the company's
  position, record it in `company.md` §9 with the date. After that, list the total and refer to
  the confirmation, and only raise items that are new or that could be non-deductible. With no
  confirmation on record, flag them every time.

Source: RSK 11.19, "Kaup á virðisaukaskattsskyldri þjónustu erlendis frá".

## Correcting a filed period
- Send a corrected return for **each period separately** on the tax authority's service site.
- If the income tax return for that year has already been filed, the correction goes in on form
  RSK 10.03 for one period, or RSK 10.26 for several periods in one report.
- Pay any amount owed as soon as possible to limit interest.
- UNVERIFIED: whether small corrections may be put in the next ordinary return. Ask the
  accountant.

Source: skatturinn.is, "Leiðréttingar og kæruleiðir" (archived copy, 27 September 2026).

## Late filing or payment
A surcharge of 1% of the unpaid amount for each day started after the due date, 10% at most.
Penalty interest is added if VAT is not paid within a month of the due date.

If Skatturinn has already estimated the VAT because no return came in, it also charges ISK 5,000 for
each return that then arrives late.

Source: "Uppgjör og skil", as above.

## Your GL setup lives in company.md, not here

This file holds the rules only. Account codes and filed amounts vary per company and do not belong
here. Record your own setup in `company.md` §9:

- Which GL accounts play which role: sales base per rate, output VAT per rate, input VAT per rate,
  and the VAT **settlement account** the period closes into.
- Most charts close each period with a settlement journal, often named something like "Uppgjör á
  VSK fyrir tímabilið …", that moves the output and input VAT balances to the settlement account.
  Leave those closing lines out when you add up a period's own VAT, or you will count twice.
- API quirk: a settlement account's `balance` field on `/accounting/accountStatement` is **not**
  cumulative. Each line's `balance` equals that line's own amount. Sum the lines yourself.

Also keep a **Filed history anchors** table in company.md §9 with one line per filed period:
period, filed amount, date paid and notes. `/vsk` uses it to spot corrections that were never
filed and to start from a known good point.
