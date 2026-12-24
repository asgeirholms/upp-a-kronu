# Bank profiles

A profile tells `scripts/parse_table.py` how to read one bank's CSV or Excel statement.

**No profile here has been tested with a real file from a bank.** Both are examples:

| Profile | What it is |
|---|---|
| `example-csv` | An invented CSV layout to copy from. It matches no particular bank. |
| `example-arion-xlsx` | Headings on row 4, `Date`, `Amount`, `Explanation`, as read by [another open-source project](https://github.com/thorsanchez/arionbanki-eydsluyfirlit). The date format and decimal separator are assumptions. |

We do not know the export layouts of Landsbankinn, Íslandsbanki, indó or the savings banks.
You can still make a profile for your own file.

Two other scripts read fixed layouts and do not use profiles:

- `scripts/parse_bank_xml.py` reads statement XML with `Faerslur` records. A
  [public Arion plugin](https://github.com/Dagur/ofxstatement-is-arionbanki) reads the same
  tag names. It does not read other banks' XML.
- `scripts/parse_card_xlsx.py` reads card statements where the currency is only visible in the
  cell format. Sheet, heading row and columns are options.

## Add your bank

1. Download a statement from your online bank as CSV or `.xlsx`. The old `.xls` format does
   not work; open it and save it as `.xlsx`.
2. Copy `example-csv.json` to `banks/my-bank.json` and change it to fit the file.
3. Check it. This writes nothing:

   ```
   python3 scripts/parse_table.py --profile my-bank --account main --check statement.csv
   ```

4. Compare the rows it prints with your online bank: dates, plus and minus, decimals.
5. Run the same command without `--check`. It writes `statement.json` next to the file.
   Use `--out` for another file or folder. It never replaces the result of another
   account or statement.

The script stops if a heading is missing, a date or amount does not fit, or a row has the
wrong number of cells. It then writes nothing. Total rows and rows without a date are skipped
and listed. If the file has balances, it also checks that they add up.

It reads one file at a time. Without an `id` column, row ids are the account label plus the
row number, so export the whole period as one file.

## Keys

| Key | Meaning | Default |
|---|---|---|
| `name` | Name of the layout | |
| `status` | `example`, or `tested` when someone has checked it against a real export | `example` |
| `evidence` | How we know the layout | |
| `format` | `csv` or `xlsx` | required |
| `encoding` | CSV only. Often `utf-8-sig`, `iso-8859-1` or `cp1252` | `utf-8-sig` |
| `delimiter` | CSV only. One character, `"\t"` for tab | `;` |
| `sheet` | Excel only. Sheet name. Required if the file has more than one sheet | the only sheet |
| `header_row` | Row number of the headings | `1` |
| `columns` | Our name on the left, the exact heading in the file on the right | required |
| `date_format` | `DD.MM.YYYY`, `DD-MM-YYYY`, `DD/MM/YYYY` or `YYYY-MM-DD` | `DD.MM.YYYY` |
| `decimal` | `,` or `.` | `,` |
| `currency` | Currency of the amounts when there is no currency column | `ISK` |
| `negate_amount` | `true` if purchases are shown as plus | `false` |
| `debit_is_negative` | `true` if the debit column has minus signs | `false` |

Names you can use in `columns`:

- Required: `date`, and either `amount` or both `debit` (money out) and `credit` (money in).
- Optional: `id`, `value_date`, `balance`, `description`, `text`, `counterparty`, `kennitala`,
  `reference`, `invoice_no`, `currency`, `foreign_currency`, `foreign_amount`.

Only map `id` if the bank gives every row its own number.

## Example

All data here is invented. Statement:

```csv
Dags;Texti;Út;Inn;Staða
05.01.2026;Prufukaffi ehf.;1.250,00;;98.750,00
06.01.2026;Greiðsla frá Dæmi slf.;;20.000,00;118.750,00
Samtals;;1.250,00;20.000,00;
```

Profile:

```json
{
  "name": "Debit and credit example",
  "status": "example",
  "format": "csv",
  "encoding": "utf-8-sig",
  "delimiter": ";",
  "columns": {
    "date": "Dags",
    "description": "Texti",
    "debit": "Út",
    "credit": "Inn",
    "balance": "Staða"
  }
}
```

## Share a profile

Send the profile and a short sample with invented data. Never send a real statement. Replace
every name, kennitala, account number, reference and amount, but keep the headings, the number
and date style, the encoding and the total rows. Say which bank it is, which export button you
used and when. Use `tested` only if you compared the result with a real export of your own.
