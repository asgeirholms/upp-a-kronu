# Upp á krónu

**Óopinber verkfæri fyrir bókhald í Payday**

[English](README.en.md)

Ókeypis verkfæri sem hjálpa þér að bera bókhaldið í [Payday](https://payday.is) saman við
bankann, finna það sem vantar eða stemmir ekki og undirbúa VSK-skil. Þú keyrir þau á þinni
eigin tölvu með Claude Code, og ekkert er bókað í Payday nema þú samþykkir það.

![Yfirlitsskýrsla með tilbúnum gögnum: tekjur, gjöld, ógreiddir reikningar og áætlaður VSK](docs/images/report-overview.png)

*Fyrirtækið og allar tölur á myndinni eru tilbúningur.*

> **Þú berð ábyrgð á þínu bókhaldi.** Við erum ekki bókarar, endurskoðendur eða skattaráðgjafar.
> Þetta er verkfæri sem við notum okkur til aðstoðar, og við erum sjálf með bókara. Ef þú notar það
> er það á þína ábyrgð: farðu yfir allar tölur, berðu þær saman við Payday og bankann og spurðu
> bókarann þinn áður en þú skilar einhverju.

## Hver erum við?

[Mánahöll ehf.](https://manaholl.is) hjálpar fólki að leysa vandamál með gervigreind. Við smíðuðum
þessi verkfæri fyrir okkar eigið bókhald í Payday og deilum þeim ókeypis með öðrum sem nota Payday.

Verkefnið er óopinbert og tengist ekki Payday. Það er líka nýtt. Við höfum prófað lesturinn,
afstemminguna og VSK-tölurnar á okkar eigin bókhaldi á Linux, en ekki á Windows eða macOS.

## Prófaðu á tveimur mínútum, án aðgangs

Þú þarft hvorki aðgang að Payday né Claude til að skoða sýnidæmið.

1. Opnaðu síðu verkefnisins, `https://github.com/asgeirholms/upp-a-kronu`. Smelltu á **Code** og svo
   **Download ZIP**.
2. Afþjappaðu skrána. Á Windows: hægrismelltu og veldu **Extract All**.
3. Opnaðu möppuna `docs/demo` og tvísmelltu á `overview.html` eða `audit.html`.

Skýrslurnar opnast í vafranum og virka án nettengingar. `overview.html` er yfirlit yfir
reksturinn. `audit.html` er afstemming með lista yfir atriði sem þú samþykkir eða hafnar. Þar er
ein skekkja upp á 4.990 kr. höfð með viljandi, svo þú sjáir hvernig hún birtist.

Ef þú ert með Python 3.10 eða nýrra getur þú líka búið skýrslurnar til upp á nýtt:

```
python3 scripts/report.py demo
```

Á Windows skrifar þú `py` í stað `python3`.

## Hvað verður um gögnin þín?

> **Forsíðureglan okkar:** gerðu ráð fyrir að allt sem þú deilir á netinu, líka með gervigreind,
> geti einn daginn endað á forsíðu blaðanna. Deildu því aðeins því sem þú getur svarað fyrir.
>
> Mundu að í bókhaldinu eru líka upplýsingar um annað fólk, til dæmis viðskiptavini og starfsfólk.
> Það á líka að geta treyst þér.

Þetta skiptir máli hér, því sumar skipanirnar láta Claude lesa raunveruleg gögn:

| Hvað þú notar | Hvað Claude sér |
|---|---|
| Sýnidæmið og skiladagarnir | Engin raunveruleg gögn |
| `pull_data.py` og `report.py overview`, keyrt í skipanalínu **án Claude** | Ekkert. Gögnin fara frá Payday í þína tölvu og ekki lengra |
| `/report` | Samtölur og fjölda |
| `/setup`, `/pulse`, `/vsk`, `/audit` og `/receipts` | Færslur, kvittanir og `company.md`. Þar geta verið nöfn, kennitölur og upphæðir |

Ef þú vilt engu deila skaltu halda þig við fyrstu tvær línurnar. Svona býrð þú til yfirlitið án
Claude, eftir að uppsetningunni hér að neðan er lokið:

```
python scripts/pull_data.py
python scripts/report.py overview
```

- **Verkefnið safnar engu.** Það rekur engan netþjón og höfundarnir sjá aldrei gögnin þín.
- **Það sem Claude les fer til Anthropic**, fyrirtækisins á bak við Claude. Það á við um
  bankafærslur, reikninga, kvittanir og `company.md`. Þar geta verið nöfn og kennitölur annarra.
- **Veldu rétta áskrift.** Eins og við lásum skilmálana 23. desember 2026 má ekki nota
  einstaklingsáskriftir (Pro, Max og Ultra) í atvinnuskyni á EES-svæðinu.
  Viðskiptaskilmálar gilda um Team, Enterprise og API. Lestu gildandi skilmála áður en þú
  notar raunveruleg gögn.
- **Skýrslurnar eru venjulegar skrár á tölvunni þinni.** Þær eru ekki dulkóðaðar.

Nánar í [PRIVACY.md](PRIVACY.md).

## Hvað er gert við bókhaldið þitt?

| | |
|---|---|
| **Lesið** | Reikningar, gjöld, bókhaldslyklar, lánardrottnar og hreyfingar. |
| **Skrifað, ef þú samþykkir** | Ný gjöld sem fylgja fyrri bókun hjá sama lánardrottni. Þú sérð listann fyrst og samþykkir hann með kóða. Einnig dagbókarfærslur, en aðeins sem **drög** sem þú bókar í Payday. |
| **Aldrei gert** | Engu er breytt, eytt eða bakfært. Reikningar og greiðslur eru ekki stofnuð og VSK er ekki skilað. |

- Finnist sama upphæð í ógreiddum reikningi eða nálægri bókun er ekkert bókað. Þú ákveður það í
  Payday.
- Ef fyrri bókun vantar eða er óljós fer atriðið á lista yfir það sem þú gerir í Payday.
- Spurningar um VSK og skatta eru merktar fyrir bókarann. Claude ákveður þær ekki.
- **API-lykillinn sjálfur er ekki takmarkaður.** Við vitum ekki um leslykil hjá Payday, svo
  lykillinn veitir í raun fullan skrifaðgang. Mörkin hér að ofan eru í verkfærunum, ekki hjá
  Payday. Geymdu lykilinn eins og lykilorð.

## Uppsetning

Þú þarft:

- Python 3.10 eða nýrra
- [Claude Code](https://code.claude.com/docs/en/setup) og áskrift sem hentar (ókeypis áskrift
  dugar ekki)
- aðgang að Payday þar sem þú getur búið til API-aðgang

Hefur þú aldrei notað skipanalínu? Fylgdu þá
**[leiðbeiningum skref fyrir skref](docs/getting-started.md)**. Hér er stutta útgáfan.

**1. Sæktu verkefnið** sem ZIP eins og að ofan, eða með git:

```
git clone https://github.com/asgeirholms/upp-a-kronu
cd upp-a-kronu
```

**2. Settu upp Python-umhverfi** í möppunni.

macOS og Linux:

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

Ef Windows segir að ekki megi keyra skriftur skaltu keyra
`Set-ExecutionPolicy -Scope Process RemoteSigned` og reyna svo aftur við línu tvö. Það gildir
aðeins í þeim glugga.

**3. Settu Payday-lykilinn í `.env`.** Þú býrð hann til í Payday undir Stillingar →
Vefþjónustur / API. Opnaðu `.env` í textaritli og límdu inn bæði gildin. Ekki líma lykilinn í
spjallið við Claude.

**4. Athugaðu uppsetninguna:**

```
python scripts/doctor.py
```

Hver lína byrjar á `OK` eða `FIX`. Eðlilegt er að `company.md` vanti enn. Þessi skipun tengist ekki Payday. Bættu við `--online` til að
prófa innskráninguna líka.

**5. Ræstu Claude Code** í sama glugga með `claude` og skrifaðu `/setup`. Claude hjálpar þér þá
að búa til `company.md`, sem geymir bókhaldslykla, bankareikninga og annað um fyrirtækið þitt.

## Skipanirnar

Þú skrifar þær í Claude Code.

| Skipun | Hvað hún gerir | Skrifar í Payday? |
|---|---|---|
| `/setup` | Hjálpar þér að setja allt upp og fylla út `company.md` | Nei |
| `/pulse` | Athugar stöðuna: gjöld sem hætt er að bóka, reikninga sem eru komnir fram yfir eindaga og föst drög | Nei |
| `/audit 2026-09-01` | Stemmir banka- og kortafærslur tímabilsins af við bókhaldið og sýnir hvað þarf að laga | Aðeins það sem þú samþykkir |
| `/receipts 2026-01` | Parar kvittanir mánaðarins við gjöld og raðar þeim í möppu. Þú dregur þær sjálf(ur) inn í Payday | Nei |
| `/vsk maí-jún 2026` | Reiknar tölur fyrir VSK-skýrslu og ber þær saman við bókhaldið. Þú skilar sjálf(ur) á skattur.is | Nei |
| `/report` | Býr til gagnvirka skýrslu sem opnast í vafra | Nei |

Byrjaðu á `/pulse`.

Fyrir `/audit` býrð þú til möppu með heiti tímabilsins, til dæmis `2026-09-01`, og setur
bankayfirlitin í hana. Claude stoppar og sýnir þér niðurstöðuna áður en nokkuð er bókað.

## Skattar og skiladagar 2027

- [Skattar og skil 2027](docs/skattar-2027.md): hvað breytist um áramótin og hvað er enn óstaðfest.
- Skiladagar ársins, með launaskilum, í dagatalið þitt:

  ```
  python3 scripts/deadlines.py --payroll --ics skilafrestir-2027.ics
  ```

  Opnaðu svo `.ics`-skrána í dagatalsforriti. Bættu við `--vat annual` ef þú skilar VSK einu sinni
  á ári, `--company-type sole` ef þú ert með rekstur á eigin kennitölu og `--dividends` ef félagið
  greiðir arð.

Berðu dagana saman við skattadagatal Skattsins.

## Hvaða bankaskrár virka?

Verkfærin sækja ekkert úr bankanum. Þú hleður yfirlitinu niður sjálf(ur).

| Skrá | Staða |
|---|---|
| XML-yfirlit með `Faerslur`-færslum | Lesið beint. Opin viðbót fyrir Arion les sömu heiti. |
| Kortayfirlit í `.xlsx` | Lesið beint. Þú getur valið blað, fyrirsagnarlínu og dálka. |
| Önnur yfirlit í CSV eða `.xlsx` | Virka ef þú lýsir dálkunum í lítilli stillingaskrá. |
| PDF og gamla `.xls`-sniðið | Virka ekki. |

**Enginn banki er staðfestur.** Fyrstu tvo lesarana höfum við prófað á okkar eigin yfirlitum, en
stillingaskrárnar tvær sem fylgja eru óprófuð sýnidæmi. Við þekkjum ekki snið Landsbankans,
Íslandsbanka, indó eða sparisjóðanna. Í [banks/README.md](banks/README.md) er sýnt hvernig þú
bætir þínum banka við.

## Gott að vita

- Payday gefur ekki upp í API-inu hvaða bankafærslur eru paraðar. Þess vegna er borið saman við
  skrár úr bankanum.
- Ekki er hægt að hengja kvittun við gjald sem er þegar til. Þess vegna dregur þú kvittanirnar inn.
- Reglur og snið miðast við Ísland og bókhald í krónum.

Fyrir þá sem vilja kafa dýpra: [scripts/README.md](scripts/README.md) lýsir öllum skipunum og
[docs/payday-api-notes.md](docs/payday-api-notes.md) því sem við vitum um API Payday.

## Taktu þátt

Ábendingar eru vel þegnar, á íslensku eða ensku. Mest vantar bankasnið og yfirlestur bókara.
**Aldrei senda raunveruleg gögn**, hvorki í ábendingum né skjáskotum. Sjá
[CONTRIBUTING.md](CONTRIBUTING.md). Tilkynntu öryggisgalla samkvæmt [SECURITY.md](SECURITY.md).

## Leyfi og fyrirvari

[MIT-leyfi](LICENSE), © Mánahöll ehf. Þú notar verkfærin á eigin ábyrgð og þau koma án nokkurrar
tryggingar. Mánahöll ber ekki ábyrgð á villum, röngum skilum, sektum eða öðru tjóni sem kann að
hljótast af notkun þeirra. Ekkert hér er bókhalds-, skatta- eða lögfræðiráðgjöf.

Payday er vörumerki eiganda síns, og Claude er vörumerki Anthropic. Heitin eru aðeins notuð til að
segja hvað verkfærin vinna með. Hvorugt fyrirtækið stendur að verkefninu eða hefur samþykkt það.
