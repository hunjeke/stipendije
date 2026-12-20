# -*- coding: utf-8 -*-
"""
obavijesti.py — prijava na obavijesti o novim natjecajima mailom

Stranica je besmislena bez servisa koji prima prijave, pa se gradi tek kad
je BREVO_FORMA popunjena. Dok nije, web.py ju preskace i nigdje ne stoji
poveznica na nju — bolje da ne postoji nego da postoji i ne radi.

Sto Brevo mora imati prije nego se ovo ukljuci:
  1. obrazac (Contacts -> Forms) s poljima EMAIL, ZUPANIJA, TIP, GRAD
  2. ukljucenu dvostruku potvrdu (double opt-in)
  3. stranicu zahvale koja vraca na stipendije.hr
  4. atribut GRAD (Contacts -> Settings -> Contact attributes, tip Text)
Iz Brevovog ugradbenog koda treba samo adresa iz action="...", nista drugo.

GRAD nudi sve 556 jedinica lokalne samouprave, ne samo ona mjesta koja
pratimo (vidi mjesta.py). Polje ostaje neobavezno: tko ga preskoci dobiva
drzavne i zupanijske natjecaje, tko ga ispuni dobiva jos i svoj grad — a
gradskih natjecaja je daleko najvise.

Odabir mjesta koje jos ne pratimo nije promasen podatak nego upravo onaj
koji nam treba: pokazuje odakle su ljudi i koji izvor dodati sljedeci.
"""
import json
import os

from zajednicko import glava, navigacija, podnozje, WA_KANAL

# --- UKLJUCIVANJE --------------------------------------------------------
BREVO_FORMA = "https://b61131ba.sibforms.com/serve/MUIFAJWhHDPHDllmv3n8haYPynJiODYXR6hb0JSOer_RGjh48yZUwYNtHCLk5L80DDSOGD4DS2TREuM_ySiaPA28xfflYaPO38yiWwFBUQn-Pf4NJua26qCfiLBIHbq8Mx7qevm2akOP1dCoxNw1GXoMqyIghRmwbWxDpM18iflgc7dOFNkg11RkYzwLE4nwoXq8_y4v5iTa9A0Q4g=="

# Adresa Brevo obrasca nije u HTML-u kao action, nego kodirana u data-cilj, a
# postavlja je skripta tek pri slanju (vidi _ZASTITA_JS). Od 7.12.2026. robot je
# obrascem upisivao tude poslovne adrese (uvijek prva zupanija i "ucenik"); robot
# koji samo cita HTML sad nema kamo poslati.
import base64 as _b64
_CILJ = _b64.b64encode(BREVO_FORMA.encode()).decode() if BREVO_FORMA else ""
# -------------------------------------------------------------------------

IZVORI = "sources.json"


def mjesta_po_zupaniji(put=IZVORI):
    """{zupanija: [mjesto, ...]} — sve jedinice lokalne samouprave.

    Prije je ponuda bila samo popis mjesta koja pratimo, uz obrazlozenje da
    bi odabir nepracenog grada bio obecanje koje ne mozemo odrzati. To je
    bilo krivo s dvije strane. Covjek iz Čepina nije mogao reci da je iz
    Čepina, pa je polje preskocio — i mi nismo saznali da nam Čepin treba.
    A upravo je to podatak zbog kojeg polje postoji: sto ljudi biraju, to je
    popis izvora koje vrijedi dodati sljedece.

    Zato se nudi sluzbeni popis svih 556 jedinica, a praceno mjesto koje na
    njemu nije (drukcije zapisano ime) se dodaje da se ne izgubi.

    USKLADIVANJE IMENA je ovdje bitno i tiho lomljivo. Vrijednost koju covjek
    odabere mora doslovno odgovarati polju `podrucje` u sources.json, inace
    natjecaj za Pulu nikad ne stigne onome tko je odabrao Pulu. Sluzbeni
    popis istarska mjesta vodi dvojezicno ("Pula-Pola"), a sources.json
    hrvatski ("Pula"). Gdje sluzbeno ime pocinje pracenim imenom i crticom,
    zadrzava se oblik iz sources.json — tako se poklapaju i ne treba dirati
    sources.json. Sve sto se ni tako ne poklopi ispise se kao upozorenje
    pri gradnji, da se ne otkrije tek kad nekome ne stigne mail."""
    from mjesta import MJESTA
    sve = {z: list(v) for z, v in MJESTA.items()}

    praceno = {}
    if os.path.exists(put):
        for s in json.load(open(put, encoding="utf-8")):
            p = (s.get("podrucje") or "").strip()
            z = (s.get("zupanija") or "").strip()
            if not p or not z or p == z:
                continue
            if p == "Cijela Hrvatska" or p.endswith("županija"):
                continue
            praceno.setdefault(z, set()).add(p)

    for z, mjesta in praceno.items():
        popis = sve.setdefault(z, [])
        for m in sorted(mjesta):
            if m in popis:
                continue
            # "Pula" naspram sluzbenog "Pula-Pola": zadrzi nas oblik
            dvojezicno = [x for x in popis if x.startswith(m + "-")]
            if dvojezicno:
                popis[popis.index(dvojezicno[0])] = m
                continue
            print(f"  UPOZORENJE: praćeno mjesto '{m}' ({z}) nije na "
                  f"službenom popisu — dodano, provjeri zapis imena")
            popis.append(m)

    return {z: sorted(v, key=_abc) for z, v in sve.items()}


def _abc(t):
    """Sortiranje koje č, ć, š, ž ne baca na kraj popisa."""
    for a, b in (("č", "c"), ("ć", "c"), ("đ", "d"), ("š", "s"), ("ž", "z")):
        t = t.replace(a, b).replace(a.upper(), b.upper())
    return t.lower()


ZUPANIJE = [
    "Bjelovarsko-bilogorska županija",
    "Brodsko-posavska županija",
    "Dubrovačko-neretvanska županija",
    "Grad Zagreb",
    "Istarska županija",
    "Karlovačka županija",
    "Koprivničko-križevačka županija",
    "Krapinsko-zagorska županija",
    "Ličko-senjska županija",
    "Međimurska županija",
    "Osječko-baranjska županija",
    "Požeško-slavonska županija",
    "Primorsko-goranska županija",
    "Sisačko-moslavačka županija",
    "Splitsko-dalmatinska županija",
    "Šibensko-kninska županija",
    "Varaždinska županija",
    "Virovitičko-podravska županija",
    "Vukovarsko-srijemska županija",
    "Zadarska županija",
    "Zagrebačka županija",
]


