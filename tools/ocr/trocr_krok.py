"""Kroky s TrOCR (knihovna transformers): doladění modelu na přepsaných řádcích ruky a čtení řádků modelem. Slouží
německému kurentu, který PP-OCRv6 v krakenu skoro nezná. Běží v prostředí s krakenem, do kterého instalace přidá
transformers a startovní model (install.ps1 -TrOCR, install.sh --trocr).

    python trocr_krok.py trenuj <složka ruky> <startovní model (složka)> [--epochy 20] [--trpelivost 5]
    python trocr_krok.py cti <model (složka)> <přípona> <složka řádků>... [--jen <seznam id>] [--paprsky 1]
    python trocr_krok.py stahni <složka>     startovní model z Hugging Face (instalace), jen když ve složce není

trenuj vezme z <složka ruky>/prepis.tsv řádky s účelem trenink a --overeni z nich odloží k výběru epochy: na pár
desítkách řádků se model přeučí za několik epoch a kontrolní řádky se do výběru plést nesmějí. Nejlepší epochu uloží
do <složka ruky>/trocr/ s doladeni.json; trénink skončí, když se --trpelivost epoch nezlepší. Rozpracovaný
trénink je v trocr.novy/, takže složka trocr/ má vždy celý model.
cti zapíše ke každému <id>.png soubor <id>.<přípona>.txt. Řádek, který ho už má, přeskočí: na procesoru trvá čtení
ruky hodiny a musí jít přerušit a navázat. S --znovu přečte všechny.
"""
import argparse
import json
import os
import random
import shutil
import sys
import time
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # konzole Windows neumí češtinu v cp1252
# model je vždy místní složka; bez síťových dotazů na Hugging Face a bez jeho upozornění
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spolecne import lev, priprav_sadu  # noqa: E402

# startovní model: TrOCR Univerzity v Bernu pro kurent 19. století; revize pevná, aby šel výsledek zopakovat
START = "dh-unibe/trocr-kurrent"
START_REVIZE = "2882072ac68f7aa09353a71092ebd5510f4b82cd"
START_POPIS = "dh-unibe/trocr-kurrent (Hugging Face, MIT; kurent 19. století)"


def nacti(slozka):
    from transformers import TrOCRProcessor, VisionEncoderDecoderModel
    from transformers.utils import logging
    logging.disable_progress_bar()
    procesor = TrOCRProcessor.from_pretrained(slozka)
    model = VisionEncoderDecoderModel.from_pretrained(slozka)
    # trénink podle nich posouvá popisky a generate podle nich začíná a končí; ne každý TrOCR je má v config.json
    tok, c = procesor.tokenizer, model.config
    if c.decoder_start_token_id is None:
        c.decoder_start_token_id = tok.cls_token_id
    if c.pad_token_id is None:
        c.pad_token_id = tok.pad_token_id
    if c.eos_token_id is None:
        c.eos_token_id = tok.sep_token_id
    return procesor, model


def obrazek(p, zmenit=False):
    """Výřez řádku; při tréninku lehce natočený, roztažený nebo rozmazaný, aby se model nenaučil výřezy nazpaměť."""
    from PIL import Image, ImageFilter
    o = Image.open(p).convert("RGB")
    if zmenit:
        o = o.rotate(random.uniform(-1.5, 1.5), resample=Image.BICUBIC, expand=True, fillcolor=(255, 255, 255))
        w, h = o.size
        o = o.resize((max(8, int(w * random.uniform(0.9, 1.1))), h), Image.BICUBIC)
        if random.random() < 0.3:
            o = o.filter(ImageFilter.GaussianBlur(random.uniform(0.3, 0.8)))
    return o


def precti(procesor, model, pngy, paprsky):
    import torch
    px = procesor(images=[obrazek(p) for p in pngy], return_tensors="pt").pixel_values
    with torch.no_grad():
        # config.json modelů TrOCR mívá use_cache false; bez mezipaměti je čtení šestkrát pomalejší, text stejný
        ids = model.generate(px, max_new_tokens=128, num_beams=paprsky, use_cache=True)
    return [t.strip() for t in procesor.batch_decode(ids, skip_special_tokens=True)]


