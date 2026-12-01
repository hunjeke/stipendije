#!/usr/bin/env python3
"""
stipendije.hr scraper — v3
===========================
Cita popis izvora iz sources.json, dohvaca svaku stranicu (HTML ili PDF),
salje sadrzaj Claude API-ju da izvuce strukturirane podatke o stipendiji,
i SAM PROGRAMSKI racuna je li natjecaj OTVOREN / ROK ISTEKAO
na temelju stvarnog danasnjeg datuma.

Novo u v3:
  - slijedi poveznice na PDF natjecaje (najava na stranici, tekst u PDF-u)
  - prepoznaje kad stranica kaze da natjecaja NEMA, pa ne cita datume iz arhive
  - vraca izravnu poveznicu na natjecaj kad ju nade

Iz v2:
  - cita PDF-ove, 4 formata datuma, cache, --force

Pokretanje:
    export ANTHROPIC_API_KEY="sk-ant-..."
    python3 scraper.py
    python3 scraper.py --force     # ignoriraj cache, obradi sve ispocetka
"""

import json
import csv
import os
import html as html_lib
import re
import sys
import time
import hashlib
import argparse
import calendar
from datetime import datetime, date, timedelta
from io import BytesIO
from urllib.parse import urljoin, urlparse

import requests
import urllib3
from bs4 import BeautifulSoup

# Neke gradske stranice imaju neispravan SSL certifikat pa ih dohvacamo
# s verify=False. Ovo utisava upozorenje koje bi inace zatrpalo ispis.
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    import anthropic
except ImportError:
    # Nedostatak paketa ne smije rusiti sam uvoz modula: web.py iz njega
    # posuduje racun statusa i provjeru iznosa, a za to klijent ne treba.
    # Greska se javlja tek kad se scraper stvarno pokrene.
    anthropic = None

try:
    from pypdf import PdfReader
    PDF_SUPPORT = True
except ImportError:
    PDF_SUPPORT = False

SOURCES_FILE = "sources.json"
OUTPUT_JSON = "output.json"
OUTPUT_CSV = "output.csv"
OUTPUT_HTML = "output.html"
CACHE_FILE = ".cache.json"
# Dva posla, dva modela.
# Prva razina je trijaza: "ima li na ovoj rubrici ista o stipendijama" — to
# Haiku radi dobro i vrti se 120 puta po radu, pa mora biti jeftin.
# Druga razina cita sam natjecaj i iz njega vadi iznos, rok i uvjete. Ondje se
# grijesi i ondje greska boli, a dogada se tek desetak puta po radu — zato Sonnet.
MODEL = "claude-haiku-5-5"
MODEL_NATJECAJ = "claude-sonnet-5-5"
REQUEST_TIMEOUT = 25
DELAY_SEC = 2
MAX_CHARS = 15000

# Cache pamti rezultat dok se stranica ne promijeni. Kad se promijeni NACIN
# citanja (prompt, drugi prolaz po podstranicama), stari rezultati vise ne
# vrijede — podigni ovaj broj i cijeli cache se jednom ponovno procita.
VERZIJA_EKSTRAKCIJE = 3

# Verzija dopunjavanja: povecava se kad popravak omoguci da se iz ISTE
# stranice izvuce nesto sto se prije nije moglo — citanje priloga, novi oblik
# roka, novo ime mjeseca.
#
# Zasto postoji. Kes pamti rezultat po sadrzaju stranice, a uz zapis stoji i
# oznaka da je dopuna iznosa vec pokusana. Stranica se nije promijenila, pa
# se rezultat uzima iz kesa i popravak nikad ne dode na red — 15.10.2026.
# citanje Odluka i racunanje roka iz datuma objave nisu promijenili nista
# upravo zato. Kad se ovaj broj poveca, iznova se citaju samo zapisi kojima
# nesto nedostaje; ostali ostaju u kesu, pa se ne placa cijeli krug.
VERZIJA_DOPUNE = 2

# Gornja granica dodatnih poziva modelu u drugom prolazu, po jednom radu.
# Osigurac protiv skupog iznenadenja: ako bi neocekivano puno izvora trazilo
# drugu razinu, radije preskoci ostatak nego da run posalje tisuce poziva.
# Prvi rad nakon praznog cachea realno potrosi 100-160 od ovoga.
MAKS_DRUGI_PROLAZ = 250

HR_MONTHS = {
    "siječnja": 1, "sijecnja": 1, "siječanj": 1,
    "veljače": 2, "veljace": 2, "veljača": 2,
    "ožujka": 3, "ozujka": 3, "ožujak": 3,
    "travnja": 4, "travanj": 4,
    "svibnja": 5, "svibanj": 5,
    "lipnja": 6, "lipanj": 6,
    "srpnja": 7, "srpanj": 7,
    "kolovoza": 8, "kolovoz": 8,
    "rujna": 9, "rujan": 9,
    "listopada": 10, "listopad": 10,
    "studenoga": 11, "studenog": 11, "studeni": 11,
    "prosinca": 12, "prosinac": 12,
    # Istarski gradovi su dvojezicni i rok znaju objaviti samo na talijanskom:
    # Unione Italiana je pisala "27 settembre 2026" i rok se nije procitao, pa
    # natjecaj nije bio vidljiv nikome.
    "gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4, "maggio": 5,
    "giugno": 6, "luglio": 7, "agosto": 8, "settembre": 9, "ottobre": 10,
    "novembre": 11, "dicembre": 12,
}

# Mjeseci koje poznajemo, za provjeru je li model izmislio ime mjeseca.
# Vidjeno uzivo: "do 6. christie do 13:00 sati".
IMENA_MJESECI = tuple(HR_MONTHS)

EXTRACTION_PROMPT = """Analiziraj tekst stranice o stipendijama i vrati TOCNO ovaj JSON, bez ikakvog dodatnog teksta:

{{
  "naslov_natjecaja": "KRATAK naslov onoga sto se dodjeljuje, najvise 6 rijeci, ili null",
  "iznos": "iznos stipendije kako je naveden (npr. '200 EUR mjesecno, 10 mjeseci') ili null",
  "iznosi": [{{"eur": 380, "razdoblje": "mjesecno", "mjeseci": 10, "za": "učenici", "do": false}}],
  "iznos_je_fond": true/false — je li broj UKUPAN proracun programa, a ne iznos po korisniku,
  "dokaz_iznos": "recenica PREPISANA DOSLOVNO sa stranice u kojoj pise iznos, ili null",
  "dokaz_rok": "recenica PREPISANA DOSLOVNO sa stranice u kojoj pise rok, ili null",
  "rok_tekst": "rok prijave DOSLOVNO kako pise u tekstu (npr. '4. studenoga 2025.') ili null ako nema konkretnog trenutnog natjecaja",
  "uvjeti": "tko se moze prijaviti, 1-2 recenice, ili null",
  "upute_za_prijavu": "3-6 kratkih koraka odvojenih s ' | ', ili null",
  "ima_otvoren_natjecaj": true/false — je li ocito da JE objavljen konkretan natjecaj (ne samo opca stranica o programu),
  "napomena": "bilo sto neuobicajeno sto covjek treba znati, ili null",
  "poveznica_natjecaj": "ako na stranici postoji poveznica koja vodi IZRAVNO na tekst natjecaja (a ne na popis), upisi ju ovdje; inace null"
}}

DOKAZI: uz iznos i rok prepisi recenicu iz koje si ih procitao — DOSLOVNO,
znak po znak, onako kako stoji u tekstu gore, bez skracivanja i preoblikovanja.
Ta se recenica strojno trazi u tekstu stranice; ako je ne nade, podatak se
odbacuje. Zato nemoj sastavljati recenicu koja "otprilike odgovara" niti
prepisivati iz vlastitog znanja — ako recenice s tim podatkom nema u tekstu,
vrati null i za dokaz i za sam podatak.

IZNOSI: "iznos" ostavi doslovno kako pise. Uz to rastavi isti podatak u polje
"iznosi", da se stipendije mogu usporedivati:
  "eur"       — samo broj, bez valute i bez tocke za tisuce (2325, 380, 1250.50)
  "razdoblje" — "mjesecno", "godisnje" ili "jednokratno"
  "mjeseci"   — koliko mjeseci traje isplata, ili null ako ne pise
  "za"        — kome pripada TAJ iznos, jedna-dvije rijeci ("učenici", "studenti",
                "učenici izvan grada"), ili null. PIŠI S KVAČICAMA — to ide
                doslovno na stranicu
  "do"        — true ako je to gornja granica ("do 3000 EUR"), inace false
Ako natjecaj ima vise razreda, upisi SVAKI kao zaseban unos: "380 EUR za ucenike,
520 EUR za studente, 10 mjeseci" daje dva unosa, oba s mjeseci=10. Ako iznos nije
naveden brojem ("potpuno financiran studij"), vrati praznu listu [].

"iznos_je_fond" je true samo kad je broj ukupan novac koji davatelj dijeli svima
zajedno (npr. "144.000,00 eura osigurano je u proracunu za ovu mjeru"), a ne ono
sto dobiva pojedini ucenik. To je vazno: takav broj prikazan kao iznos stipendije
grubo obmanjuje prijavitelja.

NASLOV: "naslov_natjecaja" je ono sto pise na kartici na stranici, pa mora
covjeku odmah reci STO se dodjeljuje. Izbaci "Natjecaj za dodjelu", ime grada,
skolsku godinu i broj klase — to se vec vidi drugdje. Dobro: "Stipendije za
deficitarna zanimanja", "Stipendije za ucenike i studente", "Stipendije za
studij u Britaniji". Lose: "Natjecaj za dodjelu stipendija Grada X za ucenike
prvih razreda za skolsku godinu 2026./2027.". Ako natjecaja nema, vrati null.

PRVO PROVJERI O CEMU JE NATJECAJ. Zanimaju nas ISKLJUCIVO stipendije i novcane
potpore za SKOLOVANJE ucenika i studenata. Ako je natjecaj o bilo cemu drugom —
subvencije za solarne panele, energetska obnova, poticaji poduzetnicima,
sufinanciranje vrtica, javna nabava, zaposljavanje, najam stanova, komunalno —
vrati sve null i ima_otvoren_natjecaj=false, cak i ako ima jasan rok i iznos.

POSEBNO PAZI na potpore koje idu ZAPOSLENIM ljudima, a ne ucenicima i studentima:
npr. potpore lijecnicima specijalistima, uciteljima ili drugim deficitarnim
zanimanjima ZA RAD u nekom gradu, potpore za stambeno zbrinjavanje, naknade za
novorodence. To NISU stipendije, bez obzira sto se ponekad zovu "potpora" i
imaju mjesecni iznos. Stipendija se dodjeljuje osobi koja se JOS SKOLUJE
(ucenik ili student), za vrijeme trajanja skolovanja.
Opce rubrike "natjecaji i javni pozivi" sadrze svakakve natjecaje; uzmi u obzir
samo one o stipendijama, skolarinama i potporama za ucenike i studente.

VAZNO: za "rok_tekst" prepisi datum doslovno iz teksta. Ne racunaj i ne zakljucuj je li rok prosao — to radi program zasebno.
Ako stranica nema jasan natjecaj (samo meni/navigacija), vrati sve null i ima_otvoren_natjecaj=false.

NAJVAZNIJE PRAVILO: ako stranica bilo gdje kaze da trenutno NEMA otvorenih natjecaja
(npr. "trenutacno nema otvorenih natjecaja", "natjecaj je zatvoren", "natjecaj ce biti
objavljen u...", "prijave su zavrsene"), tada OBAVEZNO vrati ima_otvoren_natjecaj=false
i rok_tekst=null — bez obzira na to koliko datuma vidis na stranici. Datumi zatvorenih
natjecaja, arhiva i najave buducih objava NISU rok za prijavu.
Rok upisi SAMO ako je jasno da se na taj natjecaj moze prijaviti upravo sada.

POPISNE STRANICE: rubrika koja nabraja vise natjecaja NIJE sama po sebi razlog
da vratis false. Ako na popisu stoji barem jedan natjecaj za stipendiju ucenika
ili studenta i uz njega se vidi rok prijave, uzmi taj natjecaj (onaj s najblizim
rokom koji jos nije prosao) i vrati ima_otvoren_natjecaj=true. Ako je na popisu
samo naslov natjecaja bez roka, vrati ima_otvoren_natjecaj=false i rok_tekst=null
— taj natjecaj se cita sa svoje podstranice, ne odavde.

Ako tekst sadrzi odjeljak "--- TEKST IZ PRILOZENOG PDF-a ---", taj dio je sam natjecaj
i ima prednost pred kratkom najavom sa stranice.

TEKST STRANICE:
---
{page_text}
---
"""