# Visoka ucilista za polje FAKULTET u prijavi. Izvor: postani-student.hr
# (popis sastavnica i ucilista, 12/2026); zajednicki studiji nekoliko
# fakulteta izostavljeni.
FAKULTETI = [
    'Agronomski fakultet Sveučilišta u Zagrebu',
    'Akademija dramske umjetnosti Sveučilišta u Zagrebu',
    'Akademija likovnih umjetnosti Sveučilišta u Zagrebu',
    'Akademija primijenjenih umjetnosti',
    'Akademija za umjetnost i kulturu u Osijeku',
    'Arhitektonski fakultet Sveučilišta u Zagrebu',
    'Biotehnički odjel Sveučilišta u Slavonskom Brodu',
    'Edukacijsko-rehabilitacijski fakultet Sveučilišta u Zagrebu',
    'EFFECTUS veleučilište',
    'Ekonomski fakultet Sveučilišta u Dubrovniku',
    'Ekonomski fakultet Sveučilišta u Osijeku',
    'Ekonomski fakultet Sveučilišta u Rijeci',
    'Ekonomski fakultet Sveučilišta u Splitu',
    'Ekonomski fakultet Sveučilišta u Zagrebu',
    'Evanđeosko teološko veleučilište',
    'Fakultet agrobiotehničkih znanosti Osijek',
    'Fakultet biotehnologije i razvoja lijekova Sveučilišta u Rijeci',
    'Fakultet dentalne medicine Sveučilišta u Rijeci',
    'Fakultet ekonomije i turizma Dr. Mijo Mirković u Puli',
    'Fakultet elektrotehnike i primijenjenog računarstva Sveučilišta u Dubrovniku',
    'Fakultet elektrotehnike i računarstva Sveučilišta u Zagrebu',
    'Fakultet elektrotehnike, računarstva i informacijskih tehnologija Osijek',
    'Fakultet elektrotehnike, strojarstva i brodogradnje Sveučilišta u Splitu',
    'Fakultet filozofije i religijskih znanosti',
    'Fakultet građevinarstva, arhitekture i geodezije Sveučilišta u Splitu',
    'Fakultet hrvatskih studija Sveučilišta u Zagrebu',
    'Fakultet informatike i digitalnih tehnologija Sveučilišta u Rijeci',
    'Fakultet informatike u Puli',
    'Fakultet kemijskog inženjerstva i tehnologije Sveučilišta u Zagrebu',
    'Fakultet organizacije i informatike u Varaždinu Sveučilišta u Zagrebu',
    'Fakultet političkih znanosti Sveučilišta u Zagrebu',
    'Fakultet primijenjene matematike i informatike',
    'Fakultet prirodnih znanosti u Puli',
    'Fakultet prometnih znanosti Sveučilišta u Zagrebu',
    'Fakultet strojarstva i brodogradnje Sveučilišta u Zagrebu',
    'Fakultet šumarstva i drvne tehnologije',
    'Fakultet turizma i ruralnog razvoja u Požegi Sveučilišta u Osijeku',
    'Fakultet za dentalnu medicinu i zdravstvo Osijek',
    'Fakultet za fiziku Sveučilišta u Rijeci',
    'Fakultet za forenzičke znanosti bez pravne osobnosti Sveučilišta u Splitu',
    'Fakultet za matematiku Sveučilišta u Rijeci',
    'Fakultet za medije i odnose s javnošću Sveučilišta u Dubrovniku',
    'Fakultet za menadžment u turizmu i ugostiteljstvu Sveučilišta u Rijeci',
    'Fakultet za odgojne i obrazovne znanosti Sveučilišta u Osijeku',
    'Fakultet za odgojne i obrazovne znanosti u Puli',
    'Fakultet zdravstvenih studija Sveučilišta u Rijeci',
    'Fakultet zdravstvenih znanosti Sveučilišta u Splitu',
    'Fakultet znanosti o moru bez pravne osobnosti Sveučilišta u Splitu',
    'Farmaceutsko-biokemijski fakultet Sveučilišta u Zagrebu',
    'Filozofski fakultet Sveučilišta u Osijeku',
    'Filozofski fakultet Sveučilišta u Rijeci',
    'Filozofski fakultet Sveučilišta u Zagrebu',
    'Filozofski fakultet u Puli',
    'Filozofski fakultet u Splitu',
    'Geodetski fakultet Sveučilišta u Zagrebu',
    'Geotehnički fakultet Sveučilišta u Zagrebu',
    'Građevinski fakultet Sveučilišta u Rijeci',
    'Građevinski fakultet Sveučilišta u Zagrebu',
    'Građevinski i arhitektonski fakultet Sveučilišta u Osijeku',
    'Grafički fakultet Sveučilišta u Zagrebu',
    'Hrvatsko katoličko sveučilište u Zagrebu',
    'Istarsko veleučilište',
    'Katolički bogoslovni fakultet Sveučilišta u Splitu',
    'Katolički bogoslovni fakultet Sveučilišta u Zagrebu',
    'Katolički bogoslovni fakultet u Đakovu Sveučilišta u Osijeku',
    'Kemijsko-tehnološki fakultet Sveučilišta u Splitu',
    'Kineziološki fakultet Sveučilišta u Osijeku',
    'Kineziološki fakultet Sveučilišta u Splitu',
    'Kineziološki fakultet Sveučilišta u Zagrebu',
    'Libertas Međunarodno sveučilište',
    'Medicinski fakultet Sveučilišta u Osijeku',
    'Medicinski fakultet Sveučilišta u Rijeci',
    'Medicinski fakultet Sveučilišta u Splitu',
    'Medicinski fakultet Sveučilišta u Zagrebu',
    'Medicinski fakultet u Puli',
    'Metalurški fakultet Sveučilišta u Zagrebu',
    'MUP - Veleučilište kriminalistike i javne sigurnosti',
    'Muzička akademija Sveučilišta u Zagrebu',
    'Muzička akademija u Puli',
    'Odjel društveno-humanističkih znanosti Sveučilišta u Slavonskom Brodu',
    'Odjel za anglistiku Sveučilišta u Zadru',
    'Odjel za arheologiju Sveučilišta u Zadru',
    'Odjel za biologiju Sveučilišta u Osijeku',
    'Odjel za ekologiju, agronomiju i akvakulturu Sveučilišta u Zadru',
    'Odjel za ekonomiju Sveučilišta u Zadru',
    'Odjel za etnologiju i antropologiju Sveučilišta u Zadru',
    'Odjel za filozofiju Sveučilišta u Zadru',
    'Odjel za fiziku Sveučilišta u Osijeku',
    'Odjel za francuske i frankofonske studije Sveučilišta u Zadru',
    'Odjel za geografiju Sveučilišta u Zadru',
    'Odjel za germanistiku Sveučilišta u Zadru',
    'Odjel za hispanistiku i iberske studije Sveučilišta u Zadru',
    'Odjel za informacijske znanosti i tehnologije Sveučilišta u Zadru',
    'Odjel za izobrazbu učitelja i odgojitelja Sveučilišta u Zadru',
    'Odjel za kemiju Sveučilišta u Osijeku',
    'Odjel za klasičnu filologiju Sveučilišta u Zadru',
    'Odjel za kroatistiku Sveučilišta u Zadru',
    'Odjel za lingvistiku Sveučilišta u Zadru',
    'Odjel za nastavničke studije u Gospiću',
    'Odjel za pedagogiju Sveučilišta u Zadru',
    'Odjel za povijest Sveučilišta u Zadru',
    'Odjel za povijest umjetnosti Sveučilišta u Zadru',
    'Odjel za primijenjene komunikacijske znanosti Sveučilišta u Zadru',
    'Odjel za primijenjenu ekologiju Sveučilišta u Dubrovniku',
    'Odjel za psihologiju Sveučilišta u Zadru',
    'Odjel za rusistiku Sveučilišta u Zadru',
    'Odjel za sociologiju Sveučilišta u Zadru',
    'Odjel za talijanistiku Sveučilišta u Zadru',
    'Odjel za zdravstvene studije Sveučilišta u Dubrovniku',
    'Odjel za zdravstvene studije Sveučilišta u Zadru',
    'Pomorski fakultet Sveučilišta u Dubrovniku',
    'Pomorski fakultet Sveučilišta u Rijeci',
    'Pomorski fakultet Sveučilišta u Splitu',
    'Pomorski odjel Sveučilišta u Zadru',
    'Poslovno veleučilište Zagreb',
    'Pravni fakultet Sveučilišta u Osijeku',
    'Pravni fakultet Sveučilišta u Rijeci',
    'Pravni fakultet Sveučilišta u Splitu',
    'Pravni fakultet Sveučilišta u Zagrebu',
    'Prehrambeno tehnološki fakultet Sveučilišta u Osijeku',
    'Prehrambeno-biotehnološki fakultet Sveučilišta u Zagrebu',
    'Prirodoslovno-matematički fakultet Sveučilišta u Splitu',
    'Prirodoslovno-matematički fakultet Sveučilišta u Zagrebu',
    'RIT Croatia',
    'Rudarsko-geološko-naftni fakultet Sveučilišta u Zagrebu',
    'Stomatološki fakultet Sveučilišta u Zagrebu',
    'Strojarski fakultet Sveučilišta u Slavonskom Brodu',
    'Sveučilišni centar za protestantsku teologiju Matija Vlačić Ilirik',
    'Sveučilišni odjel za stručne studije',
    'Sveučilište Algebra Bernays',
    'Sveučilište Josipa Jurja Strossmayera u Osijeku',
    'Sveučilište Jurja Dobrile u Puli',
    'Sveučilište obrane i sigurnosti "Dr. Franjo Tuđman"',
    'Sveučilište Sjever',
    'Sveučilište u Dubrovniku',
    'Sveučilište u Rijeci',
    'Sveučilište u Slavonskom Brodu',
    'Sveučilište u Splitu',
    'Sveučilište u Zadru',
    'Sveučilište u Zagrebu',
    'Sveučilište VERN',
    'Tehnički fakultet Sveučilišta u Rijeci',
    'Tehnički fakultet u Puli',
    'Tehnički odjel Sveučilišta u Slavonskom Brodu',
    'Tehničko veleučilište u Zagrebu',
    'Tekstilno-tehnološki fakultet Sveučilišta u Zagrebu',
    'Teološko-katehetski odjel Sveučilišta u Zadru',
    'Učiteljski fakultet Sveučilišta u Rijeci',
    'Učiteljski fakultet Sveučilišta u Zagrebu',
    'Umjetnička akademija Sveučilišta u Splitu',
    'Veleučilište "Lavoslav Ružička" u Vukovaru',
    'Veleučilište "Nikola Tesla" u Gospiću',
    'Veleučilište Aspira',
    'Veleučilište Ivanić-Grad',
    'Veleučilište PAR',
    'Veleučilište s pravom javnosti BALTAZAR ZAPREŠIĆ',
    'Veleučilište studija sigurnosti',
    'Veleučilište u Bjelovaru',
    'Veleučilište u Karlovcu',
    'Veleučilište u Križevcima',
    'Veleučilište u Rijeci',
    'Veleučilište u Šibeniku',
    'Veleučilište u Virovitici',
    'Veleučilište Velika Gorica',
    'Veterinarski fakultet Sveučilišta u Zagrebu',
    'Zagrebačka škola ekonomije i managementa',
    'Zdravstveno veleučilište u Zagrebu',
]


