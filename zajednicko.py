# -*- coding: utf-8 -*-
import re
"""Zajednicki dijelovi svih stranica: tokeni, CSS, navigacija, podnozje."""

EMAIL = "erik.hunjek@gmail.com"
WA_KANAL = "https://whatsapp.com/channel/0029Vb8yRo75Ui2aMzBAjv1a"
INSTAGRAM = "https://www.instagram.com/stipendije.hr/"
DOMENA = "stipendije.hr"

# Puna adresa stranice — koristi se za sliku u pregledu linka.
# Kad domena proradi, promijeni u "https://stipendije.hr"
BAZA = "https://stipendije.hr"

# Google Analytics — upisi svoj ID (izgleda kao "G-XXXXXXXXXX").
# Dok je prazno, mjerenje i traka za kolacice se NE prikazuju.
GA_ID = "G-2BPS973W81"

FONTS = ""   # pisma se ucitavaju iz vlastite mape /f/, bez vanjskih zahtjeva

# Public Sans (12/2026; prije Bricolage Grotesque + IBM Plex, koji su
# odavali "AI izgled"). Podskup s hintingom, iz paketa public-sans.
PISMA_CSS = """
@font-face{font-family:"PublicSans";src:url("{put}f/publicsans-400.woff2") format("woff2");
  font-weight:400;font-style:normal;font-display:swap}
@font-face{font-family:"PublicSans";src:url("{put}f/publicsans-500.woff2") format("woff2");
  font-weight:500;font-style:normal;font-display:swap}
@font-face{font-family:"PublicSans";src:url("{put}f/publicsans-600.woff2") format("woff2");
  font-weight:600;font-style:normal;font-display:swap}
@font-face{font-family:"PublicSans";src:url("{put}f/publicsans-700.woff2") format("woff2");
  font-weight:700;font-style:normal;font-display:swap}
@font-face{font-family:"PublicSans";src:url("{put}f/publicsans-800.woff2") format("woff2");
  font-weight:800;font-style:normal;font-display:swap}
"""

KOLACICI_CSS = """
.kol{position:fixed;left:0;right:0;bottom:0;z-index:80;background:var(--tinta);
  color:#F2F4F8;padding:1rem 1.15rem;display:none}
.kol.vidljiva{display:block}
.kol-w{max-width:780px;margin:0 auto;display:flex;gap:1rem;
  align-items:center;justify-content:space-between;flex-wrap:wrap}
.kol p{margin:0;font-size:.86rem;line-height:1.5;max-width:52ch;color:#D6D9D2}
.kol a{color:#F2F4F8;text-decoration:underline}
.kol-gumbi{display:flex;gap:.6rem;flex-shrink:0}
.kol button{font-family:"PublicSans",sans-serif;font-size:.87rem;
  padding:.55rem 1rem;border:1.5px solid #F2F4F8;background:none;
  color:#F2F4F8;cursor:pointer}
.kol button.da{background:#F2F4F8;color:var(--tinta);font-weight:600}
.kol button:hover{border-color:#fff}
@media(max-width:600px){
  /* traka je na mobitelu zauzimala 138 px prvog ekrana i prekrivala prvu
     karticu; sada stane u jedan redak s tipkama uz tekst */
  .kol{padding:.6rem .8rem}
  .kol-w{gap:.6rem;flex-wrap:nowrap}
  .kol p{font-size:.78rem;line-height:1.35}
  .kol button{padding:.45rem .7rem;font-size:.82rem;white-space:nowrap}
}
"""

