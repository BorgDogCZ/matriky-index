"""Zkouška skriptů pluginu (plugin/skills/*) bez sítě: z_rodokmenu.py na vymyšleném projektu rodokmenu a klonu
indexu, kontrola přepisu ve formular.py.

    python -I tools/zkouska_pluginu.py
"""
import csv
import datetime
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLY = ROOT / "plugin" / "skills"
chyb = 0


def over(podminka, popis):
    global chyb
    print(("ok   " if podminka else "CHYBA") + " " + popis)
    chyb += 0 if podminka else 1


def modul(cesta, jmeno):
    spec = importlib.util.spec_from_file_location(jmeno, cesta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


z = modul(SKILLY / "do-indexu" / "z_rodokmenu.py", "z_rodokmenu")
f = modul(SKILLY / "pomoc-indexu" / "formular.py", "formular")

# převody
over(z.text_z_orig("[Datum] 14. února 1890\n[Dům] 112\n[Otec] Jan Nowak(?) z Lhoty\n[Kmotr] […] Swoboda")
     == "14. února 1890|112|Jan Nowak[?] z Lhoty|… Swoboda", "orig → text: bez názvů sloupců, [?], …, |")
over(z.text_z_orig("Anno 1750 die [...] baptizatus\nest Joannes") == "Anno 1750 die … baptizatus|est Joannes",
     "orig bez sloupců: řádky → |")
over(z.datum_iso("27. 1. 1755") == "1755-01-27" and z.datum_iso("14. února 1890") == "1890-02-14"
     and z.datum_iso("březen 1801") == "1801-03" and z.datum_iso("kolem 1723") == "~1723" and z.datum_iso("?") == "",
     "datum na ISO")
over(z.snimek_a_poznamka("34 (str. 62)") == ("34", "str. 62") and z.snimek_a_poznamka("0124R") == ("124R", "")
     and z.snimek_a_poznamka(7) == ("7", ""), "číslo snímku a poznámka")
over(z.ctenar("Jan + claude-opus-5-5/high 2026-11-01") == z.ctenar("Jan + claude-sonnet-5-5/medium (z rodokmenu, přeneseno 2026-12-18)")
     and z.ctenar("claude-opus-5-5/high 2026-01-01") != z.ctenar("claude-sonnet-5-5/high 2026-01-01"),
     "čtenář: jméno bez modelu a data, anonymně model")
over(z.id_z_odkazu("https://aron.vychodoceskearchivy.cz/apu/4470bbc4-1111-2222-3333-444455556666")[2] == "4470bbc4",
     "odkaz ARON → složka")

letos = datetime.date.today().year
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    projekt, klon = tmp / "rodokmen", tmp / "index"
    (projekt / "data").mkdir(parents=True)
    (projekt / "data" / "svazky.json").write_text(json.dumps({
        "pf": {"svazek": "Lhota 03, N 1780–1800", "url": "https://www.portafontium.eu/register/soap-pn/lhota-03"},
        "aron": {"svazek": "Holice N 1880–1900", "url": "https://aron.vychodoceskearchivy.cz/apu/4470bbc4-1111-2222-3333-444455556666"},
        "jinde": {"svazek": "Matricula", "url": "https://data.matricula-online.eu/de/x"}}), encoding="utf-8")
    (projekt / "data" / "zaznamy.json").write_text(json.dumps([
        {"klic": "a", "svazek": "pf", "snimek": "34 (str. 62)", "druh": "N", "datum": "27. 1. 1785", "shrnuti": "SOUKROMÉ"},
        {"klic": "b", "svazek": "aron", "snimek": 5, "druh": "O", "datum": "3. 2. 1890", "cetl": "claude-fable-5-2/high 2026-12-01"},
        {"klic": "mlady", "svazek": "pf", "snimek": 40, "druh": "Z", "datum": f"1. 1. {letos - 10}"},
        {"klic": "jinde", "svazek": "jinde", "snimek": 1, "druh": "N", "datum": "1. 1. 1800"},
        {"klic": "bez", "svazek": "pf", "snimek": 2, "druh": "N", "datum": "1. 1. 1790"}]), encoding="utf-8")
    (projekt / "data" / "prepisy.json").write_text(json.dumps({
        "a": {"orig": "[Datum] 27. Jan.\n[Dítě] Joannes(?)", "cs": "SOUKROMÉ"},
        "b": {"orig": "[Ženich] Wáclaw Nowák", "cs": "x"}, "mlady": {"orig": "x"}, "jinde": {"orig": "x"}}),
        encoding="utf-8")
    (projekt / "data" / "osoby.py").write_text("P = {1: dict(n='SOUKROMÉ')}", encoding="utf-8")
    (klon / "tools").mkdir(parents=True)
    (klon / "tools" / "kontrola.py").write_text("", encoding="utf-8")
    k = klon / "knihy" / "portafontium" / "lhota-03"
    k.mkdir(parents=True)
    (k / "kniha.yaml").write_text('archiv: "portafontium"\nkniha: "lhota-03"\nurl: "https://www.portafontium.eu/register/soap-pn/lhota-03"\n', encoding="utf-8")
    puvodni = "snimek\tdatum\ttyp\tobec\tosoby\tostatni\tjistota\tcetl\todkaz\r\n1\t1780\tN\t\tdítě: X\t\tvysoká\tPetr 2026-01-01\t\r\n"
    with open(k / "precteno.tsv", "w", encoding="utf-8", newline="") as fh:
        fh.write(puvodni)

    def spust(*a):
        return subprocess.run([sys.executable, "-I", str(SKILLY / "do-indexu" / "z_rodokmenu.py"), *map(str, a)],
                              capture_output=True, text=True, encoding="utf-8")

    r = spust("navrh", projekt, "--jmeno", "Jan Novák", "--model", "claude-opus-5-5/high", "--index", klon)
    navrh = [json.loads(x) for x in (projekt / "pracovni" / "do-indexu" / "zapisy.jsonl").read_text(encoding="utf-8").splitlines()]
    over(r.returncode == 0 and [d["klic"] for d in navrh] == ["a", "b"], "navrh: jen N/O/Z s přepisem, ve lhůtě, známý archiv")
    vse = json.dumps(navrh, ensure_ascii=False)
    over("SOUKROMÉ" not in vse, "navrh: nic ze shrnuti, cs ani osoby.py")
    over(navrh[0]["text"] == "27. Jan.|Joannes[?]" and navrh[0]["snimek"] == "34" and navrh[0]["ostatni"] == "str. 62"
         and navrh[0]["kniha"] == "lhota-03" and navrh[1]["kniha"] == "4470bbc4", "navrh: text, snímek, kniha")
    over(navrh[0]["cetl"].startswith("Jan Novák + claude-opus-5-5/high ")
         and navrh[1]["cetl"] == "Jan Novák + claude-fable-5-2/high 2026-12-01", "navrh: cetl jménem a modelem, ze záznamu")
    over("vca/4470bbc4" in (projekt / "pracovni" / "do-indexu" / "nove_knihy.json").read_text(encoding="utf-8"),
         "navrh: nová kniha")
    navrh[0].update(obec="Lhota", osoby="dítě: Joannes [?]", jistota="střední")
    navrh[1].update(osoby="ženich: Wáclaw Nowák", jistota="vysoká")
    (projekt / "pracovni" / "do-indexu" / "zapisy.jsonl").write_text(
        "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in navrh), encoding="utf-8")
    r = spust("zapis", projekt, "--index", klon)
    with open(k / "precteno.tsv", encoding="utf-8", newline="") as fh:
        po = fh.read()
    over(r.returncode == 0 and po.startswith("snimek\tdatum\ttyp\tobec\tosoby\tostatni\tjistota\tcetl\todkaz\ttext\r\n1\t1780")
         and po.endswith("27. Jan.|Joannes[?]\r\n"), "zapis: hlavička +text, původní řádky beze změny, nový řádek")
    over((klon / "knihy" / "vca" / "4470bbc4" / "kniha.yaml").exists(), "zapis: kniha.yaml nové knihy")
    spust("zapis", projekt, "--index", klon)
    with open(k / "precteno.tsv", encoding="utf-8", newline="") as fh:
        over(fh.read() == po, "zapis podruhé: totéž čtení téhož čtenáře se nepřidá")
    r = spust("hotovo", projekt)
    over(r.returncode == 0 and json.loads((projekt / "pracovni" / "do-indexu" / "odeslano.json").read_text()) == ["a", "b"],
         "hotovo: odeslané klíče")
    spust("navrh", projekt, "--model", "claude-opus-5-5/high", "--index", klon)
    over((projekt / "pracovni" / "do-indexu" / "zapisy.jsonl").read_text(encoding="utf-8") == "",
         "navrh po odeslání: nic znovu")

# kontrola přepisu ve formular.py
def prepis(radky):
    out = io.StringIO()
    w = csv.writer(out, delimiter="\t", lineterminator="\n")
    w.writerow(f.SLOUPCE)
    w.writerows(radky)
    return list(csv.DictReader(io.StringIO(out.getvalue()), delimiter="\t"))


dobre = [[f"0018L_{i:02d}", "trenink", "Jan Nowak", "jistá", "", ""] for i in range(1, 51)] + \
        [[f"0019L_{i:02d}", "kontrola", "Anna", "", "", ""] for i in range(1, 21)]
over(f.chyby_prepisu(prepis(dobre)) == [], "formular: úplný přepis projde")
spatne = [r[:] for r in dobre]
spatne[0][2] = "Jan|Nowak"
spatne[1][5] = "návrh: zápis"
over(len(f.chyby_prepisu(prepis(spatne))) == 2, "formular: | v textu a nezkontrolovaný návrh")
over(any("kontrola" in c for c in f.chyby_prepisu(prepis(dobre[:55]))), "formular: málo kontrolních řádků")

print(f"\n{'vše v pořádku' if not chyb else f'{chyb} chyb'}")
sys.exit(1 if chyb else 0)