# Uobicajene kratice -> sluzbeni naziv (upis "efzg" nudi Ekonomski fakultet).
KRATICE_FAKULTETA = {
    'EFZG': 'Ekonomski fakultet Sveučilišta u Zagrebu',
    'FFZG': 'Filozofski fakultet Sveučilišta u Zagrebu',
    'FER': 'Fakultet elektrotehnike i računarstva Sveučilišta u Zagrebu',
    'FSB': 'Fakultet strojarstva i brodogradnje Sveučilišta u Zagrebu',
    'FOI': 'Fakultet organizacije i informatike u Varaždinu Sveučilišta u Zagrebu',
    'PMF': 'Prirodoslovno-matematički fakultet Sveučilišta u Zagrebu',
    'PMFST': 'Prirodoslovno-matematički fakultet Sveučilišta u Splitu',
    'PBF': 'Prehrambeno-biotehnološki fakultet Sveučilišta u Zagrebu',
    'RGN': 'Rudarsko-geološko-naftni fakultet Sveučilišta u Zagrebu',
    'TTF': 'Tekstilno-tehnološki fakultet Sveučilišta u Zagrebu',
    'ALU': 'Akademija likovnih umjetnosti Sveučilišta u Zagrebu',
    'ADU': 'Akademija dramske umjetnosti Sveučilišta u Zagrebu',
    'ERF': 'Edukacijsko-rehabilitacijski fakultet Sveučilišta u Zagrebu',
    'FPZG': 'Fakultet političkih znanosti Sveučilišta u Zagrebu',
    'FPZ': 'Fakultet prometnih znanosti Sveučilišta u Zagrebu',
    'FKIT': 'Fakultet kemijskog inženjerstva i tehnologije Sveučilišta u Zagrebu',
    'FBF': 'Farmaceutsko-biokemijski fakultet Sveučilišta u Zagrebu',
    'TVZ': 'Tehničko veleučilište u Zagrebu',
    'ZŠEM': 'Zagrebačka škola ekonomije i managementa',
    'EFRI': 'Ekonomski fakultet Sveučilišta u Rijeci',
    'FFRI': 'Filozofski fakultet Sveučilišta u Rijeci',
    'PFRI': 'Pomorski fakultet Sveučilišta u Rijeci',
    'MEDRI': 'Medicinski fakultet Sveučilišta u Rijeci',
    'EFST': 'Ekonomski fakultet Sveučilišta u Splitu',
    'FFST': 'Filozofski fakultet u Splitu',
    'KTF': 'Kemijsko-tehnološki fakultet Sveučilišta u Splitu',
    'FESB': 'Fakultet elektrotehnike, strojarstva i brodogradnje Sveučilišta u Splitu',
    'EFOS': 'Ekonomski fakultet Sveučilišta u Osijeku',
    'FFOS': 'Filozofski fakultet Sveučilišta u Osijeku',
    'PRAVOS': 'Pravni fakultet Sveučilišta u Osijeku',
    'FERIT': 'Fakultet elektrotehnike, računarstva i informacijskih tehnologija Osijek',
    # ucilista u Varazdinu ciji naziv ne sadrzi grad
    'Varaždin': ['Fakultet organizacije i informatike u Varaždinu Sveučilišta u Zagrebu',
                 'Geotehnički fakultet Sveučilišta u Zagrebu',
                 'Sveučilište Sjever'],
}

CSS = """
.ob{padding:2.6rem 0 0;max-width:46rem}
.ob h1{font-size:clamp(1.7rem,5vw,2.3rem);margin-bottom:.6rem}
.ob .lead{font-size:1.04rem;color:var(--tinta-2);max-width:52ch;margin:0 0 1.8rem}
.ob h2{font-size:1.16rem;margin:2.4rem 0 .5rem}
.ob p{font-size:.96rem;line-height:1.65}
.ob .sitno{font-size:.86rem;color:var(--tinta-2)}

.obr{border:1.5px solid var(--tinta);background:var(--karta);padding:1.4rem 1.3rem}
.obr label{display:block;font-size:.84rem;font-weight:600;color:var(--tinta);
  margin:0 0 .3rem}
.obr .red{margin-bottom:1rem}
.obr input[type=email],.obr input[name=GRAD],.obr input[name=FAKULTET],.obr select{width:100%;font-family:"PublicSans",sans-serif;
  font-size:.95rem;padding:.65rem .7rem;border:1px solid var(--linija);
  background:var(--papir);color:var(--tinta)}
.obr input[type=email]:focus,.obr input[name=GRAD]:focus,.obr input[name=FAKULTET]:focus,.obr select:focus{outline:2px solid var(--plava);
  outline-offset:-1px}
.obr button{width:100%;background:var(--plava);color:#fff;border:0;
  font-family:"PublicSans",sans-serif;font-weight:600;font-size:.98rem;
  padding:.8rem 1rem;cursor:pointer}
.obr button:hover{filter:brightness(1.12)}
.obr .pom{font-size:.8rem;color:var(--tinta-2);margin:.35rem 0 0;line-height:1.45}
.obr .neo{font-weight:400;color:var(--tinta-2);font-size:.78rem}
.obr .pristanak{display:flex;gap:.6rem;align-items:flex-start;margin:0 0 1.1rem}
.obr .pristanak input{margin-top:.2rem;flex-shrink:0}
.obr .pristanak span{font-size:.84rem;color:var(--tinta-2);line-height:1.5}
.obr .pristanak a{color:var(--plava)}
.zamka{position:absolute;left:-9999px;width:1px;height:1px;opacity:0}

.sto{display:grid;grid-template-columns:1fr 1fr;gap:.9rem;margin:.4rem 0 0}
.sto div{border:1px solid var(--linija);background:var(--karta);padding:.95rem 1rem}
.sto .ozn{font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:.68rem;letter-spacing:.09em;
  text-transform:uppercase;color:var(--plava);margin-bottom:.35rem}
.sto p{margin:0;font-size:.9rem;line-height:1.55}
@media(max-width:600px){.sto{grid-template-columns:1fr}}
"""


MJESTA = mjesta_po_zupaniji()