CSS = KOLACICI_CSS + """
:root{
  --papir:#F2F4F8;      /* papir s plavim tonom */
  --karta:#FFFFFF;
  --tinta:#141B2D;      /* mornarska tinta */
  --tinta-2:#565F76;    /* prigusena */
  --linija:#DBE0EA;
  --plava:#1D4ED8;      /* glavna boja: veze, naglasci, znak */
  --plava-t:#1739A0;    /* tamnija, za hover */
  --otvoreno:#15803D;   /* zelena znaci samo: natjecaj je otvoren */
  --hitno:#B91C1C;      /* rok istjece */
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--papir);color:var(--tinta);
  font-family:"PublicSans",system-ui,sans-serif;font-size:16px;line-height:1.6;
  -webkit-font-smoothing:antialiased}
.w{max-width:780px;margin:0 auto;padding:0 1.15rem}

/* --- navigacija --- */
.vrh{border-bottom:1px solid var(--linija);background:var(--papir);
  position:sticky;top:0;z-index:30}
.vrh .w{display:flex;align-items:center;justify-content:space-between;
  gap:.8rem;padding-top:.7rem;padding-bottom:.7rem}
.logo{display:flex;align-items:center;gap:.6rem;text-decoration:none;
  color:var(--tinta)}
.znak{width:40px;height:40px;flex-shrink:0;display:block}
.ime{font-family:"PublicSans",sans-serif;font-weight:800;
  font-size:1.32rem;letter-spacing:-.022em}
.ime span{color:var(--plava)}
footer .teme-p{margin:0 0 1rem;padding-bottom:.9rem;font-size:.9rem;
  border-bottom:1px solid var(--linija);line-height:2}
footer .teme-p a{color:var(--tinta);text-decoration:none;
  border-bottom:1px solid var(--linija)}
footer .teme-p a:hover{color:var(--plava);border-bottom-color:var(--plava)}
.nav{display:flex;gap:.2rem}
.nav a{font-size:.86rem;color:var(--tinta-2);text-decoration:none;
  padding:.55rem .5rem;border-bottom:1.5px solid transparent;
  line-height:1.2}
.nav a:hover{color:var(--plava)}
.nav a.tu{color:var(--plava);border-bottom-color:var(--plava)}

/* --- mobitel --- */
@media(max-width:600px){
  body{font-size:15.5px}
  .w{padding:0 .95rem}
  .znak{width:34px;height:34px}
  .ime{font-size:1.12rem}
  .nav{gap:0}
  .nav a{font-size:.8rem;padding:.55rem .38rem}
  footer{font-size:.84rem}
}
@media(max-width:380px){
  .ime span{display:none}          /* ".hr" ide van kad je stvarno tijesno */
  .nav a{font-size:.76rem;padding:.55rem .3rem}
}

/* --- tipografija --- */
h1{font-family:"PublicSans",sans-serif;font-weight:800;
  font-size:clamp(1.9rem,5.5vw,2.7rem);line-height:1.08;letter-spacing:-.028em;
  margin:0 0 .5rem}
h2{font-family:"PublicSans",sans-serif;font-weight:700;
  font-size:1.18rem;letter-spacing:-.015em;margin:0}
h3{font-family:"PublicSans",sans-serif;font-weight:700;
  font-size:1.04rem;letter-spacing:-.012em;margin:0 0 .15rem;line-height:1.28}
.meta{font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:.7rem;
  letter-spacing:.09em;text-transform:uppercase;color:var(--tinta-2)}

/* --- sekcije --- */
.sek{padding:2.6rem 0 0}
.sek-vrh{display:flex;align-items:baseline;gap:.7rem;
  padding-bottom:.7rem;border-bottom:1.5px solid var(--tinta);margin-bottom:1.1rem}
.sek-vrh .broj{font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:.95rem;
  font-weight:500;color:var(--tinta);margin-left:auto}
.uvod{color:var(--tinta-2);font-size:.92rem;margin:-.5rem 0 1.2rem}

/* --- podnozje --- */
footer{margin-top:3.5rem;border-top:1px solid var(--linija);
  padding:1.8rem 0 3rem;font-size:.87rem;color:var(--tinta-2)}
footer p{margin:.55rem 0}
footer .upoz-p{border-left:3px solid var(--plava);padding-left:.9rem;
  margin:0 0 1rem;color:var(--tinta-2)}
footer .upoz-p strong{color:var(--tinta)}
footer a{color:var(--plava)}
footer .sitno{font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:.7rem;
  letter-spacing:.05em;margin-top:1.4rem;color:#8A909E}

/* --- upozorenje --- */

a:focus-visible,button:focus-visible,summary:focus-visible,
input:focus-visible,select:focus-visible{outline:2px solid var(--plava);outline-offset:2px}
@media (prefers-reduced-motion:reduce){
  *{animation:none!important;transition:none!important}
}
"""


