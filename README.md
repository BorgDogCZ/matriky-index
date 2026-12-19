# Index matrik

Doslovné přepisy zápisů z matrik a dalších knih se jmény, každý s místem na skenu v archivu, a strojový text celých
knih, ve kterém jde hledat jména. Index je veřejný a společný: co jednou někdo přečetl, nemusí číst nikdo další.

## ➜ [pe-pan.github.io/matriky-index](https://pe-pan.github.io/matriky-index/)

Na webu hledáte předky v přečtených zápisech, prohlížíte knihy a mapu čtení a v prohlížeči přepisujete řádky, ze
kterých se model naučí číst celou knihu. Nic se neinstaluje a účet nepotřebujete.

## Tady na GitHubu

- **Data:** `knihy/<archiv>/<kniha>/`, co v indexu je, ukazuje [PREHLED.md](PREHLED.md).
- **Poslání čtení:** pull request (Claude Code nebo jiný agent ho připraví sám podle [AGENTS.md](AGENTS.md)),
  formulář „Nové čtení“ v [Issues](../../issues/new/choose), úprava `precteno.tsv` v prohlížeči, nebo bez účtu
  [formulář na webu](https://pe-pan.github.io/matriky-index/cist.html#zapis).
- **Čtení celé knihy** s Claudem, se skripty nebo jen přepisem řádků: [CTENI-KNIHY.md](CTENI-KNIHY.md).
- **Plugin pro Claude Code** se skilly `do-indexu` (zápisy přečtené při práci na rodokmenu se skillem
  [rodokmen](https://github.com/sarsonj/rodokmen-skill) do indexu) a `pomoc-indexu` (zbylé tokeny na prosby
  o přečtení a přepis řádků písaře, bez instalace): v Claude Code `/plugin marketplace add pe-pan/matriky-index`,
  pak `/plugin install matriky-index@matriky-index`. Skilly jsou v [plugin/skills/](plugin/skills/).
- **Otázky a nápady:** [Diskuze](../../discussions).

## Dokumenty

| | |
|---|---|
| [JAK-TO-FUNGUJE.md](JAK-TO-FUNGUJE.md) | co se stane s vaším čtením, přepisem nebo žádostí o knihu, co je veřejné |
| [CONTRIBUTING.md](CONTRIBUTING.md) | pravidla, kontrola, lhůty, licence, ohleduplnost k archivům |
| [docs/FORMAT.md](docs/FORMAT.md) | složky a soubory knihy, `precteno.tsv`, `prepisy-radku.tsv`, `vyklad.tsv`, archivy |
| [docs/HLEDANI.md](docs/HLEDANI.md) | hledání skriptem, soubory obcí pro AI asistenty, shoda a rozpor čtení |
| [CTENI-KNIHY.md](CTENI-KNIHY.md) | čtení celé knihy modelem doladěným na ruku písaře |
| [docs/STROJOVE-CTENI.md](docs/STROJOVE-CTENI.md) | nástroje strojového čtení (PERO, Transkribus, PP-OCRv6, TrOCR…) a výsledky pokusů |
| [PERO.md](PERO.md) | strojové čtení knihy v PERO OCR a jeho import |
| [AGENTS.md](AGENTS.md) | pokyny pro AI agenty |

Licence: nástroje MIT ([LICENSE](LICENSE)), data v `knihy/` CC BY 4.0 ([LICENSE-DATA.md](LICENSE-DATA.md)).
