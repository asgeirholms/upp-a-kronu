# Fyrstu skrefin

Fyrir þá sem hafa aldrei notað skipanalínu. Gefðu þér góðan tíma og taktu eitt skref í einu.
Uppsetningin sjálf breytir engu í Payday.

Viltu bara sjá hvernig þetta lítur út? Gerðu skref 1 og opnaðu svo `docs/demo/overview.html` með
tvísmelli. Þá þarftu ekkert af hinu.

## Áður en þú byrjar

Lestu [PRIVACY.md](../PRIVACY.md). Það sem Claude les fer til Anthropic, og eins og við
lásum skilmálana má ekki nota einstaklingsáskriftir í atvinnuskyni. Ef þú færir
bókhald fyrir aðra þarftu líklega leyfi þeirra.

## 1. Sæktu verkefnið

1. Opnaðu `https://github.com/asgeirholms/upp-a-kronu` í vafra.
2. Smelltu á græna hnappinn **Code** og veldu **Download ZIP**.
3. Afþjappaðu skrána. Á Windows: hægrismelltu og veldu **Extract All**. Á Mac: tvísmelltu.
4. Settu möppuna á góðan stað og gefðu henni nafnið `payday`. Forðastu möppur sem þú deilir með
   öðrum, til dæmis í OneDrive, Dropbox eða iCloud. Bókhaldsgögnin þín lenda í þessari möppu.

Passaðu að `README.md` sé beint inni í `payday`. Stundum verður til mappa inni í möppu.

## 2. Settu upp Python