# Druga razina: vec smo na stranici pojedinog natjecaja. Pitanje vise nije
# "ima li ovdje ista", nego "procitaj ovo tocno". Zato zaseban prompt: bez
# opreza koji na popisnoj stranici sprjecava laznu uzbunu, a s naglaskom na
# tocnost brojki — ovo je jedini tekst koji ce itko procitati o toj stipendiji.
NATJECAJ_PROMPT = """Pred tobom je tekst JEDNOG natjecaja za stipendiju. Vrati TOCNO ovaj JSON, bez ikakvog dodatnog teksta:

{{
  "naslov_natjecaja": "KRATAK naslov onoga sto se dodjeljuje, najvise 6 rijeci, ili null",
  "iznos": "iznos stipendije doslovno kako pise, ili null",
  "iznosi": [{{"eur": 380, "razdoblje": "mjesecno", "mjeseci": 10, "za": "učenici", "do": false}}],
  "iznos_je_fond": true/false — je li broj UKUPAN proracun programa, a ne iznos po korisniku,
  "dokaz_iznos": "recenica PREPISANA DOSLOVNO iz teksta u kojoj pise iznos, ili null",
  "dokaz_rok": "recenica PREPISANA DOSLOVNO iz teksta u kojoj pise rok, ili null",
  "rok_tekst": "rok prijave DOSLOVNO kako pise, ili null",
  "uvjeti": "tko se moze prijaviti, 1-2 recenice, ili null",
  "upute_za_prijavu": "3-6 kratkih koraka odvojenih s ' | ', ili null",
  "ima_otvoren_natjecaj": true/false,
  "napomena": "bilo sto neuobicajeno sto covjek treba znati, ili null",
  "poveznica_natjecaj": null
}}

OVA STRANICA JE SAM NATJECAJ, ne rubrika s popisom. Ako u tekstu stoji natjecaj
za stipendiju ucenika ili studenata, vrati ima_otvoren_natjecaj=true i popuni
polja. Nemoj vracati false samo zato sto nesto nedostaje — natjecaj bez
navedenog iznosa i dalje je natjecaj.

Vrati ima_otvoren_natjecaj=false samo ako: tekst nije o stipendiji za skolovanje
(npr. potpora zaposlenima, subvencija, javna nabava), ili je ovo obavijest o
REZULTATIMA odnosno rang-lista, ili tekst izricito kaze da su prijave zavrsene.

ROK: prepisi datum doslovno. Ako je naveden raspon ("od 7. do 30. rujna"),
prepisi cijeli raspon — program sam racuna koji je datum zadnji. Ne racunaj i ne
zakljucuj je li rok prosao.

IZNOSI: "iznos" ostavi doslovno. Uz to rastavi isti podatak u "iznosi":
  "eur" — samo broj (2325, 380, 1250.50); "razdoblje" — "mjesecno", "godisnje"
  ili "jednokratno"; "mjeseci" — trajanje isplate ili null; "za" — kome pripada
  taj iznos ("učenici", "studenti"), s kvačicama jer ide doslovno na
  stranicu, ili null ako je jedinstven; "do" — true kad
  je gornja granica. Svaki razred ide kao zaseban unos. Ako iznos nije naveden
  brojem, vrati praznu listu [].
Iznos u drugoj valuti (CAD, USD) NE upisuj u "eur" — ostavi praznu listu, a
doslovni tekst zadrzi u "iznos".

DOKAZI: uz iznos i rok prepisi recenicu iz koje si ih procitao, DOSLOVNO, znak
po znak. Ta se recenica strojno trazi u tekstu gore; ako je ne nade, podatak se
odbacuje. Ne sastavljaj recenicu po sjecanju i ne dopunjuj je — ako recenice s
tim podatkom nema, vrati null i za dokaz i za podatak.

TEKST NATJECAJA:
---
{page_text}
---
"""


# Neki serveri (npr. gradske/zupanijske stranice) odbijaju ocite botove.
# Predstavljamo se kao obican preglednik i saljemo puno zaglavlje.
BROWSER_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "hr-HR,hr;q=0.9,en;q=0.8",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}

# Razlog zadnjeg neuspjelog dohvata. Dosad je svaki pad zavrsio kao
# "stranica nedostupna", pa se iz output.json nije vidjelo je li server pao,
# odbio nas ili je adresa promijenjena — a to su tri razlicita popravka.
ZADNJI_RAZLOG = ""


def _razlog_greske(e):
    """Kratak razlog neuspjelog dohvata, citljiv bez kopanja po zapisniku."""
    if isinstance(e, requests.exceptions.HTTPError) and e.response is not None:
        return f"HTTP {e.response.status_code}"
    if isinstance(e, requests.exceptions.SSLError):
        return "SSL certifikat"
    if isinstance(e, requests.exceptions.ConnectTimeout):
        return "server se ne javlja"
    if isinstance(e, requests.exceptions.ReadTimeout):
        return f"istek vremena ({REQUEST_TIMEOUT}s)"
    if isinstance(e, requests.exceptions.TooManyRedirects):
        return "vrti se u preusmjeravanjima"
    if isinstance(e, requests.exceptions.ConnectionError):
        return "nema veze sa serverom (DNS ili odbijen spoj)"
    return type(e).__name__


# Znakovi po kojima se prepoznaje zastitni meduzaslon umjesto stranice.
#
# Dio gradskih stranica stoji iza zastite od botova. Ona vrati HTTP 200 i
# kratku stranicu s porukom "provjeravamo vas zahtjev", a scraper ju
# procita kao obicnu stranicu bez natjecaja i zapise NEMA AKTIVNOG
# NATJECAJA. To je najgora vrsta promasaja: izgleda kao pokrivenost.
# Klanjec je tako tjednima stajao kao prazan, a natjecaj za 2026./2027.
# je cijelo vrijeme bio iza te provjere.
#
# Trazi se u prvih par tisuca znakova i samo na kratkim stranicama —
# prava rubrika s natjecajima je uvijek dulja od ovoga.
MEDUZASLON = (
    "please wait while your request is being verified",
    "checking your browser before accessing",
    "just a moment...",
    "enable javascript and cookies to continue",
    "ddos protection by",
    "attention required! | cloudflare",
    "provjeravamo vas zahtjev",
)
MEDUZASLON_NAJVISE = 1200   # znakova; dulji tekst nije meduzaslon


def _je_meduzaslon(tekst):
    """Vraca prepoznatu poruku zastite (istinito) ili "" (lazno).

    Poruka se vraca, a ne samo da/ne, da se u statusu vidi KOJA zastita
    blokira — 26.11.2026. odjednom ih je bilo 85 na posve razlicitim
    serverima, a iz "zastita od botova" nije se dalo zakljuciti zasto."""
    if len(tekst) > MEDUZASLON_NAJVISE:
        return ""
    # bez kvacica jer hrvatska varijanta poruke dolazi i s njima i bez njih
    n = bez_kvacica(tekst)
    return next((k for k in MEDUZASLON if k in n), "")


def fetch_content(url, retries=2, tiho=False):
    """Dohvati stranicu. Vraca (tekst, hash, sirovi_html).

    Sirovi HTML sluzi da se u njemu potraze poveznice na PDF natjecaje;
    kod PDF-a je None. Pri neuspjehu vraca (None, None, None).
    Podrzava i HTML i PDF. Pokusava vise puta jer stranice znaju povremeno pasti."""
    global ZADNJI_RAZLOG
    ZADNJI_RAZLOG = ""
    resp = None
    last_error = None
    for attempt in range(retries + 1):
        try:
            resp = requests.get(url, headers=BROWSER_HEADERS,
                                timeout=REQUEST_TIMEOUT, allow_redirects=True,
                                verify=False)
            resp.raise_for_status()
            break
        except requests.RequestException as e:
            last_error = e
            if attempt < retries:
                wait = 3 * (attempt + 1)
                print(f"  . pokusaj {attempt + 1} nije uspio, cekam {wait}s...")
                time.sleep(wait)
            else:
                ZADNJI_RAZLOG = _razlog_greske(e)
                if not tiho:
                    print(f"  ! Greska pri dohvatu nakon {retries + 1} "
                          f"pokusaja: {ZADNJI_RAZLOG} — {e}")
                return None, None, None
    if resp is None:
        ZADNJI_RAZLOG = _razlog_greske(last_error) if last_error else "nepoznato"
        if not tiho:
            print(f"  ! Greska pri dohvatu: {last_error}")
        return None, None, None

    content_type = resp.headers.get("Content-Type", "").lower()

    # Dio hrvatskih stranica ne javlja kodiranje u zaglavlju. requests tada
    # pretpostavi latin-1 i "Natječaj" postane "NatjeÄaj" — model takav tekst
    # cita krivo, a provjera navoda ga vise ne moze naci. Pogodi kodiranje.
    if "charset" not in content_type:
        try:
            resp.encoding = resp.apparent_encoding or resp.encoding
        except Exception:
            pass

    nisko = url.lower().split("?")[0]
    if nisko.endswith(".docx") or "wordprocessingml" in content_type:
        text = tekst_iz_worda(resp.content)
        if not text:
            if not tiho:
                print("  ! Ne mogu procitati Word dokument")
            return None, None, None
        sirovi = None
    elif nisko.endswith(".doc") or content_type.startswith("application/msword"):
        # stari binarni .doc — ne pokusavamo, vidi tekst_iz_worda
        if not tiho:
            print("  ! Stari .doc format se ne cita, preskacem")
        return None, None, None
    elif "pdf" in content_type or nisko.endswith(".pdf"):
        if not PDF_SUPPORT:
            print("  ! PDF stranica, ali 'pypdf' nije instaliran (pip install pypdf)")
            return None, None, None
        try:
            reader = PdfReader(BytesIO(resp.content))
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception as e:
            if not tiho:
                print(f"  ! Ne mogu procitati PDF: {e}")
            return None, None, None
        sirovi = None
    else:
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        text = soup.get_text(separator="\n")
        sirovi = resp.text

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    cleaned = "\n".join(lines)[:MAX_CHARS]
    if not cleaned:
        if not tiho:
            print("  ! Stranica dohvacena ali prazna nakon ciscenja")
        return None, None, None
    poruka = _je_meduzaslon(cleaned)
    if poruka:
        ZADNJI_RAZLOG = (f"zastita od botova: \"{poruka}\", HTTP {resp.status_code}, "
                         f"server {resp.headers.get('server', '?')}")
        if not tiho:
            print("  ! Umjesto stranice je zastitni meduzaslon — "
                  "izvor ide u rucnu provjeru, ne u 'nema natjecaja'")
        return None, None, None
    content_hash = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:16]
    return cleaned, content_hash, sirovi


def bez_kvacica(s):
    """'Natječaj za učenike' -> 'natjecaj za ucenike'.

    Kljucne rijeci nize pisane su bez kvacica, a tekst poveznica nije —
    bez ovoga 'natjeca' nikad ne pronade 'Natječaj'."""
    zamjena = {"č": "c", "ć": "c", "ž": "z", "š": "s", "đ": "d"}
    return "".join(zamjena.get(z, z) for z in str(s).lower())


# Rijeci koje odaju da poveznica vodi na ishod, a ne na natjecaj na koji se
# jos moze prijaviti. Citanje rang-liste kao natjecaja bila bi gadna greska.
NIJE_NATJECAJ = ("rezultat", "rang", "zapisnik", "zakljuc", "odluka",
                 "lista kandidata", "obavijest o rezultat", "ugovor",
                 "izvjes", "pravilnik", "obrazac", "privol", "izjav",
                 "arhiva", "ponisten", "isprav")



