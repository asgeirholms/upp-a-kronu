# Persónuvernd / Privacy

[Íslenska](#íslenska) · [English](#english)

## Íslenska

Þetta er óopinbert verkefni. Það tengist ekki Payday og er hvorki skatta- né
lögfræðiráðgjöf.

**Forsíðureglan okkar:** gerðu ráð fyrir að allt sem þú deilir á netinu, líka með gervigreind, geti
einn daginn endað á forsíðu blaðanna. Deildu því aðeins því sem þú getur svarað fyrir. Mundu að í
bókhaldinu eru líka upplýsingar um annað fólk, til dæmis viðskiptavini og starfsfólk. Það á líka að
geta treyst þér.

Í [README](README.md#hvað-verður-um-gögnin-þín) sérðu hvaða skipanir láta Claude lesa raunveruleg
gögn og hvernig þú býrð til yfirlitið án Claude.

**Verkefnið safnar engum gögnum.** Það rekur engan netþjón og höfundar þess fá aldrei
gögnin þín. Þú keyrir það á þinni eigin tölvu með þínum eigin aðgangi að Payday.

**Gögn sem Claude les fara til Anthropic.** Þegar Claude Code les skrá eða úttak úr
skipun er innihaldið sent til Anthropic, eða til þess þjónustuaðila sem þú hefur valið.
Það á við um `company.md`, bankafærslur, reikninga og kvittanir. Skrifturnar reikna á
þinni tölvu og fela sum auðkenni, en Claude getur lesið hverja þá skrá sem þú leyfir.
Í bankayfirlitum eru líka nöfn og kennitölur annarra.

**Skoðaðu hvaða skilmálar gilda um áskriftina þína.** Svona lásum við skilmálana
23. desember 2026. Þeir geta hafa breyst, svo lestu gildandi skilmála áður en þú vinnur
með raunveruleg gögn.

| | Einstaklingsáskrift (Free, Pro, Max, Ultra) | Viðskiptaskilmálar (Team, Enterprise, API) |
|---|---|---|
| Notkun í rekstri | Skilmálar fyrir EES undanskilja notkun í atvinnuskyni | Heimil |
| Þjálfun líkana | Já, ef kveikt er á þeirri stillingu | Nei, nema þú samþykkir það sérstaklega |
| Geymslutími hjá Anthropic | 5 ár ef þjálfun er leyfð, annars 30 dagar | Að jafnaði 30 dagar |
| Vinnslusamningur | Ekki hluti af skilmálunum | Fylgir skilmálunum |

Heimildir (á ensku): [neytendaskilmálar](https://www.anthropic.com/legal/consumer-terms),
[viðskiptaskilmálar](https://www.anthropic.com/legal/commercial-terms),
[persónuverndarstefna](https://www.anthropic.com/legal/privacy),
[gagnanotkun í Claude Code](https://code.claude.com/docs/en/data-usage).

**Skýrslur eru skrár á þinni tölvu.** Þær eru ekki dulkóðaðar. Farðu með þær eins og
bankayfirlit.

**Slökkt er á „artifacts“ í þessari möppu.** Artifact er vefsíða sem vistast hjá
Anthropic. Stillingin nær aðeins til innbyggða tólsins í Claude Code, ekki til annarra
tenginga sem þú hefur bætt við. Ekki birta skýrslur með kennitölum, launum,
bankaupplýsingum eða nöfnum viðskiptavina.

**Afrit sem gott er að vita af.** Claude Code geymir samtöl ódulkóðuð í
`~/.claude/projects/` á tölvunni þinni, að jafnaði í 30 daga. Ekki nota `/feedback` og
ekki samþykkja að deila samtali þar sem unnið var með raunveruleg gögn. Þessu er **ekki**
eytt eftir 30 daga:

- **Minni Claude** (auto memory) í `~/.claude/projects/<verkefni>/memory/`. Claude skrifar þar
  punkta, til dæmis um fyrirtækið þitt og viðskiptavini. Sjálfgefið er kveikt á því. Skoðaðu það
  og slökktu á því með `/memory`.
- `~/.claude/history.jsonl` geymir það sem þú hefur skrifað til Claude þar til þú eyðir því.
- Samtöl sem voru hafin eða síðast haldið áfram í Claude Desktop eða Cowork, nema þú stillir
  `desktopSessionCleanupPeriodDays`.

**Innskráning í Payday** geymist ódulkóðuð í `data/.token-cache.json` og gildir í um
sólarhring. Skráaverkfæri Claude mega ekki opna hana, en skriftur geta það. Ekki senda öðrum
`data`-möppuna.

**Ábyrgð þín.** Fyrirtæki sem vinnur með persónuupplýsingar er að jafnaði ábyrgðaraðili
samkvæmt lögum nr. 90/2018. Ef þú færir bókhald fyrir aðra ertu líklega vinnsluaðili og
þarft heimild viðskiptavinar áður en þú notar gervigreindarþjónustu. Skýrslurnar eru
vinnugögn og koma ekki í stað lögboðinnar varðveislu bókhalds.

**Fannstu leka?** Ekki setja raunveruleg gögn í opna ábendingu. Sjá
[SECURITY.md](SECURITY.md).

Valfrjálsar stillingar sem draga úr afritum eru [neðst á síðunni](#optional-settings).

## English

This is an unofficial project. It is not affiliated with Payday, and it is not tax or
legal advice.

**Our front-page rule:** assume that anything you share online, also with an AI, may one day end up
on the front page. Only share what you can answer for. Remember that your books also hold
information about other people, such as customers and employees. They need to be able to trust you
too.

The [README](README.en.md#what-happens-to-your-data) shows which commands let Claude read real data, and
how to build the overview without Claude.

**The project collects nothing.** It has no server, and the maintainers never receive your
data. You run it on your own computer with your own Payday credentials.

**Data that Claude reads goes to Anthropic.** When Claude Code reads a file or the output
of a command, that content is sent to Anthropic, or to the model provider you configured.
This includes `company.md`, bank transactions, invoices and receipts. The scripts calculate
on your computer and mask some identifiers, but Claude can read any file you allow it to.
Bank statements also contain other people's names and kennitölur.

**Check which terms apply to your plan.** This is how we read them on 23 December 2026.
They may have changed, so read the current terms before you use real data.

| | Consumer plans (Free, Pro, Max, Ultra) | Commercial terms (Team, Enterprise, API) |
|---|---|---|
| Business use | The EEA terms exclude commercial use | Permitted |
| Model training | Yes, if that setting is on | No, unless you opt in |
| Kept by Anthropic | 5 years if training is allowed, otherwise 30 days | 30 days as standard |
| Data processing agreement | Not part of the terms | Included in the terms |

Sources: [consumer terms](https://www.anthropic.com/legal/consumer-terms),
[commercial terms](https://www.anthropic.com/legal/commercial-terms),
[privacy policy](https://www.anthropic.com/legal/privacy),
[Claude Code data usage](https://code.claude.com/docs/en/data-usage).

**Reports are files on your computer.** They are not encrypted. Treat them like a bank
statement.

**Artifacts are turned off in this folder.** An artifact is a web page stored by Anthropic.
The setting covers only Claude Code's built-in tool, not other connectors you have added.
Do not publish reports that contain kennitölur, salaries, bank details or customer names.

**Copies to know about.** Claude Code keeps unencrypted transcripts in
`~/.claude/projects/` on your computer, for 30 days by default. Do not use `/feedback`, and
do not agree to share a transcript, after working with real data. These are **not** deleted
after 30 days:

- **Auto memory** in `~/.claude/projects/<project>/memory/`. Claude writes notes there, for
  example about your company and customers. It is on by default. Read it and turn it off with
  `/memory`.
- `~/.claude/history.jsonl` keeps what you typed to Claude until you delete it.
- Transcripts of sessions started or last continued in Claude Desktop or Cowork, unless you set
  `desktopSessionCleanupPeriodDays`.

Sources: [memory](https://code.claude.com/docs/en/memory),
[the .claude folder](https://code.claude.com/docs/en/claude-directory).

**The Payday login token** is stored unencrypted in `data/.token-cache.json` and is valid for
about 24 hours. Claude's file tools are blocked from opening it, but scripts can. Do not send
anyone the `data` folder.

**Your responsibilities.** A business that handles personal data is normally the controller
under Act no. 90/2018 and the GDPR. If you keep books for others, you are probably their
processor and need their authorisation before you use an AI service. The reports are working
copies and do not replace the records that bookkeeping law requires you to keep.

**Found a leak?** Do not put real data in a public issue. See [SECURITY.md](SECURITY.md).

### Optional settings

The repository does not change these for you. To use them, add what you want to
`~/.claude/settings.json`, which applies to all your Claude Code projects:

```json
{
  "cleanupPeriodDays": 7,
  "desktopSessionCleanupPeriodDays": 7,
  "autoMemoryEnabled": false,
  "env": {
    "DISABLE_TELEMETRY": "1",
    "DISABLE_ERROR_REPORTING": "1",
    "DISABLE_FEEDBACK_COMMAND": "1",
    "CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY": "1"
  }
}
```

- `cleanupPeriodDays` deletes local transcripts sooner. You can then no longer resume
  sessions older than that. `desktopSessionCleanupPeriodDays` does the same for Claude Desktop
  and Cowork.
- `autoMemoryEnabled` set to `false` stops Claude from writing notes to itself. Notes already
  written stay until you delete them. `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` does the same.
- The `env` lines turn off usage metrics, error reports, the `/feedback` command and the
  survey. Turning off telemetry can make some features, such as Remote Control, unavailable.

The rules in this repository's `.claude/settings.json` stop Claude's file tools from
reading `.env` and make Claude ask before it books expenses. They lower the risk of a
mistake. They are not a sandbox: a script that Claude runs can still read any file you can.
