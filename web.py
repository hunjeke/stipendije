# -*- coding: utf-8 -*-
"""
Gradi javnu stranicu iz output.json:
  docs/index.html      natjecaji + filter
  docs/vodic.html      kako do stipendije
  docs/impressum.html  podaci o pruzatelju

Tehnicki statusi (GRESKA, PROVJERITI) se NE prikazuju javno.
"""
import json
import os
import re
from datetime import datetime, timedelta
from scraper import bez_kvacica

from zajednicko import (CSS_KARTICE, glava, navigacija, podnozje, oblik,
                        sredi_naslov, EMAIL, DOMENA, BAZA, WA_KANAL,
                        INSTAGRAM)

ULAZ = "output.json"
IZVORI = "sources.json"
MAPA = "docs"
SVI = "Cijela Hrvatska"

# Kad je odabrana zupanija, sto s drzavnim izvorima u popisu pracenih?
#   True  = skupe se iza gumba (kraca stranica, manje suma)
#   False = svi ostaju vidljivi (duza stranica, vise sadrzaja odjednom)
# Otvoreni natjecaji su UVIJEK vidljivi, neovisno o ovoj postavci.
SKLOPI_DRZAVNE = True

# boja po vrsti izvora — i informacija i vizualni ritam
BOJE = {
    "Grad": "grad", "Općina": "grad", "Županija": "zup",
    "Sveučilište": "sve", "Zaklada": "zak", "Tvrtka": "tvr",
    "Ministarstvo": "drz", "Međunarodno": "med", "Agregator": "drz",
}