def _o_stipendiji(spoj):
    """Govori li naslov poveznice o stipendiji.

    Dio gradova svoju stipendiju ne zove tako: Rovinj dodjeljuje "novcane
    potpore ucenicima i studentima", drugi "pomoc za skolovanje". Trazenje
    same rijeci "stipendija" takve je natjecaje preskakalo.

    "Potpora" se prima samo uz ucenika, studenta ili skolovanje — inace bi
    ulazile i potpore poljoprivrednicima i novorodencadi, kojih je po
    gradskim rubrikama vise nego stipendija."""
    # Trazi se "stipend", ne "stipendij": Varazdinov natjecaj zove se
    # "Natjecaj stipendiranje ucenika i studenata", a "stipendiranje" ne
    # sadrzi "stipendij" — poslije "stipend" ide "r". Zbog toga je grad s
    # otvorenim natjecajem mjesecima bio zaveden kao grad bez natjecaja.
    # Isto propadaju "stipendisti" i "stipendiste". Druge rijeci s nizom
    # "stipend" u hrvatskom nema, pa sira provjera ne pusta nista krivo.
    if "stipend" in spoj or "skolarin" in spoj:
        return True
    if "potpor" in spoj or "pomoc" in spoj:
        return any(k in spoj for k in ("ucenic", "student", "skolovanj", "ucenik"))
    return False


def natjecaj_poveznice(html, baza, maks=2):
    """Nadi poveznice s popisne stranice koje vode na sam natjecaj za stipendiju.

    Vecina gradova nema stranicu 'stipendije' nego rubriku 'javni natjecaji' na
    kojoj stoji samo naslov s poveznicom. Na takvoj stranici nema ni iznosa ni
    roka, pa model s pravom kaze da natjecaja nema — a natjecaj je jedan klik
    dalje. Zato takve poveznice ovdje otvaramo i citamo."""
    kandidati = []
    for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
                         html, re.I | re.S):
        href, tekst = m.group(1), m.group(2)
        if href.lower().startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        pun = _izravni(href, baza)        # ista domena i nije sama popisna stranica
        # priloge (.pdf, .docx) hvata pdf_poveznice, ne ovaj prolaz
        if not pun or pun.lower().split("?")[0].endswith((".pdf", ".docx")):
            continue
        cist = bez_kvacica(re.sub(r"<[^>]+>", " ", tekst))
        spoj = cist + " " + bez_kvacica(href)
        # mora mirisati na stipendiju, a ne na bilo koji javni natjecaj
        if not _o_stipendiji(spoj):
            continue
        if any(k in spoj for k in NIJE_NATJECAJ):
            continue
        if pun not in kandidati:
            kandidati.append(pun)
        if len(kandidati) >= maks:
            break
    return kandidati


# Rezultati natjecaja (rang-liste, bodovne liste). Ljudi ih traze na Googleu
# ("obz stipendije rezultati", "grad osijek stipendije rezultati"), a dosad
# ih stranica zatvorenog natjecaja nije pokazivala. Prihvaca se samo
# poveznica koja nosi OVU skolsku godinu ("2026./2027.", "2026-2027"), da se
# lanjska lista ne pokaze kao ovogodisnja (12/2026).
REZ_RIJECI = ("rang", "rezultat", "bodovn", "konacn", "privremen",
              "lista za stipend", "liste za stipend", "odluka o dodjeli",
              "odluku o dodjeli")


def rezultati_poveznica(html, baza, danas=None):
    """Vrati (url, tekst) poveznice na rezultate ove skolske godine ili (None, None)."""
    if not html:
        return None, None
    danas = danas or date.today()
    y = danas.year if danas.month >= 9 else danas.year - 1
    god = re.compile(rf"{y}\s*[./-]+\s*(?:20)?{(y + 1) % 100:02d}(?!\d)")
    for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
                         html, re.I | re.S):
        href, tekst = m.group(1), m.group(2)
        if href.lower().startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        cist_tekst = re.sub(r"\s+", " ", html_lib.unescape(
            re.sub(r"<[^>]+>", " ", tekst))).strip()
        spoj = bez_kvacica(cist_tekst) + " " + bez_kvacica(href).replace("-", " ")
        spoj_god = bez_kvacica(cist_tekst) + " " + bez_kvacica(href)
        if not _o_stipendiji(spoj):
            continue
        if not any(k in spoj for k in REZ_RIJECI):
            continue
        if not god.search(spoj_god):
            continue
        return urljoin(baza, href), cist_tekst[:160]
    return None, None


# Kad se trazi IZNOS, "odluka" vise nije razlog za preskakanje. Iznosi
# gradskih i zupanijskih stipendija redovito stoje u zasebnom dokumentu
# imena "Odluka o vrsti, broju i mjesecnom iznosu stipendija" — a njega je
# filtar NIJE_NATJECAJ izbacivao jer sadrzi rijec "odluka". Zato su kartice
# Varazdinske zupanije, Bakra i Vodnjana ostajale bez iznosa iako je podatak
# bio u prilogu uz natjecaj koji je scraper vec otvorio.
#
# Ishodi (rezultati, rang-liste, zapisnici) i dalje se preskacu: iz njih bi
# se mogao procitati lanjski iznos kao ovogodisnji.
NIJE_IZNOS = ("rezultat", "rang", "zapisnik", "lista kandidata",
              "obavijest o rezultat", "ugovor", "privol", "izjav",
              "arhiva", "ponisten")


def tekst_iz_worda(podaci):
    """Tekst iz .docx. Vraca "" kad ne ide.

    Gradovi natjecaj objave kao stranicu, a iznos ostave u prilogu — i taj
    prilog nije uvijek PDF. Bakar uz natjecaj drzi "Odluku o stipendijama",
    Varazdinska zupanija isto tako. Dok se citao samo PDF, te su kartice
    ostajale bez iznosa iako je podatak bio jedan klik dalje.

    .docx je zip u kojem tekst stoji u word/document.xml. Cita se bez nove
    ovisnosti: raspakiraj, izbaci oznake, ostavi tekst. Prijelomi odlomaka
    (</w:p>) postaju novi redovi da se recenice ne slijepe u jednu.

    Stari binarni .doc se ovako ne da procitati i namjerno se ne pokusava —
    bolje prazno nego smece koje model procita kao iznos."""
    import zipfile
    from io import BytesIO
    try:
        with zipfile.ZipFile(BytesIO(podaci)) as z:
            xml = z.read("word/document.xml").decode("utf-8", "ignore")
    except Exception:
        return ""
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab[^>]*/>", " ", xml)
    tekst = re.sub(r"<[^>]+>", "", xml)
    tekst = html_lib.unescape(tekst)
    redovi = [r.strip() for r in tekst.splitlines() if r.strip()]
    return "\n".join(redovi)


def pdf_poveznice(html, baza, maks=2, za_iznos=False):
    """Nadi poveznice na PDF koje djeluju kao natjecaj, s iste domene.

    Namjerno preskace rezultate, rang-liste i zapisnike — to nisu natjecaji,
    a citanje starih rezultata kao aktualnog natjecaja bila bi gadna greska.
    Ograniceno na 2 datoteke da se ne prokopa cijela arhiva."""
    kandidati = []
    for m in re.finditer(
            r'<a[^>]+href=["\']([^"\']+\.(?:pdf|docx)[^"\']*)["\']([^>]*)>(.*?)</a>',
            html, re.I | re.S):
        href, tekst = m.group(1), m.group(3)
        pun = urljoin(baza, href)
        if urlparse(pun).netloc != urlparse(baza).netloc:
            continue
        cist = bez_kvacica(re.sub(r"<[^>]+>", " ", tekst))
        spoj = cist + " " + bez_kvacica(href)
        if za_iznos:
            # dokument o iznosu: ili je sam natjecaj, ili odluka/pravilnik
            # koji propisuje visinu
            zanimljiv = (any(k in spoj for k in ("natjeca", "javni poziv",
                                                 "stipend", "poziv"))
                         or (("odluk" in spoj or "visin" in spoj
                              or "iznos" in spoj) and "stipend" in spoj))
            if not zanimljiv or any(k in spoj for k in NIJE_IZNOS):
                continue
        else:
            if not any(k in spoj for k in ("natjeca", "javni poziv",
                                           "stipend", "poziv")):
                continue
            if any(k in spoj for k in NIJE_NATJECAJ):
                continue
        if pun not in kandidati:
            kandidati.append(pun)
        if len(kandidati) >= maks:
            break
    return kandidati


# Koliko je puta koja greska API-ja vracena u ovom prolazu.
#
# Greska pojedinog izvora je normalna i rad se zbog nje ne prekida: jedna
# stranica koja ne odgovara ne smije srusiti citanje ostalih 176. Ali kad se
# ISTA greska ponovi desetak puta, to vise nije izvor nego kvar kod nas.
# 29.10.2026. je promjena modela razbila citanje odgovora
# ('ThinkingBlock' object has no attribute 'text') i palo je svako svjeze
# citanje — a rad je zavrsio zeleno, jer je svaki pad bio "samo jos jedan
# izvor". Dva puta po 25 minuta je otislo prije nego se vidjelo.
GRESKE_API = {}
PRAG_ISTE_GRESKE = 10


def _pitaj_model(client, prompt, model):
    raw = ""
    try:
        response = client.messages.create(
            model=model,
            # 1000 je bilo dovoljno dok je odgovor bio samo JSON. Modeli koji
            # prvo razmisljaju trose isti proracun na razmisljanje, pa im uz
            # staru granicu zna ponestati prostora prije nego dodu do
            # odgovora. Place se samo ono sto se stvarno ispise, pa visa
            # granica ne kosta nista dok nije potrebna.
            max_tokens=4000,
            messages=[{"role": "user", "content": prompt}],
        )
        # Noviji modeli vracaju prvo blok razmisljanja, pa tek onda tekst.
        # Staro `response.content[0].text` je na njima pucalo s
        # "'ThinkingBlock' object has no attribute 'text'" — i to tiho, kao
        # greska pojedinog izvora, pa je rad izgledao uspjesno dok nijedan
        # svjeze procitan izvor nije dao nista. Zato se uzima prvi tekstualni
        # blok, bez obzira koliko ih je ispred njega.
        raw = ""
        for blok in response.content:
            if getattr(blok, "type", "") == "text" and getattr(blok, "text", ""):
                raw = blok.text.strip()
                break
        if not raw:
            print("  ! Model nije vratio tekst")
            return {"greska": "odgovor bez teksta"}
        raw = re.sub(r"^```(json)?|```$", "", raw, flags=re.MULTILINE).strip()
        return json.loads(raw)
    except json.JSONDecodeError:
        print("  ! Model nije vratio valjan JSON")
        return {"greska": "neispravan JSON", "sirovi_odgovor": raw[:300]}
    except Exception as e:
        print(f"  ! Greska API-ja: {e}")
        kljuc = str(e)[:120]
        GRESKE_API[kljuc] = GRESKE_API.get(kljuc, 0) + 1
        return {"greska": str(e)}


def extract_with_claude(client, page_text):
    """Prva razina: rubrika s popisom natjecaja."""
    return _pitaj_model(client, EXTRACTION_PROMPT.format(page_text=page_text), MODEL)


# Koliko je puta skupi model pozvan u ovom prolazu — ispisuje se na kraju,
# da se po racunu ne mora pogadati odakle je dosao.
SKUPIH_POZIVA = 0