# Verzija slike za pregled linka. WhatsApp, Viber i Facebook pamte sliku po
# adresi i ne gledaju je li se datoteka promijenila. Kad zamijenis pregled.png,
# povecaj ovaj broj — nova adresa tjera ih da sliku skinu ponovno.
# Stil kartica natjecaja. Iste kartice stoje na naslovnici i na
# stranicama zupanija, pa stil mora biti na jednom mjestu — inace
# zupanijske stranice ostanu bez njega, kao dosad.
CSS_KARTICE = """
/* --- kartice --- */
.k{background:var(--karta);border:1px solid var(--linija);
  padding:1.05rem 1.15rem;margin-bottom:.75rem}
.k.otv{border-left:3px solid var(--otvoreno)}
.k.skriveno{display:none}
.k .zag{display:flex;justify-content:flex-start;gap:.7rem;
  align-items:baseline;flex-wrap:wrap}
.status{font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:.66rem;letter-spacing:.09em;
  text-transform:uppercase;padding:.2rem .5rem;white-space:nowrap;
  flex-shrink:0;align-self:flex-start;max-width:100%}
.status.otv{background:#DCFCE7;color:var(--otvoreno)}
.status.zat{background:var(--papir);color:var(--tinta-2)}
/* stupnjevi hitnosti: crveno do 3 dana, zuto do 14, dalje ostaje zeleno */
.status.hitno{background:#FEE2E2;color:var(--hitno)}
.status.uskoro{background:#FEF3C7;color:#92400E}
.k .izvor{font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:.68rem;
  letter-spacing:.06em;text-transform:uppercase;color:var(--tinta-2);
  margin-bottom:.55rem}
.polja{display:grid;grid-template-columns:8.5rem minmax(0,1fr);
  gap:.28rem .9rem;font-size:.9rem;margin:.5rem 0 0}
.polja dt{color:var(--tinta-2)}
.polja dd{margin:0;min-width:0;overflow-wrap:anywhere}
.polja dd.iznos{font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-weight:500}
/* podatak kojeg na izvoru nema — vidljiv, ali tisi od stvarnog iznosa */
.polja .nema{color:var(--tinta-2);font-style:italic}
/* kome pripada koji iznos kad ih natjecaj ima vise (ucenici / studenti) */
.polja .za{color:var(--tinta-2);font-family:"PublicSans",sans-serif;font-weight:400}
.polja .za::after{content:" —";}
/* duga recenica o uvjetima zauzme pola kartice; skracena je na dva retka
   i otvara se klikom. Bez JS-a ostaje skracena, ali je "vise" skriven. */
.polja dd.skrati .tekst{display:-webkit-box;-webkit-line-clamp:2;
  -webkit-box-orient:vertical;overflow:hidden}
.polja .vise{display:none;background:none;border:0;padding:.12rem 0 0;
  font-family:inherit;font-size:.83rem;color:var(--plava);cursor:pointer}
.polja .vise:hover{text-decoration:underline}
.js .polja .vise{display:block}
.k details{margin-top:.75rem;font-size:.88rem}
.k summary{cursor:pointer;color:var(--plava);font-weight:500}
.k details ol{margin:.55rem 0 0;padding-left:1.25rem;color:var(--tinta-2)}
.k details li{margin-bottom:.3rem}
.k .dno{display:flex;align-items:center;gap:1.1rem;flex-wrap:wrap;margin-top:.8rem}
.k .dno .veza{margin-top:0}
/* tiha poveznica na vlastitu stranicu natjecaja — glavni poziv ostaje izvor */
.detalji{font-size:.85rem;color:var(--tinta-2);text-decoration:underline;
  text-underline-offset:3px}
.detalji:hover{color:var(--plava)}
.veza{display:inline-block;margin-top:.8rem;font-size:.88rem;font-weight:500;
  color:var(--tinta);text-decoration:none;border-bottom:1.5px solid var(--plava);
  padding-bottom:1px}
.veza:hover{color:var(--plava)}
.nema-rez{display:none;border:1px dashed var(--linija);padding:1.05rem 1.15rem;
  color:var(--tinta-2);font-size:.9rem;margin:0}
.nema-rez.vidljivo{display:block}
.zatvoreni-omot{margin-top:.4rem}
@media(max-width:600px){
  /* kartice */
  .k{padding:.95rem .9rem}
  /* oznaka uvijek iznad naslova, da ne skace i ne izlazi van */
  .k .zag{flex-direction:column-reverse;align-items:flex-start;gap:.45rem}
  .k .zag h3{min-width:0;width:100%}
  h3{font-size:.97rem}
  .status{font-size:.62rem;padding:.18rem .45rem}
  /* oznaka i podatak dijele redak i na mobitelu: kartica je upola niza,
     a stupac oznaka drzi pogled na istoj crti kroz sve natjecaje */
  .polja{grid-template-columns:6.6rem minmax(0,1fr);gap:.3rem .6rem}
  .polja dt{font-size:.74rem;line-height:1.35;color:#8A909E}
  .polja dd{font-size:.92rem}
  /* veca povrsina za prst */
  .k summary{padding:.35rem 0}
  .veza{padding:.4rem 0 .3rem}
}
"""