def _skripta_grad():
    """Polje za grad: upisuje se, ne trazi kroz popis.

    Popis ima 555 mjesta, a i unutar jedne zupanije ih zna biti 55
    (Splitsko-dalmatinska). Izbornik s 55 stavki na mobitelu znaci dugo
    listanje, pa je polje sada obicno tekstualno s prijedlozima: covjek
    utipka "cep" i dobije Čepin. Popis prijedloga se puni tek kad se
    odabere zupanija, pa su ponudena samo mjesta iz nje.

    Dvije stvari koje upis donosi, a izbornik nije imao:

    Kvacice se ne moraju pogoditi. "cepin" i "Cepin" nadu Čepin, jer se
    usporeduje bez kvacica i bez velikih slova. Na mobilnoj tipkovnici to
    je razlika izmedu prijave i odustajanja.

    Ali upis znaci i da covjek moze utipkati bilo sto, a vrijednost mora
    doslovno odgovarati polju `podrucje` u sources.json — inace natjecaj
    nikad ne stigne. Zato se prije slanja upisano ime prevodi u sluzbeno
    (pa "cepin" postane "Čepin"), a ako se ne poklopi ni s cim, slanje se
    zaustavi uz poruku. Prazno polje i dalje znaci "preskoci"."""
    return """<style>
.predl{position:absolute;left:0;right:0;z-index:20;margin:2px 0 0;padding:0;
  list-style:none;background:var(--papir);border:1px solid var(--linija);
  box-shadow:0 6px 18px rgba(0,0,0,.12);max-height:16rem;overflow:auto}
.predl li{padding:.55rem .7rem;font-size:.92rem;cursor:pointer}
.predl li:hover,.predl li.akt{background:var(--karta);color:var(--plava)}
</style>
<script>
(function(){
  // Moze se ucitati vise puta (poziv gore, dolje, skocni): svaki obrazac
  // spaja se samo jednom, pa i oni koji su na stranici nize od prve skripte.
  var MJESTA = __MJESTA__;
  var FAKULTETI = __FAKULTETI__;
  var KRATICE = __KRATICE__;
  var brojac = 0;

  function gol(s){
    s = (s || "").toLowerCase();
    var a = "čćđšž", b = "ccdsz";
    var out = "";
    for(var i=0;i<s.length;i++){
      var j = a.indexOf(s[i]);
      out += j < 0 ? s[i] : b[j];
    }
    return out.replace(/\\s+/g, " ").trim();
  }

  // Padajuci prijedlozi dok se tipka; usporeduje bez kvacica i velikih
  // slova, a naziv koji pocinje upisanim ide prvi.
  var SITNE = ["i", "u", "o", "s", "za", "na", "bez", "dr."];
  function predlozi(polje, dohvati, kratice){
    var omot = polje.parentNode;
    omot.style.position = "relative";
    var ul = document.createElement("ul");
    ul.className = "predl";
    ul.hidden = true;
    polje.insertAdjacentElement("afterend", ul);
    var akt = -1;
    function zatvori(){ ul.hidden = true; ul.innerHTML = ""; akt = -1; }
    function odaberi(v){ polje.value = v; zatvori();
      polje.dispatchEvent(new Event("change")); }
    function prikazi(){
      var q = gol(polje.value), lst = dohvati() || [];
      ul.innerHTML = ""; akt = -1;
      if(!q){ zatvori(); return; }
      var prvi = [], drugi = [], ostali = [];
      var qr = q.split(" ");
      for(var i=0;i<lst.length;i++){
        var g = gol(lst[i]), rijeci = g.split(/[\\s\\-"]+/);
        if(g.indexOf(q) === 0){ prvi.push(lst[i]); continue; }
        // svaka upisana rijec je pocetak neke rijeci u nazivu
        // ("ekonomski zag"), ili kratica od pocetnih slova ("fer", "pmf")
        var sve = true;
        for(var k=0;k<qr.length && sve;k++){
          var ima = false;
          for(var m=0;m<rijeci.length;m++)
            if(rijeci[m].indexOf(qr[k]) === 0){ ima = true; break; }
          sve = ima;
        }
        var krat = "";
        for(var m=0;m<rijeci.length;m++)
          if(rijeci[m] && SITNE.indexOf(rijeci[m]) < 0) krat += rijeci[m][0];
        if(sve || (q.length > 1 && qr.length === 1 && krat.indexOf(q) === 0))
          drugi.push(lst[i]);
        else if(g.indexOf(q) > 0) ostali.push(lst[i]);
      }
      if(kratice){
        var po_kratici = [];
        for(var kk in kratice){
          if(gol(kk).indexOf(q) !== 0) continue;
          var cilj = [].concat(kratice[kk]);
          for(var c=0;c<cilj.length;c++)
            if(po_kratici.indexOf(cilj[c]) < 0) po_kratici.push(cilj[c]);
        }
        var rest = prvi.concat(drugi, ostali).filter(function(x){
          return po_kratici.indexOf(x) < 0; });
        prvi = po_kratici; drugi = rest; ostali = [];
      }
      var nadeno = prvi.concat(drugi, ostali).slice(0, 8);
      if(!nadeno.length){ zatvori(); return; }
      for(var j=0;j<nadeno.length;j++){
        var li = document.createElement("li");
        li.textContent = nadeno[j];
        li.addEventListener("mousedown", function(e){
          e.preventDefault(); odaberi(this.textContent); });
        ul.appendChild(li);
      }
      ul.hidden = false;
    }
    function oznaci(n){
      var li = ul.children;
      if(!li.length) return;
      if(akt >= 0) li[akt].className = "";
      akt = (n + li.length) % li.length;
      li[akt].className = "akt";
    }
    polje.addEventListener("input", prikazi);
    polje.addEventListener("focus", prikazi);
    polje.addEventListener("blur", function(){ setTimeout(zatvori, 100); });
    polje.addEventListener("keydown", function(e){
      if(ul.hidden) return;
      if(e.key === "ArrowDown"){ e.preventDefault(); oznaci(akt + 1); }
      else if(e.key === "ArrowUp"){ e.preventDefault(); oznaci(akt - 1); }
      else if(e.key === "Enter" && akt >= 0){
        e.preventDefault(); odaberi(ul.children[akt].textContent); }
      else if(e.key === "Escape"){ zatvori(); }
    });
  }

  function spoji(zup){
    var obr = zup.form;
    if(!obr || obr.__spojen) return;
    obr.__spojen = true;
    // Fakultet: samo za studente; prijedlozi s popisa, a upis koji se
    // poklopi bez kvacica pretvara se u sluzbeni naziv.
    var fak = obr.querySelector("input[name=FAKULTET]");
    var tip = obr.querySelector("select[name=TIP]");
    if(fak && tip){
      var fred = fak.closest("[data-fakultet]") || fak;
      predlozi(fak, function(){ return FAKULTETI; }, KRATICE);
      var tipPromjena = function(){
        var da = tip.value === "student" || tip.value === "oba";
        if(da) fred.removeAttribute("hidden");
        else { fred.setAttribute("hidden", ""); fak.value = ""; }
      };
      tip.addEventListener("change", tipPromjena);
      tipPromjena();
      fak.addEventListener("blur", function(){
        var v = (fak.value || "").trim();
        for(var kk in KRATICE)
          if(gol(kk) === gol(v) && typeof KRATICE[kk] === "string"){
            fak.value = KRATICE[kk]; return; }
        for(var i=0;i<FAKULTETI.length;i++){
          if(gol(FAKULTETI[i]) === gol(v)){ fak.value = FAKULTETI[i]; return; }
        }
        fak.value = v;
      });
    }

    var grad = obr.querySelector("input[name=GRAD]");
    if(!grad) return;
    var red = grad.closest(".red") || grad;

    grad.setAttribute("autocomplete", "off");
    var popis = [];
    // Vlastiti prijedlozi umjesto <datalist>: preglednik u datalisti trazi
    // s kvacicama, pa "cak" nije nudio Čakovec (12/2026).
    predlozi(grad, function(){ return popis; });

    function osvjezi(){
      popis = MJESTA[zup.value] || [];
      grad.value = "";
      grad.placeholder = popis.length
        ? "Počni tipkati, npr. " + popis[0]
        : "";
      if(red.setAttribute){
        if(popis.length) red.removeAttribute("hidden");
        else red.setAttribute("hidden", "");
      }
    }

    function sredi(){
      var v = (grad.value || "").trim();
      if(!v){ grad.value = ""; grad.setCustomValidity(""); return true; }
      for(var i=0;i<popis.length;i++){
        if(gol(popis[i]) === gol(v)){
          grad.value = popis[i];        // upisano -> sluzbeno ime
          grad.setCustomValidity("");
          return true;
        }
      }
      grad.setCustomValidity(
        "Nema takvog mjesta u toj županiji. Odaberi iz prijedloga ili "
        + "ostavi prazno.");
      return false;
    }

    zup.addEventListener("change", osvjezi);
    grad.addEventListener("input", function(){ grad.setCustomValidity(""); });
    grad.addEventListener("blur", sredi);
    obr.addEventListener("submit", function(e){
      if(!sredi()){
        e.preventDefault();
        grad.reportValidity();
        grad.focus();
      }
    });
    osvjezi();
  }

  var sve = document.querySelectorAll("select[name=ZUPANIJA]");
  for(var i=0;i<sve.length;i++) spoji(sve[i]);
})();
</script>""".replace("__MJESTA__", json.dumps(MJESTA, ensure_ascii=False)).replace(
        "__FAKULTETI__", json.dumps(FAKULTETI, ensure_ascii=False)).replace(
        "__KRATICE__", json.dumps(KRATICE_FAKULTETA, ensure_ascii=False))


def _opcije():
    return "".join(f'<option value="{z}">{z}</option>' for z in ZUPANIJE)


# Javni kljuc Cloudflare Turnstile widgeta "stipendije.hr" (Site Key nije
# tajna; Secret Key je samo u Brevu). Prazno = bez provjere.
TURNSTILE_KLJUC = "0x4AAAAAAGy-1I2bsRtCVjHC"