def procitaj_natjecaj(client, page_text, samo_jeftino=False):
    """Druga razina: stranica pojedinog natjecaja.

    Prvo pita jeftin model. Vecina natjecaja je obican tekst s iznosom i
    rokom i jeftini ih procita jednako dobro; skupi se zove samo kad jeftini
    ne vrati ni iznos ni rok, dakle kad je stranica stvarno teska. Prije je
    svaka podstranica isla na skupi model, a njih je u jednom prolazu
    sedamdesetak — to je bila najveca stavka na racunu.

    "samo_jeftino" je za trazenje iznosa u prilogu: ondje se trazi jedna
    brojka iz dokumenta koji ju ili ima ili nema, pa se skupi model ne isplati.
    """
    global SKUPIH_POZIVA
    prompt = NATJECAJ_PROMPT.format(page_text=page_text)
    odgovor = _pitaj_model(client, prompt, MODEL)
    if samo_jeftino:
        return odgovor

    # Rok koji se ne da pretvoriti u datum jednako je neupotrebljiv kao da
    # ga nema: natjecaj zavrsi u statusu "PROVJERITI RUCNO" i ne vidi ga
    # nitko. Dosad se skupi model zvao samo kad jeftini ne bi nasao NI
    # iznos NI rok, pa se za takve nije zvao nikad — rok_tekst je postojao,
    # samo je glasio "15 dana od objave" ili "mjesec septembar".
    #
    # Na dan pisanja ovoga takvih je bilo 18 od 24 zaglavljena zapisa, medu
    # njima tri dubrovacka natjecaja zbog kojih cijela Dubrovacko-neretvanska
    # zupanija nije imala nijedan natjecaj na stranici.
    rok = (odgovor.get("rok_tekst") or "").strip()
    # "upotrebljiv" znaci: ili je datum, ili je "N dana od objave" sto se
    # poslije pretvori u datum. Sve ostalo ("mjesec septembar", "12 dana")
    # zavrsi kao PROVJERITI RUCNO.
    upotrebljiv = bool(parse_hr_date(rok)) or bool(RELATIVAN_ROK.search(rok))

    if "greska" not in odgovor:
        if upotrebljiv:
            return odgovor
        if rok:
            razlog = f"procitao rok koji nije datum ({rok[:40]!r})"
        elif odgovor.get("iznos"):
            # Iznos bez roka je cesto opisna stranica programa, ne natjecaj.
            # Takve se ne eskaliraju — bilo bi to desetke poziva po prolazu
            # na stranice na kojima roka ni nema.
            return odgovor
        else:
            razlog = "nije nasao ni iznos ni rok"
    else:
        razlog = "nije odgovorio"

    print(f"  . {MODEL} {razlog} — pitam {MODEL_NATJECAJ}")
    bolji = _pitaj_model(client, prompt, MODEL_NATJECAJ)
    SKUPIH_POZIVA += 1
    if "greska" in bolji and "JSON" not in str(bolji.get("greska")):
        print(f"  ! {MODEL_NATJECAJ} nije odgovorio — ostaje odgovor {MODEL}")
        return odgovor
    return bolji


def parse_hr_date(text):
    """Prepoznaje: '4. studenoga 2025.' | '15.10.2025.' | '2025-10-15' | '15/10/2025'

    Kad u tekstu stoji vise datuma, uzima se POSLJEDNJI. Rok se cesto pise kao
    raspon ("prijave od 14. listopada do 28. listopada") ili kao dva roka u
    jednoj recenici ("30. listopada za ucenike; 20. studenog za studente"). Dok
    se uzimao prvi datum, racunao se pocetak prijava kao rok, pa su natjecaji
    nestajali sa stranice dok su jos trajali: Koprivnicko-krizevacka (stvarni
    rok 18.10.) i Velika Gorica (20.10.) tako se nisu vidjele uopce, a Istarska
    zupanija (28.10.) nestala bi pri sljedecem prolazu.

    Gleda se samo polje 'rok_tekst', koje sadrzi rok i nista drugo, pa posljednji
    datum u njemu nije neki nepovezan datum iz teksta natjecaja."""
    if not text:
        return None
    t = str(text).lower()
    nadeni = []
    for m in re.finditer(r"(\d{1,2})\.?\s+([a-zčćšđž]+)\s+(\d{4})", t):
        day, mon, yr = m.groups()
        month = HR_MONTHS.get(mon)
        if month:
            try: nadeni.append(date(int(yr), month, int(day)))
            except ValueError: pass
    for m in re.finditer(r"(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})", t):
        day, mon, yr = m.groups()
        try: nadeni.append(date(int(yr), int(mon), int(day)))
        except ValueError: pass
    for m in re.finditer(r"(\d{4})-(\d{1,2})-(\d{1,2})", t):
        yr, mon, day = m.groups()
        try: nadeni.append(date(int(yr), int(mon), int(day)))
        except ValueError: pass
    for m in re.finditer(r"(\d{1,2})/(\d{1,2})/(\d{4})", t):
        day, mon, yr = m.groups()
        try: nadeni.append(date(int(yr), int(mon), int(day)))
        except ValueError: pass
    if nadeni:
        return max(nadeni)

    # "do kraja listopada 2026." — zadnji dan tog mjeseca
    m = re.search(r"kraja?\s+([a-zčćšđž]+)\s*(\d{4})", t)
    if m:
        mon, yr = m.groups()
        month = HR_MONTHS.get(mon)
        if month:
            try:
                return date(int(yr), month,
                            calendar.monthrange(int(yr), month)[1])
            except ValueError:
                pass

    # Bez godine: "do 24. listopada", "31. listopada tekuce godine".
    # Godina se pogada, ali samo ako ispadne rok koji je jos pred nama. Bez te
    # ograde bi se godisnji rok iz veljace danas prikazao kao otvoren natjecaj,
    # a on se raspisuje tek za nekoliko mjeseci.
    m = re.search(r"(\d{1,2})\.\s*([a-zčćšđž]+)", t)
    if m:
        day, mon = m.groups()
        month = HR_MONTHS.get(mon)
        if month:
            danas = date.today()
            for godina in (danas.year, danas.year + 1):
                try:
                    kandidat = date(godina, month, int(day))
                except ValueError:
                    break
                razmak = (kandidat - danas).days
                # samo rok koji je jos pred nama, i to najvise dva mjeseca:
                # datum bez godine je cesto datum objave, a ne rok prijave
                if 0 <= razmak <= 60:
                    return kandidat
    return None


# "15 dana od dana objave natjecaja", "20 dana od objave", "8 dana nakon
# objave". Golo "12 dana" se namjerno NE hvata: bez toga od cega se broji,
# svaki izracun bi bio nagadanje.
RELATIVAN_ROK = re.compile(
    r"\b(\d{1,2})\s*(?:\([^)]{1,20}\))?\s*dan[aei]?\b[^.;]{0,40}?"
    r"(?:od\s+(?:dana\s+)?objav|nakon\s+objav|od\s+objav)", re.I)

_OBJAVA_UZORCI = (
    re.compile(r"(?:objavljeno|datum\s+objave|objava)\s*[:\-–]?\s*"
               r"(\d{1,2}\s*\.\s*\d{1,2}\s*\.\s*\d{4})", re.I),
    re.compile(r"(?:objavljeno|datum\s+objave|objava)\s*[:\-–]?\s*"
               r"(\d{1,2}\.?\s+[a-zčćšđž]+\s+\d{4})", re.I),
)


# Mnoge gradske stranice vrte WordPress, koji datum objave stavlja u samu
# adresu: /2026/10/20/natjecaj-za-dodjelu-stipendija/. To je datum objave
# po samoj gradi adrese, ne nagadanje — pouzdaniji od bilo cega u tekstu.
_DATUM_U_ADRESI = re.compile(r"/(20\d\d)/(\d{1,2})/(\d{1,2})(?:/|$)")


def datum_objave(tekst, html="", url=""):
    """Kad je natjecaj objavljen. None kad se ne da pouzdano procitati.

    Redom se gleda ono sto je najmanje podlozno zabuni: datum u adresi,
    strojni podatak u HTML-u, pa izricita oznaka u tekstu. Bilo koji datum
    sa stranice NE dolazi u obzir — na gradskim rubrikama ih ima desetak i
    svaki bi dao drugi rok."""
    m = _DATUM_U_ADRESI.search(url or "")
    if m:
        g, mj, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mj <= 12 and 1 <= d <= 31:
            try:
                return date(g, mj, d)
            except ValueError:
                pass
    for uzorak in (r'<time[^>]+datetime="(\d{4}-\d{2}-\d{2})',
                   r'property="article:published_time"[^>]+content="'
                   r'(\d{4}-\d{2}-\d{2})',
                   r'name="date"[^>]+content="(\d{4}-\d{2}-\d{2})'):
        m = re.search(uzorak, html or "", re.I)
        if m:
            d = parse_hr_date(m.group(1))
            if d:
                return d
    for uzorak in _OBJAVA_UZORCI:
        m = uzorak.search(tekst or "")
        if m:
            d = parse_hr_date(m.group(1))
            if d:
                return d
    return None


def rok_iz_objave(rok_tekst, tekst, html="", url=""):
    """Rok naveden kao "N dana od objave" pretvoren u datum.

    Dok se to nije racunalo, takav natjecaj nije imao rok pa se nigdje nije
    prikazivao — Jastrebarsko, Brodsko-posavska i Sisacko-moslavacka tako
    nisu bili vidljivi nikome, iako su otvoreni.

    Vraca (novi_rok_tekst, odakle) ili (None, None). Na kartici stoji samo
    datum, bez napomene da je izracunat: racun je "N dana od objave" i
    pogrijesi samo ako je datum objave kriv, a to je rijetko. Natuknica da
    datum mozda nije tocan citala bi se kao da se stranici ne moze vjerovati,
    a ne kao preciznost. Porijeklo se pamti u polju "_rok_izracunat" — ne
    prikazuje se, ali po njemu provjera moze javiti takve rokove."""
    m = RELATIVAN_ROK.search(rok_tekst or "")
    if not m:
        return None, None
    dani = int(m.group(1))
    if not 1 <= dani <= 90:
        return None, None
    obj = datum_objave(tekst, html, url)
    if not obj:
        return None, None
    rok = obj + timedelta(days=dani)
    return (f"{rok.day}. {MJESEC_U_RIJECI[rok.month]} {rok.year}.",
            f"{dani} dana od objave {obj.day}.{obj.month}.{obj.year}.")


MJESEC_U_RIJECI = {
    1: "siječnja", 2: "veljače", 3: "ožujka", 4: "travnja", 5: "svibnja",
    6: "lipnja", 7: "srpnja", 8: "kolovoza", 9: "rujna", 10: "listopada",
    11: "studenoga", 12: "prosinca",
}


def _izravni(kandidat, baza):
    """Prihvati poveznicu samo ako je na istoj domeni i razlicita od popisa."""
    if not kandidat:
        return None
    pun = urljoin(baza, str(kandidat).strip())
    if not pun.startswith(("http://", "https://")):
        return None
    if urlparse(pun).netloc != urlparse(baza).netloc:
        return None
    if pun.rstrip("/") == baza.rstrip("/"):
        return None
    return pun


RAZDOBLJA = ("mjesecno", "godisnje", "jednokratno")

# Koliko znakova smije imati oznaka "za" (kome pripada iznos) na kartici.
MAKS_OZNAKA = 60


def sredi_iznose(sirovo, maks=4):
    """Provjeri i ocisti listu iznosa koju je vratio model.

    Model povremeno vrati broj kao "380,00 EUR", razdoblje koje nismo trazili
    ili praznu stavku. Sve sto ne prode provjeru se odbacuje — kriva brojka na
    kartici gora je od nikakve, jer po njoj covjek odlucuje hoce li se prijaviti.
    Doslovni "iznos" ionako ostaje kao zaliha."""
    if not isinstance(sirovo, list):
        return []
    ishod = []
    for s in sirovo[:maks]:
        if not isinstance(s, dict):
            continue
        eur = s.get("eur")
        if isinstance(eur, str):
            # "1.250,50" -> 1250.50 ; "380,00 EUR" -> 380
            t = re.sub(r"[^\d.,]", "", eur).replace(".", "").replace(",", ".")
            try:
                eur = float(t)
            except ValueError:
                continue
        if not isinstance(eur, (int, float)) or not 0 < eur < 10_000_000:
            continue
        razd = str(s.get("razdoblje") or "").strip().lower()
        if razd not in RAZDOBLJA:
            razd = None
        mj = s.get("mjeseci")
        mj = mj if isinstance(mj, int) and 0 < mj <= 60 else None
        za = s.get("za")
        if za:
            za = re.sub(r"\s+", " ", str(za)).strip()
            # Rez na 40 znakova sjekao je usred rijeci ("...doktorskog s"),
            # a oznake poput "studenti poslijediplomskoga doktorskog studija"
            # legitimno su duge. Sada se rez radi na granici rijeci.
            if len(za) > MAKS_OZNAKA:
                za = za[:MAKS_OZNAKA].rsplit(" ", 1)[0].rstrip(" ,;-")
        else:
            za = None
        ishod.append({"eur": round(float(eur), 2), "razdoblje": razd,
                      "mjeseci": mj, "za": za or None, "do": bool(s.get("do"))})
    return ishod