SLIKA_V = 3


_MJESEC_IME = {
    "siječnja": 1, "sijecnja": 1, "veljače": 2, "veljace": 2, "ožujka": 3,
    "ozujka": 3, "travnja": 4, "svibnja": 5, "lipnja": 6, "srpnja": 7,
    "kolovoza": 8, "rujna": 9, "listopada": 10, "studenoga": 11,
    "studenog": 11, "prosinca": 12,
}

_DATUM_U_TEKSTU = re.compile(
    r"(\d{1,2})\.?\s+(" + "|".join(_MJESEC_IME) + r")\s+(\d{4})"
    r"|(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})", re.I)

# "za učenike srednjih škola", "za studente" — oznaka skupine iza datuma.
# Znamenke su izvan oznake: bez toga "15.11. za studente i 31.10. za učenike"
# daje oznaku "studente i 31", jer se hvatalo sve do prve tocke.
_ZA_SKUPINU = re.compile(
    r"^[\s,;:.–—-]*za\s+([a-zčćšđžA-ZČĆŠĐŽ][^;,.\n\d]{2,34})")

# Veznik kojim recenica prelazi na sljedeci rok ostaje visjeti na kraju
# oznake ("učenike srednjih škola te do"). Skida se s kraja, koliko ih ima.
_VEZNIK_NA_KRAJU = re.compile(
    r"(?:\s+(?:i|te|a|pa|do|od|zaključno|najkasnije))+\s*$", re.I)


def _ocisti_oznaku(s):
    return _VEZNIK_NA_KRAJU.sub("", s.strip().rstrip(".")).strip()