def esc(v):
    if v is None or str(v).strip() == "":
        return ""
    return (str(v).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def iso_rok(status):
    m = re.search(r"(\d{4}-\d{2}-\d{2})", status or "")
    return m.group(1) if m else ""


def domena_izvora(url):
    """Institucija kojoj adresa pripada ("www.opatija.hr/80032-2/" -> "opatija.hr").

    Sluzi za brojanje izvora. Rucni upis iz rucni.json nosi adresu samog
    natjecaja, a ne naslovnice izvora, pa se po punoj adresi ne bi prepoznao
    kao izvor koji se vec prati."""
    m = re.match(r"https?://([^/?#]+)", (url or "").strip(), re.I)
    if not m:
        return ""
    h = m.group(1).lower().split(":")[0]
    return h[4:] if h.startswith("www.") else h


def ucitaj_izvore():
    """URL -> (podrucje, zupanija, ocekivani mjesec, je li usko usmjeren)."""
    p, z, o, u = {}, {}, {}, {}
    if os.path.exists(IZVORI):
        for s in json.load(open(IZVORI, encoding="utf-8")):
            k = s["url"].rstrip("/")
            p[k] = s.get("podrucje") or SVI
            z[k] = s.get("zupanija") or ""
            o[k] = s.get("ocekivano") or ""
            u[k] = bool(s.get("usko"))
    return p, z, o, u


CSS_INDEX = CSS_KARTICE + """
/* --- hero --- */
.hero{padding:3.2rem 0 .4rem}
.hero .oznaka{display:inline-block;margin-bottom:1rem}

/* prazno stanje */
.prazno{margin-top:1.8rem;border:1.5px solid var(--tinta);background:var(--karta);
  padding:1.3rem 1.15rem}
.prazno .kad{font-family:"PublicSans",sans-serif;font-weight:700;
  font-size:1.35rem;letter-spacing:-.02em;margin:0 0 .35rem}
.prazno p{margin:.35rem 0;font-size:.92rem;color:var(--tinta-2)}

/* --- traka s brojkama --- */
.brojke{display:flex;flex-wrap:wrap;gap:.4rem 2.2rem;margin:1.1rem 0 0;
  padding:.85rem 0;border-top:1px solid var(--linija);
  border-bottom:1px solid var(--linija)}
.brojke span{display:flex;align-items:baseline;gap:.4rem}
.brojke b{font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:1.22rem;font-weight:500;
  color:var(--tinta);line-height:1.1}
.brojke i{font-style:normal;font-size:.8rem;color:var(--tinta-2)}
.brojke .hitno{color:var(--hitno)}

/* --- filter --- */
.filteri{margin:1.5rem 0 0;background:var(--karta);border:2px solid var(--plava);
  padding:1.15rem 1.2rem 1.25rem}
.red-f{display:flex;gap:.7rem;flex-wrap:wrap;align-items:center}
.red-f #zupanija{flex:1;min-width:13rem;margin:0}
/* tipke "za koga": pola otvorenih je samo za ucenike, pola samo za studente */
.za-koga{display:flex;flex-shrink:0}
.cip{font-family:"PublicSans",sans-serif;font-size:.9rem;font-weight:500;
  padding:.72rem .85rem;border:1.5px solid var(--tinta);border-left-width:0;
  background:var(--papir);color:var(--tinta-2);cursor:pointer}
.cip:first-child{border-left-width:1.5px}
.cip:hover{background:#fff;color:var(--tinta)}
.cip.odabran{background:var(--tinta);color:#fff;border-color:var(--tinta)}
.oznaka-f{display:block;font-family:"PublicSans",sans-serif;
  font-weight:700;font-size:1.06rem;letter-spacing:-.012em;
  color:var(--tinta);margin-bottom:.65rem}
#zupanija{width:100%;max-width:460px;background:var(--papir);
  border:1.5px solid var(--tinta);border-radius:0;padding:.78rem 2.6rem .78rem .9rem;
  font-family:"PublicSans",sans-serif;font-size:1rem;font-weight:500;
  color:var(--tinta);cursor:pointer;appearance:none;-webkit-appearance:none;
  background-image:url("data:image/svg+xml;charset=utf-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='13' height='8'%3E%3Cpath d='M1 1l5.5 5.5L12 1' stroke='%231D4ED8' stroke-width='2' fill='none'/%3E%3C/svg%3E");
  background-repeat:no-repeat;background-position:right 1rem center}
#zupanija:hover,#zupanija:focus{border-color:var(--plava);background-color:#fff}
.pojasnjenje{margin:.7rem 0 0;font-size:.85rem;color:var(--tinta-2);max-width:48ch}


/* --- zbijeni popis zatvorenih izvora --- */
.rd{display:flex;align-items:center;gap:.75rem;padding:.62rem .3rem;
  border-bottom:1px solid var(--linija);text-decoration:none;color:var(--tinta);
  font-size:.92rem}
.rd:first-of-type{border-top:1px solid var(--linija)}
.rd:hover{background:var(--karta)}
.rd-naziv{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;
  white-space:nowrap}
.rd-pod{font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:.68rem;letter-spacing:.06em;
  text-transform:uppercase;color:var(--tinta-2);white-space:nowrap;flex-shrink:0}
.rd-str{color:var(--tinta-2);font-size:.85rem;flex-shrink:0}
.rd:hover .rd-str{color:var(--otvoreno)}
.tocka,i.tocka{width:8px;height:8px;flex-shrink:0;border-radius:50%;display:inline-block}
.tocka.grad{background:#15803D}
.tocka.zup{background:#1D4ED8}
.tocka.sve{background:#7A4E9E}
.tocka.zak{background:#B8860B}
.tocka.tvr{background:#B91C1C}
.tocka.drz{background:#141B2D}
.tocka.med{background:#0F8A8A}
.legenda{display:flex;flex-wrap:wrap;gap:.5rem 1.1rem;margin:.2rem 0 1.1rem;
  font-size:.74rem;color:var(--tinta-2)}
.legenda span{display:flex;align-items:center;gap:.35rem}
@media(max-width:600px){
  .rd{font-size:.88rem;gap:.55rem;padding:.6rem .2rem}
  .rd-pod{display:none}
}
.popis-zup{display:flex;flex-wrap:wrap;gap:.45rem}
.popis-zup a{font-size:.88rem;color:var(--tinta);text-decoration:none;
  border:1px solid var(--linija);background:var(--karta);padding:.42rem .75rem}
.popis-zup a:hover{border-color:var(--plava);color:var(--plava)}
/* kad je odabrana zupanija, lokalne stipendije idu prve */
.zat-sklop>summary{display:flex;align-items:baseline;gap:.9rem;cursor:pointer;
  list-style:none;border-bottom:1.5px solid var(--tinta);padding-bottom:.5rem;
  margin:2.4rem 0 1.1rem}
.zat-sklop>summary::-webkit-details-marker{display:none}
.zat-sklop>summary::after{content:"Prikaži";margin-left:auto;font-family:"PublicSans",sans-serif;
  font-size:.86rem;color:var(--plava);white-space:nowrap}
.zat-sklop[open]>summary::after{content:"Sakrij"}
.zat-naslov{font-family:"PublicSans",sans-serif;font-weight:700;font-size:1.35rem;
  letter-spacing:-.02em;color:var(--tinta)}
.zat-sklop>summary:hover .zat-naslov{color:var(--plava)}
.grupa{display:flex;flex-direction:column}
.grupa .k{order:0}
/* drzavna stipendija je prva dok se gleda cijela Hrvatska; cim se
   odabere zupanija, skripta joj doda razred "drzavna" i ona padne
   ispod zupanijskih i gradskih natjecaja (pravilo .k.drzavna nize) */
.grupa .k.prvo{order:-1}
.k.prvo{border-left:3px solid var(--plava)}
.grupa .k.drzavna{order:2}
.grupa .nema-rez{order:3}
.medja{order:1;display:none;margin:.5rem 0 .9rem;
  font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:.7rem;letter-spacing:.09em;
  text-transform:uppercase;color:var(--tinta-2);
  border-top:1px solid var(--linija);padding-top:.85rem}
.medja.vidljiva{display:block}
/* sklapanje drzavnih izvora kad je odabrana zupanija */
.k.drzavna.sklopljena{display:none}
.prekidac{order:2;display:none;background:var(--karta);
  border:1px dashed var(--linija);width:100%;padding:.75rem 1rem;
  font-family:"PublicSans",sans-serif;font-size:.88rem;color:var(--tinta-2);
  cursor:pointer;text-align:left;margin-bottom:.9rem}
.prekidac:hover{border-color:var(--plava);color:var(--tinta)}
.prekidac.vidljiv{display:block}
@media(max-width:600px){
  /* hero */
  .hero{padding:2rem 0 .4rem}

  .prazno{padding:1.05rem .95rem}
  .prazno .kad{font-size:1.2rem}

  /* traka s brojkama — jedan redak, da ne potisne prvu karticu ispod ruba */
  .brojke{gap:.3rem 1.1rem;padding:.6rem 0;margin:.9rem 0 0}
  .brojke span{flex-direction:column;gap:0}
  .brojke b{font-size:1.02rem}
  .brojke i{font-size:.72rem}

  /* filter */
  .filteri{margin:1rem 0 0;padding:.8rem .8rem .85rem}
  .oznaka-f{font-size:1rem}
  .red-f{gap:.5rem;flex-wrap:nowrap}
  .red-f #zupanija{min-width:0;flex:1 1 auto}
  #zupanija{max-width:100%;font-size:.95rem;padding:.62rem 2rem .62rem .7rem;
    background-position:right .7rem center}
  .cip{padding:.62rem .5rem;font-size:.84rem}
  .pojasnjenje{font-size:.76rem;margin-top:.5rem}
  .medja{font-size:.66rem;margin:.35rem 0 .8rem}

  /* sekcije */
  .sek{padding:2rem 0 0}
  h2{font-size:1.06rem}
  .sek-vrh{gap:.5rem}
  .sek-vrh .broj{font-size:.86rem}

}
@media(max-width:380px){
}
"""


_MJESECI = {"siječnja": 1, "sijecnja": 1, "veljače": 2, "veljace": 2,
            "ožujka": 3, "ozujka": 3, "travnja": 4, "svibnja": 5,
            "lipnja": 6, "srpnja": 7, "kolovoza": 8, "rujna": 9,
            "listopada": 10, "studenoga": 11, "studenog": 11, "prosinca": 12}

_MJ_UZORAK = "|".join(_MJESECI)
# "30. rujna 2026." — dan, mjesec rijecju, godina
_DATUM_G = re.compile(r"\b(\d{1,2})\.\s*(" + _MJ_UZORAK + r")\s*(\d{4})\.?",
                      re.IGNORECASE)
# "7. rujna" — dan i mjesec rijecju, bez godine (pocetak raspona)
_DATUM_BG = re.compile(r"\b(\d{1,2})\.\s*(" + _MJ_UZORAK + r")\b", re.IGNORECASE)
# "4.11.2026." — vec brojkama, ali bez vodece nule
_DATUM_N = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\.?")


def datumi_u_brojke(tekst):
    """'do 30. rujna 2026.' -> 'do 30.09.2026.'

    Datumi se provlace i kroz uvjete, upute i napomene, gdje ih model prepisuje
    onako kako pisu na izvoru. Ovdje se izjednacuju s rokom na kartici da na
    istoj kartici ne stoje dva zapisa istog datuma u dva oblika.

    Dira samo ono sto ima dan: "30. rujna 2026." i "7. rujna" u rasponu, te
    dodaje vodecu nulu vec brojcanim datumima. Recenice poput "objavljuje se
    izmedu rujna i prosinca" nemaju dan i ostaju netaknute, kao i skolska
    godina "2026./2027." koja nije datum."""
    if not tekst:
        return tekst
    t = str(tekst)
    t = _DATUM_G.sub(lambda m: "%02d.%02d.%s." % (int(m.group(1)),
                                                  _MJESECI[m.group(2).lower()],
                                                  m.group(3)), t)
    t = _DATUM_N.sub(lambda m: "%02d.%02d.%s." % (int(m.group(1)), int(m.group(2)),
                                                  m.group(3)), t)
    t = _DATUM_BG.sub(lambda m: "%02d.%02d." % (int(m.group(1)),
                                                _MJESECI[m.group(2).lower()]), t)
    return t


def rok_brojkama(r):
    """Rok uvijek u istom obliku: 30.09.2026.

    Izvori pisu rok kako im padne na pamet — "30. rujna 2026. godine do 12:00
    sati", "14. do 23. rujna 2026.", "6. listopada 2026. do 13:00". Na kartici
    to izgleda neuredno i tesko se usporeduje. Datum se zato ne prepisuje sa
    stranice nego se ispisuje iz onoga sto je program vec isparsirao, pa se
    prikazani datum nikad ne moze razici s odbrojavanjem dana.

    Sat se zadrzava kad ga izvor navodi — kod roka u 12:00 to je razlika izmedu
    predane i propustene prijave. Ako datum nije isparsiran, ostaje izvorni
    tekst: bolje nesto nego prazno polje."""
    izvorni = r.get("rok_tekst") or ""
    # Jedan natjecaj zna imati rok po skupini — Kastav 30.10. za ucenike i
    # 20.11. za studente. Jedan datum tada laze polovici ljudi, pa se
    # ispisuju oba, svaki sa svojom oznakom.
    from zajednicko import rok_po_skupinama_tekst
    po_skupinama = rok_po_skupinama_tekst(izvorni)
    if po_skupinama:
        return esc(po_skupinama)
    iso = iso_rok(r.get("status") or "")
    if not iso:
        return esc(izvorni)
    g, m, d = iso.split("-")
    out = f"{d}.{m}.{g}."
    sat = re.search(r"\b(\d{1,2}):(\d{2})\b", izvorni)
    if sat:
        out += f" do {int(sat.group(1)):02d}:{sat.group(2)}"
    return esc(out)


def eur(n):
    """1250.0 -> '1.250 €' ; 2250.5 -> '2.250,50 €' (hrvatski zapis)"""
    cijeli = int(n)
    ost = int(round((float(n) - cijeli) * 100))
    s = f"{cijeli:,}".replace(",", ".")
    return f"{s},{ost:02d} €" if ost else f"{s} €"


_RAZDOBLJE_RIJEC = {"mjesecno": "mjesečno", "godisnje": "godišnje",
                    "jednokratno": "jednokratno"}


def _dinamika(s):
    """'mjesečno · 10 mjeseci' — kako se i koliko dugo isplacuje."""
    d = _RAZDOBLJE_RIJEC.get(s.get("razdoblje") or "", "")
    if s.get("mjeseci"):
        mj = f"{s['mjeseci']} " + oblik(s["mjeseci"], "mjesec", "mjeseca", "mjeseci")
        d = f"{d} · {mj}" if d else mj
    return d


# Model vraca "za" bez kvacica jer su i primjeri u uputi napisani tako
# ("ucenici"). Popis je kratak namjerno: ovo nije pokusaj da se kvacice vrate
# bilo kojoj rijeci, nego da se isprave one koje se ovdje stvarno pojavljuju.
_KVACICE = {
    "ucenici": "učenici", "ucenika": "učenika", "ucenik": "učenik",
    "ucenicima": "učenicima", "ucenice": "učenice", "ucenicama": "učenicama",
    "srednjoskolci": "srednjoškolci", "srednjoskolac": "srednjoškolac",
    "srednjoskolaca": "srednjoškolaca", "srednjoskolce": "srednjoškolce",
    "osnovnoskolci": "osnovnoškolci", "osnovnoskolac": "osnovnoškolac",
    "djaci": "đaci", "djak": "đak", "djaka": "đaka",
    "sportasi": "sportaši", "sportas": "sportaš",
    "strucni": "stručni", "strucnih": "stručnih", "strucni studiji": "stručni studiji",
    "ucilista": "učilišta", "ucilistu": "učilištu", "ucilisti": "učilišti",
    "skole": "škole", "skola": "škola", "skoli": "školi", "skolske": "školske",
    "skolskih": "školskih", "srednjih": "srednjih",
    "nastavnicki": "nastavnički", "nastavnickih": "nastavničkih",
    "drustvene": "društvene", "drustvenih": "društvenih", "drustv": "društv",
    "prirodoslovni": "prirodoslovni", "visokoskolci": "visokoškolci",
}


def s_kvacicama(t):
    """Vrati kvacice rijecima koje ih je model ispustio ('ucenici' -> 'učenici').

    Dira samo rijeci s popisa i samo ako su cijele male — 'Ucenici' na pocetku
    recenice ostaje, a broj i interpunkcija se ne mijenjaju."""
    def zamijeni(m):
        return _KVACICE.get(m.group(0), m.group(0))
    return re.sub(r"[a-zćčžšđ]+", zamijeni, str(t))


def ocisti_oznaku(t):
    """Makni rep odrezane rijeci iz oznake koja je nastala prije popravka.

    Stariji zapisi u kesu imaju "za" odsjeceno na tocno 40 znakova, usred
    rijeci ("studenti poslijediplomskoga doktorskog s"). Dok se izvor ponovno
    ne procita, takav rep se ovdje odreze da se na kartici ne vidi.
    """
    t = str(t or "").strip()
    if len(t) < 38 or t.endswith((".", ")", "%")):
        return t
    zadnja = t.rsplit(" ", 1)[-1]
    # rijec od 1-2 slova na kraju duge oznake je gotovo sigurno odsjecena
    if len(zadnja) <= 2 and " " in t:
        return t.rsplit(" ", 1)[0].rstrip(" ,;-")
    return t


def spoji_raspone(stavke):
    """'od 1.025,50 do 1.470 € poslijedoktorandima' je JEDAN raspon, ne dvije
    stipendije. Model ga vraca kao dva unosa s istom oznakom, od kojih drugi
    ima do=True. Dva retka citaju se kao dva razlicita novca, pa se spajaju."""
    ishod, preskoci = [], set()
    for i, s in enumerate(stavke):
        if i in preskoci:
            continue
        par = None
        for j in range(i + 1, len(stavke)):
            d = stavke[j]
            if (j not in preskoci and d.get("za") == s.get("za")
                    and d.get("razdoblje") == s.get("razdoblje")
                    and bool(d.get("do")) != bool(s.get("do"))):
                par = (j, d)
                break
        if par and not s.get("do"):
            j, d = par
            if d["eur"] > s["eur"]:
                preskoci.add(j)
                s = dict(s, raspon_do=d["eur"], do=False)
        ishod.append(s)
    return ishod


def iznos_polja(r, otvorena=False, ima_vezu=False, skrati=True):
    """Iznos razlozen u retke tablice: [(oznaka, sadrzaj, monospace), ...].

    Skoro pola izvora ima vise razreda — ucenici jedno, studenti drugo, pa jos
    treci iznos za one izvan grada. Svaki razred ide u svoj redak, inace se ne
    daju usporedivati.

    Kad svi razredi dijele istu dinamiku isplate, ona se izdvaja u zaseban
    redak umjesto da se ponavlja uz svaki iznos. Time redak ostaje kratak, sto
    je jedino sto na mobitelu stane u sirinu kartice.

    Kad je broj ukupan proracun programa, a ne iznos po korisniku, mijenja se
    i oznaka: 144.000 € pod "Iznos" citalo bi se kao da toliko dobiva jedan
    ucenik."""
    stavke = r.get("iznosi") or []
    if not stavke:
        # scraper nije uspio rastaviti — ostaje doslovni tekst s izvora,
        # obicnim pismom jer je to recenica, a ne brojka
        t = datumi_u_brojke(r.get("iznos"))
        if t:
            # Kad scraper iznos nije uspio rastaviti na brojke, ostaje
            # doslovna recenica s izvora. Viskovo je tako na kartici imalo
            # cetiri recenice i 340 znakova — kartica je narasla na pola
            # ekrana, a brojka koju covjek trazi bila je zakopana u njima.
            # Duga recenica se skracuje i otvara klikom, isto kao uvjeti.
            if skrati and len(t) > GRANICA_IZNOSA:
                return [("Iznos",
                         f'<span class="tekst">{esc(t)}</span>'
                         '<button type="button" class="vise" data-vise>više'
                         '</button>', False, "skrati")]
            return [("Iznos", esc(t), False)]
        if not otvorena:
            return []
        # Kod dijela zupanija iznos stoji samo u prilozenom pravilniku ili
        # odluci. Prazno polje izgleda kao propust stranice, pa se kaze da
        # podatka nema i uputi se onamo gdje jest.
        poruka = ("piše u tekstu natječaja" if ima_vezu
                  else "nije naveden na stranici izvora")
        return [("Iznos", f'<span class="nema">{poruka}</span>', False)]

    # Kad su svi razredi na istom novcu, razredi ne znace nista — Baska je
    # vratila tri stavke od 125 € samo zato sto nabraja tri vrste skola.
    # Tri jednaka retka ne govore vise od jednoga.
    bez_za = {(s["eur"], s.get("razdoblje"), s.get("mjeseci"), s.get("do"))
              for s in stavke}
    if len(bez_za) == 1:
        stavke = [dict(stavke[0], za=None)]
    stavke = spoji_raspone(stavke)

    oznaka = "Ukupni fond" if r.get("iznos_je_fond") else "Iznos"
    dinamike = {_dinamika(s) for s in stavke}
    zajednicka = dinamike.pop() if len(dinamike) == 1 else None

    polja = []
    for i, s in enumerate(stavke):
        dio = ("do " if s.get("do") else "") + eur(s["eur"])
        if s.get("raspon_do"):
            dio = eur(s["eur"]) + " – " + eur(s["raspon_do"])
        if zajednicka is None:
            d = _dinamika(s)
            if d:
                dio += " " + d
        if s.get("za") and len(stavke) > 1:
            dio = (f'<span class="za">{esc(s_kvacicama(ocisti_oznaku(s["za"])))}</span> '
                   + dio)
        polja.append((oznaka if i == 0 else "", dio, True))

    if zajednicka:
        # jedan iznos: dinamika stane uz njega; vise njih: ide u svoj redak
        if len(polja) == 1:
            polja[0] = (polja[0][0], polja[0][1] + " " + zajednicka, True)
        else:
            polja.append(("Isplata", zajednicka, False))
    return polja


def naslov_kartice(r):
    """Sto pise na vrhu kartice.

    Ime izvora ("MZO — svi natjecaji") ne govori ucieniku nista o tome sto
    dobiva. Kad scraper zna naslov samog natjecaja, ide on; ime izvora ostaje
    na poveznici pri dnu kartice.

    Iznimka su stranice koje godinama drze staru objavu: Durdevac je u rubrici
    stipendija imao natjecaj iz 2021., Novi Vinodolski iz 2012. Takav naslov
    ("Studentske stipendije Grada Durdevca 2021./2022.") u redu zatvorenih
    izgleda kao da smo procitali nesto aktualno. Kad je rok iz prosle godine
    ili starije, ide ime izvora."""
    naslov = sredi_naslov(r.get("naslov_natjecaja"))
    if naslov:
        rok = iso_rok(r.get("status") or "")
        if rok and rok[:4] < str(datetime.now().year):
            return r.get("naziv") or naslov
    return naslov or r.get("naziv")


# Iznad ovoliko znakova recenica o uvjetima prelazi dva retka i kartica
# naraste; tada se skracuje i dobiva "vise".
GRANICA_SKRACIVANJA = 110

# Isto, ali za iznos. Nize je jer iznos je brojka: cim se raspise u recenicu,
# oko ga vise ne nalazi.
GRANICA_IZNOSA = 90

# Kome je natjecaj namijenjen. Sluzi filtru "ucenik / student": student ne
# treba prelaziti preko sest natjecaja za srednjoskolce da bi nasao svoja tri.
_ZA_UCENIKA = re.compile(r"ucenic|ucenik|srednjoskol|srednje skole|"
                         r"srednjih skola|osnovnoskol|maturant")
_ZA_STUDENTA = re.compile(r"student|studij|fakultet|visoko ucilis|visokih ucilis|"
                          r"preddiplom|diplomsk|poslijediplom|doktorand|akademsk")


def _komu(tekst):
    """(za_ucenike, za_studente) za jedan tekst."""
    t = _kljuc_naslova(tekst)
    return bool(_ZA_UCENIKA.search(t)), bool(_ZA_STUDENTA.search(t))


def za_koga(r):
    """'ucenik' | 'student' | 'oba'.

    Kad nismo sigurni, vraca 'oba' — bolje pokazati natjecaj objema skupinama
    nego ga sakriti onome tko na njega ima pravo.

    Gleda se po redu, od najjaceg dokaza prema najslabijem, jer sve u jednom
    tekstu zna dati pogresan odgovor: uvjeti Grada Pazina kazu "Ucenicki dio
    istog natjecaja zatvoren je 30. rujna", a to je recenica o tome da
    ucenicima NIJE za prijaviti. Zbrkano u isti tekst s naslovom, rijec
    "ucenicki" pretvorila je studentski natjecaj u natjecaj za oboje — i
    ucenik je dobio mail sa dvije stipendije za koje ne moze predati prijavu.

      1. naslov — jedino mjesto gdje izvor sam kaze za koga je natjecaj
      2. iznosi[].za — strukturiran podatak, ne proza
      3. sve zajedno — zaliha kad prva dva ne kazu nista
    """
    uc, st = _komu(r.get("naslov_natjecaja") or "")
    if uc != st:
        return "ucenik" if uc else "student"

    za = [str(i.get("za") or "") for i in (r.get("iznosi") or [])]
    if any(za):
        uc, st = _komu(" ".join(za))
        if uc != st:
            return "ucenik" if uc else "student"

    izvori = [r.get("naslov_natjecaja"), r.get("uvjeti"), r.get("naziv")] + za
    uc, st = _komu(" ".join(x for x in izvori if x))
    if uc != st:
        return "ucenik" if uc else "student"
    return "oba"


# Stranice koje opisuju POSTUPAK, a ne natjecaj. Na stranici o STEM
# stipendijama stoji recenica "Javni poziv raspisuje ministar do 25.
# listopada za tekucu akademsku godinu" — to je pravilo iz pravilnika, a ne
# rok prijave. Model ju je 15.10.2026. procitao kao otvoren natjecaj, pa je
# na stranici osvanula STEM stipendija s rokom koji ne postoji: javni poziv
# za 2026./2027. tada jos nije bio raspisan.
#
# Blokira se samo tocna adresa opisne stranice. Kad javni poziv izade, dobit
# ce vlastitu adresu pod /istaknute-teme/natjecaji-196/ i proci normalno;
# njegov izlazak prati strazar.py.
OPISNE_STRANICE = {
    "https://mzom.gov.hr/istaknute-teme/odgoj-i-obrazovanje/visoko-obrazovanje"
    "/drzavne-stipendije/162",
    # Rubrika "potpore studentima": uz poziv za tekucu godinu nosi i tekst
    # proslih, pa je model 19.11.2026. procitao rok "16. sijecnja" umjesto
    # 13.1.2027. Poziv je upisan rukom (rucni.json) s adresom samog natjecaja.
    "https://mzom.gov.hr/istaknute-teme/odgoj-i-obrazovanje/visoko-obrazovanje"
    "/potpore-studentima/164",
    # Objava Velike Gorice o natjecaju Zagrebacke zupanije (raspisan 20.10.,
    # rok 15 dana od objave u dnevnom listu). Model je 30.11.2026. upisao
    # izmisljen rok 12.12. pa je natjecaj stajao kao otvoren i otisao mailom.
    "https://gorica.hr/2026/10/natjecaj-za-dodjelu-stipendija-zagrebacke-"
    "zupanije-za-skolsku-akademsku-godinu-2026-2027-za-ucenike-i-studente",
}


# Cirilicna slova koja izgledaju isto kao latinicna. Model procitajuci
# stranicu zna ubaciti koje medu latinicna — Vinkovci su dosli kao
# "за академsku godinu". Ljudskom oku to je obicna rijec, ali trazilici,
# citacu ekrana i nasoj usporedbi naslova to su druga slova: isti natjecaj
# procitan dvaput ne bi se prepoznao kao isti.
_CIRILICA = str.maketrans({
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O",
    "Р": "P", "С": "C", "Т": "T", "У": "Y", "Х": "X", "Ј": "J", "Ѕ": "S",
    "І": "I", "Ү": "Y", "Ԍ": "G",
    "а": "a", "в": "b", "е": "e", "к": "k", "м": "m", "н": "n", "о": "o",
    "р": "p", "с": "c", "т": "t", "у": "y", "х": "x", "ј": "j", "ѕ": "s",
    "і": "i", "д": "d", "и": "i", "л": "l", "г": "r", "п": "n", "б": "b",
})


def bez_cirilice(s):
    """Zamijeni cirilicna slova latinicnima koja izgledaju isto."""
    return (s or "").translate(_CIRILICA)


def je_naslov_izvora(r):
    """Je li "naslov natjecaja" zapravo naziv stranice s koje je procitan.

    Kad model na rubrici ne nade naslov, zna vratiti naziv same rubrike —
    "Grad Slavonski Brod — natjecaji". To nije natjecaj nego popis, i u
    mailu bi stajalo kao da jest. Zapis se zato tretira kao zatvoren: izvor
    ostaje pracen, ali se nista ne objavljuje ni salje dok se ne procita
    pravi naslov."""
    n = _kljuc_naslova(r.get("naslov_natjecaja") or "")
    return bool(n) and n == _kljuc_naslova(r.get("naziv") or "")


def _naslov_nosi_zupaniju(naslov, zupanija, podrucje):
    """Govori li naslov da je natjecaj zupanijski, a ne gradski.

    Gradske stranice prenose zupanijski natjecaj kao svoju vijest. Zapis
    tada ima podrucje grada, a naslov kaze cije je: "Stipendije Zagrebacke
    zupanije". Bez ovoga isti natjecaj stoji tri puta, pod Velikom Goricom,
    Vrbovcem i Jastrebarskim, i pretplatnik ga u jednom mailu dobije tri
    puta kao tri razlicite stipendije.

    Ako naslov spominje i sam grad, ostaje gradski — tada je rijec o
    natjecaju grada, makar se zupanija negdje spominjala."""
    if not zupanija or zupanija == podrucje:
        return False
    n = _kljuc_naslova(bez_cirilice(naslov))
    if not n or "zupanij" not in n:
        return False
    if podrucje and _kljuc_naslova(podrucje) in n:
        return False
    # "Zagrebacka zupanija" -> korijen "zagreback", koji pokriva i
    # "zagrebacke" i "zagrebackoj".
    korijen = _kljuc_naslova(zupanija.replace(" županija", ""))[:-1]
    return bool(korijen) and korijen in n


def zupanijski_umjesto_grada(parovi):
    """Natjecaj zupanije vrati zupaniji, makar ga je objavio grad."""
    out, vraceni = [], []
    for r, pod, zup in parovi:
        if _naslov_nosi_zupaniju(r.get("naslov_natjecaja") or "", zup, pod):
            vraceni.append((r.get("naslov_natjecaja") or "", pod, zup))
            out.append((r, zup, zup))
        else:
            out.append((r, pod, zup))
    return out, vraceni


_SIN = {"ucenicima": "ucenik", "ucenike": "ucenik", "ucenici": "ucenik",
        "ucenik": "ucenik", "ucenicke": "ucenik", "studentima": "student",
        "studente": "student", "studenti": "student", "studentske": "student",
        "studentska": "student", "stipendije": "stip", "stipendija": "stip",
        "stipendiju": "stip", "stipendiranje": "stip"}
_BEZ_RIJECI = {"za", "i", "u", "od", "grad", "grada", "skolsku", "akademsku",
               "godinu", "skolska", "akademska", "godina"}


def _otisak_naslova(naslov):
    """Naslov svean na skup rijeci bez godine, padeza i veznika.

    "Stipendije ucenicima i studentima" i "Stipendije za ucenike i
    studente" daju isti otisak; "Stipendije nadarenim studentima" i
    "Stipendije studentima s invaliditetom" ne. _isti_natjecaj je ovdje
    prelabav: 4.11. je Dubrovnikova cetiri razlicita poziva i Rovinjeva tri
    s istim rokom proglasio istim natjecajem, pa se za brisanje stranice
    trazi tocno poklapanje."""
    t = re.sub(r"\b20\d\d\.?(/\d{2,4}\.?)?", " ", bez_kvacica(naslov or ""))
    rijeci = [_SIN.get(x, x) for x in re.findall(r"[a-z0-9]+", t)]
    return frozenset(x for x in rijeci if x not in _BEZ_RIJECI)


def _istovjetni(arhiv):
    """[[slug, ...], ...] — skupine zapisa koji su isti natjecaj.

    Isto podrucje, isti rok i isti otisak naslova. Tri grada Zagrebacke
    zupanije prenijela su isti natjecaj pa su postojale tri gotovo
    identicne stranice koje su se s zupanijskom natjecale za isti upit."""
    skupine = {}
    for s, z in arhiv.items():
        if not z.get("rok_iso"):
            continue
        k = (z.get("podrucje") or "", z["rok_iso"],
             _otisak_naslova(z.get("naslov")))
        if k[2]:
            skupine.setdefault(k, []).append(s)
    return [v for v in skupine.values() if len(v) > 1]


# Stare adrese stranica natjecaja -> danasnja stranica (put od korijena).
_POCETAK_BUILDA = __import__("time").time() - 1

STARE_ADRESE = {
    # Stare stranice koje web.py vise ne gradi (19.11.2026.): ostale su sa
    # zastarjelim sadrzajem, pa vode na sadasnju stranicu istog natjecaja.
    "ceepus-freemover-stipendije-ljetni-semestar-2026":
        "natjecaj/ceepus-freemover-stipendije-2026.html",
    "drzavne-stipendije-studente-pripadnike-romske-nacionalne-manjine-2026":
        "natjecaj/drzavne-stipendije-studente-roma-2026.html",
    "drzavne-stipendije-studente-rome-2026":
        "natjecaj/drzavne-stipendije-studente-roma-2026.html",
    "kastav-ucenicke-studentske-stipendije-2026":
        "natjecaj/kastav-ucenicke-studentske-stipendije-grada-kastva-2026.html",
    "kraljevica-stipendije-ucenicima-studentima-2026":
        "natjecaj/kraljevica-nagrade-stipendije-ucenicima-studentima-2026.html",
    "krk-stipendije-grada-krka-ucenike-2026":
        "natjecaj/krk-stipendije-ucenicima-skolsku-2026.html",
    "stipendije-nacionalnog-stipendijskog-programa-slovacke-2026":
        "natjecaj/stipendije-nacionalnog-programa-slovacke-2026.html",
    "stipendije-studente-elektrotehnika-2026":
        "natjecaj/stipendija-studente-elektrotehnike-2026.html",
    "stipendije-studente-ikt-tehnologija-2026":
        "natjecaj/stipendije-ministarstva-obrane-studente-informacijsko-komunikacijskih-2026.html",
    "stipendije-vojne-stipendiste-studente-it-2026":
        "natjecaj/stipendije-vojne-studente-it-2026.html",
    "stipendije-vojnim-stipendistima-it-a-2026":
        "natjecaj/stipendije-vojne-studente-it-2026.html",
    "stipendije-zavrsar-d-st-2026":
        "stipendije-tvrtki-i-zaklada.html",
    "viskovo-stipendije-ucenike-studente-2026":
        "natjecaj/viskovo-stipendije-ucenicima-studentima-2026.html",
    "zapresic-stipendije-ucenicima-studentima-grada-zapresica-2026":
        "natjecaj/zapresic-stipendije-ucenicima-studentima-2026.html",
    "potpore-prijevoz-studenata-invaliditetom-2027":
        "natjecaj/potpora-prijevoz-studenata-invaliditetom-2027.html",
    "vukovar-drzavne-stipendije-studente-2026":
        "drzavna-stipendija.html",
    "drzavne-stipendije-studente-2026":
        "drzavna-stipendija.html",
    "dodjela-drzavnih-stipendija-2026":
        "drzavna-stipendija.html",
    "drzavne-stipendije-stem-podrucja-2026":
        "stem-stipendije.html",
    "osijek-drzavne-stipendije-stem-podrucjima-2026":
        "stem-stipendije.html",
    "drzavne-stipendije-studente-romske-nacionalne-manjine-2026":
        "natjecaj/drzavne-stipendije-studente-roma-2026.html",
    "osijek-stipendije-ucenicima-studentima-2026":
        "natjecaj/osijek-stipendije-grada-osijeka-2026.html",
    "vrbovec-stipendije-grada-vrbovca-2026":
        "natjecaj/vrbovec-stipendije-ucenike-studente-2026.html",
    "dakovo-ucenicke-studentske-stipendije-2026":
        "natjecaj/dakovo-ucenicke-studentske-stipendije-grada-dakova-2026.html",
    "karlovac-stipendije-ucenike-studente-2026":
        "natjecaj/karlovac-stipendije-redovitim-ucenicima-studentima-2026.html",
    "makarska-stipendije-ucenicima-srednjih-skola-deficitarnih-zanimanja-2026":
        "natjecaj/makarska-stipendije-ucenicima-deficitarnih-zanimanja-2026.html",
    "makarska-jednokratna-potpora-ucenicima-srednjih-skola-2027":
        "natjecaj/makarska-jednokratna-financijska-potpora-ucenicima-srednjih-skola-2027.html",
    "makarska-jednokratna-potpora-uceniku-srednje-skole-2027":
        "natjecaj/makarska-jednokratna-financijska-potpora-ucenicima-srednjih-skola-2027.html",
    "kastela-stipendije-grada-ucenicima-studentima-2026":
        "natjecaj/kastela-stipendije-ucenicima-studentima-2026.html",
    "novigrad-stipendije-redovite-studente-2026":
        "natjecaj/novigrad-stipendije-redovitim-studentima-2026.html",
    "novigrad-stipendije-redovitim-studentima-akademske-godine-2026":
        "natjecaj/novigrad-stipendije-redovitim-studentima-2026.html",
    "stipendije-studentima-informacijsko-komunikacijskih-tehnologija-2026":
        "natjecaj/stipendije-vojne-studente-it-2026.html",
    "stipendije-vojne-stipendiste-it-2026":
        "natjecaj/stipendije-vojne-studente-it-2026.html",
    "kastav-stipendije-ucenicima-studentima-grada-kastva-2026":
        "natjecaj/kastav-ucenicke-studentske-stipendije-grada-kastva-2026.html",
    "vinkovci-stipendije-grada-vinkovaca-studente-2026":
        "natjecaj/vinkovci-stipendije-grada-vinkovaca-sku-godinu-2026.html",
    "vinkovci-stipendije-grada-vinkovaca-2026":
        "natjecaj/vinkovci-stipendije-grada-vinkovaca-sku-godinu-2026.html",
    "vinkovci-stipendije-grada-vinkovaca-akademsku-godinu-2026":
        "natjecaj/vinkovci-stipendije-grada-vinkovaca-sku-godinu-2026.html",
    "sinj-studentske-stipendije-grad-2026":
        "natjecaj/sinj-studentske-stipendije-grada-sinja-2026.html",
    "sveta-nedelja-stipendije-skolsku-akademsku-godinu-2026":
        "natjecaj/sveta-nedelja-stipendije-skolsku-godinu-2026.html",
    "zagrebacka-zupanija-stipendije-zagrebacke-zupanije-2026":
        "natjecaj/vrbovec-stipendije-zagrebacke-zupanije-2026.html",
    "splitsko-dalmatinska-zupanija-pomoc-obiteljima-troje-vise-djece-2026":
        "natjecaj/splitsko-dalmatinska-zupanija-pomoc-obiteljima-troje-vise-djece-skolov-2026.html",
    "splitsko-dalmatinska-zupanija-potpora-obiteljima-troje-vise-djece-2026":
        "natjecaj/splitsko-dalmatinska-zupanija-pomoc-obiteljima-troje-vise-djece-skolov-2026.html",
    "zapresic-stipendija-ucenicima-studentima-grada-zapresica-2026":
        "natjecaj/zapresic-stipendije-ucenicima-studentima-2026.html",
    "slavonski-brod-grad-natjecaji-2026":
        "zupanija/brodsko-posavska.html",
}


def _preusmjeri(mapa, stari, novi):
    """Stranicu krivog citanja pretvori u preusmjerenje na ispravnu.

    Brisanje bi dalo 404 svakome tko klikne poveznicu iz maila koji je vec
    otisao, a ostavljanje bi ostavilo stranicu s krivim rokom. Preusmjerenje
    rjesava oboje: stara adresa radi, a vodi na jedini tocan zapis."""
    s_slug = (stari.get("slug") or "").strip()
    n_slug = (novi.get("slug") or "").strip()
    if not s_slug or not n_slug or s_slug == n_slug:
        return
    mapa_n = os.path.join(mapa, "natjecaj")
    os.makedirs(mapa_n, exist_ok=True)
    put = os.path.join(mapa_n, f"{s_slug}.html")
    cilj = f"{n_slug}.html"
    with open(put, "w", encoding="utf-8") as f:
        f.write(f"""<!doctype html>
<html lang="hr"><head><meta charset="utf-8">
<title>Natječaj je premješten</title>
<link rel="canonical" href="https://stipendije.hr/natjecaj/{cilj}">
<meta name="robots" content="noindex">
<meta http-equiv="refresh" content="0; url={cilj}"></head>
<body><p>Ovaj natječaj sada stoji na
<a href="{cilj}">ovoj stranici</a>.</p></body></html>""")


def opisna_stranica(r):
    """Je li zapis nastao citanjem stranice koja samo opisuje postupak."""
    for k in ("poveznica_natjecaj", "poveznica", "url"):
        if (r.get(k) or "").strip().rstrip("/").lower() in OPISNE_STRANICE:
            return True
    return False


def je_drzavna(r):
    """Je li ovo natjecaj za drzavnu stipendiju (MZO, socio-ekonomski status).

    Jedini natjecaj koji vrijedi za cijelu zemlju i za koji se prijavljuju
    desetci tisuca ljudi odjednom. Zato smije na vrh popisa, dok su ostali
    poredani po hitnosti roka — rok u Sibeniku Zagrepcaninu ne znaci nista,
    a ovaj znaci svima.
    """
    from drzavna import MZO_SOCIO, POVEZNICA, ROK
    from scraper import parse_hr_date, bez_kvacica
    u = (r.get("url") or "").rstrip("/")
    # Dvije adrese: rubrika ministarstva o drzavnim stipendijama i sam
    # natjecaj te godine. Rucni upis nosi adresu natjecaja, procitani zapis
    # adresu rubrike — po jednoj od njih zapis se uvijek prepozna.
    if u in {a.rstrip("/") for a in (MZO_SOCIO, POVEZNICA) if a}:
        return True
    # Isti natjecaj stize i s opisne stranice ministarstva i s fakultetskih
    # stranica koje ga prenose (TVZ). Naslovi su im razliciti, a sve rijeci
    # koje dijele su opce ("drzavne", "stipendije", "studente"), pa ih
    # usporedba naslova namjerno ne spaja — inace bi se spojila bilo koja
    # dva natjecaja tako nazvana. Ovdje ih spaja rok: 3. studenoga u 12:00
    # ima tocno jedan natjecaj u godini.
    rok = parse_hr_date(ROK)
    naslov = bez_kvacica(r.get("naslov_natjecaja") or "")
    return bool(rok and iso_rok(r.get("status") or "") == rok.isoformat()
                and ("drzavne stipendije" in naslov
                     or "drzavnih stipendija" in naslov)
                and "rome" not in naslov and "romsk" not in naslov)


def je_drzavna_stem(r):
    """Je li ovo drzavna stipendija za STEM podrucja.

    Drzavne su dvije i obje idu na vrh popisa — za obje se prijavljuju
    desetci tisuca ljudi iz cijele zemlje, pa im rok u Sibeniku nije
    konkurencija. Ali su DVIJE, s razlicitim iznosom, brojem i rokom.
    Zato stoji odvojeno od je_drzavna(): ondje se po toj oznaci i spajaju
    duplikati, pa bi zajednicka oznaka slila socio-ekonomsku i STEM u
    jednu karticu — a to su dva natjecaja i dvije prijave.
    """
    from scraper import bez_kvacica
    adrese = set()
    try:
        from stem import POVEZNICA as STEM_POZIV
        if STEM_POZIV:
            adrese.add(STEM_POZIV.rstrip("/"))
    except Exception:
        pass
    for k in ("url", "poveznica_natjecaj"):
        if (r.get(k) or "").strip().rstrip("/") in adrese:
            return True
    naslov = bez_kvacica(r.get("naslov_natjecaja") or "").lower()
    return bool(re.search(r"\bstem\b", naslov)
                and ("drzavne stipendije" in naslov
                     or "drzavnih stipendija" in naslov))


def ima_iznos(r):
    """Zna li se koliko stipendija nosi.

    Natjecaj bez iznosa nije manje vrijedan, ali je na popisu slabiji: covjek
    ga mora otvoriti da bi doznao isplati li mu se. Takvi idu ispod onih kod
    kojih brojka stoji na kartici."""
    for i in (r.get("iznosi") or []):
        if i.get("eur"):
            return True
    return bool((r.get("iznos") or "").strip())


# Natjecaj zna u istom popisu imati iznose za ljude koji nisu ucenici ni
# studenti. Slovacki nacionalni program daje 620 EUR studentu, 1.025,50 EUR
# doktorandu i do 1.470,00 EUR poslijedoktorandu — a 1.470 je zavrsilo u
# traci na vrhu kao "najveci iznos". Srednjoskolac koji to procita misli da
# negdje postoji stipendija od 1.470 eura za njega.
_NIJE_UCENIK = ("poslijedoktor", "postdoc", "profesor", "istraziv",
                "znanstven", "umjetnik", "umjetnic", "predava")


def za_ucenika_ili_studenta(oznaka):
    """Odnosi li se iznos na ucenika ili studenta.

    Oznaka koja spominje studenta ili ucenika prolazi i kad uz nju stoji
    jos nesto ("studenti poslijediplomskoga doktorskog studija") — doktorand
    jest student. Odbija se samo ono sto je ocito netko drugi."""
    o = bez_kvacica_lokalno(oznaka or "")
    if not o.strip():
        return True
    if "student" in o or "ucenik" in o or "ucenic" in o:
        return True
    return not any(k in o for k in _NIJE_UCENIK)


def bez_kvacica_lokalno(s):
    z = {"č": "c", "ć": "c", "ž": "z", "š": "s", "đ": "d"}
    return "".join(z.get(x, x) for x in str(s).lower())


def kartica(r, otvorena, podrucje, zupanija, vlastita=None):
    naziv = esc(naslov_kartice(r))
    # ako je scraper nasao izravnu poveznicu na natjecaj, koristi nju
    izravna = r.get("poveznica_natjecaj")
    url = izravna or r.get("url") or ""
    # Samo http(s): poveznica "javascript:..." s neke provaljene stranice ne
    # smije postati gumb na nasoj.
    url = esc(url) if str(url).lower().startswith(("http://", "https://")) else "#"
    tekst_veze = ("Otvori natječaj" if izravna and otvorena
                  else "Službena stranica")
    polja_iznosa = iznos_polja(r, otvorena, bool(izravna))
    rok = rok_brojkama(r)
    uvjeti = esc(datumi_u_brojke(r.get("uvjeti")))
    iso = iso_rok(r.get("status") or "")

    polja = ""
    # monospace ide na brojke, da se iznosi medusobno poravnaju; doslovne
    # recenice s izvora ostaju u obicnom pismu jer se u mono citaju tesko
    # Redak moze nositi i dodatni razred (npr. "skrati" za dugu recenicu),
    # pa se prima i trojka i cetvorka.
    for redak in polja_iznosa:
        oznaka, sadrzaj, mono = redak[0], redak[1], redak[2]
        dodatni = redak[3] if len(redak) > 3 else ""
        razredi = " ".join(x for x in ("iznos" if mono else "", dodatni) if x)
        polja += (f'<dt>{oznaka}</dt>'
                  f'<dd class="{razredi}">{sadrzaj}</dd>')
    if rok and otvorena:
        polja += f'<dt>Rok prijave</dt><dd>{rok}</dd>'
    if uvjeti:
        # kratka recenica stane u dva retka sama; duga se skrati i otvara klikom
        if len(uvjeti) > GRANICA_SKRACIVANJA:
            polja += ('<dt>Tko se prijavljuje</dt>'
                      f'<dd class="skrati"><span class="tekst">{uvjeti}</span>'
                      '<button type="button" class="vise" data-vise>više</button>'
                      '</dd>')
        else:
            polja += f'<dt>Tko se prijavljuje</dt><dd>{uvjeti}</dd>'
    polja = f'<dl class="polja">{polja}</dl>' if polja else ""

    upute = datumi_u_brojke(r.get("upute_za_prijavu")) or ""
    koraci = "".join(f"<li>{esc(k.strip())}</li>"
                     for k in upute.split("|") if k.strip())
    upute_html = (f'<details><summary>Kako se prijaviti</summary><ol>{koraci}</ol></details>'
                  if koraci and otvorena else "")

    if otvorena:
        znak = '<span class="status otv" data-znak>Otvoreno</span>'
        klasa = ("k otv prvo" if (je_drzavna(r) or je_drzavna_stem(r))
                 else "k otv")
    else:
        znak = '<span class="status zat">Zatvoreno</span>'
        klasa = "k"

    # Poveznica na vlastitu stranicu natjecaja. Kartica ostaje kratka, a tko
    # hoce cijele uvjete i upute ide na stranicu koja se moze i indeksirati.
    detalji = (f'<a class="detalji" href="{esc(vlastita)}">Detalji natječaja</a>'
               if vlastita else "")

    # najveci mjesecni iznos na kartici — traka na vrhu iz njih racuna "do X €"
    mjesecni = [i.get("eur") for i in (r.get("iznosi") or [])
                if i.get("razdoblje") == "mjesecno" and i.get("eur")
                and za_ucenika_ili_studenta(i.get("za"))]
    naj = f' data-eur="{int(max(mjesecni))}"' if mjesecni else ""

    return (f'<article class="{klasa}" data-podrucje="{esc(podrucje)}" '
            f'data-zupanija="{esc(zupanija)}" data-rok="{iso}"'
            f' data-za="{za_koga(r)}"{naj}>'
            f'<div class="zag"><h3>{naziv}</h3>{znak}</div>'
            f'<div class="izvor">{esc(podrucje)}</div>'
            f'{polja}{upute_html}'
            f'<div class="dno">'
            f'<a class="veza" href="{url}" target="_blank" rel="noopener">'
            f'{tekst_veze} &rarr;</a>{detalji}</div></article>')


def _kljuc_naslova(s):
    """'Stipendije za deficitarna zanimanja!' -> 'stipendije za deficitarna zanimanja'"""
    z = {"č": "c", "ć": "c", "ž": "z", "š": "s", "đ": "d"}
    s = "".join(z.get(x, x) for x in str(s).lower())
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s)).strip()