_ZASTITA_JS = """
<style>
@keyframes obrTresi{0%,100%{transform:none}20%,60%{transform:translateX(-6px)}40%,80%{transform:translateX(6px)}}
.obr-tresi{animation:obrTresi .35s;border-color:#C2410C!important}
form[data-cilj] button[type=submit].obr-siv{background:#8A93A6!important}
form[data-cilj] button[type=submit].obr-salje{opacity:.85;pointer-events:none}
.obr-vrti{display:inline-block;width:1em;height:1em;margin-right:.45em;vertical-align:-.15em;
  border:2px solid rgba(255,255,255,.45);border-top-color:#fff;border-radius:50%;
  animation:obrVrti .7s linear infinite}
@keyframes obrVrti{to{transform:rotate(360deg)}}
</style>
<script>
(function(){
  if(window.__zastitaSpojena) return;
  window.__zastitaSpojena = true;
  var t0 = Date.now();

  // Sto fali, redom kojim se ispunjava. Gumb to kaze umjesto "Prijavi me"
  // i posivi, ali ostaje klikljiv: klik pokaze i protrese polje koje fali.
  function fali(f){
    var p = [].slice.call(f.querySelectorAll("input,select")).filter(function(x){
      return x.required && x.offsetParent !== null; });
    for(var i=0;i<p.length;i++){
      var x = p[i];
      if(x.validity.valid) continue;   // checkValidity bi protresao polje
      if(x.type === "checkbox") return "Označi pristanak";
      if(x.name === "EMAIL") return x.value ? "Provjeri mail" : "Upiši mail";
      if(x.name === "ZUPANIJA") return "Odaberi županiju";
      if(x.name === "TIP") return "Učenik ili student?";
      return "Ispuni što fali";
    }
    return "";
  }
  function osvjezi(f){
    var b = f.querySelector("button[type=submit]");
    if(!b || b.classList.contains("obr-salje")) return;
    if(!b.dataset.tekst) b.dataset.tekst = b.textContent;
    var poruka = fali(f);
    b.textContent = poruka || b.dataset.tekst;
    b.classList.toggle("obr-siv", !!poruka);
  }
  function spoji(){
    [].forEach.call(document.querySelectorAll("form[data-cilj]"), function(f){
      if(f.__ux) return; f.__ux = true;
      f.addEventListener("input", function(){ osvjezi(f); });
      f.addEventListener("change", function(){ osvjezi(f); });
      // Polje koje ne prode provjeru preglednika se protrese.
      f.addEventListener("invalid", function(e){
        var x = e.target; x.classList.remove("obr-tresi");
        void x.offsetWidth; x.classList.add("obr-tresi");
      }, true);
      f.addEventListener("animationend", function(e){
        e.target.classList.remove("obr-tresi"); });
      osvjezi(f);
    });
  }
  if(document.readyState === "loading")
    document.addEventListener("DOMContentLoaded", spoji);
  else spoji();
  // Tip se zna odabrati skriptom nakon ucitavanja; tada gumb treba osvjeziti.
  setTimeout(spoji, 800);

  // Cloudflare Turnstile (12/2026). Brevo obrazac ima Captcha blok, pa
  // Brevo odbija prijavu bez valjanog tokena; robot koji salje izravno na
  // Brevoovu adresu vise ne prolazi. Provjera je nevidljiva. Skripta se
  // ucitava tek kad covjek dirne obrazac, pa Cloudflare ne vidi svaki posjet.
  // Svaki obrazac ima svoj token (vrijedi jednom i oko 5 minuta).
  var KLJUC = "__TURNSTILE__";
  var cekaju = [];
  function ucitaj(){
    if(window.__tsUcitan) return; window.__tsUcitan = true;
    window.__tsSpreman = function(){ var c = cekaju; cekaju = []; c.forEach(function(f){ f(); }); };
    var sc = document.createElement("script");
    sc.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit&onload=__tsSpreman";
    sc.async = true; document.head.appendChild(sc);
  }
  function upisi(f, tok){
    ["cf-turnstile-response", "g-recaptcha-response"].forEach(function(ime){
      var x = f.querySelector('input[name="' + ime + '"]');
      if(!x){ x = document.createElement("input"); x.type = "hidden"; x.name = ime; f.appendChild(x); }
      x.value = tok;
    });
  }
  function provjera(f){
    if(f.__ts !== undefined || !KLJUC) return;
    f.__ts = null;
    var kut = document.createElement("div");
    kut.style.cssText = "position:absolute;width:0;height:0;overflow:hidden";
    f.appendChild(kut);
    var kreni = function(){
      f.__ts = turnstile.render(kut, {
        sitekey: KLJUC, "response-field": false, language: "hr",
        callback: function(tok){
          f.__tok = tok; upisi(f, tok);
          if(f.__cekam){ f.__cekam = false; f.submit(); }
        },
        "expired-callback": function(){ f.__tok = ""; turnstile.reset(f.__ts); },
        "error-callback": function(){ f.__tok = ""; }
      });
    };
    if(window.turnstile && turnstile.render) kreni(); else { cekaju.push(kreni); ucitaj(); }
  }
  ["focusin", "pointerdown"].forEach(function(dog){
    document.addEventListener(dog, function(e){
      var f = e.target && e.target.closest && e.target.closest("form[data-cilj]");
      if(f) provjera(f);
    }, true);
  });

  document.addEventListener("submit", function(e){
    var f = e.target;
    if(!f || !f.getAttribute || !f.getAttribute("data-cilj")) return;
    if(e.defaultPrevented) return;   // npr. krivo upisano mjesto
    var zamka = f.querySelector("input[name=email_address_check]");
    // Covjek ne ispuni skriveno polje i ne posalje obrazac u 3 sekunde.
    if((zamka && zamka.value) || Date.now() - t0 < 3000){
      e.preventDefault();
      return;
    }
    try { f.action = atob(f.getAttribute("data-cilj")); }
    catch(x){ e.preventDefault(); return; }
    // Dok Brevo ne odgovori: vrtnja na gumbu, pa se ne klikne dvaput.
    var b = f.querySelector("button[type=submit]");
    if(b){
      b.classList.remove("obr-siv"); b.classList.add("obr-salje");
      b.innerHTML = '<span class="obr-vrti"></span>Šaljem…';
    }
    // Provjera jos nije gotova: posalji cim stigne token.
    if(KLJUC && !f.__tok){
      e.preventDefault();
      f.__cekam = true;
      provjera(f);
      // Ako provjera ne stigne (npr. blokator oglasa blokira Cloudflare),
      // ne ostavljaj covjeka na "Šaljem…" zauvijek.
      setTimeout(function(){
        if(!f.__cekam) return;
        f.__cekam = false;
        if(b){ b.classList.remove("obr-salje");
               b.textContent = "Provjera nije uspjela, klikni ponovno"; }
        if(window.turnstile && f.__ts) turnstile.reset(f.__ts);
      }, 10000);
    }
  }, false);
  // Natrag u pregledniku vrati stranicu iz memorije s gumbom "Šaljem…".
  window.addEventListener("pageshow", function(){
    [].forEach.call(document.querySelectorAll("button.obr-salje"), function(b){
      b.classList.remove("obr-salje"); b.textContent = b.dataset.tekst || "Prijavi me";
    });
  });
})();
</script>""".replace("__TURNSTILE__", TURNSTILE_KLJUC)


_POZIV_JS = """
<script>
(function(){
  if(window.__pozivSpojen) return;
  window.__pozivSpojen = true;
  var p = location.pathname.toLowerCase(), tip = "";
  if(/drzavna|stem|studentske/.test(p)) tip = "student";
  else if(/ucenicke/.test(p)) tip = "ucenik";
  function spoji(){
    var obr = document.querySelectorAll("form[data-poziv]");
    for(var i=0;i<obr.length;i++){
      var t = obr[i].querySelector("select[name=TIP]");
      if(tip && t && !t.value){
        t.value = tip;
        t.dispatchEvent(new Event("change"));
      }
      obr[i].addEventListener("submit", function(){
        try{
          var ime = "prijava-" + (p.replace(/^\\/|\\.html$/g, "")
                                   .replace(/\\//g, "-") || "naslovnica")
                    + "-" + (this.getAttribute("data-poziv") || "gore");
          if(window.goatcounter && window.goatcounter.count)
            window.goatcounter.count({path: ime, title: "Prijava na mail", event: true});
        }catch(e){}
      });
    }
  }
  if(document.readyState === "loading")
    document.addEventListener("DOMContentLoaded", spoji);
  else spoji();
})();
</script>"""


# Ako je covjek dosao s naslovnice gdje je vec odabrao zupaniju, ne tjeraj
# ga da bira dvaput. U adresi stoji samo oznaka zupanije — nikad mail.
_PRESELEKT = """
<script>
(function(){
  var p = new URLSearchParams(location.search).get("z");
  if(!p) return;
  var s = document.getElementById("ZUPANIJA");
  if(!s) return;
  for(var i=0;i<s.options.length;i++){
    if(s.options[i].value === p){
      s.selectedIndex = i;
      s.dispatchEvent(new Event("change"));
      break;
    }
  }
})();
</script>"""