def rokovi_po_skupinama(rok_tekst):
    """[(iso, oznaka), ...] kad jedan natjecaj ima rok po skupini.

    Grad Kastav objavljuje: "30. listopada 2026. godine, za učenike srednjih
    škola; 20. studenog 2026. godine, za studente". To je jedan natjecaj s
    dva roka, ali program iz te recenice izvuce jedan datum — i to onaj
    kasniji, jer se parsiranje namjerno drzi zadnjeg datuma zbog raspona
    ("od 1. do 18. listopada"). Posljedica: ucenik iz Kastva na kartici
    procita 20. studenoga, a njegov rok je 30. listopada. To je najgora
    greska koju ova stranica moze napraviti.

    Zato se, kad uz svaki datum stoji oznaka skupine, prikazuju svi rokovi
    s oznakama umjesto jednog datuma. Vraca [] kad uzorka nema — tada sve
    ostaje kako je bilo.

    Trazi se najmanje dva datuma i oznaka iza svakog. Raspon "od 1. do 18.
    listopada 2026." nema "za ..." iza datuma, pa ovdje ne upada."""
    if not rok_tekst:
        return []
    t = str(rok_tekst)
    nadeni = []
    for m in _DATUM_U_TEKSTU.finditer(t):
        if m.group(1):
            d, mj, g = int(m.group(1)), _MJESEC_IME[m.group(2).lower()], m.group(3)
        else:
            d, mj, g = int(m.group(4)), int(m.group(5)), m.group(6)
        if not (1 <= mj <= 12 and 1 <= d <= 31):
            continue
        nadeni.append((f"{g}-{mj:02d}-{d:02d}", m.end()))
    if len(nadeni) < 2:
        return []

    out = []
    for i, (iso, kraj) in enumerate(nadeni):
        rep = t[kraj:nadeni[i + 1][1] if i + 1 < len(nadeni) else len(t)]
        # "godine" i sat stoje izmedu datuma i oznake, pa se preskacu
        rep = re.sub(r"^[\s,;:.]*(godine|god\.)", "", rep, flags=re.I)
        sat = re.match(r"^[\s,;:.]*(?:do\s*)?(\d{1,2})[:,](\d{2})(?:\s*sati)?",
                       rep, re.I)
        vrijeme = f"{int(sat.group(1))}:{sat.group(2)}" if sat else ""
        if sat:
            rep = rep[sat.end():]
        m = _ZA_SKUPINU.match(rep)
        if not m:
            return []
        oznaka = _ocisti_oznaku(m.group(1))
        if not oznaka:
            return []
        out.append((iso, vrijeme, "za " + oznaka))

    # Dva roka za istu skupinu nisu rokovi po skupinama nego raspon.
    if len({o for _, _, o in out}) < len(out):
        return []
    return out


_OZNAKA_UCENIK = re.compile(r"ucenic|ucenik|srednjoskol|srednje skole|"
                            r"srednjih skola|maturant")
_OZNAKA_STUDENT = re.compile(r"student|studij|fakultet|preddiplom|diplomsk|"
                             r"akademsk")


def _oznaka_za(oznaka):
    """Kojoj skupini pripada oznaka uz rok: "ucenik", "student" ili ""."""
    t = oznaka.lower()
    for a, b in (("č", "c"), ("ć", "c"), ("ž", "z"), ("š", "s"), ("đ", "d")):
        t = t.replace(a, b)
    uc = bool(_OZNAKA_UCENIK.search(t))
    st = bool(_OZNAKA_STUDENT.search(t))
    if uc and not st:
        return "ucenik"
    if st and not uc:
        return "student"
    return ""


def _datum(iso, vrijeme):
    g, m, d = iso.split("-")
    return f"{d}.{m}.{g}." + (f" do {vrijeme}" if vrijeme else "")


def rok_po_skupinama_tekst(rok_tekst, tip=""):
    """Rokovi po skupinama u jednom retku, ili "" kad ih nema.

    "30.10.2026. za učenike srednjih škola · 20.11.2026. za studente".

    `tip` je skupina primatelja ("ucenik" / "student"). Kad je poznata i
    kad joj pripada tocno jedan od rokova, ispisuje se samo taj i bez
    oznake: studentu u studentskom mailu ucenicki rok ne treba, a datum
    koji nije njegov je datum koji moze krivo zapamtiti. Na stranici tip
    nije poznat, pa ondje i dalje stoje oba.

    Ako filtriranje ne ostavi tocno jedan rok, ispisuju se svi — bolje
    previse nego pogresan."""
    redovi = rokovi_po_skupinama(rok_tekst)
    if tip:
        moji = [r for r in redovi if _oznaka_za(r[2]) == tip]
        if len(moji) == 1:
            return _datum(moji[0][0], moji[0][1])
    return " · ".join(f"{_datum(iso, vrijeme)} {oznaka}"
                      for iso, vrijeme, oznaka in redovi)