def _za_usporedbu(t):
    """Svedi tekst na golo slovo i broj — mala slova, bez kvacica i interpunkcije.

    Stranice se razlikuju u razmacima, navodnicima i crticama, a model to pri
    prepisivanju uredno ujednaci. Bez ovoga bi gotovo svaki tocan navod pao na
    razmaku ili na drugoj vrsti crtice."""
    t = bez_kvacica(str(t))
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def dokaz_vrijedi(dokaz, tekst_stranice, najmanje=25):
    """Pojavljuje li se navedena recenica doista na stranici.

    Ovo je jedina provjera u cijelom lancu koju model ne moze zaobici govoreci
    uvjerljivo: navod se strojno trazi u tekstu koji je skinut sa stranice.
    Izmisljen iznos trazi i izmisljenu recenicu, a nju usporedba ne nade.

    Vraca True (navod postoji), False (ne postoji) ili None (model ga nije dao,
    pa se nema sto provjeriti)."""
    if not dokaz or not tekst_stranice:
        return None
    d = _za_usporedbu(dokaz)
    if len(d) < najmanje:            # prekratko da bi išta dokazivalo
        return None
    return d in _za_usporedbu(tekst_stranice)


def _brojevi_iz_teksta(t):
    """Svi brojevi koji se pojavljuju u tekstu, u svim razumnim citanjima.

    Hrvatski pise "2.325,00" (tocka za tisuce), izvori na engleskom "3,000".
    Isti niz znamenki zato ide u skup u oba citanja — namjerno popustljivo,
    jer ovo je sito protiv izmisljenih brojki, a ne mjerenje."""
    out = set()
    for m in re.finditer(r"\d[\d.,]*", str(t)):
        s = m.group(0).rstrip(".,")
        kandidati = []
        if "," in s:                       # hrvatski decimalni zarez
            cijeli, _, dec = s.rpartition(",")
            kandidati.append(cijeli.replace(".", "") + "." + dec)
        else:
            kandidati.append(s.replace(".", ""))      # "2.325" -> 2325
        kandidati.append(s.replace(",", ""))          # "3,000" -> 3000
        for k in kandidati:
            try:
                out.add(round(float(k), 2))
            except ValueError:
                pass
    return out


def provjeri_iznose(stavke, doslovno):
    """Zadrzi samo iznose koji se stvarno pojavljuju u tekstu s izvora.

    Provjera oblika hvata neispravan zapis, ali ne i netocan broj: ako model
    procita 380 kao 830, brojka izgleda posve uredno i zavrsi na kartici, gdje
    po njoj covjek odlucuje hoce li se prijaviti. Zato se svaka brojka mora
    naci i u doslovnom tekstu koji je prepisan sa stranice.

    Kad doslovnog teksta nema, nema se s cime usporediti pa se odbacuje sve —
    radije prazno polje nego brojka za koju ne znamo odakle je."""
    if not stavke:
        return [], 0
    nadeni = _brojevi_iz_teksta(doslovno) if doslovno else set()
    ostaje = [s for s in stavke if round(float(s["eur"]), 2) in nadeni]
    return ostaje, len(stavke) - len(ostaje)


def cist_naslov(s, maks=70):
    """Sredi naslov natjecaja da stane na karticu.

    Model povremeno ipak vrati cijeli sluzbeni naslov; ovdje se skrati na
    granici rijeci umjesto da razbije izgled kartice."""
    if not s:
        return None
    s = re.sub(r"\s+", " ", str(s)).strip(" .;:-—")
    if not s:
        return None
    if len(s) > maks:
        rez = s[:maks].rsplit(" ", 1)[0]
        s = (rez or s[:maks]) + "…"
    s = s[0].upper() + s[1:]
    # Gornji strip skida i tocku iza godine, a ona je dio rednog broja:
    # "...2026./2027." je postajalo "...2026./2027". Vrati je.
    if re.search(r"\b(?:19|20)\d\d\.?/(?:(?:19|20)?\d\d)$", s) \
            or re.search(r"\b(?:19|20)\d\d$", s):
        s += "."
    return s


# Rijeci oko kojih se u dugom dokumentu nalazi ono sto nas zanima.
KLJUCNE = ("iznos", "eura", "eur", "kuna", "mjesecn", "mjesečn", "visin",
           "rok", "prijav", "stipendij", "€")