def _popunjenost(r):
    """Koliko je zapis bogat — kod duplikata zadrzavamo potpuniji."""
    n = sum(1 for k in ("iznos", "rok_tekst", "uvjeti", "upute_za_prijavu",
                        "poveznica_natjecaj") if r.get(k))
    # Isti natjecaj s dva izvora zna doci jednom s razdobljem isplate, a jednom
    # bez njega. "620 €" i "620 € mjesecno" nisu isti podatak, pa zapis koji zna
    # razdoblje vrijedi vise — inace pobijedi onaj koji je slucajno prvi.
    if any(i.get("razdoblje") for i in (r.get("iznosi") or [])):
        n += 1
    return n


# rijeci koje nista ne razlikuju — gotovo svaki natjecaj ih ima u naslovu
_OPCE = {"stipendija", "stipendije", "stipendijama", "stipendiranje",
         "natjecaj", "natjecaja", "javni", "poziv", "potpora", "potpore",
         "ucenik", "ucenici", "ucenike", "ucenicima", "student", "studenti",
         "studente", "studentima", "skolska", "skolsku", "godina", "godinu",
         "akademska", "akademsku", "dodjela", "dodjelu"}
_VEZNE = {"za", "u", "i", "na", "od", "do", "s", "sa", "te", "iz", "po", "koji"}