def sredi_naslov(t):
    """Akademska godina uvijek u istom obliku: 2026./2027.

    Izvori je pisu na tri nacina, pa su na popisu stajala tri oblika iste
    godine jedan ispod drugoga:

        Stipendije ucenicima i studentima 2026./2027     (bez zavrsne tocke)
        Studentske stipendije za akademsku godinu 2026/2027   (bez obje)
        Stipendije Grada Krka 2026./2027.                (ispravno)

    Zavrsna tocka nije sitnica nego dio broja: 2026. je redni broj godine.
    Nestajala je jer scraper s kraja naslova skida interpunkciju, da naslov
    ne zavrsi dvotockom ili crticom.

    Ne dira se nista osim godina na kraju naslova.
    """
    if not t:
        return t
    t = str(t).rstrip()
    # "2026/2027" i "2026 / 2027" -> "2026./2027"
    t = re.sub(r"\b(19|20)(\d\d)\s*/\s*((?:19|20)?\d\d)\b",
               r"\1\2./\3", t)
    # naslov koji zavrsava godinom dobiva tocku: "... 2026./2027" -> "...2027."
    if re.search(r"\b(?:19|20)\d\d\.?/(?:(?:19|20)?\d\d)$", t) \
            or re.search(r"\b(?:19|20)\d\d$", t):
        t += "."
    return t


def oblik(n, jd, gjd, gmn):
    """Hrvatski broj + imenica: 1 izvor / 2-4 izvora / 5+ izvora.
    Pazi na 11-14 (uvijek mnozina) i na 21, 31... (jednina)."""
    z_, d = abs(n) % 10, abs(n) % 100
    if d in (11, 12, 13, 14):
        return gmn
    if z_ == 1:
        return jd
    if z_ in (2, 3, 4):
        return gjd
    return gmn


def glava(naslov, opis, dodatni_css="", dodatni_head="", put=""):
    return f"""<!DOCTYPE html>
<html lang="hr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{naslov}</title>
<meta name="description" content="{opis}">
<meta property="og:title" content="{naslov}">
<meta property="og:description" content="{opis}">
<meta property="og:type" content="website">
<meta property="og:image" content="{BAZA}/pregled.png?v={SLIKA_V}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:locale" content="hr_HR">
<meta property="og:site_name" content="Stipendije.hr">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{BAZA}/pregled.png?v={SLIKA_V}">
<link rel="icon" href="{put}favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="48x48" href="{put}favicon-48.png">
<link rel="icon" type="image/png" sizes="96x96" href="{put}favicon-96.png">
<link rel="icon" type="image/png" sizes="192x192" href="{put}favicon-192.png">
<link rel="apple-touch-icon" href="{put}apple-touch-icon.png">
<meta name="theme-color" content="#1D4ED8">
<link rel="preload" href="{put}f/plex-400.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{put}f/bricolage-800.woff2" as="font" type="font/woff2" crossorigin>
{dodatni_head}
<style>{PISMA_CSS.replace("{put}", put)}{CSS}{dodatni_css}</style>
<script data-goatcounter="https://stipendije.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</head>
<body>"""


def navigacija(tu, put=""):
    def k(s):
        return ' class="tu"' if s == tu else ""
    return f"""<header class="vrh"><div class="w">
  <a class="logo" href="{put}./" aria-label="stipendije.hr, početna">
    <svg class="znak" viewBox="0 0 100 100" aria-hidden="true" focusable="false">
      <rect x="0" y="0" width="100" height="100" rx="22" fill="#1D4ED8"/>
      <text x="50" y="53" text-anchor="middle" dominant-baseline="central"
            font-family="'PublicSans',sans-serif" font-weight="700"
            font-size="62" fill="#FFFFFF">S</text>
    </svg>
    <span class="ime">Stipendije<span>.hr</span></span>
  </a>
  <nav class="nav">
    <a href="{put}./"{k('natjecaji')}>Natječaji</a>
    <a href="{put}drzavna-stipendija.html"{k('drzavna')}>Državna</a>
    <a href="{put}vodic.html"{k('vodic')}>Vodič</a>
  </nav>
</div></header>"""