def obrazac():
    """Sam obrazac. Vraca prazno ako servis nije spojen."""
    if not BREVO_FORMA:
        return ""
    return f"""<form class="obr" method="POST" action="#" data-cilj="{_CILJ}">
  <div class="red">
    <label for="EMAIL">Tvoj mail</label>
    <input type="email" id="EMAIL" name="EMAIL" required
           placeholder="ime@primjer.com" autocomplete="email">
  </div>
  <div class="red">
    <label for="ZUPANIJA">Gdje živiš</label>
    <select id="ZUPANIJA" name="ZUPANIJA" required>
      <option value="">Odaberi županiju</option>
      {_opcije()}
    </select>
  </div>
  <div class="red" id="red-grad" hidden>
    <label for="GRAD">Tvoj grad ili općina
      <span class="neo">— nije obavezno</span></label>
    <input id="GRAD" name="GRAD" type="text" autocomplete="off"
           placeholder="Počni tipkati">
    <p class="pom">Na popisu su svi hrvatski gradovi i općine. Ako odabereš
      svoj, javljamo ti i kad on raspiše stipendiju — a takvih je kroz jesen
      daleko najviše. Ako ga još ne pratimo, javit ćemo ti čim ga dodamo.</p>
  </div>
  <div class="red">
    <label for="TIP">Tko si</label>
    <select id="TIP" name="TIP" required>
      <option value="">Odaberi</option>
      <option value="ucenik">Učenik srednje škole</option>
      <option value="student">Student</option>
      <option value="oba">I jedno i drugo me zanima</option>
    </select>
  </div>
  <div class="red" data-fakultet hidden>
    <label for="FAKULTET">Fakultet ili veleučilište
      <span class="neo">— nije obavezno</span></label>
    <input id="FAKULTET" name="FAKULTET" type="text" autocomplete="off"
           placeholder="Počni tipkati, npr. Ekonomski">
    <p class="pom">Po njemu ti javljamo i stipendije tvrtki i zaklada za
      tvoj studij.</p>
  </div>
  <div class="pristanak">
    <input type="checkbox" id="pristanak" required>
    <span><label for="pristanak" style="display:inline;font-weight:400">
      Slažem se da mi stipendije.hr šalje obavijesti o natječajima na mail.
      Odjaviti se mogu kad hoću, poveznicom u svakoj poruci. Imam 16 ili više
      godina, ili suglasnost roditelja.</label>
      <a href="privatnost.html">Što radimo s podacima</a></span>
  </div>
  <!-- Brevo ocekuje oba. email_address_check je zamka za robote i mora
       ostati prazno; covjek ga ne vidi, robot ga popuni i prijava otpada.
       locale je ono sto njihov obrazac salje, pa saljemo isto. -->
  <input type="text" name="email_address_check" value="" class="zamka"
         tabindex="-1" autocomplete="off" aria-hidden="true">
  <input type="hidden" name="locale" value="en">
  <button type="submit">Prijavi me na obavijesti</button>
</form>""" + _ZASTITA_JS + _skripta_grad() + _PRESELEKT


def poziv(put="", naslov="Javi mi kad izađe natječaj za mene",
          opis="Odaberi županiju i dobivaš mail samo kad se otvori natječaj "
               "koji te se tiče. Ne šaljemo ništa drugo.", mjesto="gore"):
    """Blok s prijavom na mail — u JEDNOM koraku, izravno na Brevo.

    Prije je ovdje bila samo zupanija i gumb "Dalje" na zasebnu stranicu s
    punim obrascem. 1.-8.12.2026. tu je stranicu otvorilo 466 ljudi, a
    obrazac poslalo najvise 148: dvije trecine su odustale na drugom koraku.
    Sad su mail, zupanija i tip ovdje; grad (kad se odabere zupanija) i
    fakultet (za studente) su neobavezni i pojavljuju se u istom okviru.
    Do 17.12.2026. grada ovdje nije bilo, pa gradski natjecaji nisu imali
    kome ici: obrazac mora nuditi SVA polja koja Brevo prima (EMAIL,
    ZUPANIJA, GRAD, TIP, FAKULTET). Tip se unaprijed odabere po stranici
    (drzavna/STEM/studentske -> student, ucenicke -> ucenik), a svako slanje
    broji se u GoatCounteru kao dogadaj "prijava-<stranica>"."""
    if not BREVO_FORMA:
        return ""
    return f"""<style>
.obp{{margin:1.6rem 0 .4rem;border:1.5px solid var(--tinta);background:var(--karta);
  padding:1.1rem 1.15rem}}
.obp b{{display:block;font-family:"PublicSans",sans-serif;font-weight:700;
  font-size:1.08rem;letter-spacing:-.012em;margin-bottom:.2rem}}
.obp span.uv{{display:block;font-size:.88rem;color:var(--tinta-2);margin-bottom:.9rem}}
.obp form{{display:flex;gap:.6rem;flex-wrap:wrap}}
.obp input[type=email],.obp select{{flex:1;min-width:13rem;font-family:"PublicSans",sans-serif;
  font-size:.92rem;padding:.6rem .7rem;border:1px solid var(--linija);
  background:var(--papir);color:var(--tinta)}}
.obp .prist{{flex-basis:100%;display:flex;gap:.5rem;align-items:flex-start;
  font-size:.78rem;color:var(--tinta-2);line-height:1.45}}
.obp .prist input{{margin-top:.15rem;flex-shrink:0}}
.obp .prist a{{color:var(--plava)}}
.obp button{{background:var(--plava);color:#fff;border:0;font-family:"PublicSans",sans-serif;
  font-weight:600;font-size:.92rem;padding:.65rem 1.1rem;cursor:pointer;
  white-space:nowrap}}
.obp button:hover{{filter:brightness(1.12)}}
.obp .fk{{flex-basis:100%;position:relative}}
.obp .fk[hidden]{{display:none}}
.obp .fk input[name=GRAD]{{margin-bottom:0}}
.obp .fk input{{width:100%;font-family:"PublicSans",sans-serif;font-size:.92rem;
  padding:.6rem .7rem;border:1px solid var(--linija);background:var(--papir);
  color:var(--tinta)}}
.obp .zamka{{position:absolute;left:-9999px;width:1px;height:1px;opacity:0}}
@media(max-width:600px){{.obp button{{width:100%}}}}
</style>
<aside class="obp">
  <b>{naslov}</b>
  <span class="uv">{opis}</span>
  <form method="POST" action="#" data-cilj="{_CILJ}" data-poziv="{mjesto}">
    <input type="email" name="EMAIL" required placeholder="Tvoj mail"
           autocomplete="email" aria-label="Tvoj mail">
    <select name="ZUPANIJA" required aria-label="Županija">
      <option value="">Odaberi županiju</option>
      {_opcije()}
    </select>
    <select name="TIP" required aria-label="Tko si">
      <option value="">Učenik ili student?</option>
      <option value="ucenik">Učenik srednje škole</option>
      <option value="student">Student</option>
      <option value="oba">I jedno i drugo</option>
    </select>
    <div class="fk red" hidden>
      <input name="GRAD" type="text" autocomplete="off"
             aria-label="Grad ili općina" placeholder="Grad ili općina (nije obavezno)">
    </div>
    <div class="fk" data-fakultet hidden>
      <input name="FAKULTET" type="text" autocomplete="off"
             aria-label="Fakultet ili veleučilište"
             placeholder="Fakultet ili veleučilište (nije obavezno)">
    </div>
    <label class="prist"><input type="checkbox" required>
      <span>Slažem se da mi stipendije.hr šalje obavijesti o natječajima na
      mail; odjava je u svakoj poruci. Imam 16 ili više godina, ili
      suglasnost roditelja. <a href="{put}privatnost.html">Što radimo s
      podacima</a></span></label>
    <input type="text" name="email_address_check" value="" class="zamka"
           tabindex="-1" autocomplete="off" aria-hidden="true">
    <input type="hidden" name="locale" value="en">
    <button type="submit">Prijavi me</button>
  </form>
</aside>""" + _ZASTITA_JS + _skripta_grad() + _POZIV_JS