- **Windows og Mac:** sæktu Python á [python.org/downloads](https://www.python.org/downloads/) og
  keyrðu uppsetninguna.
- **Linux:** Python er oftast til staðar. Á Ubuntu og Debian þarf líka
  `sudo apt install python3-venv`.

## 3. Opnaðu skipanalínu í möppunni

Skipanalína er gluggi þar sem þú skrifar skipanir og ýtir á Enter.

- **Windows:** ýttu á Start-hnappinn, skrifaðu `PowerShell` og opnaðu forritið.
- **Mac:** ýttu á Cmd og bil, skrifaðu `Terminal` og opnaðu forritið.
- **Linux:** opnaðu Terminal.

Skrifaðu `cd` og bil, dragðu `payday`-möppuna inn í gluggann og ýttu á Enter. Nú vinnur glugginn í
möppunni.

Athugaðu Python. Skrifaðu `py --version` á Windows en `python3 --version` á Mac og Linux. Svarið á
að vera 3.10 eða hærra.

## 4. Undirbúðu möppuna

Límdu eina línu í einu og ýttu á Enter á eftir hverri.

**Windows:**

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Ef Windows segir að ekki megi keyra skriftur skaltu skrifa þetta og reyna svo línu tvö aftur.
Breytingin gildir aðeins í þessum glugga:

```powershell
Set-ExecutionPolicy -Scope Process RemoteSigned
```

**Mac og Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Þegar `(.venv)` birtist fremst í línunni er umhverfið virkt.

**Í hvert sinn sem þú opnar nýjan glugga** þarftu að fara í möppuna eins og í skrefi 3 og keyra
aftur línu tvö: `.venv\Scripts\Activate.ps1` á Windows eða `source .venv/bin/activate` á Mac og
Linux. Ef Windows stoppaði þig áður þarftu líka að keyra
`Set-ExecutionPolicy -Scope Process RemoteSigned` aftur á undan línu tvö, því sú breyting gildir
aðeins í einum glugga.

## 5. Tengdu Payday

1. Skráðu þig inn á [app.payday.is](https://app.payday.is).
2. Farðu í **Stillingar** og svo **Vefþjónustur / API**, og búðu til nýjan aðgang. Heitin í Payday
   geta hafa breyst.
3. Opnaðu `.env`:
   - Windows: `notepad .env`
   - Mac: `open -e .env`
   - Linux: `nano .env`
4. Settu gildin tvö úr Payday í stað `your-client-id-here` og `your-client-secret-here`. Vistaðu.

Lykillinn veitir skrifaðgang að bókhaldinu. Ekki senda hann í tölvupósti og ekki líma hann í
spjallið við Claude. Ef hann lekur skaltu eyða honum í Payday og búa til nýjan.

## 6. Athugaðu hvort allt sé rétt

```
python scripts/doctor.py
```

Línur sem byrja á `FIX` segja hvað vantar. `company.md` má vanta núna, því hún verður til í skrefi 8.
Þegar hinar línurnar byrja á `OK` getur þú prófað innskráninguna:

```
python scripts/doctor.py --online
```

Þá á nafn fyrirtækisins þíns að birtast. Þessi skipun les aðeins nafnið og breytir engu.

## 7. Settu upp Claude Code

Fylgdu [leiðbeiningum Anthropic](https://code.claude.com/docs/en/setup). Þar er líka
[byrjendahjálp fyrir skipanalínuna](https://code.claude.com/docs/en/terminal-guide). Báðar síðurnar
eru á ensku.

Opnaðu nýjan glugga, farðu í möppuna og virkjaðu umhverfið eins og í skrefi 4. Skrifaðu svo:

```
claude
```

Í fyrsta sinn opnast vafri þar sem þú skráir þig inn. Claude spyr líka hvort þú treystir möppunni.
Þú mátt skrifa til Claude á íslensku.

## 8. Lýstu fyrirtækinu þínu

Skrifaðu í Claude:

```
/setup
```

Claude hjálpar þér að búa til `company.md`: hvaða bókhaldslykill á við hvern bankareikning, hvaða
kort þú notar og hvernig þú skilar VSK. Ef þú veist ekki svarið skaltu segja það og spyrja bókarann
seinna. Ekki giska.

## 9. Fyrsta athugunin

```
/pulse
```

Þetta les bókhaldið og segir þér hvað þarf að skoða. Engu er breytt í Payday.

## 10. Fyrsta afstemmingin

1. Búðu til möppu inni í `payday` með heiti tímabilsins, til dæmis `2026-09-01`.
2. Sæktu yfirlit úr netbankanum og settu í möppuna. Sjá [hvaða skrár virka](../banks/README.md)
   (á ensku).
3. Skrifaðu `/audit 2026-09-01` í Claude.
4. Lestu niðurstöðuna vandlega. Claude stoppar og bíður eftir þér.
5. Ef Claude leggur til að bóka gjöld færðu lista með fjölda, heildarupphæð og kóða. Samþykktu
   aðeins ef þú kannast við hverja línu.

Byrjaðu á stuttu tímabili sem þú þekkir vel. Þá sérðu fljótt hvort tölurnar passa.

## Ef eitthvað gengur ekki

| Vandamál | Lausn |
|---|---|
| `python3` finnst ekki á Windows | Notaðu `py`, eða `python` þegar umhverfið er virkt. Segðu Claude það líka. |
| `requests` vantar | Virkjaðu umhverfið (skref 4) og keyrðu `python -m pip install -r requirements.txt`. |
| `claude` finnst ekki | Opnaðu nýjan glugga. Ef það dugar ekki, sjá [hjálp Anthropic](https://code.claude.com/docs/en/troubleshoot-install). |
| `.env` sést ekki í möppunni | Nöfn sem byrja á punkti eru oft falin. Opnaðu skrána með skipuninni í skrefi 5. |
| Bankaskráin er ekki lesin | Sjá [banks/README.md](../banks/README.md). Ekki laga tölur í skránni í höndunum. |
| `UNKNOWN` eftir bókun | Ekki reyna aftur strax. Athugaðu fyrst í Payday hvort gjaldið varð til. |

Þú getur spurt á síðu verkefnisins, en **aldrei setja raunveruleg gögn, lykla eða skjáskot úr
bókhaldinu þar inn**.