def suzi(tekst, maks):
    """Skrati dugi dokument na dijelove u kojima moze biti iznos ili rok.

    Prilozeni pravilnik zna imati trideset tisuca znakova, a iznos je u dvije
    recenice. Slanje cijelog dokumenta modelu placa se po znaku, pa se salje
    pocetak (ondje je gotovo uvijek naslov i glavnina uvjeta) i prozori oko
    kljucnih rijeci. Kad je dokument ionako kratak, vraca se cijeli."""
    if len(tekst) <= maks:
        return tekst
    glava = maks // 3
    dijelovi = [(0, glava)]
    nisko = bez_kvacica(tekst)
    trazi_od, prozor = glava, 1200
    while sum(b - a for a, b in dijelovi) < maks and trazi_od < len(tekst):
        nadeno = min((p for p in (nisko.find(k, trazi_od) for k in KLJUCNE)
                      if p >= 0), default=-1)
        if nadeno < 0:
            break
        a, b = max(0, nadeno - prozor // 3), nadeno + prozor
        if dijelovi and a <= dijelovi[-1][1]:
            dijelovi[-1] = (dijelovi[-1][0], max(dijelovi[-1][1], b))
        else:
            dijelovi.append((a, b))
        trazi_od = b
    return "\n…\n".join(tekst[a:b] for a, b in dijelovi)[:maks]


def tekst_natjecaja_s_prilozima(url, tiho=True, za_iznos=False, maks_pdf=2):
    """Tekst stranice natjecaja spojen s tekstom njezinih PDF priloga.

    Gradovi rok i naslov stave na stranicu, a iznos ostave u prilozenom
    natjecaju. Bez priloga kartica zavrsi s praznim iznosom iako je podatak
    jedan klik dalje."""
    t, _, html = fetch_content(url, retries=0, tiho=tiho)
    if not t:
        return None, 0
    procitano = 0
    if html and PDF_SUPPORT:
        for pdf_url in pdf_poveznice(html, url, maks=maks_pdf,
                                     za_iznos=za_iznos):
            pdf_t, _, _ = fetch_content(pdf_url, retries=0, tiho=True)
            if pdf_t:
                print(f"  + procitan prilog uz natjecaj: "
                      f"{pdf_url.rsplit('/', 1)[-1][:45]}")
                t = (t + "\n\n--- TEKST IZ PRILOZENOG PDF-a ---\n"
                     + suzi(pdf_t, MAX_CHARS // 2))
                procitano += 1
            time.sleep(1)
    return suzi(t, MAX_CHARS), procitano



def compute_status(rok_tekst, ima_otvoren_natjecaj):
    """Status se racuna PROGRAMSKI, ne prepusta se modelu."""
    if not ima_otvoren_natjecaj:
        return "NEMA AKTIVNOG NATJEČAJA (opća stranica)"
    rok = parse_hr_date(rok_tekst) if rok_tekst else None
    if rok is None:
        return "PROVJERITI RUČNO (rok nije jasno parsiran)"
    today = date.today()
    if rok >= today:
        days = (rok - today).days
        if days <= 14:
            return f"OTVORENO — rok za {days} dana ({rok.isoformat()})"
        return f"OTVORENO (rok {rok.isoformat()})"
    return f"ROK ISTEKAO ({rok.isoformat()}) — čeka se novi ciklus"


def ucitaj_prethodno(putanja=None):
    """Rezultat prethodnog rada, po adresi izvora."""
    putanja = putanja or OUTPUT_JSON
    if not os.path.exists(putanja):
        return {}
    try:
        with open(putanja, "r", encoding="utf-8") as f:
            return {r.get("url"): r for r in json.load(f) if r.get("url")}
    except (json.JSONDecodeError, OSError, AttributeError):
        return {}



def ucitaj_prethodne_dodatne(putanja=None):
    """Dodatni natjecaji prethodnog rada (oni s podstranica), po adresi izvora.

    ucitaj_prethodno pamti jedan zapis po adresi, a izvor kao MZO ili AMPEU
    daje vise natjecaja s iste rubrike. Kad rubrika jednom ne odgovori, glavni
    zapis se zadrzao, a ovi su nestajali: 26.11.2026. tako su sa stranice
    otisle Kina (rok 29.1.) i Makarska (28.2.) jer je server vratio zaslon
    zastite od botova."""
    putanja = putanja or OUTPUT_JSON
    out = {}
    if not os.path.exists(putanja):
        return out
    try:
        with open(putanja, "r", encoding="utf-8") as f:
            for r in json.load(f):
                izvor = r.get("_izvor_url")
                if izvor and r.get("url") != izvor:
                    out.setdefault(izvor, []).append(r)
    except (json.JSONDecodeError, OSError, AttributeError):
        return {}
    return out


# Koliko natjecaja smije doci s jedne rubrike uz onaj glavni. Zagreb ih ima
# pet, Rovinj tri; bez granice bi jedna losa stranica mogla povuci desetke
# poziva modelu.
MAKS_DODATNIH = 3


HR_MJ = ["sijec", "veljac", "ozuj", "travn", "svibn", "lipn", "srpn",
         "kolovoz", "rujn", "listopad", "studen", "prosin"]


def rok_nije_u_tekstu(rok_tekst, tekst, izracunat=False):
    """Je li model izmislio datum roka: dana i mjeseca nema nigdje u tekstu.

    30.11.2026. je za natjecaj Zagrebacke zupanije (raspisan 20.10., rok
    "15 dana od objave u dnevnom listu") upisan rok 12. prosinca 2026., a
    toga datuma na stranici nema. Natjecaj je otisao mailom kao otvoren.
    Izracunat rok (iz datuma objave) se ovdje ne dira."""
    if izracunat or not rok_tekst or not tekst:
        return False
    d = parse_hr_date(rok_tekst)
    if not d:
        return False
    t = bez_kvacica(tekst).lower()
    dan, mj = d.day, d.month
    obrasci = [rf"\b0?{dan}\s*\.\s*0?{mj}\b",
               rf"\b0?{dan}\s*\.?\s*{HR_MJ[mj-1]}"]
    return not any(re.search(p, t) for p in obrasci)


def sastavi_zapis(ime, adresa, kategorija, extracted, tekst_izvora, now,
                  poveznica=None, izvor_url=None):
    """Zapis iz procitanog natjecaja, s istim provjerama kao glavni.

    Postoji zato sto jedna rubrika zna nositi vise natjecaja. Dosad se uzimao
    prvi i stalo se; Rovinj je tako od tri natjecaja pokazivao jedan, a romska
    drzavna stipendija nije se vidjela uopce. Sada svaki dobiva svoj zapis,
    a ova funkcija osigurava da prolazi kroz istu provjeru iznosa i navoda
    kao i glavni — da se popustljivost ne uvuce na sporedni ulaz."""
    ima_otvoren = extracted.get("ima_otvoren_natjecaj", False)
    iznosi, odbaceno = provjeri_iznose(
        sredi_iznose(extracted.get("iznosi")), extracted.get("iznos"))

    if dokaz_vrijedi(extracted.get("dokaz_iznos"), tekst_izvora) is False and iznosi:
        iznosi = []

    r = {
        "naziv": ime,
        "url": adresa,
        "kategorija": kategorija,
        "naslov_natjecaja": cist_naslov(extracted.get("naslov_natjecaja")),
        "iznos": extracted.get("iznos"),
        "iznosi": iznosi,
        "iznos_je_fond": bool(extracted.get("iznos_je_fond")),
        "rok_tekst": extracted.get("rok_tekst"),
        "uvjeti": extracted.get("uvjeti"),
        "upute_za_prijavu": extracted.get("upute_za_prijavu"),
        "napomena": extracted.get("napomena"),
        "poveznica_natjecaj": poveznica,
        "status": ("PROVJERITI RUČNO (datum roka ne postoji u tekstu)"
                   if ima_otvoren and rok_nije_u_tekstu(
                       extracted.get("rok_tekst"), tekst_izvora,
                       bool(extracted.get("_rok_izracunat")))
                   else compute_status(extracted.get("rok_tekst"), ima_otvoren)),
        "zadnje_provjereno": now,
        "_ima_otvoren": ima_otvoren,
        "_dopuna_pokusana": True,
    }
    if izvor_url:
        # Adresa zapisa je adresa samog natjecaja, a ne rubrike s koje je
        # dosao. Bez ovoga stranica ne bi znala kojoj zupaniji pripada, jer
        # tu adresu u sources.json ne bi nasla.
        r["_izvor_url"] = izvor_url
    # Porijeklo izracunatog roka ide uz zapis, ali se ne prikazuje — po njemu
    # provjera javlja rokove koje nitko nije procitao, nego su izvedeni.
    if extracted.get("_rok_izracunat"):
        r["_rok_izracunat"] = extracted["_rok_izracunat"]
    return r, odbaceno


def zadrzi_ako_je_nestao(novi, stari):
    """Ne daj da jedno lose citanje izbrise natjecaj koji jos traje.

    Stranice gradova znaju jednom vratiti praznu ljusku ili samo poruku o
    ucitavanju, a model zna promasiti. Posljedica je bila da natjecaj s rokom
    za dva tjedna nestane sa stranice usred sezone — a to je upravo ono zbog
    cega stranica postoji.

    Zato zapis prezivi neuspjelo citanje sve dok mu rok ne prode. Rok je
    prirodan istek: kad dode, natjecaj ionako odlazi s popisa otvorenih, pa
    zadrzani zapis ne moze zauvijek visjeti."""
    if not stari:
        return novi, False
    if "datum roka ne postoji" in (novi.get("status") or ""):
        return novi, False                      # rok je bio izmisljen — ne cuvaj ga
    if (novi.get("status") or "").startswith("OTVORENO"):
        return novi, False                      # novo citanje je uspjelo
    if not (stari.get("status") or "").startswith("OTVORENO"):
        return novi, False                      # ni prije nije bio otvoren
    rok = parse_hr_date(stari.get("rok_tekst") or "")
    if not rok or rok < date.today():
        return novi, False                      # rok je prosao — neka ode
    zadrzan = dict(stari)
    zadrzan["zadnje_provjereno"] = novi.get("zadnje_provjereno")
    zadrzan["_zadrzan"] = True
    zadrzan["_zadnja_potvrda"] = (stari.get("_zadnja_potvrda")
                                  or stari.get("zadnje_provjereno"))
    return zadrzan, True


def _nepotpun(zapis):
    """Fali li zapisu nesto sto bi novi popravak mogao naci.

    Potpunom zapisu se ne vraca: njemu novo citanje ne moze dati vise, a
    platilo bi se kao da moze."""
    st = zapis.get("status") or ""
    if st.startswith("PROVJERITI"):
        return True
    if not zapis.get("_ima_otvoren"):
        return False
    ima_iznos = bool(zapis.get("iznosi") or (zapis.get("iznos") or "").strip())
    ima_rok = bool(parse_hr_date(zapis.get("rok_tekst") or ""))
    return not (ima_iznos and ima_rok)


def load_cache():
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def save_cache(cache):
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def write_html(results):
    """Napise output.html - otvara se duplim klikom u pregledniku.
    Ovo je radni pregled za tebe, nije javna stranica (to radi web.py)."""
    def status_class(s):
        if s.startswith("OTVORENO"):
            return "otvoreno"
        if s.startswith("ROK ISTEKAO"):
            return "isteklo"
        if s.startswith("GRE"):
            return "greska"
        if s.startswith("PROVJERITI"):
            return "provjeriti"
        return "neaktivno"

    def esc(v):
        if v is None or v == "":
            return "&mdash;"
        return (str(v).replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;").replace('"', "&quot;"))

    order = {"otvoreno": 0, "provjeriti": 1, "greska": 2, "neaktivno": 3, "isteklo": 4}
    rows = sorted(results, key=lambda r: order.get(status_class(r.get("status", "")), 9))

    otvorenih = sum(1 for r in results if r.get("status", "").startswith("OTVORENO"))
    provjera = sum(1 for r in results
                   if r.get("status", "").startswith(("PROVJERITI", "GRE")))

    cards = []
    for r in rows:
        cls = status_class(r.get("status", ""))
        upute = r.get("upute_za_prijavu") or ""
        koraci = "".join(f"<li>{esc(k.strip())}</li>"
                         for k in upute.split("|") if k.strip()) if upute else ""
        cards.append(f"""
    <article class="kartica {cls}">
      <div class="zaglavlje">
        <h2>{esc(r.get('naziv'))}</h2>
        <span class="oznaka {cls}">{esc(r.get('status'))}</span>
      </div>
      <dl>
        <dt>Iznos</dt><dd>{esc(r.get('iznos'))}</dd>
        <dt>Rok</dt><dd>{esc(r.get('rok_tekst'))}</dd>
        <dt>Uvjeti</dt><dd>{esc(r.get('uvjeti'))}</dd>
        <dt>Kategorija</dt><dd>{esc(r.get('kategorija'))}</dd>
      </dl>
      {f'<div class="upute"><strong>Kako se prijaviti</strong><ol>{koraci}</ol></div>' if koraci else ''}
      <a class="izvor" href="{esc(r.get('poveznica_natjecaj') or r.get('url'))}" target="_blank">Otvori sluzbeni natjecaj &rarr;</a>
      <div class="provjereno">Provjereno: {esc(r.get('zadnje_provjereno'))}</div>
    </article>""")

    html = f"""<!DOCTYPE html>
<html lang="hr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>stipendije.hr &mdash; radni pregled</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, "Segoe UI", Roboto, sans-serif;
         margin: 0; padding: 2rem 1rem; background: #f4f5f7; color: #1a1a1a; }}
  .omot {{ max-width: 900px; margin: 0 auto; }}
  h1 {{ font-size: 1.6rem; margin: 0 0 .3rem; }}
  .podnaslov {{ color: #666; margin-bottom: 1.5rem; font-size: .9rem; }}
  .sazetak {{ display: flex; gap: 1rem; flex-wrap: wrap; margin-bottom: 2rem; }}
  .broj {{ background: #fff; border-radius: 8px; padding: .8rem 1.2rem;
           border: 1px solid #e0e0e0; }}
  .broj b {{ display: block; font-size: 1.6rem; }}
  .broj span {{ font-size: .8rem; color: #666; }}
  .kartica {{ background: #fff; border-radius: 10px; padding: 1.2rem;
              margin-bottom: 1rem; border: 1px solid #e0e0e0;
              border-left: 5px solid #ccc; }}
  .kartica.otvoreno {{ border-left-color: #1a9c4a; }}
  .kartica.isteklo {{ border-left-color: #c0392b; opacity: .65; }}
  .kartica.greska {{ border-left-color: #e67e22; }}
  .kartica.provjeriti {{ border-left-color: #e6b800; }}
  .zaglavlje {{ display: flex; justify-content: space-between;
                align-items: flex-start; gap: 1rem; flex-wrap: wrap; }}
  h2 {{ font-size: 1.05rem; margin: 0 0 .6rem; }}
  .oznaka {{ font-size: .72rem; padding: .25rem .6rem; border-radius: 20px;
             white-space: nowrap; font-weight: 600; }}
  .oznaka.otvoreno {{ background: #d8f3e2; color: #0d6b32; }}
  .oznaka.isteklo {{ background: #fadbd8; color: #922b21; }}
  .oznaka.greska {{ background: #fdebd0; color: #a04000; }}
  .oznaka.provjeriti {{ background: #fcf3cf; color: #7d6608; }}
  .oznaka.neaktivno {{ background: #eee; color: #555; }}
  dl {{ display: grid; grid-template-columns: 110px 1fr; gap: .35rem 1rem;
        margin: .5rem 0; font-size: .9rem; }}
  dt {{ color: #777; }}
  dd {{ margin: 0; }}
  .upute {{ background: #f8f9fa; border-radius: 6px; padding: .8rem;
            margin: .8rem 0; font-size: .88rem; }}
  .upute ol {{ margin: .5rem 0 0; padding-left: 1.2rem; }}
  .upute li {{ margin-bottom: .3rem; }}
  .izvor {{ display: inline-block; margin-top: .5rem; color: #1558d6;
            text-decoration: none; font-size: .9rem; }}
  .izvor:hover {{ text-decoration: underline; }}
  .provjereno {{ font-size: .75rem; color: #999; margin-top: .6rem; }}
</style>
</head>
<body>
<div class="omot">
  <h1>stipendije.hr &mdash; radni pregled izvora</h1>
  <p class="podnaslov">Automatski generirano {datetime.now().strftime('%d.%m.%Y. u %H:%M')}
     &middot; {len(results)} izvora</p>
  <div class="sazetak">
    <div class="broj"><b>{otvorenih}</b><span>trenutno otvorenih</span></div>
    <div class="broj"><b>{provjera}</b><span>treba provjeriti</span></div>
    <div class="broj"><b>{len(results)}</b><span>ukupno izvora</span></div>
  </div>
  {"".join(cards)}
</div>
</body>
</html>"""

    with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="ignoriraj cache, obradi sve")
    ap.add_argument("--samo", metavar="TEKST",
                    help="obradi samo izvore ciji naziv ili url sadrze TEKST "
                         "(za probu na jednom izvoru, bez trosenja na svih 120)")
    ap.add_argument("--limit", type=int, metavar="N",
                    help="obradi najvise N izvora")
    args = ap.parse_args()

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("GRESKA: nedostaje ANTHROPIC_API_KEY.")
        print("Postavi s: export ANTHROPIC_API_KEY='sk-ant-...'")
        sys.exit(1)

    if not os.path.exists(SOURCES_FILE):
        print(f"GRESKA: {SOURCES_FILE} ne postoji.")
        sys.exit(1)

    if anthropic is None:
        print("GRESKA: nedostaje 'anthropic' paket. Instaliraj s: pip install anthropic")
        sys.exit(1)
    client = anthropic.Anthropic(api_key=api_key)
    with open(SOURCES_FILE, "r", encoding="utf-8") as f:
        sources = json.load(f)

    # Proba na dijelu izvora NE smije prepisati output.json — inace bi stranica
    # ostala samo s tih par izvora. Zato se u probnom radu nista ne zapisuje.
    proba = bool(args.samo or args.limit)
    if args.samo:
        t = bez_kvacica(args.samo)
        sources = [s for s in sources
                   if t in bez_kvacica(s.get("naziv", ""))
                   or t in bez_kvacica(s.get("url", ""))]
        if not sources:
            print(f"Nijedan izvor ne odgovara '{args.samo}'.")
            sys.exit(1)
    if args.limit:
        sources = sources[:args.limit]
    if proba:
        print(f"PROBNI RAD na {len(sources)} izvora — "
              f"output.json/csv/html i cache se NE mijenjaju.\n")

    cache = {} if args.force else load_cache()
    prethodno = ucitaj_prethodno()
    prethodni_dodatni = ucitaj_prethodne_dodatne()
    zadrzanih = 0
    results, needs_review, skipped = [], [], 0
    pdf_procitano = 0
    drugih_poziva = 0        # koliko je dodatnih poziva modelu otislo na podstranice
    nadeno_drugim = 0        # koliko je natjecaja naden tek na drugoj razini
    dopunjenih_iznosa = 0
    izracunatih_rokova = 0   # iznos naknadno dohvacen iz samog natjecaja
    odbacenih_iznosa = 0     # brojke koje se nisu poklopile s tekstom izvora
    pao_dokaz_iznos = 0      # iznos ugasen jer navedene recenice nema na stranici
    pao_dokaz_rok = 0        # rok bez potvrde u tekstu — samo se prijavljuje
    bez_dokaza = 0           # model uopce nije dao navod
    granica_javljena = False

    if not PDF_SUPPORT:
        print("NAPOMENA: 'pypdf' nije instaliran — PDF natjecaji ce biti preskoceni.")
        print("Instaliraj s: pip install pypdf\n")

    print(f"Obradujem {len(sources)} izvora...\n")

    for i, src in enumerate(sources, 1):
        name, url = src["naziv"], src["url"]
        print(f"[{i}/{len(sources)}] {name}")

        text, content_hash, sirovi = fetch_content(url)
        now = datetime.now().isoformat(timespec="minutes")

        if text is None:
            r = {"naziv": name, "url": url, "kategorija": src.get("kategorija", ""),
                 "status": ("GREŠKA — stranica nedostupna "
                            f"({ZADNJI_RAZLOG or 'nepoznato'}), provjeriti ručno"),
                 "zadnje_provjereno": now}
            r, zadrzan = zadrzi_ako_je_nestao(r, prethodno.get(url))
            if zadrzan:
                zadrzanih += 1
                print(f"  = stranica nedostupna, ali rok jos traje -> zadrzan "
                      f"zapis od {r.get('_zadnja_potvrda')}")
            results.append(r); needs_review.append(r)
            # i natjecaji s podstranica iste rubrike, dok im rok traje
            for stari in prethodni_dodatni.get(url, []):
                dz, ok = zadrzi_ako_je_nestao(
                    {"status": "GREŠKA", "zadnje_provjereno": now}, stari)
                if ok:
                    zadrzanih += 1
                    results.append(dz)
                    print(f"  = zadrzan i {str(dz.get('naslov_natjecaja'))[:50]}")
            continue

        # Ako je natjecaj samo najavljen, a sam tekst je u PDF-u iza poveznice,
        # dohvati i taj PDF i spoji ga s tekstom stranice.
        if sirovi and PDF_SUPPORT:
            for pdf_url in pdf_poveznice(sirovi, url):
                pdf_text, _, _ = fetch_content(pdf_url, retries=0, tiho=True)
                if pdf_text:
                    print(f"  + procitan PDF: {pdf_url.rsplit('/', 1)[-1][:50]}")
                    text = (text + "\n\n--- TEKST IZ PRILOZENOG PDF-a ---\n"
                            + pdf_text)[:MAX_CHARS * 2]
                    pdf_procitano += 1
                time.sleep(1)
            # hash se racuna nakon spajanja da cache prati i sadrzaj PDF-a
            content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

        kljuc = f"v{VERZIJA_EKSTRAKCIJE}:{content_hash}"
        cached = cache.get(url)
        # Otvoren natjecaj s rokom, ali bez iznosa, kojemu iznos nikad nismo
        # pokusali naci u samom natjecaju — takav zapis ne valja preskociti.
        # Inace bi popravak vrijedio tek za stranice koje se u meduvremenu
        # promijene, a stare kartice zauvijek ostale prazne.
        if cached and cached.get("hash") == kljuc:
            _c = cached["result"]
            if (_c.get("_ima_otvoren") and _c.get("rok_tekst")
                    and not _c.get("iznos")
                    and not _c.get("_dopuna_pokusana")):
                print("  . iz kesa, ali bez iznosa — trazim ga u natjecaju")
                cached = None
            elif cached.get("dopuna", 0) < VERZIJA_DOPUNE and _nepotpun(_c):
                print("  . popravljen nacin citanja — citam iznova")
                cached = None
        if cached and cached.get("hash") == kljuc:
            r = dict(cached["result"])
            r["zadnje_provjereno"] = now
            # status se PONOVO racuna jer se datum promijenio i ako se stranica nije
            r["status"] = compute_status(r.get("rok_tekst"), r.get("_ima_otvoren", False))
            results.append(r)
            # Uz glavni zapis kes nosi i ostale natjecaje s iste rubrike.
            # Bez ovoga bi nestali cim bi se stranica procitala iz kesa.
            for dr in cached.get("dodatni") or []:
                dr = dict(dr)
                dr["zadnje_provjereno"] = now
                dr["status"] = compute_status(dr.get("rok_tekst"),
                                              dr.get("_ima_otvoren", False))
                results.append(dr)
                if "PROVJERITI" in dr["status"]:
                    needs_review.append(dr)
            skipped += 1
            print(f"  = nepromijenjeno (cache) -> {r['status']}")
            if "PROVJERITI" in r["status"]:
                needs_review.append(r)
            continue

        extracted = extract_with_claude(client, text)

        if "greska" in extracted:
            r = {"naziv": name, "url": url, "kategorija": src.get("kategorija", ""),
                 "status": f"GREŠKA — {extracted['greska']}, provjeriti ručno",
                 "zadnje_provjereno": now}
            r, zadrzan = zadrzi_ako_je_nestao(r, prethodno.get(url))
            if zadrzan:
                zadrzanih += 1
                print(f"  = model nije uspio, ali rok jos traje -> zadrzan "
                      f"zapis od {r.get('_zadnja_potvrda')}")
            results.append(r); needs_review.append(r)
            time.sleep(DELAY_SEC)
            continue

        ima_otvoren = extracted.get("ima_otvoren_natjecaj", False)
        izvor_natjecaja = None
        odbaceno_ovdje = 0
        # tekst iz kojeg je podatak stvarno izvucen — prema njemu se provjerava
        # navod; kad drugi prolaz uspije, to vise nije popisna stranica
        tekst_izvora = text

        # --- drugi prolaz: popisna stranica, natjecaj jedan klik dalje ---
        # Ako popisna stranica nije dala natjecaj s rokom, otvori do dvije
        # poveznice koje na njoj izgledaju kao natjecaj za stipendiju. Tek ako
        # ni ondje nema roka, ostaje "nema aktivnog natjecaja".
        pricuva = None
        dodatni_izvori = []          # (procitano, adresa, tekst) za ostale natjecaje
        # Rubrika s vise natjecaja: prvi ide kao glavni zapis, ostali dobivaju
        # svoj. Prije se stalo na prvome, pa je Rovinj od tri natjecaja
        # pokazivao jedan, a romska drzavna stipendija nijedan.
        veze = natjecaj_poveznice(sirovi, url, maks=4) if sirovi else []
        trazi_jos = len(veze) > 1
        if veze and (trazi_jos or not (ima_otvoren and extracted.get("rok_tekst"))):
            for pod_url in veze:
                if drugih_poziva >= MAKS_DRUGI_PROLAZ:
                    if not granica_javljena:
                        print(f"  ! dosegnuta granica od {MAKS_DRUGI_PROLAZ} "
                              f"dodatnih poziva — drugi prolaz se dalje preskace")
                        granica_javljena = True
                    break
                pod_text, _, pod_html = fetch_content(pod_url, retries=0, tiho=True)
                time.sleep(1)
                if not pod_text:
                    continue

                # Na podstranici natjecaja iznos cesto nije u tekstu nego u
                # prilozenom PDF-u ("dostupan je u prilozenim dokumentima").
                # Prva razina vec cita PDF-ove; bez ovoga bi druga ostala bez
                # njih i natjecaj bi zavrsio na stranici bez iznosa.
                if pod_html and PDF_SUPPORT:
                    for pdf_url in pdf_poveznice(pod_html, pod_url):
                        pdf_text, _, _ = fetch_content(pdf_url, retries=0, tiho=True)
                        if pdf_text:
                            print(f"  + procitan prilog uz natjecaj: "
                                  f"{pdf_url.rsplit('/', 1)[-1][:45]}")
                            pod_text = (pod_text
                                        + "\n\n--- TEKST IZ PRILOZENOG PDF-a ---\n"
                                        + pdf_text)[:MAX_CHARS * 2]
                            pdf_procitano += 1
                        time.sleep(1)

                pod = procitaj_natjecaj(client, pod_text)
                drugih_poziva += 1
                time.sleep(DELAY_SEC)
                if "greska" in pod:
                    continue
                if not pod.get("ima_otvoren_natjecaj"):
                    continue
                if pod.get("rok_tekst"):
                    if not (ima_otvoren and extracted.get("rok_tekst")):
                        print(f"  + natjecaj nadem na podstranici: {pod_url[:70]}")
                        extracted = pod
                        ima_otvoren = True
                        izvor_natjecaja = pod_url
                        tekst_izvora = pod_text
                        nadeno_drugim += 1
                        continue
                    # Podstranica zna biti bas onaj natjecaj koji je rubrika
                    # vec dala. Isti naslov i isti rok znaci isti natjecaj.
                    isti = (bez_kvacica(pod.get("naslov_natjecaja") or "")
                            == bez_kvacica(extracted.get("naslov_natjecaja") or "")
                            and pod.get("rok_tekst") == extracted.get("rok_tekst"))
                    if not isti and len(dodatni_izvori) < MAKS_DODATNIH:
                        print(f"  + jos jedan natjecaj na istoj rubrici: "
                              f"{pod_url[:60]}")
                        dodatni_izvori.append((pod, pod_url, pod_text))
                    continue
                # Natjecaj bez citljivog roka nije bezvrijedan — ide u pricuvu.
                # Ako nijedna druga poveznica ne da bolji, uzet ce se ovaj i
                # zavrsiti kao "provjeriti rucno", sto je posteno: postoji, ali
                # mu ne znamo rok. Prije se u tom slucaju gubio bez traga.
                if pricuva is None:
                    pricuva = (pod, pod_url, pod_text)

        if pricuva is not None and not ima_otvoren:
            pod, pod_url, pod_text = pricuva
            print(f"  + natjecaj bez citljivog roka: {pod_url[:60]}")
            extracted, ima_otvoren = pod, True
            izvor_natjecaja, tekst_izvora = pod_url, pod_text
            nadeno_drugim += 1

        # --- dopuna: natjecaj ima rok, ali nema iznos ---
        # Prvi prolaz cita rubriku na kojoj stoji naslov i rok; iznos je cesto
        # tek u samom natjecaju ili u njegovu PDF prilogu. Dosad se u tom
        # slucaju drugi prolaz uopce nije pokretao, pa je kartica ostajala bez
        # iznosa iako je podatak bio jedan klik dalje.
        tekst_za_iznos = tekst_izvora
        dopuna_pokusana = False
        veze_za_iznos = []
        if not izvor_natjecaja:
            izravna = _izravni(extracted.get("poveznica_natjecaj"), url)
            if izravna:
                veze_za_iznos.append((izravna, True))
            # Model cesto ne vrati poveznicu iako sam kaze da "tekst natjecaja
            # stoji na podstranici". Tada posegni za istim trazilom poveznica
            # kojim se sluzi drugi prolaz — ondje su iznosi koji su nam dosad
            # izmicali (MZO, Krapinsko-zagorska...). Pogodena poveznica se
            # prihvaca samo ako joj se rok poklapa s vec procitanim, da iznos
            # s tudeg natjecaja ne zavrsi na ovoj kartici.
            if sirovi:
                for kandidat in natjecaj_poveznice(sirovi, url):
                    if kandidat not in [v for v, _ in veze_za_iznos]:
                        veze_za_iznos.append((kandidat, False))

        if (ima_otvoren and extracted.get("rok_tekst")
                and not extracted.get("iznos") and not izvor_natjecaja):
            nas_rok = parse_hr_date(extracted.get("rok_tekst"))
            for veza_natjecaja, od_modela in veze_za_iznos:
                if drugih_poziva >= MAKS_DRUGI_PROLAZ:
                    break
                pod_text, koliko = tekst_natjecaja_s_prilozima(
                    veza_natjecaja, za_iznos=True, maks_pdf=3)
                pdf_procitano += koliko
                if not pod_text:
                    continue
                dop = procitaj_natjecaj(client, pod_text)
                drugih_poziva += 1
                time.sleep(DELAY_SEC)
                if "greska" in dop or not dop.get("iznos"):
                    continue
                pod_rok = parse_hr_date(dop.get("rok_tekst"))
                # pogodena poveznica mora dokazati da je isti natjecaj;
                # poveznici koju je dao model vjerujemo osim ako se rokovi sudare
                if od_modela:
                    isti = pod_rok is None or pod_rok == nas_rok
                else:
                    isti = pod_rok is not None and pod_rok == nas_rok
                if not isti:
                    print(f"  . preskocen iznos s {veza_natjecaja[:55]} "
                          f"(rok {pod_rok} nije nas {nas_rok})")
                    continue
                print(f"  + iznos dohvacen iz natjecaja: "
                      f"{str(dop.get('iznos'))[:50]}")
                for polje in ("iznos", "iznosi", "iznos_je_fond",
                              "dokaz_iznos"):
                    extracted[polje] = dop.get(polje)
                for polje in ("upute_za_prijavu", "uvjeti"):
                    if not extracted.get(polje) and dop.get(polje):
                        extracted[polje] = dop.get(polje)
                izvor_natjecaja = veza_natjecaja
                tekst_za_iznos = pod_text
                dopunjenih_iznosa += 1
                break

        # Natjecaj je procitan u drugom prolazu, ali iznosa u njemu nema.
        # Dosad se tu stalo. Iznos je medutim cesto u dokumentu koji uz
        # natjecaj stoji kao prilog ("Odluka o ... mjesecnom iznosu
        # stipendija"), a taj se prilog pri prvom citanju preskakao. Otvori
        # istu stranicu jos jednom, ovaj put i s takvim prilozima.
        if (ima_otvoren and extracted.get("rok_tekst")
                and not extracted.get("iznos") and izvor_natjecaja
                and drugih_poziva < MAKS_DRUGI_PROLAZ):
            pod_text, koliko = tekst_natjecaja_s_prilozima(
                izvor_natjecaja, za_iznos=True, maks_pdf=3)
            pdf_procitano += koliko
            if pod_text and koliko:
                dop = procitaj_natjecaj(client, pod_text, samo_jeftino=True)
                drugih_poziva += 1
                time.sleep(DELAY_SEC)
                if "greska" not in dop and dop.get("iznos"):
                    # rok se ne provjerava: tekst je s iste adrese s koje je
                    # natjecaj vec procitan, pa ne moze biti tudi natjecaj
                    print(f"  + iznos iz priloga uz natjecaj: "
                          f"{str(dop.get('iznos'))[:50]}")
                    for polje in ("iznos", "iznosi", "iznos_je_fond",
                                  "dokaz_iznos"):
                        extracted[polje] = dop.get(polje)
                    tekst_za_iznos = pod_text
                    dopunjenih_iznosa += 1

        # Zabiljezi da je za ovaj sadrzaj stranice ucinjeno sve sto se moze.
        # Vrijedi i kad nije bilo kamo kliknuti, i kad je natjecaj vec procitan
        # u drugom prolazu pa u njemu naprosto nema iznosa (Vodnjan, Chevening).
        # Bez toga bi kes takav izvor propustao pri svakom radu i svaki put
        # placao isto citanje s istim ishodom.
        if (ima_otvoren and extracted.get("rok_tekst")
                and not extracted.get("iznos")):
            dopuna_pokusana = True

        # Rok naveden kao "N dana od objave" ovdje postaje datum. Radi se
        # tek na kraju, kad je poznato iz kojeg je teksta podatak dosao.
        if (ima_otvoren and extracted.get("rok_tekst")
                and not parse_hr_date(extracted.get("rok_tekst"))):
            # Adresa samog natjecaja, ne rubrike: datum je u njoj
            # (/2026/10/20/...), a rubrika ga nema.
            nov, odakle = rok_iz_objave(
                extracted["rok_tekst"], tekst_izvora, sirovi or "",
                (izvor_natjecaja or _izravni(extracted.get("poveznica_natjecaj"), url)
                 or url or ""))
            if nov:
                print(f"  + rok izracunat iz datuma objave: {nov} ({odakle})")
                extracted["_rok_izracunat"] = odakle
                extracted["rok_tekst"] = nov
                izracunatih_rokova += 1

        status = compute_status(extracted.get("rok_tekst"), ima_otvoren)

        iznosi, odbaceno_ovdje = provjeri_iznose(
            sredi_iznose(extracted.get("iznosi")), extracted.get("iznos"))
        if odbaceno_ovdje:
            print(f"  ! odbacenih iznosa: {odbaceno_ovdje} "
                  f"(brojka se ne pojavljuje u tekstu izvora)")
            odbacenih_iznosa += odbaceno_ovdje

        # --- navod mora postojati na stranici ---
        # Novac se gasi odmah: krivi iznos je gori od nikakvog, a kartica ima
        # pristojno "nije naveden" za taj slucaj.
        ok_iznos = dokaz_vrijedi(extracted.get("dokaz_iznos"), tekst_za_iznos)
        if ok_iznos is False and iznosi:
            print("  ! iznos odbacen — navedena recenica ne postoji na stranici")
            iznosi = []
            pao_dokaz_iznos += 1
        elif ok_iznos is None and iznosi:
            bez_dokaza += 1

        # Rok se NE gasi: bez njega bi otvoren natjecaj nestao sa stranice, a
        # to je gore od dvojbenog datuma. Umjesto toga ide u prijavu za pregled.
        ok_rok = dokaz_vrijedi(extracted.get("dokaz_rok"), tekst_izvora)
        if ok_rok is False and extracted.get("rok_tekst"):
            print("  ! rok bez potvrde u tekstu — ide na rucnu provjeru")
            pao_dokaz_rok += 1
        if ima_otvoren and rok_nije_u_tekstu(
                extracted.get("rok_tekst"), tekst_izvora,
                bool(extracted.get("_rok_izracunat"))):
            print("  ! datum roka ne postoji u tekstu — nije objavljen, ide u za-pregled")
            status = "PROVJERITI RUČNO (datum roka ne postoji u tekstu)"

        r = {
            "naziv": name, "url": url, "kategorija": src.get("kategorija", ""),
            # naslov samog natjecaja; kartica ga pokazuje umjesto imena izvora,
            # jer se natjecaj sve cesce nalazi na podstranici drugog imena
            "naslov_natjecaja": cist_naslov(extracted.get("naslov_natjecaja")),
            "iznos": extracted.get("iznos"),
            # isti podatak rastavljen na brojke, da kartica moze prikazati
            # sve stipendije u istom obliku i da se daju usporedivati;
            # svaka brojka mora se naci i u doslovnom tekstu s izvora
            "iznosi": iznosi,
            "iznos_je_fond": bool(extracted.get("iznos_je_fond")),
            "rok_tekst": extracted.get("rok_tekst"),
            "uvjeti": extracted.get("uvjeti"),
            "upute_za_prijavu": extracted.get("upute_za_prijavu"),
            "napomena": extracted.get("napomena"),
            # ako je natjecaj nadem na podstranici, ona JE izravna poveznica
            "poveznica_natjecaj": (izvor_natjecaja
                                   or _izravni(extracted.get("poveznica_natjecaj"), url)),
            "status": status,
            "zadnje_provjereno": now,
            "_ima_otvoren": ima_otvoren,
            # Zabiljezi da smo iznos vec pokusali dohvatiti iz samog natjecaja.
            # Bez toga bi se kartica bez iznosa citala iznova pri svakom radu,
            # a s time se pokusaj dogodi tocno jednom po sadrzaju stranice.
            "_dopuna_pokusana": dopuna_pokusana,
        }
        # Porijeklo izracunatog roka. Ne prikazuje se nigdje; sluzi provjeri
        # da javi rokove koje nitko nije procitao nego su izvedeni.
        if extracted.get("_rok_izracunat"):
            r["_rok_izracunat"] = extracted["_rok_izracunat"]
        rez_url, rez_tekst = rezultati_poveznica(sirovi, url)
        if rez_url:
            r["rezultati_url"], r["rezultati_tekst"] = rez_url, rez_tekst
            print(f"  + rezultati: {rez_tekst}")
        # Natjecaj koji je jucer bio otvoren, a danas ga citanje ne vidi, ne
        # smije nestati dok mu rok ne prode — vidi zadrzi_ako_je_nestao.
        r, zadrzan = zadrzi_ako_je_nestao(r, prethodno.get(url))
        if zadrzan:
            zadrzanih += 1
            print(f"  = citanje ga vise ne vidi, ali rok jos traje -> zadrzan "
                  f"zapis od {r.get('_zadnja_potvrda')}")
            status = r.get("status") or status

        results.append(r)

        # Ostali natjecaji s iste rubrike. Svaki dobiva zapis na vlastitoj
        # adresi, pa se u arhivi i na stranici vodi zasebno — kao sto i jest
        # zaseban natjecaj, s vlastitim rokom i iznosom.
        dodatni_zapisi = []
        for pod, pod_url, pod_text in dodatni_izvori:
            dr, odb = sastavi_zapis(name, pod_url, src.get("kategorija", ""),
                                    pod, pod_text, now,
                                    poveznica=pod_url, izvor_url=url)
            odbacenih_iznosa += odb
            dodatni_zapisi.append(dr)
            results.append(dr)
            print(f"  -> uz to: {dr['status'][:50]}  ({dr.get('naslov_natjecaja') or ''}" + ")")
            if "PROVJERITI" in dr["status"] or "GREŠKA" in dr["status"]:
                needs_review.append(dr)

        cache[url] = {"hash": kljuc, "dopuna": VERZIJA_DOPUNE,
                      "result": r, "dodatni": dodatni_zapisi}

        if "PROVJERITI" in status or "GREŠKA" in status or ok_rok is False or zadrzan:
            needs_review.append(r)

        print(f"  -> {status}")
        time.sleep(DELAY_SEC)

    if proba:
        print(f"\n{'='*50}")
        print("PROBNI RAD — nista nije zapisano. Rezultat:")
        for r in results:
            print(f"  {r.get('status','')[:60]}")
            print(f"     {r.get('naziv','')}")
            if r.get("rok_tekst"):
                print(f"     rok: {r['rok_tekst']}   iznos: {r.get('iznos')}")
            if r.get("poveznica_natjecaj"):
                print(f"     natjecaj: {r['poveznica_natjecaj']}")
        return

    save_cache(cache)

    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    fields = ["naziv", "naslov_natjecaja", "url", "kategorija", "iznos",
              "iznos_je_fond", "rok_tekst", "uvjeti",
              "upute_za_prijavu", "napomena", "poveznica_natjecaj",
              "status", "zadnje_provjereno"]
    # utf-8-sig = UTF-8 s BOM oznakom -> Excel na Windowsu ispravno prikaze kvacice.
    # "sep=," u prvom retku -> Excel razdvoji podatke po stupcima umjesto da sve
    # nagura u stupac A (hrvatski Windows inace ocekuje tocka-zarez).
    with open(OUTPUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        f.write("sep=,\n")
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader(); w.writerows(results)

    write_html(results)

    otvoreni = [r for r in results if r.get("status", "").startswith("OTVORENO")]

    print(f"\n{'='*50}")
    print(f"Spremljeno: {OUTPUT_HTML}  <-- OTVORI OVU DATOTEKU")
    print(f"           {OUTPUT_JSON}, {OUTPUT_CSV}")
    print(f"Ukupno izvora:        {len(results)}")
    print(f"Preskoceno (cache):   {skipped}")
    print(f"Procitanih PDF-ova:   {pdf_procitano}")
    print(f"Dodatnih poziva:      {drugih_poziva} (drugi prolaz po podstranicama)")
    # Skupi model je glavna stavka na racunu; ako ovaj broj skoci,
    # skocit ce i racun, pa neka se vidi u zapisniku svakog prolaza.
    print(f"Poziva skupom modelu: {SKUPIH_POZIVA} ({MODEL_NATJECAJ})")
    print(f"Nadeno tek 2. razinom:{nadeno_drugim}")
    print(f"Iznos iz natjecaja:   {dopunjenih_iznosa} (rok bio na rubrici, iznos u natjecaju)")
    print(f"Rok iz datuma objave: {izracunatih_rokova} (\"N dana od objave\")")
    print(f"Odbacenih iznosa:     {odbacenih_iznosa} "
          f"(brojka se nije nasla u tekstu izvora)")
    print(f"Zadrzano unatoc promasaju: {zadrzanih} "
          f"(rok jos traje, cekaju potvrdu)")
    print(f"--- provjera navoda ---")
    print(f"Iznos bez potvrde:    {pao_dokaz_iznos} (ugasen)")
    print(f"Rok bez potvrde:      {pao_dokaz_rok} (prijavljen, ostaje vidljiv)")
    print(f"Model nije dao navod: {bez_dokaza} (podatak zadrzan)")
    print(f"TRENUTNO OTVORENIH:   {len(otvoreni)}")
    print(f"Treba rucnu provjeru: {len(needs_review)}")
    if otvoreni:
        print("\nOTVORENE STIPENDIJE:")
        for r in otvoreni:
            print(f"  + {r['naziv']}: {r['status']}")
    if needs_review:
        print("\nZA RUCNU PROVJERU:")
        for r in needs_review:
            print(f"  - {r['naziv']}: {r['status']}")

    # Namjerno tek ovdje, nakon sto su output.json i .cache.json vec
    # zapisani: procitano se ne baca, a rad svejedno pada pa se stranica ne
    # pregraduje s polovicnim podacima i kvar se vidi u Actionsima.
    if GRESKE_API:
        poruka, koliko = max(GRESKE_API.items(), key=lambda t: t[1])
        if koliko >= PRAG_ISTE_GRESKE:
            print(f"\n{'='*50}")
            print(f"ZAUSTAVLJAM: ista greska API-ja ponovila se {koliko} puta")
            print(f"  {poruka}")
            print("Ovo nije kvar pojedinog izvora nego citanja odgovora "
                  "ili pristupa modelu.")
            print("Podaci i predmemorija su spremljeni; stranica nije "
                  "pregradena.")
            sys.exit(1)


if __name__ == "__main__":
    main()