def _rijeci(s):
    return {w for w in _kljuc_naslova(s).split()
            if w not in _VEZNE and len(w) > 2}


def _isti_natjecaj(a, b, prag=0.5, bez=()):
    """Jesu li dva naslova isti natjecaj isprican drugim rijecima.

    Model istom natjecaju zna dati dva naslova — Chevening je dosao kao
    "studij u Britaniji" s jednog izvora i "studij u UK-u" s drugog. Doslovna
    usporedba to ne uhvati, pa se gleda koliko se rijeci preklapa.

    Uz preklapanje mora postojati barem jedna zajednicka rijec koja nesto
    znaci. Bez toga bi se dva razlicita natjecaja, oba nazvana tek
    "Stipendije za studente", stopila u jedan i jedan bi nestao sa stranice.

    "bez" su rijeci koje se izbacuju iz usporedbe — ime podrucja. Usporedba
    se radi unutar istog podrucja, pa "Rovinja-Rovigno" u oba naslova ne
    govori nista o tome je li rijec o istom natjecaju, a napuni preklapanje:
    tri rovinjska natjecaja s istim rokom tako su se stopila u jedan."""
    A, B = _rijeci(a) - set(bez), _rijeci(b) - set(bez)
    if not A or not B:
        return False
    zajednicke = A & B
    if not (zajednicke - _OPCE):
        return False
    return len(zajednicke) / len(A | B) >= prag



def _adrese(r):
    """Sve adrese pod kojima se zapis moze pojaviti."""
    out = set()
    for k in ("url", "poveznica_natjecaj", "_izvor_url"):
        v = (r.get(k) or "").strip().rstrip("/")
        if v:
            out.add(v.lower())
    return out


def _ista_adresa(a, b):
    """Jesu li dva zapisa isti natjecaj zato sto vode na isto mjesto.

    Tri slucaja, sva tri videna uzivo:
      - ista "url" (isti natjecaj doslo i rukom i procitano),
      - "url" jednog je "poveznica_natjecaj" drugog (Krk: rucni upis vodi na
        natjecaj, procitani na rubriku koja na njega pokazuje),
      - "url" jednog je "_izvor_url" drugog (MORH: rubrika i natjecaj s nje).

    Namjerno se NE gleda poklapanje dvaju "_izvor_url": dva natjecaja s iste
    rubrike dijele roditelja, a razliciti su — to je upravo ono sto smo
    htjeli prikazati odvojeno."""
    ua = (a.get("url") or "").strip().rstrip("/").lower()
    ub = (b.get("url") or "").strip().rstrip("/").lower()
    # Dva zapisa s istog izvora koji vode na DVA razlicita teksta natjecaja
    # nisu isti natjecaj: Sisacko-moslavacka je 7.12.2026. na istoj rubrici
    # objavila natjecaj za studente i za ucenike, s istim rokom, a "ista url"
    # ih je slila u jedan pa ucenicki nije bio ni na stranici ni u mailu.
    import html as _h
    pa = _h.unescape((a.get("poveznica_natjecaj") or "")).strip().rstrip("/").lower()
    pb = _h.unescape((b.get("poveznica_natjecaj") or "")).strip().rstrip("/").lower()
    # Samo za stranice koje sve natjecaje drze na istoj adresi i razlikuju ih
    # po ?id=... (Joomla: /natj/javni?view=article&id=12340). Razlicite
    # putanje ovdje ne odlucuju — takve parove i dalje sudi ostatak funkcije.
    from urllib.parse import urlsplit
    if pa and pb and pa != pb:
        sa, sb = urlsplit(pa), urlsplit(pb)
        if (sa.netloc, sa.path) == (sb.netloc, sb.path) and sa.query != sb.query:
            return False
    if ua and ua == ub:
        return True
    return bool((ua and ua in _adrese(b)) or (ub and ub in _adrese(a)))



def _bolji(novi, stari):
    """Koji od dva zapisa o istom natjecaju zadrzati.

    Prvo bogatstvo zapisa. Kod izjednacenja prednost ima rucni upis: on
    postoji zato sto je netko otvorio natjecaj i prepisao ga, a procitani
    zna promasiti — kod stipendija Ministarstva obrane model je iz recenice
    "od 300,00 do 700,00 eura" izvukao samo donju brojku, pa je kartica
    podcjenjivala stipendiju za 400 eura.

    Ako je procitani zapis stvarno bogatiji, on pobjeduje i dalje. Grad Krk
    je takav slucaj — procitani je donio i upute za prijavu kojih u rucnom
    upisu nije bilo."""
    a, b = _popunjenost(novi), _popunjenost(stari)
    if a != b:
        return a > b
    return bool(novi.get("_rucni")) and not stari.get("_rucni")


# Portali koji prenose tude natjecaje. Nisu losi izvori — cesto prvi jave
# da je natjecaj otvoren — ali objavu pisu svojim rijecima i pod svojim
# mjestom, pa isti natjecaj zavrsi na stranici dvaput: jednom kao
# zupanijski sa sluzbenog izvora, jednom kao gradski s portala.
# Info centar za mlade Osijek tako je napravio drugu karticu za natjecaj
# Osjecko-baranjske zupanije, s podrucjem "Osijek".
#
# Zapis s ovog popisa se izbacuje SAMO kad za isti rok u istoj zupaniji
# postoji zapis s drugog izvora. Vlastiti natjecaj portala time ostaje.
PRENOSITELJI = {"icm-osijek.info", "icm-vukovar.info", "tvz.hr"}


def je_prenositelj(url):
    return domena_izvora(url) in PRENOSITELJI


# Objave koje nisu stipendija, a citaju se s rubrike na kojoj stipendije jesu.
# Jednokratna pomoc nije stipendija: ne isplacuje se mjesecno, ne vezuje se uz
# uspjeh i cesto ju trazi roditelj, a ne ucenik. Na popisu stipendija zavarava.
#
# Pise se kao (podrucje, dio naslova). Dio naslova se trazi bez kvacica i bez
# obzira na velika slova, pa preziv i promjenu u "Jednokratne financijske
# potpore ucenicima".
def nije_stipendija(r, podrucje):
    """Pravilo je u zajednicko.py jer mora vrijediti i za stranicu i za mail."""
    from zajednicko import nije_stipendija as _pravilo
    return _pravilo(r.get("naslov_natjecaja") or r.get("naziv") or "", podrucje)


def izbaci_nestipendije(parovi):
    """(preostali, izbaceni) — makni objave s popisa NISU_STIPENDIJE."""
    ostaje, van = [], []
    for par in parovi:
        (van if nije_stipendija(par[0], par[1]) else ostaje).append(par)
    return ostaje, van


def izbaci_prenositelje(parovi):
    """(preostali, izbaceni) — makni prenesene objave tudih natjecaja.

    Podrucje prenositelja ne znaci nista. ICM Vukovar je prenio drzavnu
    stipendiju, a kako mu je podrucje Vukovar, a sluzbenom zapisu "Cijela
    Hrvatska", usporedba po podrucju ih nije prepoznala kao isti natjecaj —
    pa je drzavna stipendija stajala na stranici kao vukovarska i takva bi
    otisla u mail ljudima u Vukovarsko-srijemskoj.

    Zato se gleda samo rok i naslov: portal koji prenosi tude natjecaje ne
    raspisuje vlastite, pa ako postoji sluzbeni zapis s istim rokom i istim
    natjecajem u naslovu, prenesena objava je ista stvar bez obzira odakle
    je prenesena."""
    sluzbeni = [(iso_rok(r.get("status") or ""),
                 r.get("naslov_natjecaja") or r.get("naziv") or "")
                for r, pod, zup in parovi
                if not je_prenositelj(r.get("url"))]
    ostaje, van = [], []
    for par in parovi:
        r, pod, zup = par
        rok = iso_rok(r.get("status") or "")
        naslov = r.get("naslov_natjecaja") or r.get("naziv") or ""
        dvojnik = rok and naslov and any(
            rok == rok2 and _isti_natjecaj(naslov, n2)
            for rok2, n2 in sluzbeni)
        if je_prenositelj(r.get("url")) and dvojnik:
            van.append(par)
        else:
            ostaje.append(par)
    return ostaje, van


