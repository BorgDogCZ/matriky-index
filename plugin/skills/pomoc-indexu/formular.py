"""Přepis řádků ruky bez instalace OCR (skill pomoc-indexu): podklady se vezmou z formuláře na webu indexu.

    python -I formular.py seznam                               ruce, které hledají čtenáře, a prosby o přečtení
    python -I formular.py stahni <archiv>/<kniha> <ruka>       archy, řádky, strany a prázdný prepis.tsv
    python -I formular.py over <archiv>/<kniha> <ruka>         kontrola prepis.tsv před odesláním
    python -I formular.py komentar <archiv>/<kniha> <ruka> --jmeno "Jan Novák + claude-opus-5-5/high"
                                                                         text komentáře s přepisem do issue knihy

Pracovní složka je ~/matriky-ocr/<archiv>/<kniha> (jinak --prace nebo OCR_PRACE), rozložená jako u ocr.py priprav,
takže zadání přepisu (zadani-prepisu.md vedle tohoto skriptu) platí i tady: ruce/<ruka>/arch_*.jpg po
10 řádcích s id vlevo, radky/<snímek>/<id>.png, skeny/<snímek>.jpg (zmenšená celá strana z formuláře; poloha řádku
ve skenu = ram × meritko z ruce/<ruka>/formular.json). Stahuje jen z webu indexu, nikdy z archivu.
Potřebuje Pillow (pip install pillow).
"""
import argparse
import base64
import csv
import io
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")   # konzole Windows neumí češtinu v cp1252

WEB = os.environ.get("MATRIKY_WEB", "https://pe-pan.github.io/matriky-index").rstrip("/")
SLOUPCE = ["radek", "ucel", "text", "jistota", "vyradit", "poznamka"]
MIN_TRENINK, MIN_KONTROLA = 20, 10   # jako tools/cteni_issue.py: méně workflow nepřevezme
KNIHA = re.compile(r"^[a-z0-9]+/[A-Za-z0-9._ -]+$")
RUKA = re.compile(r"^r[0-9A-Za-z_-]{1,20}$")
ID = re.compile(r"^(\d{4})([LR])_\d{2,3}$")