def kolacici(put=""):
    """Traka za pristanak. GA se ucitava TEK nakon 'Prihvacam'."""
    if not GA_ID:
        return ""
    return f"""<div class="kol" id="kol">
  <div class="kol-w">
    <p>Google Analytics, samo uz tvoj pristanak.
       <a href="{put}privatnost.html">Više o tome</a>.</p>
    <div class="kol-gumbi">
      <button type="button" id="kol-ne">Odbij</button>
      <button type="button" class="da" id="kol-da">Prihvaćam</button>
    </div>
  </div>
</div>
<script>
(function(){{
  var ID="{GA_ID}", K="kolacici-pristanak";
  function ucitajGA(){{
    if(window.__ga_ucitan) return;
    window.__ga_ucitan=true;
    var s=document.createElement("script");
    s.async=true;
    s.src="https://www.googletagmanager.com/gtag/js?id="+ID;
    document.head.appendChild(s);
    window.dataLayer=window.dataLayer||[];
    window.gtag=function(){{dataLayer.push(arguments)}};
    gtag("js",new Date());
    gtag("config",ID,{{anonymize_ip:true}});
  }}
  var traka=document.getElementById("kol");
  var izbor=null;
  try{{ izbor=localStorage.getItem(K); }}catch(e){{}}
  if(izbor==="da"){{ ucitajGA(); }}
  else if(izbor!=="ne"){{ traka.classList.add("vidljiva"); }}
  document.getElementById("kol-da").addEventListener("click",function(){{
    try{{ localStorage.setItem(K,"da"); }}catch(e){{}}
    traka.classList.remove("vidljiva"); ucitajGA();
  }});
  document.getElementById("kol-ne").addEventListener("click",function(){{
    try{{ localStorage.setItem(K,"ne"); }}catch(e){{}}
    traka.classList.remove("vidljiva");
  }});
}})();
</script>"""


def podnozje(broj_izvora, vrijeme, put=""):
    """Podnozje svih stranica.

    Nosi i poveznice na tematske stranice. Postoje zbog mjerljivog razloga:
    studentske-stipendije.html i ucenicke-stipendije.html bile su
    indeksirane, pune sadrzaja i s nula pojavljivanja u Googleu, jer na njih
    nije vodila nijedna poveznica osim iz sitemapa. Podnozje je za to pravo
    mjesto — stoji na svakoj stranici, ljudi ondje i traze takve poveznice,
    a nista ne gura s vrha. Na naslovnici su prvo stajale ispod filtera, ali
    su ondje dvostruko zbunjivale: "Učenici · Studenti" sto piksela ispod
    gumba "Učenik | Student" izgleda kao ista kontrola."""
    imenica = oblik(broj_izvora, "izvor", "izvora", "izvora") + " "
    teme = " &nbsp;·&nbsp; ".join(
        f'<a href="{put}{a}">{n}</a>' for n, a in (
            ("Učeničke stipendije", "ucenicke-stipendije.html"),
            ("Studentske stipendije", "studentske-stipendije.html"),
            ("Državna stipendija", "drzavna-stipendija.html"),
            ("STEM stipendije", "stem-stipendije.html"),
            ("VIDRA", "vidra.html"),
            ("Rokovi", "stipendije-rokovi.html"),
            ("Kada izlaze natječaji", "kada-izlaze-natjecaji.html"),
            ("Deficitarna zanimanja", "stipendije-deficitarna-zanimanja.html"),
            ("Tvrtke i zaklade", "stipendije-tvrtki-i-zaklada.html"),
            ("Osobe s invaliditetom", "potpore-invaliditet.html"),
            ("Vodič", "vodic.html")))
    return f"""<footer><div class="w">
  <p class="teme-p">{teme}</p>
  <p class="upoz-p"><strong>Provjeri prije prijave.</strong> Podatke prikupljamo
     automatski, pa su greške moguće. Vrijede rok i uvjeti sa službene stranice
     natječaja, na koju vodi poveznica uz svaki unos.</p>
  <p><strong>Kontakt:</strong> <a href="mailto:{EMAIL}">{EMAIL}</a></p>
  <p><strong>Prati nas:</strong> <a href="{WA_KANAL}" target="_blank" rel="noopener">WhatsApp kanal</a>
     &nbsp;·&nbsp; <a href="{INSTAGRAM}" target="_blank" rel="noopener">Instagram @stipendije.hr</a></p>
  <p>Nedostaje neka stipendija ili je podatak netočan? Javi nam — ispravljamo brzo.
     Posebno nam je važno ako je netočan <strong>rok prijave</strong>.</p>
  <p>Ne procjenjujemo tvoje šanse za pojedinu stipendiju. Za to pitaj instituciju
     koja je natječaj objavila.</p>
  <p class="sitno">Zadnja provjera {vrijeme} &nbsp;·&nbsp; {broj_izvora} {imenica}&nbsp;·&nbsp;
     podaci prikupljeni automatski &nbsp;·&nbsp;
     <a class="tiho" href="{put}impressum.html">Impressum</a> &nbsp;·&nbsp;
     <a class="tiho" href="{put}privatnost.html">Privatnost</a></p>
</div></footer>
{kolacici(put)}
</body>
</html>"""