def _oznaka_adrese(r):
    """Najduzi dio adrese natjecaja koji opisuje natjecaj rijecima, npr.
    "natjecaj-za-stipendije-slovacke-republike-u-akademskoj-godini-2027-2028".

    MZO i AMPEU objave isti natjecaj na svojim stranicama pod razlicitim
    naslovima, ali adresu skrate iz istog sluzbenog naslova. Kratki dijelovi
    ("natjecaji", "8279") nista ne govore, pa se gleda samo dug opis."""
    v = (r.get("poveznica_natjecaj") or r.get("url") or "").split("?")[0]
    dijelovi = [d for d in v.rstrip("/").split("/")[3:] if d.count("-") >= 4 and len(d) >= 30]
    return max(dijelovi, key=len).lower() if dijelovi else ""


def spoji_duplikate(otvorene):
    """Isti natjecaj zna doci preko dva izvora (Chevening i s MZO-a i s
    AMPEU-a) pa se na stranici pojavi dvaput.

    Spaja se samo unutar istog podrucja — inace bi se "Stipendije za
    deficitarna zanimanja" iz dva razlicita grada krivo slile u jednu, a to su
    dvije stipendije i dva novca. Uz to mora vrijediti jedno od dvoga:
      - naslovi su isti, a rokovi si ne proturjece, ili
      - rok je isti, a naslovi govore o istome drugim rijecima.
    Isti naslov uz razlicit rok najcesce znaci dva kruga istog programa, a njih
    ne treba skrivati."""
    ishod = []
    for par in otvorene:
        r, p, _ = par
        naslov = r.get("naslov_natjecaja")
        if not naslov:                       # bez naslova nema pouzdane usporedbe
            ishod.append(par)
            continue
        rok = iso_rok(r.get("status") or "")
        for i, (r2, p2, _) in enumerate(ishod):
            n2 = r2.get("naslov_natjecaja")
            if not n2 or _kljuc_naslova(p) != _kljuc_naslova(p2):
                continue
            rok2 = iso_rok(r2.get("status") or "")
            isti_rok = bool(rok) and rok == rok2
            doslovno = (_kljuc_naslova(naslov) == _kljuc_naslova(n2)
                        and (isti_rok or not rok or not rok2))
            # Ista adresa znaci isti natjecaj, bez obzira kako se zove.
            # Ovo ide prije svih ostalih provjera jer je jedino sigurno.
            if _ista_adresa(r, r2) or (je_drzavna(r) and je_drzavna(r2)):
                if _bolji(r, r2):
                    ishod[i] = par
                break

            # Dva rucna upisa se inace ne spajaju: spajanje postoji zato sto
            # isti natjecaj dode preko dva razlicita izvora, a rucne upise je
            # covjek napisao jedan po jedan i svaki je drugi natjecaj.
            if r.get("_rucni") and r2.get("_rucni"):
                continue
            # Dva zapisa koja vode na DVA razlicita teksta natjecaja su
            # dva natjecaja, makar im se naslovi preklapali i rok bio isti.
            # Grad Dubrovnik je istoga dana raspisao tri stipendije s istim
            # rokom — "nadarenim studentima", "studentima s invaliditetom" i
            # "djeci stradalnika" — i usporedba naslova ih je slila u jednu,
            # jer dijele rijeci "stipendije", "studentima" i godinu.
            #
            # To vrijedi samo kad su oba zapisa s ISTOG izvora. Kad su s
            # razlicitih, dvije adrese ne znace dva natjecaja nego dva mjesta
            # koja objavljuju isti: stipendije Zagrebacke zupanije prenijeli
            # su Jastrebarsko, Velika Gorica i Vrbovec, svaki na svojoj
            # stranici, pa je ista zupanijska stipendija stajala na stranici
            # tri puta — isti iznosi, isti rok.
            v1 = (r.get("poveznica_natjecaj") or "").strip().rstrip("/")
            v2 = (r2.get("poveznica_natjecaj") or "").strip().rstrip("/")
            if (v1 and v2 and v1 != v2
                    and domena_izvora(r.get("url")) == domena_izvora(r2.get("url"))):
                continue
            # Isti rok i isti dugi opis u adresi na dvije razlicite stranice:
            # MZO i AMPEU su 1/2027 objavili slovacke stipendije kao
            # "Stipendije Slovacke Republike za studij" i "Stipendije Vlade
            # Slovacke Republike 2027./2028." — preklapanje rijeci je 3/7, pa
            # usporedba naslova nije prepoznala isti natjecaj.
            ista_oznaka = isti_rok and bool(_oznaka_adrese(r)) and \
                _oznaka_adrese(r) == _oznaka_adrese(r2)
            if doslovno or ista_oznaka or (isti_rok and _isti_natjecaj(naslov, n2,
                                                        bez=_rijeci(p))):
                if _popunjenost(r) > _popunjenost(r2):
                    ishod[i] = par           # zadrzi potpuniji zapis
                break
        else:
            ishod.append(par)
    return ishod


# hrvatski abecedni red: ... S, Š, T, U, V, Z, Ž
_ABC = "aábcčćdđefghijklmnoprsštuvzž"
_RANG = {z: i for i, z in enumerate(_ABC)}


def hr_kljuc(s):
    """Sortiranje po hrvatskoj abecedi umjesto po kodovima znakova."""
    out = []
    for z in s.lower():
        out.append(_RANG.get(z, 99 + ord(z) % 50))
    return out


def legenda_html():
    stavke = [("grad", "Grad ili općina"), ("zup", "Županija"),
              ("sve", "Sveučilište"), ("zak", "Zaklada"),
              ("tvr", "Tvrtka"), ("drz", "Država"), ("med", "Međunarodno")]
    return ('<div class="legenda">'
            + "".join(f'<span><i class="tocka {k}"></i>{t}</span>'
                      for k, t in stavke) + '</div>')


def redak(r, podrucje, zupanija):
    """Zatvoreni izvor: jedan zbijen redak umjesto pune kartice."""
    kat = r.get("kategorija") or ""
    boja = BOJE.get(kat, "drz")
    return (f'<a class="rd k" href="{esc(r.get("url"))}" target="_blank" '
            f'rel="noopener" data-podrucje="{esc(podrucje)}" '
            f'data-zupanija="{esc(zupanija)}">'
            f'<span class="tocka {boja}" title="{esc(kat)}"></span>'
            f'<span class="rd-naziv">{esc(r.get("naziv"))}</span>'
            f'<span class="rd-pod">{esc(podrucje)}</span>'
            f'<span class="rd-str">&rarr;</span></a>')


def izbornik(podrucja):
    """Padajuci izbornik zupanija. Podrucje koje ne pripada nijednoj zupaniji
    (Grad Zagreb) stoji samo, s jasnom oznakom da je grad."""
    # kratko, jer uz njega na mobitelu stoje i tipke "Učenik / Student"
    opcije = '<option value="">Cijela Hrvatska</option>'
    for p in sorted(podrucja, key=hr_kljuc):
        # "Grad Zagreb" u sources.json vec nosi rijec Grad; bez ove
        # provjere u izborniku je pisalo "Grad Grad Zagreb".
        naziv = p if ("županija" in p or p.startswith("Grad ")) \
            else f"Grad {p}"
        opcije += f'<option value="{esc(p)}">{esc(naziv)}</option>'
    return opcije


# --- rokovi se racunaju u pregledniku, a ne pri gradnji stranice ---
# Stranica se gradi dvaput tjedno, a rok moze isteci bilo kojeg dana. Zato
# svaki posjetitelj iznova racuna dane iz data-rok: istekli natjecaji nestaju
# iz "Otvoreno za prijave" i prije nego skripta idući put prođe kroz izvore.
# Ovaj blok ide na naslovnicu I na stranice zupanija.
JS_ROKOVI = """
(function(){
  // 1 dan / 2-4 dana / 5+ dana; pazi na 11-14 i na 21, 31...
  function oblik(n,jd,gjd,gmn){
    var z=Math.abs(n)%10, d=Math.abs(n)%100;
    if(d>=11&&d<=14) return gmn;
    if(z===1) return jd;
    if(z>=2&&z<=4) return gjd;
    return gmn;
  }

  // Cijeli dani do roka po lokalnom kalendaru:
  //   n > 0  jos ima dana,  n === 0  danas je zadnji dan,  n < 0  rok je prosao.
  // Usporeduju se ponoci, pa doba dana i ljetno/zimsko vrijeme ne pomicu racun.
  function dana(iso){
    if(!iso) return null;
    var d=/^(\\d{4})-(\\d{2})-(\\d{2})$/.exec(iso);
    if(!d) return null;
    var rok=new Date(+d[1], +d[2]-1, +d[3]);
    var s=new Date(), danas=new Date(s.getFullYear(), s.getMonth(), s.getDate());
    return Math.round((rok-danas)/86400000);
  }

  var istekle=0, najblizi=null, najveci=0;
  document.querySelectorAll(".k.otv[data-rok]").forEach(function(k){
    var n=dana(k.getAttribute("data-rok"));
    if(n===null) return;
    if(n>=0){
      if(najblizi===null||n<najblizi) najblizi=n;
      var e=parseInt(k.getAttribute("data-eur")||"0",10);
      if(e>najveci) najveci=e;
    }
    if(n<0){                       // rok je prosao — van iz otvorenih
      k.classList.add("isteklo");
      k.style.display="none";
      istekle++;
      return;
    }
    var z=k.querySelector("[data-znak]");
    if(!z) return;
    // tri stupnja: crveno kad gori, zuto kad se blizi, zeleno dok ima vremena
    //
    // Prva dva dana nose dan umjesto broja. "Zadnji dan" i "Još 1 dan" su
    // stajali jedan ispod drugoga i nije se vidjelo koji je hitniji, a "još
    // 1 dan" se k tome cita dvojako: je li to danas do ponoci ili sutra?
    // "Danas" i "sutra" nemaju to pitanje.
    if(n===0){ z.className="status hitno"; z.textContent="Ističe danas"; }
    else if(n===1){ z.className="status hitno"; z.textContent="Ističe sutra"; }
    else if(n<=3){ z.className="status hitno";
      z.textContent="Još "+n+" "+oblik(n,"dan","dana","dana"); }
    else if(n<=14){ z.className="status uskoro";
      z.textContent="Još "+n+" "+oblik(n,"dan","dana","dana"); }
    else if(n<=30){ z.textContent="Još "+n+" "+oblik(n,"dan","dana","dana"); }
  });

  // Traka na vrhu: brojke se racunaju ovdje, a ne pri gradnji stranice.
  // Stranica se gradi dvaput tjedno, pa bi "jos 3 dana" drugi dan bilo netocno.
  // Brojke i traka na vrhu moraju pratiti ono sto je NA EKRANU, a ne sve sto
  // postoji. Kad se odabere "Ucenik" ili zupanija, dio kartica se sakrije, pa
  // bi stari broj tvrdio da je otvoreno deset natjecaja dok se vidi troje.
  // Zato racun stoji u funkciji koju filter poziva nakon svake promjene.
  function osvjeziBrojke(){
    var otvB=0, zatB=0, blizi=null, maks=0;
    document.querySelectorAll(".k:not(.isteklo):not(.skriveno)").forEach(function(k){
      if(k.classList.contains("otv")){
        otvB++;
        var n=dana(k.getAttribute("data-rok"));
        if(n!==null && n>=0 && (blizi===null || n<blizi)) blizi=n;
        var e=parseInt(k.getAttribute("data-eur")||"0",10);
        if(e>maks) maks=e;
      } else { zatB++; }
    });
    document.querySelectorAll("[data-broj-otv]").forEach(function(b){
      b.textContent = otvB+" "+oblik(otvB,"natječaj","natječaja","natječaja");
    });
    document.querySelectorAll("[data-broj-otv-n]").forEach(function(b){
      b.textContent = otvB;
    });
    document.querySelectorAll("[data-broj-zat]").forEach(function(b){
      b.textContent = zatB+" "+oblik(zatB,"izvor","izvora","izvora");
    });
    document.querySelectorAll("[data-broj-zat-n]").forEach(function(b){
      b.textContent = zatB;
    });
    var bNaj=document.querySelector("[data-najblizi]");
    if(bNaj){
      bNaj.textContent = blizi===null ? "\\u2014"
        : (blizi===0 ? "danas" : blizi+" "+oblik(blizi,"dan","dana","dana"));
      bNaj.className = (blizi!==null && blizi<=3) ? "hitno" : "";
    }
    var bEur=document.querySelector("[data-najveci]");
    if(bEur) bEur.textContent = maks>0 ? maks+" \\u20AC/mj." : "\\u2014";
  }
  window.__osvjeziBrojke = osvjeziBrojke;
  osvjeziBrojke();

  if(!istekle) return;

  var ziv=document.querySelectorAll(".k.otv:not(.isteklo)").length;
  if(ziv>0) return;

  var sek=document.getElementById("sek-otv");
  if(sek) sek.style.display="none";
  var prazno=document.getElementById("nema-otvorenih");
  if(prazno) prazno.style.display="";
  var sazetak=document.getElementById("sazetak-zup");
  if(sazetak && sazetak.getAttribute("data-nema"))
    sazetak.textContent=sazetak.getAttribute("data-nema");
})();

// "vise / manje" na skracenoj recenici o uvjetima. Gumb se pokazuje tek kad
// je JS ziv, jer bez njega nema sto otvoriti.
(function(){
  document.documentElement.className += " js";
  document.addEventListener("click", function(e){
    var b = e.target.closest ? e.target.closest("[data-vise]") : null;
    if(!b) return;
    var dd = b.parentNode;
    b.textContent = dd.classList.toggle("skrati") ? "više" : "manje";
  });
})();
"""