def stranica(mapa, broj_izvora, vrijeme):
    """Napise docs/prijava-obavijesti.html. Ne radi nista ako nije spojeno."""
    put_html = os.path.join(mapa, "prijava-obavijesti.html")
    if not BREVO_FORMA:
        # Ako je stranica ostala od ranije kad je servis bio spojen, makni ju —
        # inace bi na webu stajao obrazac koji nigdje ne salje.
        if os.path.exists(put_html):
            os.remove(put_html)
        return False

    html = glava(
        "Obavijesti o stipendijama na mail — stipendije.hr",
        "Ostavi mail i županiju pa ti javimo čim se otvori natječaj za "
        "stipendiju koji se odnosi na tebe. Bez reklama i bez drugih poruka.",
        dodatni_css=CSS,
    )
    html += navigacija("obavijesti")
    html += f"""<main class="w">
<div class="ob">
<h1>Javi mi kad izađe natječaj za mene</h1>
<p class="lead">Natječaji se otvaraju kroz cijelu jesen, svatko na svoj dan, i
  rokovi su kratki — često petnaest dana od objave. Umjesto da provjeravaš,
  ostavi mail i javimo ti.</p>

{obrazac()}

<h2>Što točno stiže</h2>
<div class="sto">
  <div><p class="ozn">Stiže</p>
    <p>Natječaj otvoren u tvojoj županiji, i onaj koji vrijedi za cijelu
       Hrvatsku. Ako si upisao grad, i natječaj tvog grada ili općine.
       U poruci su rok, iznos i poveznica na službenu stranicu.</p></div>
  <div><p class="ozn">Ne stiže</p>
    <p>Natječaji iz drugih županija, podsjetnici, novosti o stranici,
       reklame. Tvoj mail ne dajemo nikome i ne koristimo ga ni za što
       drugo.</p></div>
</div>

<h2>Koliko često</h2>
<p>Onoliko koliko ima natječaja, a to je neravnomjerno. U rujnu i listopadu
  može biti nekoliko poruka mjesečno, a od veljače do ljeta najčešće nijedna.
  Provjera ide dvaput tjedno, pa poruka stigne najkasnije koji dan nakon
  objave.</p>

<h2>Odjava</h2>
<p>Poveznica za odjavu stoji u svakoj poruci i radi odmah, bez pitanja. Ako
  hoćeš da ti obrišemo mail iz evidencije, javi na
  <a href="mailto:erik.hunjek@gmail.com">erik.hunjek@gmail.com</a> i brišemo ga.</p>

<h2>Ako ti je draže WhatsApp</h2>
<p>Veće natječaje javljamo i na <a href="{WA_KANAL}" target="_blank"
  rel="noopener">WhatsApp kanalu</a>. Tamo ne biraš županiju, nego stiže
  sve — a mailom stiže samo tvoje.</p>
</div>
</main>
"""
    html += podnozje(broj_izvora, vrijeme)
    with open(put_html, "w", encoding="utf-8") as f:
        f.write(html)
    return True


# --- skocni prozor -------------------------------------------------------
# Google kaznjava skocne prozore koji pokriju sadrzaj cim covjek dode s
# pretrazivanja. Zato okidac NIKAD nije ucitavanje stranice, nego scroll ili
# vrijeme — tek kad je covjek vec nesto radio na stranici.
#
# Ostala pravila, svako postoji zbog konkretnog nacina da se covjek naljuti:
#   - tko ga zatvori ne vidi ga 60 dana, tko se prijavi nikad vise
#   - na mobitelu je ploha pri dnu, ne prozor preko cijelog ekrana
#   - zatvara se s ×, tipkom Esc i klikom izvan njega
#   - ne postoji na stranici prijave ni na pravnim stranicama
# Postotak stranice je kriva mjera: 93 zatvorena natjecaja cine vecinu
# visine, pa bi 55% palo duboko u dio koji nitko ne cita. Zato se okida na
# kraju OTVORENIH natjecaja — to je trenutak kad je covjek prosao sve sto
# ga zanima i vidi da za njega mozda nema nista.
PRAG_PIKSELA = 900   # rezerva: stranice bez sekcije otvorenih
PRAG_SEKUNDI = 20
DANA_MIRA = 60       # koliko dugo se ne vraca onome tko ga je zatvorio


def skocni():
    """Skocni prozor s prijavom. Prazno dok servis nije spojen."""
    if not BREVO_FORMA:
        return ""
    return f"""<style>
.sk-sjena{{position:fixed;inset:0;z-index:90;background:rgba(10,12,16,.45);
  display:none;align-items:flex-end;justify-content:center}}
.sk-sjena.vidljiva{{display:flex}}
.sk{{background:var(--papir);width:100%;max-width:30rem;padding:1.3rem 1.2rem 1.2rem;
  border-top:3px solid var(--plava);position:relative;
  animation:sk-gore .22s ease-out}}
@keyframes sk-gore{{from{{transform:translateY(14px);opacity:0}}to{{transform:none;opacity:1}}}}
.sk b{{display:block;font-family:"PublicSans",sans-serif;font-weight:800;
  font-size:1.2rem;letter-spacing:-.015em;margin-bottom:.3rem;padding-right:1.6rem}}
.sk .sk-p{{font-size:.89rem;color:var(--tinta-2);line-height:1.5;margin:0 0 1rem}}
.sk input[type=email],.sk input[name=GRAD],.sk input[name=FAKULTET],.sk select{{width:100%;font-family:"PublicSans",sans-serif;
  font-size:.95rem;padding:.62rem .7rem;margin-bottom:.6rem;
  border:1px solid var(--linija);background:var(--karta);color:var(--tinta)}}
.sk button[type=submit]{{width:100%;background:var(--plava);color:#fff;border:0;
  font-family:"PublicSans",sans-serif;font-weight:600;font-size:.97rem;
  padding:.78rem 1rem;cursor:pointer;margin-top:.25rem}}
.sk button[type=submit]:hover{{filter:brightness(1.12)}}
.sk .sk-x{{position:absolute;top:.55rem;right:.6rem;background:none;border:0;
  font-size:1.5rem;line-height:1;color:var(--tinta-2);cursor:pointer;
  padding:.2rem .45rem}}
.sk .sk-x:hover{{color:var(--tinta)}}
.sk .sk-sitno{{font-size:.76rem;color:var(--tinta-2);margin:.7rem 0 0;line-height:1.45}}
.sk .sk-sitno a{{color:var(--plava)}}
.sk .zamka{{position:absolute;left:-9999px;width:1px;height:1px;opacity:0}}
@media(min-width:640px){{
  .sk-sjena{{align-items:center}}
  .sk{{border:1.5px solid var(--tinta);border-top:3px solid var(--plava)}}
}}
</style>
<div class="sk-sjena" id="sk-sjena" role="dialog" aria-modal="true"
     aria-labelledby="sk-naslov">
  <div class="sk">
    <button type="button" class="sk-x" id="sk-x" aria-label="Zatvori">&times;</button>
    <b id="sk-naslov">Javimo ti kad izađe natječaj za tebe</b>
    <p class="sk-p">Ostavi mail i županiju. Stiže samo natječaj koji se odnosi
      na tebe — ništa drugo ti ne šaljemo.</p>
    <form method="POST" action="#" data-cilj="{_CILJ}">
      <input type="email" name="EMAIL" required placeholder="ime@primjer.com"
             autocomplete="email" aria-label="Tvoj mail">
      <select name="ZUPANIJA" required aria-label="Županija">
        <option value="">Odaberi županiju</option>
        {_opcije()}
      </select>
      <div class="red" hidden>
        <input name="GRAD" type="text" autocomplete="off"
               aria-label="Tvoj grad ili općina" placeholder="Počni tipkati">
      </div>
      <select name="TIP" required aria-label="Tko si">
        <option value="">Učenik ili student?</option>
        <option value="ucenik">Učenik srednje škole</option>
        <option value="student">Student</option>
        <option value="oba">Oboje me zanima</option>
      </select>
      <div class="red" data-fakultet hidden>
        <input name="FAKULTET" type="text" autocomplete="off"
               aria-label="Fakultet ili veleučilište"
               placeholder="Fakultet (nije obavezno)">
      </div>
      <!-- Brevo ocekuje oba. email_address_check je zamka za robote i mora
           ostati prazno; covjek ga ne vidi, robot ga popuni i prijava otpada.
           locale je ono sto njihov obrazac salje, pa saljemo isto. -->
      <input type="text" name="email_address_check" value="" class="zamka"
             tabindex="-1" autocomplete="off" aria-hidden="true">
      <input type="hidden" name="locale" value="en">
      <button type="submit" id="sk-salji">Javi mi</button>
    </form>
    <p class="sk-sitno">Prijavom pristaješ na obavijesti o natječajima.
      Odjava je u svakoj poruci. <a href="privatnost.html">Što radimo s podacima</a></p>
  </div>
</div>
""" + _ZASTITA_JS + _skripta_grad() + _SKOCNI_JS.replace(
        "__DANA__", str(DANA_MIRA)).replace(
        "__PIKS__", str(PRAG_PIKSELA)).replace(
        "__SEK__", str(PRAG_SEKUNDI))