def trenuj(a):
    import torch
    ruka = Path(a.ruka).resolve()
    tren = [ruka / p for p in priprav_sadu(ruka)]
    if len(tren) < 20:
        sys.exit(f"přepsaných tréninkových řádků je jen {len(tren)}; potřeba je aspoň 20, lépe 50")
    random.seed(42)
    torch.manual_seed(42)
    radky = [(p, p.with_name(p.stem + ".gt.txt").read_text(encoding="utf-8").strip()) for p in sorted(tren)]
    random.shuffle(radky)
    over, tren = radky[:a.overeni], radky[a.overeni:]
    procesor, model = nacti(a.model)
    hotovy, vystup = ruka / "trocr", ruka / "trocr.novy"
    if vystup.exists():
        shutil.rmtree(vystup)
    log = open(ruka / "trenink-trocr.log", "w", encoding="utf-8")

    def pis(text):
        print(text, flush=True)
        log.write(text + "\n")
        log.flush()

    def presnost():
        model.eval()
        chyby = znaku = 0
        for i in range(0, len(over), 8):
            cast = over[i:i + 8]
            for (_, ref), hyp in zip(cast, precti(procesor, model, [p for p, _ in cast], 1)):
                chyby += lev(hyp, ref)
                znaku += len(ref)
        return round(100 * (1 - chyby / znaku), 1)

    def uloz(epocha, p):
        model.save_pretrained(vystup)
        procesor.save_pretrained(vystup)
        (vystup / "doladeni.json").write_text(json.dumps(
            {"epocha": epocha, "overeni_presnost": p, "start_presnost": start, "trenink": len(tren),
             "overeni": len(over), "lr": a.lr, "davka": a.davka}, ensure_ascii=False, indent=1), encoding="utf-8")

    pis(f"trénink {len(tren)} řádků, {len(over)} k výběru epochy; nejvýš {a.epochy} epoch")
    start = nej = presnost()
    nej_ep = 0
    pis(f"epocha 0: ověření {nej} %")
    uloz(0, nej)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.01)
    kroku = a.epochy * ((len(tren) + a.davka - 1) // a.davka)
    # krátký náběh, pak lineární pokles k nule
    plan = torch.optim.lr_scheduler.LambdaLR(opt, lambda k: min(1.0, (k + 1) / 10) * max(0.0, 1 - k / kroku))
    pad = procesor.tokenizer.pad_token_id
    for ep in range(1, a.epochy + 1):
        model.train()
        random.shuffle(tren)
        t0, ztrata = time.time(), 0.0
        for i in range(0, len(tren), a.davka):
            davka = tren[i:i + a.davka]
            px = procesor(images=[obrazek(p, True) for p, _ in davka], return_tensors="pt").pixel_values
            lab = procesor.tokenizer([t for _, t in davka], padding=True, return_tensors="pt").input_ids
            lab[lab == pad] = -100
            out = model(pixel_values=px, labels=lab)
            out.loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            plan.step()
            opt.zero_grad()
            ztrata += out.loss.item() * len(davka)
        p = presnost()
        pis(f"epocha {ep}: ztráta {ztrata / len(tren):.3f}, ověření {p} %, {time.time() - t0:.0f} s")
        if p > nej:
            nej, nej_ep = p, ep
            uloz(ep, p)
            pis(f"  uloženo (nejlepší {nej} %)")
        elif ep - nej_ep >= a.trpelivost:
            pis(f"  {a.trpelivost} epoch bez zlepšení, konec")
            break
    if hotovy.exists():
        shutil.rmtree(hotovy)
    vystup.rename(hotovy)
    pis(f"model: {hotovy} (epocha {nej_ep}, ověření {nej} %, bez doladění {start} %)")


def cti(a):
    jen = set(Path(a.jen).read_text(encoding="utf-8").split()) if a.jen else None
    pngy = [p for s in a.slozky for p in sorted(Path(s).glob("*.png"))
            if (jen is None or p.stem in jen) and (a.znovu or not p.with_name(f"{p.stem}.{a.pripona}.txt").exists())]
    if not pngy:
        print("všechny řádky už jsou přečtené", flush=True)
        return
    procesor, model = nacti(a.model)
    model.eval()
    print(f"ke čtení {len(pngy)} řádků", flush=True)
    t0 = time.time()
    for i in range(0, len(pngy), a.davka):
        davka = pngy[i:i + a.davka]
        for p, text in zip(davka, precti(procesor, model, davka, a.paprsky)):
            p.with_name(f"{p.stem}.{a.pripona}.txt").write_text(text + "\n", encoding="utf-8")
        hotovo = i + len(davka)
        if len(pngy) > 200 and (hotovo % 200 < a.davka or hotovo == len(pngy)):
            zbyva = (time.time() - t0) / hotovo * (len(pngy) - hotovo)
            print(f"{hotovo}/{len(pngy)} řádků, zbývá asi {zbyva / 60:.0f} min", flush=True)


def stahni(a):
    cil = Path(a.slozka)
    if not (cil / "model.safetensors").exists():
        os.environ["HF_HUB_OFFLINE"] = "0"
        from huggingface_hub import snapshot_download
        print(f"stahuji {START} (asi 1,3 GB) do {cil}", flush=True)
        snapshot_download(START, revision=START_REVIZE, local_dir=cil)
    # odkud model je, zapíše ocr.py do kniha.yaml
    (cil / "zdroj.txt").write_text(START_POPIS + "\n", encoding="utf-8")


ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="prikaz", required=True)
p = sub.add_parser("trenuj")
p.add_argument("ruka")
p.add_argument("model")
p.add_argument("--epochy", type=int, default=20)
p.add_argument("--trpelivost", type=int, default=5, help="konec po tolika epochách bez zlepšení (výchozí 5)")
p.add_argument("--overeni", type=int, default=7, help="tréninkové řádky odložené k výběru epochy (výchozí 7)")
p.add_argument("--lr", type=float, default=3e-5)
p.add_argument("--davka", type=int, default=4)
p.set_defaults(fn=trenuj)
p = sub.add_parser("cti")
p.add_argument("model")
p.add_argument("pripona")
p.add_argument("slozky", nargs="+")
p.add_argument("--jen", help="soubor s id řádků, které se mají číst (po jednom na řádku)")
p.add_argument("--paprsky", type=int, default=1, help="paprskové hledání: 4 je o 2–3 body přesnější a 3× pomalejší")
p.add_argument("--davka", type=int, default=16)
p.add_argument("--znovu", action="store_true", help="přečíst i řádky, které čtení už mají")
p.set_defaults(fn=cti)
p = sub.add_parser("stahni")
p.add_argument("slozka")
p.set_defaults(fn=stahni)
a = ap.parse_args()
a.fn(a)