JS = """
(function(){
  var SVI="Cijela Hrvatska";

  // 1 dan / 2-4 dana / 5+ dana; pazi na 11-14 i na 21, 31...
  function oblik(n,jd,gjd,gmn){
    var z=Math.abs(n)%10, d=Math.abs(n)%100;
    if(d>=11&&d<=14) return gmn;
    if(z===1) return jd;
    if(z>=2&&z<=4) return gjd;
    return gmn;
  }

  var izbor=document.getElementById("zupanija");
  if(!izbor) return;
  var kartice=document.querySelectorAll(".k");
  var cipovi=document.querySelectorAll("[data-za-f]");
  var zaOdabir="";

  function osvjezi(){
    var z=izbor.value;
    kartice.forEach(function(k){
      var p=k.getAttribute("data-podrucje"),
          zk=k.getAttribute("data-zupanija")||"";
      // bez odabira sve; inace: drzavne uvijek + sve iz odabrane zupanije
      var ok = !z || p===SVI || zk===z || p===z;
      if(ok && zaOdabir){
        var dz=k.getAttribute("data-za")||"oba";
        ok = dz==="oba" || dz===zaOdabir;
      }
      k.classList.toggle("skriveno",!ok);
      // Odabrana je zupanija: natjecaji za cijelu Hrvatsku padaju ispod
      // lokalnih. Tko trazi stipendiju u svom gradu prvo hoce vidjeti
      // nju, a drzavnu vec zna. Bez odabira je obrnuto i razred se mice.
      k.classList.toggle("drzavna", !!z && p===SVI);
    });
    document.querySelectorAll(".grupa").forEach(function(g){
      var ima=g.querySelectorAll(".k:not(.skriveno):not(.isteklo)").length>0;
      var por=g.querySelector(".nema-rez");
      if(por)por.classList.toggle("vidljivo",!ima);
    });
    if(window.__osvjeziBrojke) window.__osvjeziBrojke();
    sklopiDrzavne(!!z);
    medje(!!z);
  }

  // Crta "Otvoreno svima u Hrvatskoj" dijeli lokalne natjecaje od drzavnih.
  // Ima smisla samo ako je s obje strane nesto vidljivo — inace bi stajao
  // naslov iznad praznine ili iznad cijelog popisa.
  function medje(aktivno){
    var vid=":not(.skriveno):not(.isteklo):not(.sklopljena)";
    document.querySelectorAll(".grupa:not(.zatvoreni-omot) .medja")
      .forEach(function(m){
        var g=m.parentNode;
        m.classList.toggle("vidljiva", aktivno
          && g.querySelectorAll(".k.drzavna"+vid).length>0
          && g.querySelectorAll(".k"+vid+":not(.drzavna)").length>0);
      });
  }

  // Kad je odabrana zupanija, ZATVORENE drzavne se skupe iza gumba.
  // Otvorene ostaju vidljive uvijek: ako se mozes prijaviti danas,
  // nebitno je je li stipendija lokalna ili drzavna.
  var prekidac=document.getElementById("prekidac");
  var razmotano=__RAZMOTANO__;

  function sklopiDrzavne(aktivno){
    if(!prekidac) return;
    var omot=prekidac.parentNode;
    var drz=omot.querySelectorAll(".k.drzavna:not(.skriveno):not(.isteklo)");
    if(!aktivno || drz.length===0){
      prekidac.classList.remove("vidljiv");
      omot.querySelectorAll(".k.drzavna").forEach(function(k){
        k.classList.remove("sklopljena");
      });
      razmotano=false;
      return;
    }
    prekidac.classList.add("vidljiv");
    drz.forEach(function(k){ k.classList.toggle("sklopljena", !razmotano); });
    prekidac.textContent = razmotano
      ? "Sakrij dr\u017eavne izvore"
      : "Prika\u017ei jo\u0161 " + drz.length + " " +
        oblik(drz.length,"dr\u017eavni izvor","dr\u017eavna izvora","dr\u017eavnih izvora") +
        " koji vrijede za sve";
  }

  if(prekidac){
    prekidac.addEventListener("click", function(){
      razmotano=!razmotano;
      sklopiDrzavne(true);
      medje(true);
    });
  }
  izbor.addEventListener("change",osvjezi);
  cipovi.forEach(function(c){
    c.addEventListener("click",function(){
      zaOdabir=c.getAttribute("data-za-f")||"";
      cipovi.forEach(function(d){ d.classList.toggle("odabran", d===c); });
      osvjezi();
    });
  });
  osvjezi();
})();
"""



# --- WhatsApp kanal ---
# Klik iz WhatsApp grupe je jednokratan: tko danas ne nade nista za sebe, ne
# vraca se. Poziv stoji odmah ispod otvorenih natjecaja, jer je to trenutak
# kad covjek vidi da za njega jos nema nista — i kad mu obavijest najvise treba.


def __obavijesti_skocni():
    """Skocni prozor s prijavom. Prazno dok servis nije spojen."""
    import obavijesti
    return obavijesti.skocni()


def __obavijesti_poziv(put=""):
    """Blok s prijavom na mail obavijesti. Prazno dok servis nije spojen."""
    import obavijesti
    return obavijesti.poziv(put)


def __obavijesti_poziv_kraj(put=""):
    """Prijava na mail ispod popisa natjecaja. Ondje covjek vidi da za njega
    trenutno nema nicega, pa je to pravo mjesto za "javimo ti kad izade".
    Dosad je ispod popisa stajao samo WhatsApp (12/2026)."""
    import obavijesti
    return obavijesti.poziv(
        put, naslov="Nisi našao ništa za sebe?",
        opis="Natječaji izlaze kroz cijelu godinu, a najviše ujesen. Ostavi "
             "mail i odaberi županiju: javimo ti čim se otvori natječaj koji "
             "te se tiče. Ne šaljemo ništa drugo.", mjesto="dolje")


def poziv_kanal():
    """Blok s pozivom na kanal. Nosi vlastiti stil jer ide i na stranice
    zupanija, koje imaju drugi CSS. Plava, a ne zelena: zelena na stranici
    znaci samo "natjecaj je otvoren"."""
    return f"""<style>
.kanal{{margin:1.6rem 0 .4rem;border:1.5px solid var(--tinta);background:var(--karta);
  padding:1.1rem 1.15rem;display:flex;align-items:center;gap:1rem;flex-wrap:wrap}}
.kanal-txt{{flex:1;min-width:15rem}}
.kanal-txt b{{display:block;font-family:"PublicSans",sans-serif;font-weight:700;
  font-size:1.08rem;letter-spacing:-.012em;color:var(--tinta);margin-bottom:.2rem}}
.kanal-txt span{{font-size:.88rem;color:var(--tinta-2)}}
.kanal-gumb{{display:inline-block;background:var(--plava);color:#fff;
  text-decoration:none;font-weight:600;font-size:.92rem;padding:.72rem 1.1rem;
  white-space:nowrap}}
.kanal-gumb:hover{{filter:brightness(1.12)}}
@media(max-width:600px){{.kanal-gumb{{width:100%;text-align:center}}}}
</style>
<aside class="kanal">
  <div class="kanal-txt">
    <b>Ne propusti novi natječaj</b>
    <span>Rokovi su često samo 15 dana. Javimo ti na WhatsAppu čim se neki otvori.
      Rokove koji ističu objavljujemo i na <a href="{INSTAGRAM}" target="_blank" rel="noopener">Instagramu</a>.</span>
  </div>
  <a class="kanal-gumb" href="{WA_KANAL}" target="_blank" rel="noopener">Prati na WhatsAppu &rarr;</a>
</aside>"""