_SKOCNI_JS = """<script>
(function(){
  var K = "obavijesti-skocni";
  var sjena = document.getElementById("sk-sjena");
  if(!sjena) return;

  function procitaj(){
    try{
      var v = localStorage.getItem(K);
      if(!v) return null;
      if(v === "prijavljen") return "nikad";
      return Number(v) > Date.now() ? "cekaj" : null;
    }catch(e){ return null; }
  }
  if(procitaj()) return;

  function zapamti(trajno){
    try{
      localStorage.setItem(K, trajno ? "prijavljen"
        : String(Date.now() + __DANA__*24*60*60*1000));
    }catch(e){}
  }

  var prikazan = false, oko = null;
  function prikazi(){
    if(prikazan) return;
    prikazan = true;
    sjena.classList.add("vidljiva");
    document.removeEventListener("scroll", naScroll);
    clearTimeout(sat);
    if(oko) oko.disconnect();
  }
  function zatvori(){
    sjena.classList.remove("vidljiva");
    zapamti(false);
  }

  // Glavni okidac: kraj sekcije s otvorenim natjecajima. Tko je dosao dotle
  // vidio je sve sto se danas moze prijaviti — i to je trenutak kad mu
  // obavijest o buducim natjecajima stvarno nesto znaci.
  var otv = document.getElementById("sek-otv");
  var kartice = otv ? otv.querySelectorAll(".k") : [];
  var naOtvorenima = false;

  if(kartice.length && window.IntersectionObserver){
    // Ne na samom kraju sekcije — tko ima 12 otvorenih natjecaja skrolao bi
    // pet ekrana prije nego ga vidi. Dovoljno je da je prosao vecinu.
    var i = Math.max(1, Math.ceil(kartice.length * 0.6) - 1);
    oko = new IntersectionObserver(function(z){
      if(z[0].isIntersecting) prikazi();
    }, {threshold: 0.5});
    oko.observe(kartice[i]);
    naOtvorenima = true;
  }

  // Rezerva samo za stranice bez otvorenih natjecaja (izvan sezone). Kad
  // sekcija postoji, piksela nema — inace se okine prije opazaca.
  function naScroll(){
    if(window.scrollY >= __PIKS__) prikazi();
  }
  if(!naOtvorenima){
    document.addEventListener("scroll", naScroll, {passive:true});
  }
  var sat = setTimeout(prikazi, __SEK__*1000);

  document.getElementById("sk-x").addEventListener("click", zatvori);
  sjena.addEventListener("click", function(e){ if(e.target === sjena) zatvori(); });
  document.addEventListener("keydown", function(e){
    if(e.key === "Escape" && sjena.classList.contains("vidljiva")) zatvori();
  });
  document.getElementById("sk-salji").addEventListener("click", function(){
    zapamti(true);
  });
})();
</script>"""

def hvala(mapa, broj_izvora, vrijeme):
    """Stranica na koju Brevo vrati covjeka nakon slanja obrasca.

    Bez nje Brevo prikaze goli JSON odgovor, sto izgleda kao da je nesto
    puklo. Stranica postoji samo zato da covjek zna da treba otici u mail —
    kod dvostruke potvrde tu otpadne najvise ljudi.
    """
    put_html = os.path.join(mapa, "hvala.html")
    if not BREVO_FORMA:
        if os.path.exists(put_html):
            os.remove(put_html)
        return False

    html = glava(
        "Provjeri mail — stipendije.hr",
        "Prijava je zaprimljena. Ostao je jos jedan korak: potvrda poveznicom "
        "u mailu koji smo upravo poslali.",
        dodatni_css=CSS + """
.hv{text-align:center;padding:4rem 0 3rem;max-width:34rem;margin:0 auto}
.hv .kvaka{width:3.2rem;height:3.2rem;margin:0 auto 1.2rem;border-radius:50%;
  background:var(--plava);display:flex;align-items:center;justify-content:center}
.hv .kvaka svg{width:1.6rem;height:1.6rem;stroke:#fff;stroke-width:2.6;fill:none;
  stroke-linecap:round;stroke-linejoin:round}
.hv h1{font-size:clamp(1.5rem,4.5vw,2rem);margin-bottom:.7rem}
.hv p{color:var(--tinta-2);line-height:1.65}
.hv .koraci{text-align:left;border:1px solid var(--linija);background:var(--karta);
  padding:1.1rem 1.2rem;margin:1.8rem 0}
.hv .koraci p{margin:.45rem 0;font-size:.93rem;color:var(--tinta)}
.hv .natrag{display:inline-block;margin-top:.6rem;color:var(--plava);
  font-weight:600;text-decoration:none}
.hv .natrag:hover{text-decoration:underline}
""",
        dodatni_head='<meta name="robots" content="noindex">',
    )
    html += navigacija("")
    html += """<main class="w">
<div class="hv">
  <div class="kvaka"><svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M4 12.5l5.5 5.5L20 7"/></svg></div>
  <h1>Skoro gotovo — provjeri mail</h1>
  <p>Poslali smo ti poruku s poveznicom za potvrdu. Dok ne klikneš na nju,
     nisi upisan i nećemo ti ništa slati.</p>
  <div class="koraci">
    <p>Otvori mail koji si upisao.</p>
    <p>Klikni na poveznicu u poruci.</p>
    <p>Ako poruke nema za koju minutu, pogledaj u neželjenu poštu (Spam),
       a u Gmailu i u karticu Promocije.</p>
  </div>
  <a class="natrag" href="./">&larr; Natrag na natječaje</a>
</div>
</main>
"""
    html += podnozje(broj_izvora, vrijeme)
    with open(put_html, "w", encoding="utf-8") as f:
        f.write(html)
    return True


def potvrda(mapa, broj_izvora, vrijeme):
    """Stranica na koju Brevo vrati covjeka nakon klika na potvrdu u mailu.

    Razlikuje se od hvala.html: ondje covjek jos nije upisan i salje ga se u
    mail, ovdje je posao gotov. Da obje vode na istu stranicu, onaj tko je
    upravo potvrdio opet bi procitao da mora provjeriti mail.

    Trenutak potvrde je jedini u kojem covjek sigurno gleda nasu stranicu i
    zna da je sve u redu, pa ovdje stoji i poziv da doda grad — to je jedini
    podatak koji nam poslije nedostaje, a bez njega ne dobiva gradske
    natjecaje, kojih je daleko najvise.
    """
    put_html = os.path.join(mapa, "upisan.html")
    if not BREVO_FORMA:
        if os.path.exists(put_html):
            os.remove(put_html)
        return False

    html = glava(
        "Upisan si — stipendije.hr",
        "Prijava na obavijesti o stipendijama je potvrđena.",
        dodatni_css=CSS + """
.hv{text-align:center;padding:4rem 0 3rem;max-width:34rem;margin:0 auto}
.hv .kvaka{width:3.2rem;height:3.2rem;margin:0 auto 1.2rem;border-radius:50%;
  background:var(--otvoreno);display:flex;align-items:center;justify-content:center}
.hv .kvaka svg{width:1.6rem;height:1.6rem;stroke:#fff;stroke-width:2.6;fill:none;
  stroke-linecap:round;stroke-linejoin:round}
.hv h1{font-size:clamp(1.5rem,4.5vw,2rem);margin-bottom:.7rem}
.hv p{color:var(--tinta-2);line-height:1.65}
.hv .koraci{text-align:left;border:1px solid var(--linija);background:var(--karta);
  padding:1.1rem 1.2rem;margin:1.8rem 0}
.hv .koraci p{margin:.45rem 0;font-size:.93rem;color:var(--tinta)}
.hv .gumbi{display:flex;gap:.7rem;flex-wrap:wrap;justify-content:center;
  margin-top:1.4rem}
.hv .gumb{display:inline-block;background:var(--plava);color:#fff;
  font-family:"PublicSans",sans-serif;font-weight:600;font-size:.95rem;
  padding:.72rem 1.3rem;text-decoration:none}
.hv .gumb:hover{filter:brightness(1.12)}
.hv .gumb.drugi{background:var(--karta);color:var(--tinta);
  border:1.5px solid var(--tinta)}
.hv .gumb.drugi:hover{filter:none;background:var(--papir)}
.hv .sitno{font-size:.84rem;margin-top:1.6rem}
""",
        dodatni_head='<meta name="robots" content="noindex">',
    )
    html += navigacija("")
    html += f"""<main class="w">
<div class="hv">
  <div class="kvaka"><svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M4 12.5l5.5 5.5L20 7"/></svg></div>
  <h1>Upisan si</h1>
  <p>Od sad ti javljamo mailom čim se otvori natječaj koji se odnosi na tebe.
     Ništa drugo ti ne šaljemo.</p>
  <div class="koraci">
    <p>Natječaj iz tvoje županije i onaj koji vrijedi za cijelu Hrvatsku.</p>
    <p>Ako si odabrao svoj grad, i natječaj tvog grada ili općine.</p>
    <p>U svakoj poruci su rok, iznos i poveznica na službenu stranicu.</p>
  </div>
  <div class="gumbi">
    <a class="gumb" href="./">Pogledaj otvorene natječaje</a>
    <a class="gumb drugi" href="{WA_KANAL}" target="_blank"
       rel="noopener">Prati i na WhatsAppu</a>
  </div>
  <p class="sitno">Nisi odabrao grad? Poveznica za izmjenu stoji u svakoj
     poruci koju ti pošaljemo. Ondje je i odjava, radi odmah i bez pitanja.</p>
</div>
</main>
"""
    html += podnozje(broj_izvora, vrijeme)
    with open(put_html, "w", encoding="utf-8") as f:
        f.write(html)
    return True