def stahni_json(cesta):
    req = urllib.request.Request(f"{WEB}/{cesta.lstrip('/')}", headers={"User-Agent": "matriky-index formular.py"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def prace_knihy(kniha, prace=None):
    zaklad = Path(prace or os.environ.get("OCR_PRACE") or Path.home() / "matriky-ocr")
    return zaklad if prace else zaklad / kniha


def obrazek(data_url):
    return base64.b64decode(data_url.split(",", 1)[1])


def cmd_seznam(a):
    ruce = stahni_json("data/cteni-ruce.json")
    print(f"Ruce, které hledají čtenáře ({len(ruce)}):")
    for r in ruce:
        print(f"  {r['kniha']} {r['ruka']}: issue #{r['issue']}, {r.get('radku', '?')} řádků ruky, úseky {r.get('useky', '?')}")
    prosby = [p for p in stahni_json("data/prosby.json") if p.get("stav") != "precteno"]
    print(f"\nProsby o přečtení ({len(prosby)}):")
    for p in prosby:
        print(f"  #{p['issue']} {p['kniha']} sn. {p['snimek']} {p.get('typ', '')} {p.get('rok', '')} {p.get('obec', '')}"
              f"{' [DigiArchiv]' if p.get('digiarchiv') else ''} – {p.get('nazev', '')}\n      {p.get('odkaz', '')}"
              f"{chr(10) + '      pozn.: ' + p['poznamka'] if p.get('poznamka') else ''}")
    return 0


def cmd_stahni(a):
    from PIL import Image, ImageDraw, ImageFont   # jen tady: seznam, over a komentar Pillow nepotřebují
    ruce = stahni_json("data/cteni-ruce.json")
    r = next((x for x in ruce if x["kniha"] == a.kniha and x["ruka"] == a.ruka), None)
    if not r:
        sys.exit(f"{a.kniha} {a.ruka} nehledá čtenáře (formular.py seznam)")
    form = stahni_json(r["formular"])
    snimky = stahni_json(r["formular"].removesuffix("-formular.json") + "-snimky.json")
    prace = prace_knihy(a.kniha, a.prace)
    ruka = prace / "ruce" / a.ruka
    ruka.mkdir(parents=True, exist_ok=True)
    stary = ruka / "prepis.tsv"
    if stary.exists() and not a.znovu:
        with open(stary, encoding="utf-8") as f:
            if any((z.get("text") or "").strip() for z in csv.DictReader(f, delimiter="\t")):
                sys.exit(f"{stary} už má přepis; nové podklady by ho přepsaly (--znovu ho nechá vedle jako prepis-stary.tsv)")
        stary.replace(ruka / "prepis-stary.tsv")
    (prace / "skeny").mkdir(exist_ok=True)
    for sn, data in snimky.items():
        (prace / "skeny" / f"{int(sn):04d}.jpg").write_bytes(obrazek(data))
    radky = form["radky"]
    for x in radky:
        d = prace / "radky" / f"{x['snimek']:04d}"
        d.mkdir(parents=True, exist_ok=True)
        Image.open(io.BytesIO(obrazek(x["img"]))).convert("L").save(d / f"{x['id']}.png")
    # podklady bez obrázků: rámeček řádku ve skenu (ram × meritko) a měřítka stran
    (ruka / "formular.json").write_text(json.dumps(
        {"kniha": a.kniha, "ruka": a.ruka, "issue": r["issue"], "snimky": form.get("snimky", {}),
         "radky": [{k: x[k] for k in ("id", "ucel", "snimek", "strana", "ram")} for x in radky]},
        ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        pismo = ImageFont.load_default(size=18)
    except TypeError:   # starší Pillow
        pismo = ImageFont.load_default()
    for k in range(0, len(radky), 10):
        casti = []
        for x in radky[k:k + 10]:
            g = Image.open(prace / "radky" / f"{x['snimek']:04d}" / f"{x['id']}.png")
            if g.width > 1100:
                g = g.resize((1100, max(1, round(g.height * 1100 / g.width))))
            radek = Image.new("L", (1250, g.height), 255)
            radek.paste(g, (150, 0))
            ImageDraw.Draw(radek).text((4, max(0, g.height // 2 - 10)), x["id"], fill=0, font=pismo)
            casti.append(radek)
        arch = Image.new("L", (1250, sum(c.height for c in casti)), 255)
        y = 0
        for c in casti:
            arch.paste(c, (0, y))
            y += c.height
        arch.save(ruka / f"arch_{k // 10 + 1:02d}.jpg", quality=88)
    with open(stary, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(SLOUPCE)
        for x in radky:
            w.writerow([x["id"], x["ucel"], x.get("navrh") or "", "", "",
                        f"návrh: {x.get('odkud') or 'zápis v indexu'}" if x.get("navrh") else ""])
    napovedy = form.get("napovedy") or {}
    if napovedy:
        with open(ruka / "napovedy.tsv", "w", encoding="utf-8", newline="") as f:
            f.write("strana\tzapis\n")
            for strana, zapisy in napovedy.items():
                for z in zapisy if isinstance(zapisy, list) else [zapisy]:
                    f.write(f"{strana}\t{' '.join(str(z).split())}\n")
    print(f"{prace}: {len(radky)} řádků ({sum(x['ucel'] == 'trenink' for x in radky)} trénink, "
          f"{sum(x['ucel'] == 'kontrola' for x in radky)} kontrola), {-(-len(radky) // 10)} archů, {len(snimky)} stran; "
          f"issue #{r['issue']}")
    return 0


def nacti_prepis(a):
    p = prace_knihy(a.kniha, a.prace) / "ruce" / a.ruka / "prepis.tsv"
    if not p.exists():
        sys.exit(f"{p} neexistuje (nejdřív formular.py stahni)")
    with open(p, encoding="utf-8") as f:
        text = f.read()
    return p, text, list(csv.DictReader(io.StringIO(text), delimiter="\t"))


def chyby_prepisu(zaznamy):
    chyby = []
    for i, z in enumerate(zaznamy, 2):
        if list(z) != SLOUPCE:
            return [f"hlavička musí být {' '.join(SLOUPCE)}"]
        if not ID.match(z["radek"] or ""):
            chyby.append(f"řádek {i}: id {z['radek']!r} nemá tvar 0123L_04")
        if (z["jistota"] or "") not in ("", "jistá", "nejistá"):
            chyby.append(f"řádek {i}: jistota musí být jistá, nejistá nebo prázdná")
        if (z["vyradit"] or "") not in ("", "ano"):
            chyby.append(f"řádek {i}: vyradit musí být ano nebo prázdné")
        if re.search(r"[\\|]", z["text"] or ""):
            chyby.append(f"řádek {i} ({z['radek']}): znaky \\ a | do přepisu řádku nepatří")
        elif (z["text"] or "").startswith('"') or (z["poznamka"] or "").startswith('"'):
            chyby.append(f"řádek {i} ({z['radek']}): uvozovku \" na začátek nepiš (použij „)")
        elif re.search(r"[\[\]()?]", z["text"] or ""):
            print(f"pozor: řádek {i} ({z['radek']}) má v textu závorku nebo otazník; nejisté místo patří do jistoty "
                  "a poznámky, ne do textu")
    platne = [z for z in zaznamy if (z["text"] or "").strip() and z["vyradit"] != "ano"
              and not (z["poznamka"] or "").startswith("návrh:")]
    for ucel, minimum in (("trenink", MIN_TRENINK), ("kontrola", MIN_KONTROLA)):
        n = sum(z["ucel"] == ucel for z in platne)
        if n < minimum:
            chyby.append(f"přepsaných řádků {ucel} je {n}, potřeba je aspoň {minimum}")
    zbyle = sum((z["poznamka"] or "").startswith("návrh:") for z in zaznamy)
    if zbyle:
        chyby.append(f"{zbyle} řádků má pořád poznámku „návrh: …“ (nezkontrolovaný návrh se do tréninku nevezme)")
    return chyby


def cmd_over(a):
    p, _, zaznamy = nacti_prepis(a)
    chyby = chyby_prepisu(zaznamy)
    platne = [z for z in zaznamy if (z["text"] or "").strip() and z["vyradit"] != "ano"]
    print(f"{p}: {len(zaznamy)} řádků, {sum(z['ucel'] == 'trenink' for z in platne)} trénink a "
          f"{sum(z['ucel'] == 'kontrola' for z in platne)} kontrola přepsaných, "
          f"{sum(z['jistota'] == 'nejistá' for z in platne)} nejistých, {sum(z['vyradit'] == 'ano' for z in zaznamy)} vyřazených")
    for c in chyby:
        print("chyba:", c)
    return 1 if chyby else 0


def cmd_komentar(a):
    p, text, zaznamy = nacti_prepis(a)
    chyby = chyby_prepisu(zaznamy)
    if chyby:
        sys.exit("přepis neprošel kontrolou (formular.py over)")
    jmeno = " ".join(a.jmeno.split())
    if "\n" in a.jmeno or len(jmeno) < 2:
        sys.exit("--jmeno: jméno nebo přezdívka, případně s modelem (Jan Novák + claude-opus-5-5/high)")
    telo = (f"Přepis řádků ruky {a.ruka} (skill pomoc-indexu).\n\nJméno: {jmeno}\n\n```tsv\n"
            + text.rstrip("\n") + "\n```\n")
    cil = p.with_name("komentar.md")
    cil.write_text(telo, encoding="utf-8", newline="\n")
    form = json.loads((p.parent / "formular.json").read_text(encoding="utf-8"))
    print(f"{cil} ({len(telo.encode('utf-8')) // 1024} kB) do issue #{form['issue']}:\n"
          f"  gh issue comment {form['issue']} --repo pe-pan/matriky-index --body-file \"{cil}\"")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="prikaz", required=True)
    sub.add_parser("seznam").set_defaults(f=cmd_seznam)
    for jmeno, f in (("stahni", cmd_stahni), ("over", cmd_over), ("komentar", cmd_komentar)):
        p = sub.add_parser(jmeno)
        p.add_argument("kniha")
        p.add_argument("ruka")
        p.add_argument("--prace", help="pracovní složka knihy (jinak ~/matriky-ocr/<archiv>/<kniha>)")
        p.set_defaults(f=f)
        if jmeno == "stahni":
            p.add_argument("--znovu", action="store_true", help="i přes hotový přepis; ten zůstane jako prepis-stary.tsv")
        if jmeno == "komentar":
            p.add_argument("--jmeno", required=True, help="jak uvést přepisujícího (pole prepsal)")
    a = ap.parse_args()
    if getattr(a, "kniha", None) and not KNIHA.match(a.kniha):
        sys.exit("kniha jako <archiv>/<kniha>, např. vca/4470bbc4")
    if getattr(a, "ruka", None) and not RUKA.match(a.ruka):
        sys.exit("ruka jako r1, r1713 …")
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