def main():
    if not os.path.exists(ULAZ):
        print("GRESKA: nema %s" % ULAZ)
        return

    d = json.load(open(ULAZ, encoding="utf-8"))
    from zajednicko import godisnje_u_mjesecno
    for _r in (d if isinstance(d, list) else []):
        if isinstance(_r, dict) and _r.get("iznosi"):
            _r["iznosi"] = godisnje_u_mjesecno(_r["iznosi"])
    # Cirilicna slova odmah van, prije ijedne usporedbe. Ne samo iz naslova:
    # Makarska je dosla s "upisан u program deficitarnog zanimanja" u
    # uvjetima, a uvjeti idu i na karticu i u mail. Oku je to obicna rijec,
    # trazilici i citacu ekrana nije.
    for r in d:
        for k in ("naslov_natjecaja", "naziv", "uvjeti", "upute_za_prijavu",
                  "napomena", "iznos", "rok_tekst"):
            if r.get(k):
                r[k] = bez_cirilice(r[k])
    pod_map, zup_map, _, usko_map = ucitaj_izvore()
    # Adrese pracenih stranica, zapamcene PRIJE nego se u pod_map dopisu rucni
    # upisi — inace bi se rucni natjecaji brojali kao novi izvori.
    adrese_izvora = set(pod_map)

    # Natjecaji koje smo upisali rukom jer ih scraper ne moze procitati
    # (server blokira, robots.txt zabranjuje, natjecaj je skenirani PDF).
    # Prolaze isti racun statusa i istu provjeru iznosa kao i procitani.
    from scraper import compute_status, sredi_iznose
    import rucni
    rucni_zapisi, rucna_podrucja = rucni.ucitaj(compute_status, sredi_iznose)
    for u, (p, z) in rucna_podrucja.items():
        pod_map.setdefault(u, p)
        zup_map.setdefault(u, z)
    d = d + rucni_zapisi

    otvorene, zatvorene = [], []
    for r in d:
        s = r.get("status") or ""
        k = (r.get("url") or "").rstrip("/")
        # Rubrika s vise natjecaja daje zapise na adresama samih natjecaja.
        # Takva adresa nije u sources.json, pa se podrucje trazi po adresi
        # rubrike s koje je zapis dosao — inace bi natjecaj Grada Krka
        # zavrsio pod "Cijela Hrvatska".
        if k not in pod_map and r.get("_izvor_url"):
            k = r["_izvor_url"].rstrip("/")
        par = (r, pod_map.get(k, SVI), zup_map.get(k, ""))
        # opisna stranica nije natjecaj; izvor ostaje na popisu pracenih
        if opisna_stranica(r) or je_naslov_izvora(r):
            zatvorene.append(par)
        elif s.startswith("OTVORENO"):
            # Status stize iz zadnje provjere, a stranica se gradi i izmedu
            # provjera (workflow "Samo stranica"). Natjecaj kojem je rok
            # istekao jucer bio bi i dalje "otvoren" u brojkama, opisu i
            # mailu: 4.11. je naslovnica brojala 39 otvorenih, a 7 ih je
            # preglednik vec skrivao, pa je stvarno bilo 32.
            rok = iso_rok(s)
            if rok and rok < datetime.now().date().isoformat():
                zatvorene.append(par)
            else:
                otvorene.append(par)
        elif s.startswith("ROK ISTEKAO") or s.startswith("NEMA AKTIVNOG"):
            zatvorene.append(par)

    # Izvor kojemu je natjecaj upisan rukom ne smije istovremeno stajati u
    # popisu zatvorenih. Grad Krk bi inace imao dva reda: "stipendije — rok
    # 31.10." gore i "natjecaji — nema aktivnog natjecaja" dolje. Rucni upis
    # postoji bas zato sto se ta stranica ne da procitati, pa je njezino
    # "nema aktivnog natjecaja" pogresno, a ne dodatna informacija.
    rucno_pokriveno = {domena_izvora(r.get("url"))
                       for r in rucni_zapisi
                       if (r.get("status") or "").startswith("OTVORENO")} - {""}
    zatvorene = [t_ for t_ in zatvorene
                 if domena_izvora(t_[0].get("url")) not in rucno_pokriveno]

    # Spaja se i jedno i drugo. Prije se spajalo samo otvorene, pa je u
    # popisu "trenutno bez otvorenog natjecaja" Novi Vinodolski stajao tri
    # puta, a Sibenik dva — tri identicna retka, jer kartica sa starim rokom
    # ionako pokazuje ime izvora umjesto naslova natjecaja.
    # Zupanijski natjecaj koji je objavio grad vrati zupaniji prije spajanja
    # duplikata — inace se tri gradska zapisa ne mogu prepoznati kao jedan.
    otvorene, vraceni = zupanijski_umjesto_grada(otvorene)
    for naslov, pod, zup in vraceni:
        print(f"  Županijski natječaj objavio grad, vraćeno županiji: "
              f"{naslov[:46]} ({pod} -> {zup})")

    otvorene, nisu = izbaci_nestipendije(otvorene)
    zatvorene, nisu2 = izbaci_nestipendije(zatvorene)
    for r, pod, _ in nisu + nisu2:
        print(f"  Nije stipendija, izbaceno: "
              f"{(r.get('naslov_natjecaja') or r.get('naziv') or '')[:50]} ({pod})")

    otvorene, preneseni = izbaci_prenositelje(otvorene)
    for r, pod, _ in preneseni:
        print(f"  Prenesena objava tudeg natjecaja, izbaceno: "
              f"{(r.get('naslov_natjecaja') or r.get('naziv') or '')[:50]} ({pod})")

    otvorene = spoji_duplikate(otvorene)
    zatvorene = spoji_duplikate(zatvorene)

    # najhitniji prvi, ali drzavna stipendija ispred svih dok je otvorena
    # Redoslijed: drzavna uvijek prva, pa natjecaji s poznatim iznosom, pa
    # oni bez njega. Unutar svake skupine po hitnosti roka.
    otvorene.sort(key=lambda t: (0 if (je_drzavna(t[0])
                                      or je_drzavna_stem(t[0])) else 1,
                                 0 if ima_iznos(t[0]) else 1,
                                 iso_rok(t[0].get("status") or "") or "9999",
                                 t[0].get("naziv") or ""))
    zatvorene.sort(key=lambda t: t[0].get("naziv") or "")

    # popis za izbornik: zupanije + podrucja koja ne pripadaju nijednoj (npr. Grad Zagreb)
    podrucja = set()
    for _, p, z in otvorene + zatvorene:
        if p == SVI:
            continue
        podrucja.add(z if z else p)

    vrijeme = datetime.now().strftime("%d.%m.%Y.")
    ukupno = len(otvorene) + len(zatvorene)   # koliko ih je na stranici
    # Koliko izvora uopce pratimo — taj broj ide u podnozje i u vodic. Nije isto
    # sto i broj prikazanih: izvor kojemu citanje ovaj put nije uspjelo i dalje
    # pratimo, samo o njemu nemamo sto reci. Odbiti ga od ukupnog broja znacilo
    # bi tvrditi da ga ne pratimo.
    #
    # Broje se pracene stranice iz sources.json, a ne zapisi. Rucni upis iz
    # rucni.json nosi adresu samog natjecaja, pa bi kao zapis izgledao kao
    # jedanaesti izvor — dva natjecaja Opatije digla bi broj za dva, a oba su
    # s izvora koji se i tako prati. Rucni upis se broji samo ako je s domene
    # koje u sources.json nema.
    izvori_domene = {domena_izvora(k) for k in adrese_izvora} - {""}
    rucne_domene = {domena_izvora(r.get("url")) for r in rucni_zapisi} - {""}
    izvora_ukupno = len(adrese_izvora) + len(rucne_domene - izvori_domene)

    # --- stranica po natjecaju + arhiv ---
    # Svaki otvoren natjecaj dobiva vlastitu stranicu i ostaje zapisan kad mu
    # rok prode. Bez arhiva bi iznos i rok nestali cim se gradska stranica vrati
    # na obicnu, pa bi osam mjeseci u godini stranica imala sto reci samo o
    # onome sto je bas tad otvoreno.
    from natjecaji import (ucitaj_arhiv, spremi_arhiv, azuriraj,
                           dopuni_rezultate,
                           slug_natjecaja, stranica as stranica_natjecaja)
    from stranice import slug as _slug_zup
    arhiv = ucitaj_arhiv()
    # Godisnji iznos s brojem mjeseci -> mjesecni; arhiv se sprema, pa ga
    # tako vide i mail (novosti.py) i Instagram.
    for _z in arhiv.values():
        if _z.get("iznosi"):
            _z["iznosi"] = godisnje_u_mjesecno(_z["iznosi"])
    # Opisne stranice ministarstva ne ulaze u arhiv. Takav zapis nije
    # natjecaj nego stranica koja opisuje postupak, a rok koji se s nje
    # procita je rok MINISTRU da poziv raspise — ne rok za prijavu. Jednom
    # u arhivu, dobio bi vlastitu stranicu s tim datumom i otisao u sitemap:
    # stipendije.hr bi tvrdio da je rok za STEM 25.10., a stvarni je 11.11.
    novih_natjecaja = azuriraj(
        arhiv, [t for t in otvorene if not opisna_stranica(t[0])])
    # Rezultati (rang-liste) za zatvorene natjecaje ove skolske godine.
    rez = dopuni_rezultate(arhiv, [t[0] for t in otvorene + zatvorene])
    if rez:
        print(f"  rezultati dopisani: {rez}")
    # Isti popravci i nad zapisima koji su u arhiv usli prije njih. Arhiv
    # cuva podrucje kakvo je bilo pri upisu, pa bi tri zagrebacke zupanijske
    # stipendije ostale pod Velikom Goricom, Vrbovcem i Jastrebarskim i
    # poslije popravka — a mail se slaze iz arhiva, ne iz output.json.
    for s, zap in arhiv.items():
        if zap.get("naslov"):
            zap["naslov"] = bez_cirilice(zap["naslov"])
        if _naslov_nosi_zupaniju(zap.get("naslov") or "",
                                 zap.get("zupanija") or "",
                                 zap.get("podrucje") or ""):
            print(f"  Arhiv: {(zap.get('naslov') or '')[:42]} "
                  f"({zap.get('podrucje')} -> {zap['zupanija']})")
            zap["podrucje"] = zap["zupanija"]

    # Isti natjecaj dvaput u arhivi, s dva procitana roka. Kljuc arhive je
    # adresa + rok, pa kad model rok procita drukcije nego prosli put,
    # nastane DRUGI zapis umjesto da se stari ispravi. Zapresic je tako
    # stajao i s 23. i s 24. listopada; izvor kaze 23., a u mail je otislo
    # 24. Kastav isto, s 30.10. i 20.11.
    #
    # Naslovi su prerazliciti da bi ih usporedba naslova spojila ("Stipendija
    # ucenicima i studentima Grada Zapresica" i "Stipendije za ucenike i
    # studente"), pa se gleda brojka: koliko zapisa izvor DANAS daje s te
    # adrese, a koliko ih arhiva drzi otvorenih. Visak su stara citanja i
    # idu van, najstarije vidjeni prvi.
    #
    # Izvor koji se danas nije dao procitati daje nula — tada se ne dira
    # nista, inace bi jedan 403 obrisao cijelu arhivu tog grada.
    from natjecaji import adresa_natjecaja
    danas_iso = datetime.now().date().isoformat()

    def _jos_otvoren(z):
        r = z.get("rok_iso") or ""
        return (not r) or r >= danas_iso

    daje = {}
    for r, _p, _z in otvorene:
        ad = adresa_natjecaja({"poveznica": r.get("poveznica_natjecaj") or "",
                               "url": r.get("url") or ""})
        if ad:
            daje[ad] = daje.get(ad, 0) + 1

    drzi = {}
    for s, zap in arhiv.items():
        if not _jos_otvoren(zap):
            continue
        ad = adresa_natjecaja(zap)
        if ad:
            drzi.setdefault(ad, []).append(s)

    # Uvjeti su namjerno tijesni. FER na jednoj adresi (s istim sidrom) drzi
    # tri razlicite stipendije; kad ih scrape jednom procita samo jednu,
    # sire pravilo bi ostale dvije proglasilo starim citanjem i obrisalo ih.
    # Zato se cisti samo ocit slucaj: adresa s tocno dva zapisa od kojih
    # izvor danas daje jedan, stari se nije javio tjedan dana, a novi jest
    # u zadnja tri. Trostruki blizanac ostaje neocisten — to je u redu,
    # bolje nego izbrisati natjecaj koji postoji.
    prije_7 = (datetime.now().date() - timedelta(days=7)).isoformat()
    prije_3 = (datetime.now().date() - timedelta(days=3)).isoformat()
    for ad, slugovi in drzi.items():
        n = daje.get(ad, 0)
        if n != 1 or len(slugovi) != 2:
            continue
        slugovi.sort(key=lambda s: arhiv[s].get("zadnji_put") or "")
        stari, novi_s = arhiv[slugovi[0]], arhiv[slugovi[1]]
        if (stari.get("zadnji_put") or "9999") > prije_7:
            continue
        if (novi_s.get("zadnji_put") or "") < prije_3:
            continue
        ostaje = novi_s
        for s in slugovi[:1]:
            zap = arhiv[s]
            print(f"  Staro čitanje istog natječaja, izbačeno: "
                  f"{(zap.get('naslov') or s)[:40]} "
                  f"(rok {zap.get('rok_iso')}, zadnji put viđen "
                  f"{zap.get('zadnji_put')}) → ostaje rok "
                  f"{ostaje.get('rok_iso')}")
            try:
                _preusmjeri(MAPA, zap, ostaje)
            except OSError as e:
                print(f"      (preusmjerenje nije napisano: {e})")
            del arhiv[s]

    # Zapis koji je u arhiv usao prije ove provjere treba i izbaciti,
    # zajedno s vec napisanom stranicom — inace ostaje stajati na svojoj
    # adresi i poslije builda. Isto vrijedi za zapis kojemu je "naslov"
    # zapravo naziv rubrike.
    def _arhiv_nije_natjecaj(z):
        n = _kljuc_naslova(z.get("naslov") or "")
        return (opisna_stranica(z)
                or je_prenositelj(z.get("url"))
                or (bool(n) and n == _kljuc_naslova(z.get("izvor_naziv") or "")))

    for s in [s for s, z in arhiv.items() if _arhiv_nije_natjecaj(s and z)]:
        stara = os.path.join(MAPA, "natjecaj", f"{arhiv[s].get('slug') or s}.html")
        if os.path.exists(stara):
            os.remove(stara)
            print(f"  maknuta stranica: {os.path.basename(stara)}")
        print(f"  izbačeno iz arhiva: {(arhiv[s].get('naslov') or s)[:52]}")
        del arhiv[s]
    # Isti natjecaj pod vise adresa: ostaje najpotpuniji zapis, ostali se
    # preusmjeravaju na njega (ne brisu se — stara poveznica iz maila ili iz
    # Googlea mora raditi).
    preusmjereno = {}
    for skupina in _istovjetni(arhiv):
        def _bodovi(s):
            z = arhiv[s]
            return (sum(1 for p in ("iznos", "uvjeti", "upute_za_prijavu",
                                    "napomena", "poveznica") if z.get(p)),
                    len(z.get("naslov") or ""), s)
        ostaje = max(skupina, key=_bodovi)
        for s in skupina:
            if s == ostaje:
                continue
            zap = arhiv[s]
            print(f"  Isti natječaj pod više adresa: {zap.get('slug') or s}"
                  f" → {arhiv[ostaje].get('slug') or ostaje}")
            try:
                _preusmjeri(MAPA, zap, arhiv[ostaje])
            except OSError as e:
                print(f"      (preusmjerenje nije napisano: {e})")
            preusmjereno[zap.get("slug") or s] = arhiv[ostaje].get("slug") or ostaje
            del arhiv[s]
    spremi_arhiv(arhiv)

    # adresa vlastite stranice po kljucu zapisa iz output.json
    adrese = {}
    for r, p, z in otvorene:
        iso = iso_rok(r.get("status") or "")
        god = iso[:4] if iso else str(datetime.now().year)
        s = slug_natjecaja(r.get("naslov_natjecaja") or r.get("naziv") or "", p, god)
        # Adresa stranice je slug iz arhiva (zadrzava se od prvog puta), a ne
        # svjeze izracunat iz naslova: model naslov cita svaki put malo drukcije,
        # pa je poveznica s kartice vodila na stranicu koje nema (13.11.2026.
        # Search Console: 29 "Not found", medu njima Vrbovec i Split).
        from natjecaji import kljuc_zapisa
        kz = kljuc_zapisa({"poveznica": r.get("poveznica_natjecaj") or "",
                           "url": r.get("url") or "", "rok_iso": iso or ""},
                          pricuva=s)
        # Zapis kojega nema u arhivu nema ni svoju stranicu (19.11.2026.:
        # HEP-ov natjecaj prenesen s TVZ-a vodio je s 24 stranice na adresu
        # koja ne postoji) — kartica tada ostaje bez poveznice "Detalji".
        if kz not in arhiv:
            continue
        s = arhiv[kz].get("slug") or s
        s = preusmjereno.get(s, s)
        adrese[id(r)] = f"natjecaj/{s}.html"

    # ---------- hero ----------
    # Uski natjecaji (npr. samo za jedan studij) ostaju u popisu, ali ne idu
    # na vrh stranice — ondje ide nesto sto se tice vise ljudi. Ako su otvoreni
    # SAMO uski, na vrhu stoji opca poruka, a oni se vide u popisu ispod.
    siroke = [t for t in otvorene
              if not usko_map.get((t[0].get("url") or "").rstrip("/"), False)]

    # Poruka "nema otvorenih" uvijek postoji u HTML-u, samo je skrivena dok ima
    # otvorenih. Ako posjetitelju u pregledniku istekne zadnji rok, JS je otkrije
    # — bez toga bi stranica ostala prazna i bez objasnjenja.
    # Bez isticanja pojedinacnog natjecaja na vrhu: sto Zagrepcaninu znaci
    # rok u Sibeniku? Ide ravno na filter i popis.
    skrij = ' style="display:none"' if siroke else ''
    hero = f"""<div class="prazno" id="nema-otvorenih"{skrij}>
  <p class="kad">Sezona kreće u rujnu.</p>
  <p>Većina gradova, županija i sveučilišta natječaje objavljuje između rujna
     i prosinca. Rokovi su kratki, često 15 dana od objave.</p>
  <p>Izvore provjeravamo automatski dvaput tjedno. Čim se neki natječaj otvori,
     pojavit će se ovdje.</p>
</div>"""

    # ---------- traka s brojkama ----------
    # Posjetitelj s WhatsAppa u prvom ekranu dosad nije vidio nijednu brojku,
    # nego tvrdnju i padajuci izbornik. Ovdje stoje tri podatka koja sam ne bi
    # izracunao. Sve tri vrijednosti preglednik iznova racuna iz kartica, jer
    # se stranica gradi dvaput tjedno, a "jos 3 dana" stari svakog dana.
    traka = ""
    if otvorene:
        traka = (f'<div class="brojke" id="brojke">'
                 f'<span><b data-broj-otv-n>{len(otvorene)}</b> '
                 f'<i>{oblik(len(otvorene), "otvoren natječaj", "otvorena natječaja", "otvorenih natječaja")}</i></span>'
                 f'<span><b data-najblizi>—</b> <i>najbliži rok</i></span>'
                 f'<span><b data-najveci>—</b> <i>najveći iznos</i></span>'
                 f'</div>')

    # ---------- sekcije ----------
    sek_otv = ""
    if otvorene:
        sek_otv = (f'<section class="sek" id="sek-otv">'
                   f'<div class="sek-vrh"><h2>Otvoreno za prijave</h2>'
                   f'<span class="broj" data-broj-otv>{len(otvorene)} '
                   f'{oblik(len(otvorene), "natječaj", "natječaja", "natječaja")}'
                   f'</span></div>'
                   f'<div class="grupa">'
                   + "".join(kartica(r, True, p, z, adrese.get(id(r)))
                               for r, p, z in otvorene)
                   + '<div class="medja">Otvoreno svima u Hrvatskoj</div>'
                   + '<p class="nema-rez">Za odabrano područje nema otvorenih natječaja. '
                     'Pogledaj popis izvora ispod.</p></div></section>')

    sek_zat = ""
    if zatvorene:
        # Naslov mora govoriti sto popis JEST. "Izvori koje pratimo" je tvrdio
        # da pratimo samo njih, pa je broj ispadao manji od stvarnog — a otvoreni
        # natjecaji gore i izvori bez uspjesnog citanja takoder se prate.
        # Popis izvora bez otvorenog natjecaja je sklopljen. Na mobitelu je
        # zauzimao 26 000 od 43 000 piksela stranice — tko dode po natjecaj
        # prodje kroz tri ekrana onoga sto ga zanima, pa kroz sedamdeset
        # ekrana onoga sto ga ne zanima. Sadrzaj ostaje u HTML-u, pa ga
        # trazilice i dalje vide; samo se ne razmota dok se ne klikne.
        sek_zat = (f'<section class="sek"><details class="zat-sklop">'
                   f'<summary><span class="zat-naslov">'
                   f'Trenutno bez otvorenog natječaja</span>'
                   f'<span class="broj" data-broj-zat>{len(zatvorene)} '
                   f'{oblik(len(zatvorene), "izvor", "izvora", "izvora")}'
                   f'</span></summary>'
                   f'<p class="uvod">Ove izvore provjeravamo automatski svaki '
                   f'ponedjeljak i četvrtak. Čim se natječaj otvori, pojavi se gore.</p>'
                   f'<div class="grupa zatvoreni-omot">'
                   + "".join(kartica(r, False, p, z) for r, p, z in zatvorene)
                   + '<button type="button" class="prekidac" id="prekidac"></button>' 
                   + '<div class="medja">Otvoreno svima u Hrvatskoj</div>'
                   + '<p class="nema-rez">Za odabrano područje nemamo izvora. '
                     'Ako znaš neki, javi nam.</p></div></details></section>')

    # veze na stranice po zupanijama (i za korisnike i za trazilice)
    from stranice import slug as _slug
    _zup = sorted({z if z else p for _, p, z in otvorene + zatvorene if p != SVI})
    sek_zup = ('<section class="sek"><div class="sek-vrh">'
               '<h2>Pregled po županijama</h2></div>'
               '<p class="uvod">Svaka županija ima svoju stranicu s popisom '
               'natječaja i rokovima.</p><div class="popis-zup">'
               + "".join(f'<a href="zupanija/{_slug(z)}.html">'
                         f'{z.replace(" županija","")}</a>' for z in _zup)
               + '</div></section>')

    js = JS_ROKOVI + JS.replace("__RAZMOTANO__",
                                "false" if SKLOPI_DRZAVNE else "true")

    ld = json.dumps({
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "Stipendije.hr",
        "alternateName": "Stipendije u Hrvatskoj",
        "url": BAZA + "/",
        "inLanguage": "hr-HR",
        "description": ("Pregled otvorenih natječaja za stipendije u Hrvatskoj "
                        "— iznosi, rokovi prijave i upute."),
    }, ensure_ascii=False)

    # Broj otvorenih i akademska godina idu u naslov (od 9.11.2026.): dio
    # upita nosi godinu ("stipendije za studente 2026 27"), a broj kaze da je
    # popis ziv. Ucinak usporediti u Search Consoleu nakon dva tjedna.
    n = len(otvorene)
    if n % 10 == 1 and n % 100 != 11:
        broj_txt = f"{n} otvoren natječaj"
    elif n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        broj_txt = f"{n} otvorena natječaja"
    else:
        broj_txt = f"{n} otvorenih natječaja"
    html = glava(
        (f"Stipendije 2026./2027. u Hrvatskoj — {broj_txt}" if n else
         "Stipendije u Hrvatskoj — otvoreni natječaji, iznosi i rokovi"),
        (f"Trenutno {broj_txt} za stipendije u Hrvatskoj, za studente i "
         "učenike. Iznosi, rokovi prijave i upute na jednom mjestu — "
         "provjeravamo dvaput tjedno." if n else
         "Svi otvoreni natječaji za stipendije u Hrvatskoj na jednom mjestu. "
         "Iznosi, rokovi prijave i upute — automatski ažurirano dvaput tjedno."),
        CSS_INDEX,
        '<script type="application/ld+json">' + ld + '</script>')
    html += navigacija("natjecaji")
    html += f"""<main>
<section class="hero"><div class="w">
  <span class="meta oznaka">Ažurirano {vrijeme}</span>
  <h1>Sve stipendije u Hrvatskoj<br>na jednom mjestu.</h1>
  {traka}
  {hero}
  <div class="filteri">
    <div class="red-f">
      <select id="zupanija" aria-label="Županija">{izbornik(podrucja)}</select>
      <div class="za-koga" role="group" aria-label="Za koga">
        <button type="button" class="cip odabran" data-za-f="">Svi</button>
        <button type="button" class="cip" data-za-f="ucenik">Učenik</button>
        <button type="button" class="cip" data-za-f="student">Student</button>
      </div>
    </div>
    <p class="pojasnjenje">Uz odabranu županiju vide se i državne stipendije,
      na koje imaju pravo svi.</p>
  </div>
</div></section>
<div class="w">{__obavijesti_poziv()}{sek_otv}{__obavijesti_poziv_kraj()}{poziv_kanal()}{sek_zat}{sek_zup}</div>
</main>
<script>{js}</script>{__obavijesti_skocni()}"""
    html += podnozje(izvora_ukupno, vrijeme)

    os.makedirs(MAPA, exist_ok=True)
    open(os.path.join(MAPA, "index.html"), "w", encoding="utf-8").write(html)

    from stranice import (vodic, impressum, privatnost,
                          stranica_zupanije, sitemap, slug)
    vodic(MAPA, izvora_ukupno, vrijeme)
    # stranica o drzavnoj stipendiji — najveci natjecaj u godini, mora stajati
    # spremna tjednima prije nego natjecaj izade (vidi drzavna.py)
    # Blok "otvoreno je sada" na stranici drzavne stipendije. Broji se
    # samo ono sto je raspisano u toj zupaniji — natjecaji za cijelu
    # Hrvatsku se NE zbrajaju, inace bi svaka zupanija imala istih
    # devet i brojka ne bi govorila nista. Zupanijska stranica ih
    # prikazuje i broji (tako i treba), pa blok uz sebe pise da uz
    # lokalne svugdje vrijede i oni za cijelu Hrvatsku — isti broj s
    # dva znacenja je ono sto zbunjuje, ne dva razlicita broja s dva
    # jasno napisana znacenja.
    sve_zup = sorted({z if z else p for _, p, z in otvorene + zatvorene
                      if p != SVI})
    zup_otvoreno = [(zup, _slug_zup(zup),
                     sum(1 for _, p, z in otvorene
                         if p != SVI and (z == zup or p == zup)))
                    for zup in sve_zup]
    from drzavna import stranica as drzavna_stranica
    drzavna_stranica(MAPA, izvora_ukupno, vrijeme, zup_otvoreno,
                     len(otvorene))
    # STEM je odvojen natjecaj i trazi se odvojeno: Search Console pokazuje
    # 3.332 pojavljivanja na "stem stipendije" uz poziciju 6,7-9,2, jer je
    # STEM dosad bio samo odlomak na stranici o socio-ekonomskoj stipendiji.
    from stem import stranica as stem_stranica
    stem_stranica(MAPA, izvora_ukupno, vrijeme)

    # Prijava na obavijesti mailom. Gradi se tek kad je servis spojen —
    # dok nije, stranice nema i nigdje ne stoji poveznica na nju.
    import obavijesti
    if obavijesti.stranica(MAPA, izvora_ukupno, vrijeme):
        obavijesti.hvala(MAPA, izvora_ukupno, vrijeme)
        obavijesti.potvrda(MAPA, izvora_ukupno, vrijeme)
        print("  stranice obavijesti: prijava + hvala")
    impressum(MAPA, izvora_ukupno, vrijeme)
    privatnost(MAPA, izvora_ukupno, vrijeme)

    # --- zasebna stranica po zupaniji (za trazilice) ---
    putevi_natjecaja = []
    # stranice natjecaja u sitemap: otvoreni visoko, istekli nize ali ostaju
    for s, z in sorted(arhiv.items()):
        rel, otv = stranica_natjecaja(
            MAPA, z, eur, iznos_polja, datumi_u_brojke, esc,
            glava, navigacija, podnozje, izvora_ukupno, vrijeme,
            _slug_zup(z["zupanija"]) if z.get("zupanija") else "",
            poziv_kanal)
        putevi_natjecaja.append((rel, "0.8" if otv else "0.4"))
    print("  stranica po natjecaju: %d (novih %d)"
          % (len(arhiv), novih_natjecaja))

    # stranice po skupini: "ucenicke stipendije" i "studentske stipendije" su
    # medu najtrazenijim upitima, a naslovnica se za njih natjecala zajedno sa
    # svime ostalim
    # Stranice s popisom kartica (ucenici, studenti, teme, rokovi) racunaju
    # dane do roka u pregledniku kao naslovnica i zupanije: "jos 2 dana",
    # "danas zadnji dan", a istekli nestaju. Bez toga je kartica s rokom
    # koji istjece danas pisala samo "OTVORENO" (23.11.2026., Zadar).
    def podnozje_s_rokovima(*a, **k):
        return "<script>" + JS_ROKOVI + "</script>" + podnozje(*a, **k)

    # Fokus je na mail listi (12/2026): popisne stranice uz WhatsApp nose i
    # prijavu na mail, i to prvu.
    def poziv_mail_kanal():
        return __obavijesti_poziv() + poziv_kanal()

    from skupine import stranica as stranica_skupine
    for kljuc in ("ucenik", "student"):
        stranica_skupine(MAPA, kljuc, otvorene, zatvorene, za_koga, kartica,
                         oblik, glava, navigacija, podnozje_s_rokovima, izvora_ukupno,
                         vrijeme, _slug_zup, adrese, poziv_mail_kanal)

    from invaliditet import stranica as stranica_invaliditet
    stranica_invaliditet(MAPA, otvorene, zatvorene, kartica, oblik, glava,
                         navigacija, podnozje_s_rokovima, izvora_ukupno, vrijeme,
                         adrese, poziv_mail_kanal)

    from teme import stranice as stranice_tema
    tematske = stranice_tema(MAPA, otvorene, zatvorene, kartica, oblik, glava,
                             navigacija, podnozje_s_rokovima, izvora_ukupno, vrijeme,
                             adrese, poziv_mail_kanal)
    from rokovi import stranica as stranica_rokovi
    stranica_rokovi(MAPA, otvorene, kartica, oblik, glava, navigacija,
                    podnozje_s_rokovima, izvora_ukupno, vrijeme, iso_rok, adrese,
                    poziv_mail_kanal)
    from vidra import stranica as stranica_vidra
    stranica_vidra(MAPA, arhiv, glava, navigacija, podnozje, izvora_ukupno,
                   vrijeme)
    # Kalendar: kad je koji grad i zupanija raspisao natjecaj ove sezone.
    from kalendar import stranica as stranica_kalendar
    import skupine as _skupine
    stranica_kalendar(MAPA, arhiv, glava, navigacija, podnozje, izvora_ukupno,
                      vrijeme, oblik, esc, opisna_stranica, _skupine.CSS)

    putevi = [("", "1.0"), ("drzavna-stipendija.html", "0.9"),
              ("vidra.html", "0.8"),
              ("stipendije-rokovi.html", "0.8"),
              ("kada-izlaze-natjecaji.html", "0.8"),
              ("stipendije-deficitarna-zanimanja.html", "0.8"),
              ("stipendije-tvrtki-i-zaklada.html", "0.8"),
              ("potpore-invaliditet.html", "0.6"),
              ("stem-stipendije.html", "0.9"),
              ("ucenicke-stipendije.html", "0.9"),
              ("studentske-stipendije.html", "0.9"), ("vodic.html", "0.7"),
              ("impressum.html", "0.3"), ("privatnost.html", "0.3")]

    for zup in sve_zup:
        # Natjecaj koji vrijedi za cijelu Hrvatsku ide uz svaku zupaniju.
        # Filtar na naslovnici to vec radi i tekst ispod njega to obecava
        # ("Uz odabranu zupaniju vide se i drzavne stipendije"), a staticna
        # zupanijska stranica ih je izostavljala — pa je ista zupanija imala
        # dva razlicita broja otvorenih, ovisno o tome kako si do nje dosao.
        otv_z = [(r, p, z) for r, p, z in otvorene
                 if z == zup or p == zup or p == SVI]
        # Na zupanijskoj stranici prvo idu zupanijski i gradski natjecaji,
        # pa tek onda oni koji vrijede za cijelu Hrvatsku (i drzavna).
        # Naslovnica ima obrnut redoslijed jer ondje nema uzeg izbora.
        otv_z.sort(key=lambda t: 1 if t[1] == SVI else 0)
        zat_z = [(r, p, z) for r, p, z in zatvorene
                 if z == zup or p == zup]
        # Na zupanijskoj stranici je dosad stajao samo WhatsApp. Covjek koji
        # dode s trazilice ravno na svoju zupaniju nije imao gdje ostaviti mail.
        dio = __obavijesti_poziv("../")
        if otv_z:
            dio += ('<div class="sek-vrh" id="sek-otv"><h2>Otvoreno za prijave</h2>'
                    f'<span class="broj" data-broj-otv-n>{len(otv_z)}</span></div>'
                    + "".join(kartica(r, True, p, z,
                                      ("../" + adrese[id(r)]) if id(r) in adrese else None)
                              for r, p, z in otv_z))
        if zat_z:
            dio += ('<div class="sek-vrh" style="margin-top:2.2rem">'
                    '<h2>Trenutno bez otvorenog natječaja</h2>'
                    f'<span class="broj" data-broj-zat-n>{len(zat_z)}</span></div>'
                    + "".join(kartica(r, False, p, z) for r, p, z in zat_z))
        # i zupanijska stranica sama izbacuje istekle rokove
        dio += __obavijesti_poziv_kraj("../") + poziv_kanal()
        dio += "<script>" + JS_ROKOVI + "</script>"
        popis = [(r.get("naziv") or "", r.get("url") or "")
                 for r, _, _ in otv_z + zat_z]
        put = stranica_zupanije(MAPA, zup, dio, len(otv_z),
                                len(otv_z) + len(zat_z), sve_zup,
                                izvora_ukupno, vrijeme, popis)
        putevi.append((put, "0.8"))

    # Zupanijska stranica koju build vise ne generira ostaje na disku
    # zauvijek — prepisuje se samo ono sto se gradi. zupanija/zagreb.html
    # je tako od 12.10. tri tjedna posluzivao star popis, a Google ga je
    # za "stipendije Zagreb" nudio na poziciji 9,4 uz 727 pojavljivanja,
    # dok je ziva grad-zagreb.html imala 693.
    #
    # Postupa se kao s premjestenim natjecajem: ne brise se, jer bi 404
    # pogodio svakoga tko ima staru poveznicu, nego preusmjerava.
    # Preimenovanja se upisuju ovdje; za sve ostalo vodi na popis.
    PRESELJENE_ZUPANIJE = {"zagreb": "grad-zagreb"}
    mapa_z = os.path.join(MAPA, "zupanija")
    zive = {os.path.basename(p) for p, _ in putevi if p.startswith("zupanija/")}
    for ime_d in sorted(os.listdir(mapa_z)) if os.path.isdir(mapa_z) else []:
        if not ime_d.endswith(".html") or ime_d in zive:
            continue
        novi_slug = PRESELJENE_ZUPANIJE.get(ime_d[:-5], "")
        if f"{novi_slug}.html" in zive:
            cilj, kanon = f"{novi_slug}.html", f"zupanija/{novi_slug}.html"
            tekst = "Stipendije za ovo područje sada stoje na"
        else:
            cilj, kanon = "../", ""
            tekst = "Ova stranica vise ne postoji. Otvoreni natječaji su na"
        with open(os.path.join(mapa_z, ime_d), "w", encoding="utf-8") as f:
            f.write(f"""<!doctype html>
<html lang="hr"><head><meta charset="utf-8">
<title>Stranica je premještena</title>
<link rel="canonical" href="https://stipendije.hr/{kanon}">
<meta name="robots" content="noindex">
<meta http-equiv="refresh" content="0; url={cilj}"></head>
<body><p>{tekst}
<a href="{cilj}">ovoj stranici</a>.</p></body></html>""")
        print(f"  preusmjereno: zupanija/{ime_d} -> {cilj}")

    # Stare adrese koje je Google zapamtio, a stranice vise nema (Search
    # Console 13.11.2026.: 29 "Not found"). Nastale su dok se adresa racunala
    # iz naslova koji je model svaki put citao malo drukcije. Svaka vodi na
    # danasnju stranicu istog natjecaja; cilj je put od korijena stranice.
    for stari_slug, cilj in STARE_ADRESE.items():
        put_s = os.path.join(MAPA, "natjecaj", stari_slug + ".html")
        # Ziva je samo stranica napisana u ovom buildu. Stara datoteka koju
        # build vise ne pise (19.11.2026.: 14 takvih) dobiva preusmjerenje.
        if os.path.exists(put_s) and os.path.getmtime(put_s) >= _POCETAK_BUILDA:
            continue                      # adresa je opet ziva, ne diraj
        if not os.path.exists(os.path.join(MAPA, cilj)):
            print(f"  ! stara adresa bez cilja: {stari_slug} -> {cilj}")
            continue
        with open(put_s, "w", encoding="utf-8") as f:
            f.write(f"""<!doctype html>
<html lang="hr"><head><meta charset="utf-8">
<title>Natječaj je premješten</title>
<link rel="canonical" href="https://stipendije.hr/{cilj}">
<meta name="robots" content="noindex">
<meta http-equiv="refresh" content="0; url=../{cilj}"></head>
<body><p>Ovaj natječaj sada stoji na
<a href="../{cilj}">ovoj stranici</a>.</p></body></html>""")

    # Provjera unutarnjih poveznica: svaka poveznica na stranicu natjecaja
    # mora voditi na datoteku koja postoji. Ispisuje se u zapisnik builda.
    import re as _re
    mrtve = set()
    for korijen, _, dat in os.walk(MAPA):
        for ime_f in dat:
            if not ime_f.endswith(".html"):
                continue
            pf = os.path.join(korijen, ime_f)
            with open(pf, encoding="utf-8") as f:
                tekst = f.read()
            for h in _re.findall(r'href="((?:\.\./)?(?:natjecaj/)?[^"#:?]+\.html)"', tekst):
                c = os.path.normpath(os.path.join(korijen, h))
                if not os.path.exists(c):
                    mrtve.add((os.path.relpath(pf, MAPA), h))
    print(f"  provjera poveznica: {len(mrtve)} mrtvih")
    for odakle, kamo in sorted(mrtve)[:20]:
        print(f"    ! {odakle} -> {kamo}")

    sitemap(MAPA, putevi + putevi_natjecaja)
    print("  stranica po zupanijama: %d" % len(sve_zup))

    print("Napisano %s/index.html, vodic.html, impressum.html" % MAPA)
    print("  otvorenih: %d  zatvorenih: %d  sakriveno: %d"
          % (len(otvorene), len(zatvorene), len(d) - ukupno))
    print("  izbornik: %d zupanija" % len(podrucja))


if __name__ == "__main__":
    main()