# Objave koje nisu stipendija, a citaju se s rubrike na kojoj stipendije jesu.
#
# Jednokratna pomoc nije stipendija: ne isplacuje se mjesecno, ne vezuje se uz
# uspjeh i cesto ju trazi roditelj, a ne ucenik.
#
# Pravilo stoji OVDJE, a ne u web.py, jer mora vrijediti i za stranicu i za
# mail. Dok je stajalo samo u web.py, makarske jednokratne potpore su se
# prestale prikazivati na stranici ali su i dalje isle mailom.
#
# Trazi se dio naslova, ne cijeli: 30.10.2026. je pravilo glasilo
# "jednokratna financijska potpora" i Makarska ga je prosla vec idući tjedan
# preimenovanjem u "Jednokratna studentska potpora". Zato samo "jednokratna".
NISU_STIPENDIJE = (
    ("Makarska", "jednokratna"),
)


def _bez_kv(s):
    z = {"č": "c", "ć": "c", "ž": "z", "š": "s", "đ": "d"}
    return "".join(z.get(x, x) for x in str(s).lower())


def nije_stipendija(naslov, podrucje):
    """Je li objava na popisu onih koje nisu stipendija."""
    n = _bez_kv(naslov)
    m = _bez_kv(podrucje)
    return any(_bez_kv(p) == m and _bez_kv(k) in n for p, k in NISU_STIPENDIJE)


def godisnje_u_mjesecno(iznosi):
    """Godisnji iznos s poznatim brojem mjeseci pretvori u mjesecni.

    "2.400 EUR godisnje (10 x 240)" je za citatelja 240 EUR mjesecno kroz 10
    mjeseci — tako se usporeduje s ostalim natjecajima, na stranici, u mailu
    i na Instagramu (12/2026). Pretvara se samo kad dijeljenje izade tocno
    na cente; inace ostaje godisnji iznos kako pise u natjecaju."""
    van = []
    for i in iznosi or []:
        if (isinstance(i, dict) and i.get("razdoblje") == "godisnje"
                and i.get("eur") and isinstance(i.get("mjeseci"), int)
                and 1 < i["mjeseci"] <= 12):
            m = i["eur"] / i["mjeseci"]
            if abs(m * 100 - round(m * 100)) < 1e-6:
                i = dict(i, eur=round(m, 2), razdoblje="mjesecno")
        van.append(i)
    return van
