"use strict";
// Static file: every value that varies comes from the JSON block. All text is written with
// textContent, never as HTML, because vendor and bank text is written by strangers.
(function () {
  const data = JSON.parse(document.getElementById("report-data").textContent);
  const IS = data.lang === "is";

  const TEXT = {
    // general
    demo: ["Sýnigögn. Fyrirtækið og allar tölur eru tilbúningur.", "Demo data. The company and all figures are invented."],
    shareable: ["Útgáfa fyrir aðra: aðeins samtölur, nöfn fjarlægð.", "Shareable version: totals only, names removed."],
    masked: ["Kennitölur, reikningsnúmer og netföng eru falin.", "Identity numbers, account numbers and e-mail addresses are masked."],
    skip: ["Beint í efni", "Skip to content"],
    contents: ["Efnisyfirlit", "Contents"],
    generated: ["Búið til", "Generated"],
    print: ["Prenta", "Print"],
    showTable: ["Sýna sem töflu", "Show as a table"],
    total: ["Samtals", "Total"],
    amount: ["Upphæð", "Amount"],
    date: ["Dags.", "Date"],
    all: ["Allt", "All"],
    search: ["Leita", "Search"],
    reset: ["Hreinsa síur", "Clear filters"],
    csv: ["Sækja CSV", "Download CSV"],
    more: ["Sýna fleiri", "Show more"],
    noRows: ["Ekkert fannst. Prófaðu að hreinsa síurnar.", "Nothing found. Try clearing the filters."],
    none: ["Ekkert", "None"],
    unnamed: ["Án nafns", "No name"],
    noAccount: ["Bókhaldslykil vantar", "No account"],
    // overview
    overview: ["Yfirlit yfir bókhald", "Bookkeeping overview"],
    revenue: ["Tekjur án VSK", "Revenue excl. VAT"],
    expenses: ["Bókuð gjöld", "Booked expenses"],
    result: ["Mismunur", "Difference"],
    resultNote: ["Ekki hagnaður: laun, afskriftir og lokafærslur eru ekki hér.", "Not profit: payroll, depreciation and closing entries are not included."],
    unpaid: ["Ógreiddir reikningar", "Unpaid invoices"],
    overdue: ["Komnir fram yfir eindaga", "Past final due date"],
    overdueInvoices: ["Reikningar komnir fram yfir eindaga", "Invoices past final due date"],
    vatNow: ["Áætlaður VSK", "Estimated VAT"],
    attention: ["Þarf að skoða", "Worth a look"],
    attentionNone: ["Ekkert sérstakt fannst í þessum gögnum.", "Nothing stood out in this data."],
    byMonth: ["Tekjur og gjöld eftir mánuðum", "Revenue and expenses by month"],
    byMonthNote: ["Veldu mánuð til að sjá gjöldin að baki.", "Choose a month to see the expenses behind it."],
    chartKeys: ["Örvar færa milli mánaða, Enter sýnir færslur.", "Arrow keys move between months, Enter shows the rows."],
    inMillions: ["Upphæðir í milljónum króna", "Amounts in millions of krónur"],
    inThousands: ["Upphæðir í þúsundum króna", "Amounts in thousands of krónur"],
    inKronur: ["Upphæðir í krónum", "Amounts in krónur"],
    month: ["Mánuður", "Month"],
    unpaidLead: ["Reikningar sem Payday sýnir sem senda og ógreidda", "Invoices that Payday lists as sent and not paid"],
    unpaidWarn: ["Hlutagreiðslur sjást ekki í þessum gögnum. Berðu saman við Payday áður en þú minnir á greiðslu.", "Partial payments are not visible in this data. Check in Payday before you send a reminder."],
    age: ["Dagar fram yfir eindaga", "Days past final due date"],
    not_due: ["Ekki komið fram yfir eindaga", "Not past final due date"],
    d1_30: ["1 til 30 dagar", "1 to 30 days"],
    d31_60: ["31 til 60 dagar", "31 to 60 days"],
    d61_90: ["61 til 90 dagar", "61 to 90 days"],
    d90_plus: ["Fleiri en 90 dagar", "More than 90 days"],
    no_date: ["Eindaga vantar", "No final due date"],
    count: ["Fjöldi", "Count"],
    number: ["Nr.", "No."],
    customer: ["Viðskiptavinur", "Customer"],
    due: ["Eindagi", "Final due date"],
    daysLate: ["Dagar fram yfir eindaga", "Days late"],
    withVat: ["Upphæð með VSK", "Amount incl. VAT"],
    whereTo: ["Í hvað fara peningarnir?", "Where does the money go?"],
    costNote: ["Gjöld eru án VSK þegar innskattur er frádráttarbær, annars með VSK.", "Expenses exclude VAT when it is deductible, otherwise they include it."],
    pick: ["Veldu línu til að sía færslurnar fyrir neðan.", "Choose a line to filter the rows below."],
    vendors: ["Lánardrottnar", "Vendors"],
    vendor: ["Lánardrottinn", "Vendor"],
    accounts: ["Bókhaldslyklar", "Accounts"],
    account: ["Lykill", "Account"],
    showAll: ["Sýna alla", "Show all"],
    showFewer: ["Sýna færri", "Show fewer"],
    rows: ["Færslur", "Rows"],
    text: ["Lýsing", "Description"],
    cost: ["Gjöld", "Expense"],
    vat: ["VSK", "VAT"],
    inputVat: ["Innskattur", "Input VAT"],
    status: ["Staða", "Status"],
    paid: ["Greitt", "Paid"],
    notPaid: ["Ógreitt", "Unpaid"],
    vatTitle: ["Áætlun um VSK", "VAT estimate"],
    vatWarn: ["Þetta er áætlun. Berðu hana saman við VSK-skýrsluna í Payday áður en þú skilar.", "This is an estimate. Compare it with the VAT report in Payday before you file."],
    vatNote: ["Útskattur kemur af reikningum, kreditreikningar dragast frá. Innskattur er aðeins af gjöldum sem eru merkt frádráttarbær.", "Output VAT comes from invoices, less credit notes. Input VAT only counts expenses marked as deductible."],
    period: ["Tímabil", "Period"],
    base24: ["Velta 24%", "Sales 24%"],
    base11: ["Velta 11%", "Sales 11%"],
    base0: ["Velta 0%", "Sales 0%"],
    baseOther: ["Önnur velta", "Other sales"],
    output: ["Útskattur", "Output VAT"],
    input: ["Innskattur", "Input VAT"],
    toPay: ["Til greiðslu", "To pay"],
    partial: ["ekki heilt tímabil", "incomplete period"],
    negativeRefund: ["Mínus í síðasta dálki þýðir inneign.", "A minus in the last column means a refund."],
    foreign: ["Erlend kaup án VSK", "Foreign purchases without VAT"],
    foreignLead: ["Þessir lánardrottnar virðast erlendir og enginn VSK er bókaður. Spurðu bókarann hvort reikna þurfi VSK af þessum kaupum.", "These vendors look foreign and no VAT is booked. Ask your accountant whether VAT must be self-assessed on these purchases."],
    reason: ["Af hverju hér", "Why it is here"],
    country: ["Skráð land er ekki Ísland", "Registered country is not Iceland"],
    no_kennitala: ["Kennitölu vantar", "No Icelandic identity number"],
    deadlines: ["Næstu skiladagar", "Next deadlines"],
    deadlinesNote: ["Miðað við einkahlutafélag með tveggja mánaða VSK-tímabil. Staðfestu dagana hjá Skattinum.", "Assumes a limited company with two-month VAT periods. Confirm the dates with Skatturinn."],
    source: ["Um gögnin", "About the data"],
    file: ["Skrá", "File"],
    fetched: ["Sótt", "Fetched"],
    rowsFetched: ["Línur sóttar", "Rows fetched"],
    rowsTotal: ["Línur í Payday", "Rows in Payday"],
    mismatch: ["vantar línur", "rows missing"],
    // audit
    summary: ["Samantekt", "Summary"],
    sumTest: ["Stemmir bókhaldið við bankann?", "Do the accounts match the bank?"],
    sumLead: ["Hver lína skýrir hluta af muninum á stöðu í banka og stöðu í bókhaldi. Ef allt er skýrt verður munurinn núll.", "Each line explains part of the difference between the bank and the books. When everything is explained, the difference is zero."],
    scaleNote: ["Súlurnar sýna breytingar. Kvarðinn byrjar ekki í núlli.", "The bars show changes. The scale does not start at zero."],
    bank: ["Staða í banka", "Bank balance"],
    book: ["Staða í bókhaldi", "Book balance"],
    residual: ["Óútskýrður mismunur", "Unexplained difference"],
    running: ["Staða", "Balance"],
    ok: ["Stemmir", "Matches"],
    bad: ["Stemmir ekki", "Does not match"],
    unknown: ["Ekki hægt að prófa", "Cannot be tested"],
    unknownNote: ["Stöðu vantar í gögnin.", "A balance is missing from the data."],
    noAccounts: ["Engir banka- eða kortareikningar voru prófaðir.", "No accounts were tested."],
    fixes: ["Atriði sem þarf að ákveða", "Items to decide"],
    booksNothing: ["Ekkert er bókað og engu er breytt í Payday þótt þú sækir ákvarðanirnar. Skráin geymir aðeins svörin þín.", "Downloading decisions books nothing and changes nothing in Payday. The file is only your answer."],
    notStored: ["Síðan geymir ekkert. Sæktu skrána áður en þú lokar.", "This page stores nothing. Download the file before you close it."],
    finding: ["Atriði", "Item"],
    issue: ["Tegund", "Type"],
    confidence: ["Vissa", "Confidence"],
    decision: ["Ákvörðun", "Decision"],
    approve: ["Samþykkja", "Approve"],
    reject: ["Hafna", "Reject"],
    ask_accountant: ["Spyrja bókara", "Ask accountant"],
    undecided: ["Óákveðið", "Undecided"],
    note: ["Athugasemd", "Note"],
    noteFor: ["Athugasemd við", "Note on"],
    download: ["Sækja ákvarðanir", "Download decisions"],
    load: ["Opna fyrri ákvarðanir", "Open earlier decisions"],
    decided: ["ákveðin", "decided"],
    unsaved: ["Ósóttar breytingar", "Changes not downloaded"],
    saved: ["Skrá sótt", "File downloaded"],
    loadBad: ["Þessi skrá á ekki við þessa skýrslu.", "This file does not belong to this report."],
    loaded: ["Fyrri ákvarðanir opnaðar", "Earlier decisions opened"],
    from: ["Lykill núna", "Account now"],
    to: ["Tillaga", "Suggested"],
    high: ["Mikil", "High"], medium: ["Miðlungs", "Medium"], low: ["Lítil", "Low"],
    missing_expense: ["Óbókuð gjöld", "Missing expense"],
    possible_duplicate: ["Möguleg tvíbókun", "Possible duplicate"],
    unmatched_deposit: ["Óbókuð innborgun", "Unmatched deposit"],
    wrong_account: ["Rangur lykill", "Wrong account"],
    vat_question: ["Spurning um VSK", "VAT question"],
    missing_receipt: ["Fylgiskjal vantar", "Missing receipt"],
    refund: ["Endurgreiðsla", "Refund"],
    unexplained: ["Óútskýrt", "Unexplained"],
    open: ["Opið", "Open"],
  };
  const CHECKS = {
    draft_invoices: ["Reikningar í drögum, ekki taldir með", "Draft invoices, not counted"],
    draft_expenses: ["Gjöld í drögum, ekki talin með", "Draft expenses, not counted"],
    skipped_invoices: ["Reikningar sem ekki var hægt að lesa og eru ekki taldir með", "Invoices that could not be read and are not counted"],
    skipped_expenses: ["Gjöld sem ekki var hægt að lesa og eru ekki talin með", "Expenses that could not be read and are not counted"],
    invoice_lines_differ: ["Reikningar þar sem línur og samtala stemma ekki", "Invoices whose lines and total differ"],
    credit_positive: ["Kreditreikningar með jákvæðri upphæð, reiknaðir sem neikvæðir", "Credit notes with a positive amount, counted as negative"],
    cancelled_without_credit: ["Ógiltir reikningar án kreditreiknings, bakfærðir á ógildingardegi", "Cancelled invoices without a credit note, reversed on the cancellation date"],
    credit_not_matched: ["Ógiltir reikningar þar sem upphæð eða dagsetning kreditreiknings stemmir ekki", "Cancelled invoices whose credit note has another amount or date"],
    deductible_unknown: ["Gjöld án upplýsinga um frádrátt, innskattur ekki reiknaður", "Expenses with no deductible mark, input VAT not counted"],
    no_due_date: ["Ógreiddir reikningar án eindaga", "Unpaid invoices without a final due date"],
    period_outside_pull: ["Tímabilið nær út fyrir sóttu gögnin. Tölur geta vantað.", "The period goes beyond the fetched data. Figures may be missing."],
    no_meta: ["Ekki er vitað hvenær gögnin voru sótt", "It is not known when the data was fetched"],
    stale_days: ["Dagar síðan gögnin voru sótt", "Days since the data was fetched"],
    incomplete_files: ["Skrár þar sem línur vantar miðað við Payday", "Files with fewer rows than Payday reports"],
  };
  const PLAIN_CHECKS = ["period_outside_pull", "no_meta"];
  const own = (table, key) => Object.prototype.hasOwnProperty.call(table, key);
  const pickLang = (pair) => pair[IS ? 0 : 1];
  const t = (key) => pickLang(TEXT[key]);
  // Codes from the findings file: translate known ones, show the rest as written.
  const label = (code) => (own(TEXT, code) ? t(code) : String(code).replace(/_/g, " "));

  // --- formatting (by hand: not every browser ships Icelandic locale data) ---
  const MONTHS = IS
    ? ["janúar", "febrúar", "mars", "apríl", "maí", "júní", "júlí", "ágúst", "september", "október", "nóvember", "desember"]
    : ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const SHORT = MONTHS.map((m) => m.slice(0, 3));
  const MINUS = "\u2212", NBSP = "\u00a0";

  function num(value, decimals) {
    if (value === null || value === undefined) return "";
    const places = decimals === undefined ? (Math.abs(value - Math.round(value)) < 0.005 ? 0 : 2) : decimals;
    const parts = Math.abs(value).toFixed(places).split(".");
    const text = parts[0].replace(/\B(?=(\d{3})+$)/g, ".") + (parts[1] ? "," + parts[1] : "");
    return (value < 0 && /[1-9]/.test(text) ? MINUS : "") + text;
  }
  const unit = data.currency === "ISK" ? "kr." : data.currency;
  const money = (value) => num(value, data.kind === "overview" ? 0 : undefined) + NBSP + unit;
  const signed = (value) => (value > 0 ? "+" : "") + num(value);
  function day(iso) {
    const m = /^(\d{4})-(\d\d)-(\d\d)/.exec(iso || "");
    return m ? m[3] + "." + m[2] + "." + m[1] : iso || "";
  }
  function longDay(iso) {
    const m = /^(\d{4})-(\d\d)-(\d\d)/.exec(iso || "");
    return m ? Number(m[3]) + (IS ? ". " : " ") + MONTHS[m[2] - 1] + " " + m[1] : iso || "";
  }
  const stamp = (iso) => (iso ? day(iso) + (iso.length > 15 ? " " + (IS ? "kl. " : "") + iso.slice(11, 16) : "") : "");
  const monthName = (key) => MONTHS[key.slice(5, 7) - 1] + " " + key.slice(0, 4);
  const monthSpan = (from, to) => SHORT[from.slice(5, 7) - 1] + "\u2013" + SHORT[to.slice(5, 7) - 1] + " " + to.slice(0, 4);

  const ALPHABET = "0123456789aábcdðeéfghiíjklmnoóprstuúvwxyýzþæö";
  function compare(a, b) {
    if (typeof a === "number" && typeof b === "number") return a - b;
    const x = String(a).toLowerCase(), y = String(b).toLowerCase();
    for (let i = 0; i < Math.min(x.length, y.length); i++) {
      if (x[i] === y[i]) continue;
      const p = ALPHABET.indexOf(x[i]), q = ALPHABET.indexOf(y[i]);
      return p === q ? (x[i] < y[i] ? -1 : 1) : p - q;
    }
    return x.length - y.length;
  }

  // --- DOM helpers ---
  const SVG = "http://www.w3.org/2000/svg";
  function fill(node, attrs, children) {
    for (const [key, value] of Object.entries(attrs || {})) {
      if (value === null || value === undefined || value === false) continue;
      if (key === "text") node.textContent = value;
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value === true ? "" : value);
    }
    for (const child of children || []) if (child) node.append(child);
    return node;
  }
  const h = (tag, attrs, children) => fill(document.createElement(tag), attrs, children);
  const s = (tag, attrs, children) => fill(document.createElementNS(SVG, tag), attrs, children);
  let ids = 0;
  const newId = () => "n" + ++ids;

  function icon(kind) {
    const shapes = {
      ok: "M3 8.5l3.2 3.2L13 4.8",
      bad: "M8 3v6.2M8 12.2v.8",
      unknown: "M5.6 6a2.4 2.4 0 1 1 3.6 2c-.8.5-1.2.9-1.2 1.8M8 12.4v.6",
    };
    return s("svg", { class: "icon", viewBox: "0 0 16 16", "aria-hidden": "true" }, [s("path", { d: shapes[kind] })]);
  }

  function download(name, text, type) {
    const url = URL.createObjectURL(new Blob([text], { type: type + ";charset=utf-8" }));
    const link = h("a", { href: url, download: name });
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  }
  // Excel runs text that looks like a formula. Numbers are written as numbers and left alone.
  function csvCell(value) {
    if (typeof value === "number") return String(value).replace(".", ",");
    let text = value === null || value === undefined ? "" : String(value);
    if (/^\s*[=+\-@\uff1d\uff0b\uff0d\uff20\u2212]|^[\t\r\n]/.test(text)) text = "'" + text;
    return '"' + text.replace(/"/g, '""') + '"';
  }
  const csv = (rows) => "\ufeff" + rows.map((r) => r.map(csvCell).join(";")).join("\r\n") + "\r\n";

  // --- table with sorting, filtering and paging ---
  // columns: {key, title, value(row), show(row) -> text or node, num, rank(row)}
  function table(options) {
    const { columns, rows, caption, pageSize = 50, filters = [], searchText, exportName } = options;
    let sorted = options.sort || null, limit = pageSize, hits = rows;
    const chosen = {};
    const body = h("tbody");
    const status = h("p", { class: "count", role: "status" });
    const activeFilters = h("p", { class: "print-only" });
    const more = h("button", { type: "button", class: "quiet", text: t("more"), onclick: () => {
      const first = body.children.length;
      limit += pageSize; draw();
      const target = body.children[first];
      if (target) { target.tabIndex = -1; target.focus({ preventScroll: true }); }
    } });
    const headers = columns.map((col) => {
      const th = h("th", { scope: "col", class: col.num ? "num" : null, "data-title": col.title });
      th.append(h("button", { type: "button", class: "sort", text: col.title, onclick: () => {
        sorted = { key: col.key, down: sorted && sorted.key === col.key ? !sorted.down : !!col.num };
        update();
      } }));
      return th;
    });
    const node = h("table", { class: "stack " + (options.className || ""), role: "table" }, [
      h("caption", { class: "sr", text: caption }),
      h("thead", {}, [h("tr", { role: "row" }, headers)]), body]);

    const search = h("input", { type: "search", id: newId(), autocomplete: "off", oninput: () => { limit = pageSize; update(); } });
    const selects = filters.map((f) => {
      const select = h("select", { id: newId(), onchange: () => { limit = pageSize; update(); } },
        [h("option", { value: "", text: t("all") })].concat(f.options.map((o) => h("option", { value: String(o.value), text: o.text }))));
      return { f, select };
    });
    const reset = h("button", { type: "button", class: "quiet", text: t("reset"), onclick: () => {
      search.value = ""; selects.forEach((x) => { x.select.value = ""; }); limit = pageSize; update(); search.focus();
    } });
    const controls = searchText ? h("div", { class: "filters", role: "search", "aria-label": caption }, [
      field(t("search"), search), ...selects.map((x) => field(x.f.title, x.select)), reset]) : null;
    const exporter = exportName ? h("button", { type: "button", class: "quiet", text: t("csv"), onclick: () =>
      download(exportName, csv([columns.map((c) => c.title)].concat(hits.map((r) => columns.map((c) => c.value(r))))), "text/csv") }) : null;

    function update() {
      selects.forEach((x) => { chosen[x.f.key] = x.select.value; });
      const words = search.value.toLowerCase().split(/\s+/).filter(Boolean);
      hits = rows.filter((row) => selects.every((x) => !x.select.value || String(x.f.value(row)) === x.select.value)
        && (!words.length || words.every((w) => searchText(row).toLowerCase().includes(w))));
      if (sorted) {
        const col = columns.find((c) => c.key === sorted.key), sign = sorted.down ? -1 : 1;
        const empty = (v) => v === null || v === undefined || v === "";
        hits = hits.slice().sort((a, b) => {
          const x = (col.rank || col.value)(a), y = (col.rank || col.value)(b);
          if (empty(x) || empty(y)) return empty(x) - empty(y); // blanks last, both ways
          return sign * compare(x, y);
        });
      }
      columns.forEach((c, i) => headers[i].setAttribute("aria-sort",
        !sorted || sorted.key !== c.key ? "none" : sorted.down ? "descending" : "ascending"));
      const used = selects.filter((x) => x.select.value)
        .map((x) => x.f.title + ": " + x.select.selectedOptions[0].textContent);
      if (words.length) used.push(t("search") + ": " + search.value);
      activeFilters.textContent = used.join(", ");
      draw();
      if (options.onfilter) options.onfilter(chosen);
    }
    function draw() {
      const shown = hits.slice(0, limit);
      body.replaceChildren(...shown.map((row) => h("tr", { role: "row" }, columns.map((col) => {
        const content = (col.show || col.value)(row);
        const cell = h("td", { role: "cell", class: [col.num ? "num" : "", col.className || ""].join(" ").trim() || null, "data-label": col.title });
        cell.append(content instanceof Node ? content : String(content === null || content === undefined ? "" : content));
        return cell;
      }))));
      if (!shown.length) body.append(h("tr", { role: "row" }, [h("td", { role: "cell", colspan: columns.length, class: "empty", text: t("noRows") })]));
      const counts = num(shown.length) + (IS ? " af " : " of ") + num(hits.length);
      const total = options.total ? " \u00b7 " + t("total") + " " + money(hits.reduce((a, r) => a + options.total(r), 0)) : "";
      const all = hits.length === rows.length ? "" : " (" + (IS ? "alls " : "out of ") + num(rows.length) + ")";
      status.textContent = (IS ? "S\u00fdni " : "Showing ") + counts + all + total;
      more.hidden = shown.length >= hits.length;
    }
    update();
    return {
      node: h("div", { class: "table-block" }, [controls, activeFilters, h("div", { class: "above" }, [status, exporter]), h("div", { class: "scroll" }, [node]), more]),
      set(key, value) {
        const hit = selects.find((x) => x.f.key === key);
        hit.select.value = hit.select.value === String(value) ? "" : String(value);
        limit = pageSize; update();
      },
      showAll() { const old = limit; limit = Infinity; draw(); return () => { limit = old; draw(); }; },
      redraw: update,
    };
  }
  const field = (title, control) => h("div", { class: "field" }, [h("label", { for: control.id, text: title }), control]);

  // A small table without controls.
  function plainTable(caption, heads, rows, foot) {
    const cells = (tag, row) => row.map((v, i) => h(i === 0 && tag === "td" ? "th" : tag,
      { scope: tag === "th" ? "col" : i === 0 ? "row" : null, class: heads[i].num ? "num" : null },
      [v instanceof Node ? v : document.createTextNode(v)]));
    return h("div", { class: "scroll", tabindex: "0", role: "group", "aria-label": caption }, [h("table", {}, [
      h("caption", { class: "sr", text: caption }),
      h("thead", {}, [h("tr", {}, cells("th", heads.map((x) => x.title)))]),
      h("tbody", {}, rows.map((r) => h("tr", {}, cells("td", r)))),
      foot ? h("tfoot", {}, [h("tr", {}, cells("td", foot))]) : null])]);
  }
  const asTable = (node) => h("details", { class: "as-table" }, [h("summary", { text: t("showTable") }), node]);

  function section(id, title, children) {
    const heading = h("h2", { id: id + "-h", text: title });
    return { id, title, node: h("section", { id, "aria-labelledby": id + "-h" }, [heading].concat(children)) };
  }
  const warning = (text) => h("p", { class: "warning" }, [icon("bad"), h("span", { text })]);

  // Bars with their name and amount in text, so the list is its own table.
  function barList(items, onpick) {
    const max = Math.max(1, ...items.map((x) => Math.abs(x.amount)));
    const buttons = [];
    const list = h("ul", { class: "bars" });
    const SHOWN = 8;
    items.forEach((item, i) => {
      const bar = h("span", { class: "bar" + (item.amount < 0 ? " negative" : "") });
      bar.style.width = (100 * Math.abs(item.amount)) / max + "%";
      const parts = [h("span", { class: "bar-name", text: item.name }), h("span", { class: "bar-amount", text: num(item.amount, 0) }),
        h("span", { class: "bar-track", "aria-hidden": "true" }, [bar])];
      const row = onpick
        ? h("button", { type: "button", "aria-pressed": "false", onclick: () => onpick(i) }, parts)
        : h("div", {}, parts);
      if (onpick) buttons.push(row);
      list.append(h("li", { class: i >= SHOWN ? "extra" : null }, [row]));
    });
    const wrap = h("div", { class: "bar-list" }, [list]);
    if (items.length > SHOWN) {
      const text = () => (wrap.classList.contains("open") ? t("showFewer") : t("showAll") + " (" + num(items.length) + ")");
      const toggle = h("button", { type: "button", class: "quiet", "aria-expanded": "false", onclick: () => {
        toggle.setAttribute("aria-expanded", String(wrap.classList.toggle("open")));
        toggle.textContent = text();
      } });
      toggle.textContent = text();
      wrap.append(toggle);
    }
    return { node: wrap, mark: (index) => buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(String(i) === index))) };
  }

  // --- month chart ---
  function niceStep(span) {
    const raw = span / 4, power = Math.pow(10, Math.floor(Math.log10(raw)));
    return [1, 2, 2.5, 5, 10].map((n) => n * power).find((n) => n >= raw);
  }
  function monthChart(months, onpick) {
    const values = months.flatMap((m) => [m.revenue, m.expenses]);
    const step = niceStep(Math.max(1, Math.max(0, ...values) - Math.min(0, ...values)));
    const top = Math.max(step, Math.ceil(Math.max(0, ...values) / step) * step);
    const bottom = Math.floor(Math.min(0, ...values) / step) * step;
    const scale = top >= 2e6 ? 1e6 : top >= 2e3 ? 1e3 : 1;
    const caption = scale === 1e6 ? t("inMillions") : scale === 1e3 ? t("inThousands") : t("inKronur");
    const tip = h("div", { class: "tip", hidden: true });
    const live = h("p", { class: "sr", role: "status" });
    const box = h("div", { class: "chart", tabindex: "0", role: "group", "aria-label": t("byMonth") + ". " + (onpick ? t("chartKeys") : "") });
    let current = -1, bands = [], geometry;
    const HEIGHT = 260, PAD = { left: 34, right: 4, top: 10, bottom: 26 };

    function draw() {
      const width = Math.max(240, box.clientWidth);
      const band = (width - PAD.left - PAD.right) / months.length;
      const barWidth = Math.max(2, Math.min(18, (band - 6) / 2));
      const y = (v) => PAD.top + ((top - v) / (top - bottom)) * (HEIGHT - PAD.top - PAD.bottom);
      const svg = s("svg", { viewBox: "0 0 " + width + " " + HEIGHT, width, height: HEIGHT, "aria-hidden": "true" });
      for (let v = bottom; v <= top + step / 2; v += step) {
        svg.append(s("line", { class: Math.abs(v) < step / 2 ? "axis" : "grid", x1: PAD.left, x2: width - PAD.right, y1: y(v), y2: y(v) }));
        const tick = Math.round((v / scale) * 100) / 100;
        svg.append(s("text", { class: "tick", x: PAD.left - 8, y: y(v) + 4, "text-anchor": "end", text: num(tick, Number.isInteger(tick) ? 0 : Number.isInteger(tick * 10) ? 1 : 2) }));
      }
      const every = Math.ceil(34 / band);
      bands = months.map((m, i) => {
        const left = PAD.left + band * i, middle = left + band / 2;
        const g = s("g", { class: "band" }, [s("rect", { class: "hit", x: left, y: PAD.top, width: band, height: HEIGHT - PAD.top - PAD.bottom })]);
        [["revenue", middle - barWidth - 1], ["expenses", middle + 1]].forEach(([key, x]) => {
          const value = m[key];
          if (Math.abs(y(value) - y(0)) < 0.5) return;
          g.append(s("path", { class: key, d: column(x, barWidth, y(0), y(value)) }));
        });
        if (i % every === 0) g.append(s("text", { class: "tick", x: middle, y: HEIGHT - 8, "text-anchor": "middle",
          text: SHORT[m.month.slice(5, 7) - 1] + (months.length > 12 && m.month.endsWith("-01") ? " " + m.month.slice(2, 4) : "") }));
        g.addEventListener("pointerenter", () => focus(i, false));
        if (onpick) g.addEventListener("click", () => onpick(m.month));
        svg.append(g);
        return g;
      });
      geometry = { band, width };
      box.replaceChildren(svg, tip);
    }
    function focus(i, speak) {
      current = i;
      bands.forEach((g, n) => g.classList.toggle("on", n === i));
      if (i < 0) { tip.hidden = true; return; }
      const m = months[i];
      const lines = [["revenue", m.revenue], ["expenses", m.expenses], [null, m.revenue - m.expenses]];
      tip.replaceChildren(h("strong", { text: monthName(m.month) }), h("dl", {}, lines.flatMap(([key, v]) => [
        h("dt", {}, [h("i", { class: "key " + (key || "") }), document.createTextNode(t(key || "result"))]), h("dd", { text: num(v, 0) })])));
      tip.hidden = false;
      const x = PAD.left + geometry.band * (i + 0.5);
      tip.style.left = Math.min(Math.max(0, x - tip.offsetWidth / 2), geometry.width - tip.offsetWidth) + "px";
      if (speak) live.textContent = monthName(m.month) + ". " + lines.map(([k, v]) => t(k || "result") + " " + money(v)).join(", ");
    }
    box.addEventListener("pointerleave", () => focus(-1));
    box.addEventListener("blur", () => focus(-1));
    box.addEventListener("keydown", (e) => {
      const move = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (move) focus(Math.min(months.length - 1, Math.max(0, current + move)), true);
      else if (e.key === "Escape") focus(-1);
      else if ((e.key === "Enter" || e.key === " ") && current >= 0 && onpick) onpick(months[current].month);
      else return;
      e.preventDefault();
    });
    let last = 0;
    new ResizeObserver(() => {
      if (box.clientWidth !== last) { last = box.clientWidth; draw(); }
    }).observe(box);
    const legend = h("p", { class: "legend" }, [h("span", {}, [h("i", { class: "key revenue" }), document.createTextNode(t("revenue"))]),
      h("span", {}, [h("i", { class: "key expenses" }), document.createTextNode(t("expenses"))]), h("span", { class: "unit", text: caption })]);
    return h("figure", {}, [legend, box, live]);
  }
  // Rounded at the data end, square at the zero line.
  function column(x, w, zero, end) {
    const r = Math.min(3, w / 2, Math.abs(end - zero)), d = end < zero ? r : -r;
    return "M" + x + " " + zero + "V" + (end + d) + "Q" + x + " " + end + " " + (x + r) + " " + end + "H" + (x + w - r)
      + "Q" + (x + w) + " " + end + " " + (x + w) + " " + (end + d) + "V" + zero + "Z";
  }

  // --- overview ---
  function overview() {
    const k = data.kpi, out = [];
    const detailed = !data.shareable;
    const vendorName = (i) => data.vendors[i].name || t("unnamed");
    const accountName = (i) => [data.accounts[i].code, data.accounts[i].name].filter(Boolean).join(" ") || t("noAccount");
    const lastVat = data.vat.filter((p) => !p.partial).pop() || data.vat[data.vat.length - 1];

    const line = (key, value, cls) => h("div", { class: cls || null }, [h("dt", {}, [["revenue", "expenses"].includes(key) ? h("i", { class: "key " + key }) : null, document.createTextNode(t(key))]), h("dd", { text: money(value) })]);
    const tile = (title, value, note, alert) => h("div", { class: "tile" + (alert ? " alert" : "") }, [h("dt", {}, [alert ? icon("bad") : null, document.createTextNode(title)]), h("dd", {}, [h("b", { text: value }), h("small", { text: note })])]);
    out.push({ node: h("div", { class: "opening" }, [
      h("div", {}, [h("dl", { class: "sum" }, [line("revenue", k.revenue), line("expenses", k.expenses && -k.expenses), line("result", k.result, "result")]), h("p", { class: "fine", text: t("resultNote") })]),
      h("dl", { class: "tiles" }, [
        tile(t("unpaid"), money(k.unpaid), invoiceCount(k.unpaid_count)),
        tile(t("overdue"), money(k.overdue), invoiceCount(k.overdue_count), k.overdue_count > 0),
        lastVat ? tile(t("vatNow"), money(lastVat.net), monthSpan(lastVat.from, lastVat.to) + (lastVat.partial ? ", " + t("partial") : "")) : null])]) });

    // What to look at first, each linking to its section.
    const todo = [];
    const add = (text, value, target) => todo.push(h("li", {}, [h("a", { href: "#" + target, text }), h("span", { text: value })]));
    if (k.overdue_count) add(t("overdueInvoices"), money(k.overdue), "unpaid");
    if (data.foreign.count) add(t("foreign"), money(data.foreign.amount), "foreign");
    for (const [code, n] of Object.entries(data.checks)) if (own(CHECKS, code)) add(pickLang(CHECKS[code]), PLAIN_CHECKS.includes(code) ? "" : num(n), "source");
    out.push(section("attention", t("attention"), [todo.length ? h("ul", { class: "todo" }, todo) : h("p", { text: t("attentionNone") })]));

    let rowTable = null, vendorBars, accountBars;
    const pick = (key) => (value) => { rowTable.set(key, value); document.getElementById("rows").scrollIntoView(); };
    out.push(section("months", t("byMonth"), [
      detailed ? h("p", { class: "lead screen-only", text: t("byMonthNote") }) : null,
      monthChart(data.months, detailed ? pick("month") : null),
      asTable(plainTable(t("byMonth"), [{ title: t("month") }, { title: t("revenue"), num: true }, { title: t("expenses"), num: true }, { title: t("result"), num: true }],
        data.months.map((m) => [monthName(m.month), num(m.revenue, 0), num(m.expenses, 0), num(m.revenue - m.expenses, 0)]),
        [t("total"), num(k.revenue, 0), num(k.expenses, 0), num(k.result, 0)]))]));

    const ages = barList(data.ageing.map((b) => ({ name: t(b.key) + " (" + num(b.count) + ")", amount: b.amount })));
    ages.node.classList.add("ages");
    out.push(section("unpaid", t("unpaid"), [
      h("p", { class: "lead", text: t("unpaidLead") + (IS ? " \u00feann " : " on ") + longDay(data.as_of) + "." }),
      warning(t("unpaidWarn")), h("h3", { text: t("age") }), ages.node,
      detailed && data.unpaid.length ? table({ caption: t("unpaid"), rows: data.unpaid, pageSize: 25, sort: { key: "days", down: true }, columns: [
        { key: "number", title: t("number"), value: (r) => r.number },
        { key: "customer", title: t("customer"), value: (r) => r.customer || t("unnamed"), className: "main" },
        { key: "date", title: t("date"), value: (r) => r.date, show: (r) => day(r.date) },
        { key: "due", title: t("due"), value: (r) => r.due, show: (r) => day(r.due) },
        { key: "days", title: t("daysLate"), num: true, value: (r) => r.days, show: (r) => (r.days > 0 ? num(r.days) : "\u2013") },
        { key: "amount", title: t("withVat"), num: true, value: (r) => r.amount, show: (r) => num(r.amount, 0) }],
      total: (r) => r.amount }).node : null]));

    vendorBars = barList(data.vendors.map((v) => ({ name: v.name || t("unnamed"), amount: v.amount })), detailed ? pick("vendor") : null);
    accountBars = barList(data.accounts.map((a, i) => ({ name: accountName(i), amount: a.amount })), detailed ? pick("account") : null);
    out.push(section("spending", t("whereTo"), [
      h("p", { class: "lead" }, [document.createTextNode(t("costNote") + " "), detailed ? h("span", { class: "screen-only", text: t("pick") }) : null]),
      h("div", { class: "pair" }, [h("div", {}, [h("h3", { text: t("vendors") }), vendorBars.node]), h("div", {}, [h("h3", { text: t("accounts") }), accountBars.node])])]));

    if (detailed) {
      const DATE = 0, VENDOR = 1, ACCOUNT = 2, NOTE = 3, COST = 4, VAT = 5, INPUT = 6, PAID = 7;
      rowTable = table({
        caption: t("rows"), rows: data.rows, pageSize: 20, exportName: "faerslur.csv", total: (r) => r[COST], sort: { key: "date", down: true },
        searchText: (r) => vendorName(r[VENDOR]) + " " + accountName(r[ACCOUNT]) + " " + r[NOTE] + " " + Math.round(r[COST]) + " " + num(r[COST], 0),
        filters: [
          { key: "month", title: t("month"), value: (r) => r[DATE].slice(0, 7), options: data.months.map((m) => ({ value: m.month, text: monthName(m.month) })) },
          { key: "vendor", title: t("vendor"), value: (r) => r[VENDOR], options: data.vendors.map((v, i) => ({ value: i, text: vendorName(i) })) },
          { key: "account", title: t("account"), value: (r) => r[ACCOUNT], options: data.accounts.map((a, i) => ({ value: i, text: accountName(i) })) }],
        onfilter: (f) => { vendorBars.mark(f.vendor); accountBars.mark(f.account); },
        columns: [
          { key: "date", title: t("date"), value: (r) => r[DATE], show: (r) => day(r[DATE]) },
          { key: "vendor", title: t("vendor"), value: (r) => vendorName(r[VENDOR]), className: "main" },
          { key: "text", title: t("text"), value: (r) => r[NOTE] },
          { key: "account", title: t("account"), value: (r) => accountName(r[ACCOUNT]) },
          { key: "paid", title: t("status"), value: (r) => (r[PAID] ? t("paid") : t("notPaid")) },
          { key: "vat", title: t("vat"), num: true, value: (r) => r[VAT], show: (r) => num(r[VAT], 0) },
          { key: "input", title: t("inputVat"), num: true, value: (r) => r[INPUT], show: (r) => num(r[INPUT], 0) },
          { key: "cost", title: t("cost"), num: true, value: (r) => r[COST], show: (r) => num(r[COST], 0) }],
      });
      out.push(section("rows", t("rows"), [rowTable.node]));
    }

    const other = data.vat.some((p) => p.base_other);
    const vatKeys = ["base24", "base11", "base0"].concat(other ? ["base_other"] : [], ["output", "input", "net"]);
    const vatHeads = { base24: "base24", base11: "base11", base0: "base0", base_other: "baseOther", output: "output", input: "input", net: "toPay" };
    out.push(section("vat", t("vatTitle"), [warning(t("vatWarn")), h("p", { class: "lead", text: t("vatNote") + " " + t("negativeRefund") }),
      plainTable(t("vatTitle"), [{ title: t("period") }].concat(vatKeys.map((key) => ({ title: t(vatHeads[key]), num: true }))),
        data.vat.map((p) => [h("span", {}, [document.createTextNode(monthSpan(p.from, p.to)), p.partial ? h("small", { text: t("partial") }) : null])].concat(vatKeys.map((key) => num(p[key], 0)))),
        [t("total")].concat(vatKeys.map((key) => num(data.vat.reduce((a, p) => a + p[key], 0), 0))))]));

    if (data.foreign.count) out.push(section("foreign", t("foreign"), [h("p", { class: "lead", text: t("foreignLead") }),
      detailed ? plainTable(t("foreign"), [{ title: t("vendor") }, { title: t("reason") }, { title: t("count"), num: true }, { title: t("amount"), num: true }],
        data.foreign.vendors.map((v) => [vendorName(v.vendor), t(v.reason), num(v.count), num(v.amount, 0)]), [t("total"), "", num(data.foreign.vendors.reduce((a, v) => a + v.count, 0)), num(data.foreign.amount, 0)])
        : h("p", { text: num(data.foreign.count) + " \u00b7 " + money(data.foreign.amount) })]));

    if (data.deadlines.length) out.push(section("deadlines", t("deadlines"), [h("p", { class: "lead", text: t("deadlinesNote") }), h("ul", { class: "dates" },
      data.deadlines.map((d) => h("li", {}, [h("time", { datetime: d.date, text: longDay(d.date) }), h("span", { text: d.title })])))]));

    out.push(section("source", t("source"), [h("p", { class: "lead", text: detailed ? t("masked") : t("shareable") }),
      Object.keys(data.checks).length ? h("ul", { class: "notes" }, Object.entries(data.checks).filter(([c]) => own(CHECKS, c)).map(([code, n]) => h("li", { text: pickLang(CHECKS[code]) + (PLAIN_CHECKS.includes(code) ? "" : ": " + num(n)) }))) : null,
      data.files.length ? plainTable(t("source"), [{ title: t("file") }, { title: t("fetched") }, { title: t("rowsFetched"), num: true }, { title: t("rowsTotal"), num: true }],
        data.files.map((f) => [f.name, stamp(f.pulled_at), num(f.count), f.total === null ? "\u2013" : num(f.total) + (f.total !== f.count ? " (" + t("mismatch") + ")" : "")])) : null]));
    return out;
  }
  const one = (n) => n % 10 === 1 && n % 100 !== 11; // 21 reikningur, 11 reikningar
  const invoiceCount = (n) => num(n) + " " + (IS ? (one(n) ? "reikningur" : "reikningar") : n === 1 ? "invoice" : "invoices");

  // --- audit ---
  const stateOf = (a) => (a.residual === null ? "unknown" : a.residual === 0 ? "ok" : "bad");

  function bridge(account) {
    const state = stateOf(account);
    const verdict = h("p", { class: "verdict " + state }, [icon(state), h("span", {}, [h("b", { text: t(state) }), document.createTextNode(" ")]),
      h("span", { class: "gap", text: state === "unknown" ? t("unknownNote") : t("residual") + ": " + money(account.residual) })]);
    const head = h("h3", {}, [document.createTextNode(account.name + " "), h("small", { text: account.code })]);
    if (state === "unknown") return h("article", { class: "account" }, [head, verdict]);

    let level = account.bank;
    const steps = account.items.map((item) => ({ name: item.label, amount: item.amount, from: level, to: (level += item.amount) }));
    if (state === "bad") steps.push({ name: t("residual"), amount: account.residual, from: level, to: account.gl, gap: true });
    const levels = [account.bank, account.gl].concat(steps.map((x) => x.to));
    const low = Math.min(...levels), span = Math.max(...levels) - low || 1;
    const x = (v) => 3 + (94 * (v - low)) / span; // percent, with room for the end marks
    const mark = (v) => s("line", { class: "level", x1: x(v) + "%", x2: x(v) + "%", y1: "15%", y2: "85%" });
    const drawing = (children) => h("td", { class: "drawing", "aria-hidden": "true" }, [s("svg", { width: "100%", height: "100%" }, children)]);
    const link = (v, y1, y2) => s("line", { class: "link", x1: x(v) + "%", x2: x(v) + "%", y1, y2 });
    const row = (cls, name, node, amount, balance) => h("tr", { class: cls }, [h("th", { scope: "row", text: name }), node, h("td", { class: "num", text: amount }), h("td", { class: "num", text: balance })]);
    const body = [row("end", t("bank"), drawing([link(account.bank, "50%", "100%"), mark(account.bank)]), "", num(account.bank))];
    for (const step of steps) {
      const start = x(Math.min(step.from, step.to)), width = Math.max(0.6, Math.abs(x(step.to) - x(step.from)));
      body.push(row(step.gap ? "gap-row" : "step", step.name, drawing([
        link(step.from, "0%", "50%"), link(step.to, "50%", "100%"),
        s("rect", { class: step.gap ? "gap" : step.amount < 0 ? "minus" : "plus", x: start + "%", width: width + "%", y: "50%", height: 16, transform: "translate(0 -8)", rx: 2 })]),
      signed(step.amount), num(Math.round(step.to * 100) / 100)));
    }
    body.push(row("end final", t("book"), drawing([link(account.gl, "0%", "50%"), mark(account.gl)]), "", num(account.gl)));
    return h("article", { class: "account" }, [head, verdict, h("table", { class: "bridge" }, [
      h("caption", { class: "sr", text: account.name + ": " + t("bank") + ", " + t("book") }),
      h("thead", {}, [h("tr", {}, [h("th", { scope: "col", text: "" }, [h("span", { class: "sr", text: t("text") })]), h("td", { class: "drawing", "aria-hidden": "true" }), h("th", { scope: "col", class: "num", text: t("amount") }), h("th", { scope: "col", class: "num", text: t("running") })])]),
      h("tbody", {}, body)])]);
  }

  function audit() {
    const out = [], states = data.accounts.map(stateOf);
    const good = states.filter((x) => x === "ok").length;
    const decisions = new Map();
    let dirty = false;

    const failed = data.accounts.filter((a) => stateOf(a) === "bad");
    const lines = [];
    if (data.accounts.length) lines.push(IS
      ? num(good) + " af " + num(states.length) + (one(states.length) ? " reikningi stemmir" : " reikningum stemma") + " við bankann."
      : num(good) + " of " + num(states.length) + " accounts match the bank.");
    failed.forEach((a) => lines.push(IS ? "Á reikningnum " + a.name + " eru " + money(Math.abs(a.residual)) + " óútskýrðar." : money(Math.abs(a.residual)) + " on " + a.name + " is unexplained."));
    data.accounts.filter((a) => stateOf(a) === "unknown").forEach((a) => lines.push(IS ? "Stöðu vantar fyrir reikninginn " + a.name + "." : "A balance is missing for " + a.name + "."));
    lines.push(IS ? (one(data.findings.length) ? num(data.findings.length) + " atriði bíður ákvörðunar." : num(data.findings.length) + " atriði bíða ákvörðunar.")
      : num(data.findings.length) + (data.findings.length === 1 ? " item is" : " items are") + " waiting for a decision.");
    out.push({ node: h("div", { class: "opening audit" }, [h("p", { class: "statement", text: lines.join(" ") }),
      h("ul", { class: "states" }, data.accounts.map((a, i) => h("li", { class: states[i] }, [icon(states[i]), h("a", { href: "#account-" + i, text: a.name }), h("span", { text: t(states[i]) })])))]) });

    out.push(section("sum", t("sumTest"), data.accounts.length ? [h("p", { class: "lead", text: t("sumLead") + " " + t("scaleNote") })].concat(data.accounts.map((a, i) => { const n = bridge(a); n.id = "account-" + i; return n; }))
      : [warning(t("noAccounts"))]));

    const progress = h("p", { class: "progress", role: "status" });
    const button = h("button", { type: "button", class: "primary", text: t("download"), onclick: () => {
      const list = data.findings.filter((f) => decisions.has(f.id)).map((f) => ({ id: f.id, decision: decisions.get(f.id).decision, note: decisions.get(f.id).note }));
      download("decisions.json", JSON.stringify({ report_id: data.report_id, decisions: list }, null, 1) + "\n", "application/json");
      dirty = false; report(t("saved"));
    } });
    function report(message) {
      const n = data.findings.filter((f) => decisions.has(f.id) && decisions.get(f.id).decision).length;
      progress.textContent = num(n) + (IS ? " af " : " of ") + num(data.findings.length) + " " + t("decided") + (message ? " \u00b7 " + message : dirty ? " \u00b7 " + t("unsaved") : "");
    }
    function change(id, patch) {
      const next = Object.assign({ decision: null, note: "" }, decisions.get(id), patch);
      if (next.decision || next.note) decisions.set(id, next); else decisions.delete(id);
      dirty = true; report();
    }
    window.addEventListener("beforeunload", (e) => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });

    const CHOICES = ["approve", "reject", "ask_accountant"];
    function decide(f) {
      const name = newId(), now = decisions.get(f.id) || { decision: null, note: "" };
      const note = h("input", { type: "text", maxlength: "500", placeholder: t("note"), "aria-label": t("noteFor") + " " + f.id, oninput: () => change(f.id, { note: note.value }) });
      note.value = now.note;
      return h("div", { class: "decide" }, [h("fieldset", {}, [h("legend", { class: "sr", text: t("decision") + " " + f.id })].concat(CHOICES.map((c) => {
        const input = h("input", { type: "radio", name, value: c, id: name + c, onchange: () => change(f.id, { decision: c }) });
        input.checked = now.decision === c;
        return h("span", { class: "choice " + c }, [input, h("label", { for: name + c, text: t(c) })]);
      }))), note]);
    }
    const distinct = (key) => [...new Set(data.findings.map((f) => f[key]).filter(Boolean))].map((v) => ({ value: v, text: label(v) })).sort((a, b) => compare(a.text, b.text));
    const confidenceRank = (f) => { const i = ["low", "medium", "high"].indexOf(f.confidence); return i >= 0 ? i : isNaN(parseFloat(f.confidence)) ? null : 2 * parseFloat(f.confidence); };
    const state = (f) => (decisions.get(f.id) || {}).decision || "undecided";
    const list = table({
      caption: t("fixes"), rows: data.findings, className: "findings", pageSize: 100,
      searchText: (f) => [f.id, f.description, f.counterparty, f.current_account, f.suggested_account, label(f.issue_type), f.note, num(f.amount)].join(" "),
      filters: [
        { key: "issue", title: t("issue"), value: (f) => f.issue_type, options: distinct("issue_type") },
        { key: "confidence", title: t("confidence"), value: (f) => f.confidence, options: distinct("confidence") },
        { key: "decision", title: t("decision"), value: state, options: CHOICES.concat("undecided").map((c) => ({ value: c, text: t(c) })) }],
      columns: [
        { key: "date", title: t("date"), value: (f) => f.date, show: (f) => h("span", {}, [document.createTextNode(day(f.date)), h("small", { text: f.id })]) },
        { key: "description", title: t("finding"), value: (f) => f.description, className: "main", show: (f) => h("div", {}, [h("b", { text: f.description }), h("span", { class: "party", text: f.counterparty }),
          h("span", { class: "tags", text: [label(f.issue_type), f.status && f.status !== "open" ? label(f.status) : ""].filter(Boolean).join(" \u00b7 ") }),
          f.note ? h("span", { class: "why", text: f.note }) : null,
          h("dl", { class: "move" }, [["from", f.current_account], ["to", f.suggested_account]].filter((x) => x[1]).flatMap(([key, v]) => [h("dt", { text: t(key) }), h("dd", { text: v })]))]) },
        { key: "confidence", title: t("confidence"), value: (f) => f.confidence, rank: confidenceRank, show: (f) => label(f.confidence) },
        { key: "amount", title: t("amount"), num: true, value: (f) => f.amount, show: (f) => num(f.amount) },
        { key: "decision", title: t("decision"), value: state, show: decide, className: "decision" }],
    });
    const picker = h("input", { type: "file", id: newId(), accept: ".json,application/json", class: "sr", onchange: async () => {
      let ok = false;
      try {
        const old = JSON.parse(await picker.files[0].text());
        if (old.report_id === data.report_id && Array.isArray(old.decisions)) {
          const known = new Set(data.findings.map((f) => f.id));
          for (const d of old.decisions) if (known.has(d.id)) decisions.set(d.id, { decision: CHOICES.includes(d.decision) ? d.decision : null, note: String(d.note || "") });
          ok = true;
        }
      } catch (e) { /* not a decisions file */ }
      picker.value = "";
      if (ok) list.redraw();
      report(ok ? t("loaded") : t("loadBad"));
    } });
    report();
    const loader = h("p", { class: "loader" }, [h("span", { class: "lead", text: t("notStored") }), picker, h("label", { for: picker.id, class: "quiet", text: t("load") })]);
    const dock = h("div", { class: "dock", role: "group", "aria-label": t("decision") }, [progress, button]);
    out.push(section("fixes", t("fixes"), [warning(t("booksNothing")), loader, list.node, dock]));
    printAll.push(list);
    return out;
  }

  // --- page ---
  const printAll = [];
  const parts = data.kind === "audit" ? audit() : overview();
  const sections = parts.filter((p) => p.id);
  const title = data.kind === "audit" ? data.title || t("summary") : t("overview");
  const meta = [data.period.from && data.period.to ? longDay(data.period.from) + " \u2013 " + longDay(data.period.to) : "", t("generated") + " " + stamp(data.generated)].filter(Boolean).join(" \u00b7 ");
  document.getElementById("app").append(
    h("a", { class: "skip", href: "#main", text: t("skip") }),
    h("header", {}, [data.demo || data.shareable ? h("p", { class: "banner", text: t(data.demo ? "demo" : "shareable") }) : null, h("div", { class: "head" }, [h("div", {}, [data.company ? h("p", { class: "company", text: data.company }) : null, h("h1", { text: title }), h("p", { class: "meta", text: meta })]),
      h("button", { type: "button", class: "quiet", text: t("print"), onclick: () => window.print() })])]),
    h("div", { class: "layout" }, [h("nav", { "aria-label": t("contents") }, [h("ul", {}, sections.map((x) => h("li", {}, [h("a", { href: "#" + x.id, text: x.title })])))]),
      h("main", { id: "main", tabindex: "-1" }, parts.map((p) => p.node))]));

  // A printed list must not look complete when it is not, so the audit prints every filtered row.
  let undo = [];
  window.addEventListener("beforeprint", () => {
    const closed = [...document.querySelectorAll("details:not([open])")];
    closed.forEach((d) => { d.open = true; });
    undo = printAll.map((x) => x.showAll()).concat(() => closed.forEach((d) => { d.open = false; }));
  });
  window.addEventListener("afterprint", () => { undo.forEach((f) => f()); undo = []; });
})();
