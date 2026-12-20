# -*- coding: utf-8 -*-
"""
Stranica o drzavnoj stipendiji — najveci natjecaj u godini.

Postoji zbog jednog dana: kad ministarstvo objavi natjecaj, desetci tisuca
studenata isti tjedan traze isto. Google tada ne stigne indeksirati novu
stranicu, pa ova mora stajati tjednima ranije i cekati ih spremna.

Dok natjecaja nema, stranica govori ono sto ljudi ionako traze u rujnu —
kad krecu prijave, koliko iznosi, sto pripremiti — i nudi im kanal da ih se
obavijesti. Kad natjecaj izade, mijenja se samo blok sa stanjem.

Svi podaci ovdje su prepisani s ministarstvovih stranica i iz proslogodisnjeg
natjecaja. Nijedan nije procijenjen. Sve sto se odnosi na prosli natjecaj je
tako i oznaceno, jer ove godine brojke mogu biti druge.
"""
import json
import os
import re
from datetime import date

from zajednicko import glava, navigacija, podnozje, oblik

# --- provjereni podaci (izvori su na dnu stranice) -------------------------
IZNOS = "200 €"
RATA = 9
UKUPNO = "1.800 €"
BROJ_STIPENDIJA = "12.150"
STEM_NASTAVNICKI = "600 €"
STEM_OSTALI = "300 €"
# Odluka ministra od 9. rujna 2026., objavljena 23. rujna 2026. Broj je
# poznat prije nego poziv izade, pa ga stavljamo odmah.
STEM_BROJ = "1.500"

# Prag prihoda po clanu kucanstva. 160 % proracunske osnovice za kategorije
# E i P, 60 % za D-1. Iznosi su iz natjecaja za 2026./2027.
PRAG_E = "706,30 €"
PRAG_D1 = "264,86 €"

# Bodovanje kategorije E po prihodu. Prvo i najvaznije mjerilo — ostalo se
# zbraja na njega.
BODOVI_PRIHOD = [
    ("do 190,00 €", "1.800"),
    ("190,01 – 250,00 €", "1.500"),
    ("250,01 – 320,00 €", "1.200"),
    ("320,01 – 390,00 €", "900"),
    ("390,01 – 460,00 €", "750"),
    ("460,01 – 500,00 €", "600"),
    ("500,01 – 570,00 €", "450"),
    ("570,01 – 640,00 €", "300"),
    ("640,01 – 706,30 €", "150"),
]

# Ostali kriteriji. Zbrajaju se kumulativno, i to je dio koji ljudi najcesce
# ne znaju — zato stoje svi, a ne samo oni najcesci.
BODOVI_OSTALO = [
    ("1.100", "oba roditelja umrla, nestala ili nepoznata; skrbništvo ili "
              "pravo na smještaj"),
    ("1.100", "status azilanta ili supsidijarne zaštite"),
    ("550", "jedan roditelj umro, nestao ili nepoznat"),
    ("550", "za svako preminulo dijete, ako si roditelj"),
    ("400", "oba roditelja branitelji iz Domovinskog rata ili pripadnici HVO-a"),
    ("300", "za svako dijete, ako si roditelj"),
    ("300", "studiraš izvan mjesta prebivališta i nisi u studentskom domu"),
    ("300", "deficitarno zanimanje — medicina, farmacija, računarstvo, "
            "elektrotehnika, strojarstvo, građevinarstvo, matematika, fizika, "
            "logopedija, rehabilitacija"),
    ("300", "oštećenje organizma od najmanje 60 % ili III. stupanj"),
    ("300", "kategorizirani sportaš I., II. ili III. kategorije"),
    ("300", "daroviti mladi umjetnik s nagradom s državnog ili međunarodnog "
            "natjecanja u zadnje četiri godine"),
    ("300", "oba roditelja s tjelesnim oštećenjem od 100 %"),
    ("300", "za svakog brata ili sestru s inkluzivnim dodatkom, doplatkom za "
            "pomoć i njegu ili osobnom invalidninom"),
    ("200", "studiraš izvan mjesta prebivališta i smješten si u studentskom domu"),
    ("200", "ti ili roditelji primate zajamčenu minimalnu naknadu"),
    ("200", "ti ili roditelj primate naknadu za nezaposlene branitelje ili "
            "civilne stradalnike"),
    ("200", "branitelj, pripadnik HVO-a, ili dijete jednog od njih"),
    ("200", "dijete stradale osobe I. ili II. skupine po Zakonu o "
            "protuminskom djelovanju, za svakog roditelja"),
    ("150", "za svakog brata ili sestru u redovitom školovanju, do 26 godina"),
    ("150", "roditelji razvedeni ili je prestala izvanbračna zajednica"),
    ("150", "jedan roditelj s tjelesnim oštećenjem od 100 %"),
    ("150", "oštećenje organizma do 50 % ili II. stupanj"),
]

# Razlozi zbog kojih prijava ne prolazi ni u jednoj kategoriji. Vrijedi ih
# izdvojiti jer covjek inace prikuplja papire pa ga sustav odbije na kraju.
NE_MOGU = [
    "manje od 45 ECTS bodova u prošloj akademskoj godini (ne vrijedi za prvu "
    "godinu)",
    "prosjek ispod 40 ECTS po upisanoj godini na tom studiju",
    "drugi put upisana prva godina na istoj razini studija",
    "tri puta upisan studij na istoj razini",
    "već stečena kvalifikacija na razini na koju si upisan",
    "radni odnos, obrt ili slobodno zanimanje",
    "mirovanje prava i obveza studenta u 2026./2027.",
]
STEM_IZVADAK = ("https://mzom.gov.hr/UserDocsImages//dokumenti/Obrazovanje/"
                "DrzavneStipendije/STEM-Stipendije/Izvadak-8-9-2026//"
                "Izvadak-studijskih-programa-u-STEM-podrucjima-znanosti.xlsx")
STEM_ODLUKA = ("https://mzom.gov.hr/UserDocsImages//dokumenti/Obrazovanje/"
               "DrzavneStipendije/STEM-Stipendije//"
               "Odluka-o-broju--stem---23-9-2026.pdf")
SUSTAV = "https://vidra.srce.hr/"
MZO_SOCIO = ("https://mzom.gov.hr/istaknute-teme/odgoj-i-obrazovanje/"
             "visoko-obrazovanje/drzavne-stipendije/drzavne-stipendije-za-"
             "studente-nizega-socio-ekonomskoga-statusa/1563")
MZO_STEM = "https://mzom.gov.hr/drzavne-stipendije-za-studente-u-stem-podrucjima-znanosti/1562"
# --- RUCNO GAZENJE -------------------------------------------------------
# Stranica se od sada sama prebaci kad scraper uhvati otvoren natjecaj na
# MZO izvoru (vidi _iz_podataka nize). Ove konstante trebaju samo ako to
# zakaze ili ako nesto treba ispraviti rukom:
#
#   OTVOREN = True   -> stranica pise da je otvoreno, bez obzira na podatke
#   OTVOREN = None   -> odlucuju podaci iz output.json (zadano)
#   OTVOREN = False  -> stranica pise da nije objavljen, bez obzira na podatke
#
# Natjecaj za 2026./2027. objavljen je 7. listopada 2026., prijave teku od
# 13. listopada u 12:00. Podaci su prepisani sa stranice natjecaja, ne
# procitani — zato su upisani rukom umjesto da se ceka scraper.
OTVOREN = True
ROK = "3. studenoga 2026. do 12:00"
# Dan nakon ovog datuma stranica sama prelazi u trece stanje: prijave su
# zatvorene, ceka se rang-lista. Bez toga bi stranica koja nosi vise od
# pola sve pretrage na sajtu jos tjednima pisala "prijave su otvorene" uz
# rok koji je prosao. Kad izade natjecaj za sljedecu godinu, ovdje se
# upise novi datum (ili ROK_ISO = "" da se stanje iskljuci).
ROK_ISO = "2026-11-03"
POVEZNICA = ("https://mzom.gov.hr/istaknute-teme/natjecaji-196/natjecaj-za-"
             "dodjelu-12-150-drzavnih-stipendija-za-akademsku-godinu-2026-"
             "2027-studentima-u-redovitom-statusu-koji-studiraju-na-visokim-"
             "ucilistima-u-republici-hrvatskoj/8096")
BROJ = "12.150"
# Rang-liste za 2026./2027. objavljene su 11.12.2026. Podaci su prepisani sa
# stranice rezultata Ministarstva. Kad je REZULTATI prazan, stranica ostaje
# u stanju "ceka se rang-lista". Za iducu godinu: REZULTATI = {}.
REZULTATI = {
    "objavljeno": "11. prosinca 2026.",
    "prihvat_do": "18. prosinca 2026. do 16:00",
    "prihvat_iso": "2026-12-18",
    "prigovor_do": "19. prosinca 2026.",
    "veza": ("https://mzom.gov.hr/istaknute-teme/natjecaji-196/rezultati-"
             "natjecaja-za-dodjelu-drzavnih-stipendija-za-akademsku-godinu-"
             "2026-2027/8241"),
    "dodijeljeno": "11.450 studenata s prebivalištem u Hrvatskoj i 600 "
                   "izvan nje (kategorija E) te 2 u kategoriji P",
}
                  # jer scraper iznose i brojeve vraca kao jednu pomijesanu
                  # recenicu, pa je bolje da brojke nema nego da bude kriva
PODACI = "output.json"
# -------------------------------------------------------------------------

MZO_NATJECAJ = ("https://mzom.gov.hr/istaknute-teme/natjecaji-196/natjecaj-za-"
                "dodjelu-12-150-drzavnih-stipendija-za-akademsku-godinu-2025-"
                "2026-studentima-u-redovitom-statusu-koji-studiraju-na-visokim-"
                "ucilistima-u-republici-hrvatskoj/7289")

CSS = """
/* Dvije drzavne stipendije. Izbornik ih namjerno ne razdvaja — STEM JEST
   drzavna stipendija, pa dvije stavke u izborniku za istu stvar zbunjuju,
   a cetvrta stavka na 390px izbornik gura preko ruba ekrana. Umjesto toga
   je "Drzavna" roditelj, a razdvajanje se vidi na samoj stranici, odmah
   ispod naslova — i onima koji dodu s Googlea ravno ovamo. */
.izbor{display:grid;grid-template-columns:1fr 1fr;gap:.6rem;margin:1.4rem 0}
.izbor a,.izbor span{display:block;padding:.85rem .95rem;border-radius:10px;
  border:1px solid var(--linija);text-decoration:none;background:var(--papir)}
.izbor .tu{border-color:var(--plava);background:#EFF4FF}
.izbor b{display:block;font-size:.95rem;color:var(--tinta);line-height:1.3}
.izbor small{display:block;margin-top:.2rem;font-size:.78rem;
  color:var(--tinta-2);line-height:1.35}
.izbor a:hover{border-color:var(--plava)}
@media(max-width:480px){.izbor{grid-template-columns:1fr}}
.ds{padding:2.6rem 0 0}
.ds h1{font-size:clamp(1.7rem,5vw,2.4rem);margin-bottom:.6rem}
.ds .lead{font-size:1.04rem;color:var(--tinta-2);max-width:54ch;margin:0 0 1.6rem}
.ds h2{font-size:1.24rem;margin:2.8rem 0 .3rem}
.ds .pod{color:var(--tinta-2);font-size:.92rem;margin:0 0 1.1rem;max-width:56ch}
.ds p{font-size:.96rem;line-height:1.65}

/* stanje natjecaja — jedino sto se mijenja kad natjecaj izade */
.stanje{border:2px solid var(--plava);background:var(--karta);
  padding:1.15rem 1.2rem;display:flex;gap:1rem;align-items:center;
  flex-wrap:wrap;margin-bottom:2rem}
.stanje .txt{flex:1;min-width:16rem}
.stanje b{display:block;font-family:"PublicSans",sans-serif;font-weight:700;
  font-size:1.1rem;letter-spacing:-.012em;margin-bottom:.2rem}
.stanje span{font-size:.9rem;color:var(--tinta-2)}
.stanje a{display:inline-block;background:var(--plava);color:#fff;
  text-decoration:none;font-weight:600;font-size:.92rem;padding:.72rem 1.1rem;
  white-space:nowrap}
.stanje a:hover{filter:brightness(1.12)}

/* "otvoreno je sada" — stoji samo dok su prijave za drzavnu zatvorene.
   Pola prometa stranice dolazi na ovu stranicu s upita "drzavna
   stipendija"; kad rok prode, jedino sto im je stranica nudila bilo je
   cekanje. Gradske i zupanijske stipendije traju i dalje. */
.sada{border:1px solid var(--linija);background:var(--karta);
  padding:1.1rem 1.15rem;margin:1rem 0 0}
.sada b{display:block;font-family:"PublicSans",sans-serif;font-weight:700;
  font-size:1.02rem;margin-bottom:.3rem}
.sada p{margin:0 0 .8rem;font-size:.9rem;color:var(--tinta-2)}
.popis-z{display:flex;flex-wrap:wrap;gap:.4rem}
.popis-z a{display:inline-flex;align-items:baseline;gap:.4rem;
  font-size:.85rem;text-decoration:none;color:var(--tinta);
  border:1px solid var(--linija);padding:.34rem .6rem;background:var(--papir)}
.popis-z a:hover{border-color:var(--plava);color:var(--plava)}
.popis-z span{font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:.76rem;
  color:var(--tinta-2)}
@media(max-width:600px){.popis-z a{font-size:.82rem;padding:.32rem .5rem}}

/* brojke */
.cifre{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;
  background:var(--linija);border:1px solid var(--linija);margin:0 0 .6rem}
.cifre div{background:var(--papir);padding:.95rem .9rem}
.cifre b{display:block;font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:1.32rem;
  font-weight:500;line-height:1.15;color:var(--tinta)}
.cifre span{font-size:.76rem;color:var(--tinta-2)}

/* tko ima pravo */
.tko{display:grid;grid-template-columns:repeat(3,1fr);gap:.8rem}
.tko div{border:1px solid var(--linija);background:var(--karta);padding:1rem}
.tko .ozn{font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:.68rem;letter-spacing:.09em;
  text-transform:uppercase;color:var(--plava);margin-bottom:.35rem}
.tko b{display:block;font-size:.98rem;margin-bottom:.3rem}
.tko p{margin:0;font-size:.88rem;color:var(--tinta-2);line-height:1.55}

/* koraci — okomita traka s brojevima */
.koraci{list-style:none;margin:0;padding:0;position:relative}
.koraci::before{content:"";position:absolute;left:19px;top:22px;bottom:22px;
  width:2px;background:var(--linija)}
.koraci li{position:relative;padding:0 0 1.5rem 3.4rem;min-height:2.6rem}
.koraci li:last-child{padding-bottom:0}
.kbroj{position:absolute;left:0;top:0;width:40px;height:40px;border-radius:50%;
  background:var(--plava);color:#fff;display:flex;align-items:center;
  justify-content:center;font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:1rem;
  font-weight:500;z-index:1}
.koraci h3{font-size:1.02rem;margin:.35rem 0 .3rem}
.koraci p{margin:0;font-size:.93rem;color:var(--tinta-2);line-height:1.6;
  max-width:56ch}
.koraci p + p{margin-top:.45rem}
.koraci em{font-style:normal;font-weight:500;color:var(--tinta)}
.koraci a{color:var(--tinta);text-decoration:none;
  border-bottom:1.5px solid var(--plava)}
.koraci a:hover{color:var(--plava)}
.upoz{display:inline-block;margin-top:.5rem;background:#FEF3C7;color:#92400E;
  font-size:.85rem;padding:.45rem .7rem;line-height:1.5;max-width:56ch}

/* popis za pripremu */
.spremi{list-style:none;margin:0;padding:0}
.spremi li{display:flex;gap:.7rem;align-items:flex-start;
  border-top:1px solid var(--linija);padding:.8rem 0;font-size:.95rem}
.spremi li:last-child{border-bottom:1px solid var(--linija)}
.spremi svg{flex-shrink:0;margin-top:.15rem}
.spremi small{display:block;color:var(--tinta-2);font-size:.86rem;margin-top:.15rem}

/* gdje se koji papir vadi */
.papiri{display:grid;grid-template-columns:repeat(2,1fr);gap:.8rem;margin-top:1rem}

/* bodovanje */
.bod{width:100%;border-collapse:collapse;margin-top:1rem;
  border:1px solid var(--linija);background:var(--karta)}
.bod th,.bod td{text-align:left;padding:.6rem .8rem;font-size:.92rem;
  border-bottom:1px solid var(--linija)}
.bod th{font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:.68rem;letter-spacing:.09em;
  text-transform:uppercase;color:var(--tinta-2);background:var(--papir)}
.bod tr:last-child td{border-bottom:0}
.bod td.b{font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-weight:500;white-space:nowrap;
  width:7.5rem}
.ne-moze{list-style:none;margin:1rem 0 0;padding:0}
.ne-moze li{position:relative;padding:.4rem 0 .4rem 1.4rem;font-size:.93rem;
  border-bottom:1px solid var(--linija)}
.ne-moze li:before{content:"×";position:absolute;left:.25rem;
  color:var(--hitno);font-weight:700}
.papir{border:1px solid var(--linija);background:var(--karta);padding:.95rem 1rem}
.papir h3{font-size:.98rem;margin:0 0 .35rem;line-height:1.35}
.papir .gdje{margin:0 0 .45rem;font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:.72rem;
  letter-spacing:.03em;color:var(--plava);line-height:1.5}
.papir p{margin:0;font-size:.88rem;color:var(--tinta-2);line-height:1.6}

/* vremenska crta proslogodisnjeg natjecaja */
.crta{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;
  background:var(--linija);border:1px solid var(--linija)}
.crta div{background:var(--papir);padding:.9rem}
.crta b{display:block;font-family:"PublicSans",sans-serif;font-variant-numeric:tabular-nums;font-size:.95rem;
  color:var(--tinta)}
.crta span{font-size:.8rem;color:var(--tinta-2)}

/* izvori */
.izvori{list-style:none;margin:.4rem 0 0;padding:0;font-size:.92rem}
.izvori li{padding:.5rem 0;border-bottom:1px solid var(--linija)}
.izvori a{color:var(--tinta);text-decoration:none;
  border-bottom:1.5px solid var(--plava)}
.izvori a:hover{color:var(--plava)}
.napomena{margin-top:2.4rem;border:1px dashed var(--linija);padding:1rem 1.1rem;
  font-size:.9rem;color:var(--tinta-2);line-height:1.6}

@media(max-width:700px){
  .cifre{grid-template-columns:repeat(2,1fr)}
  .tko{grid-template-columns:1fr}
  .crta{grid-template-columns:1fr}
  .papiri{grid-template-columns:1fr}
}
@media(max-width:600px){
  .ds{padding:1.9rem 0 0}
  .ds h2{font-size:1.1rem;margin-top:2.2rem}
  .stanje{padding:1rem .9rem}
  .stanje a{width:100%;text-align:center}
  .koraci li{padding-left:3rem}
  .koraci::before{left:17px}
  .kbroj{width:36px;height:36px;font-size:.92rem}
}
"""


def _kvacica():
    return ('<svg width="17" height="17" viewBox="0 0 17 17" aria-hidden="true">'
            '<circle cx="8.5" cy="8.5" r="8.5" fill="#DCFCE7"/>'
            '<path d="M4.6 8.8l2.5 2.5 5-5.2" stroke="#15803D" stroke-width="2"'
            ' fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>')


KORACI = [
    ("Provjeri kako se prijavljuješ — prije nego natječaj izađe",
     ['Na državnim stranicama to zovu <em>vjerodajnicom</em>; to su samo '
      'korisničko ime i lozinka kojima dokazuješ da si to ti.',
      f'Prijava se ne otvara imenom koje sam izmisliš. U sustav se '
      f'ulazi <strong>AAI@EduHr</strong> elektroničkim identitetom (onaj koji '
      f'dobiješ na fakultetu) ili prijavom preko sustava <strong>e-Građani</strong> — onom istom kojom otvaraš e-Poreznu ili e-Zdravstveno.',
      'Ako ti AAI lozinka ne radi ili je nikad nisi aktivirao, to se rješava na '
      'matičnom fakultetu i zna potrajati koji dan.'],
     'Ovo je najčešći razlog zbog kojeg ljudi propuste rok — ne sam natječaj, '
     'nego to što na zadnji dan otkriju da se ne mogu prijaviti u sustav.'),

    ("Otvori sustav VIDRA",
     [f'Prijave idu isključivo preko <a href="{SUSTAV}" target="_blank" '
      f'rel="noopener">vidra.srce.hr</a> — nacionalnog sustava za studentske '
      f'natječaje. Isti sustav vodi i natječaje za smještaj i prijevoz.',
      'Nema papirnate prijave i ništa se ne šalje poštom.'], None),

    ("Ispuni elektronički obrazac",
     ['Velik dio podataka sustav sam dohvaća iz državnih registara čim se '
      'prijaviš, pa ne prepisuješ ono što država već zna o tebi.',
      'Tvoje je da provjeriš je li dohvaćeno točno i dopuniš ostalo.'], None),

    ("Priloži samo ono što sustav nije sam dohvatio",
     ['Prilozi moraju biti <strong>na hrvatskome jeziku</strong> i predaju se '
      'samo elektronički — ništa se ne šalje poštom.',
      'Koji dokumenti trebaju ovisi o tvojim okolnostima, a ne o tome tko si. '
      'Većina studenata ne prilaže gotovo ništa. Popis i gdje se što vadi je '
      '<a href="#papiri">niže na ovoj stranici</a>.'], None),

    ("Rezultati, rang-lista i prihvaćanje",
     ['Bodovi i mjesto na rang-listi vide se u samom sustavu. Kod socio-ekonomske '
      'kategorije na bodove utječu prihodi kućanstva, braća i sestre u školovanju, '
      'život u domu i upis deficitarnog zanimanja.',
      'Ako prođeš, imaš rok da stipendiju prihvatiš i potpišeš ugovor. '
      'Isplata ide mjesečno, do 15. u mjesecu.'],
     'Prihvaćanje ima svoj rok, odvojen od roka prijave. Tko ga prespava, '
     'gubi stipendiju koju je već dobio.'),
]

# Sto sustav dohvaca sam. Ovo je najkorisniji podatak na stranici: ljudi
# krenu skupljati papire koje nitko ne trazi.
SAM_DOHVACA = [
    ("Prihodi kućanstva", "iz EDIP registra Porezne uprave"),
    ("Invaliditet", "iz Registra osoba s invaliditetom"),
    ("Roditeljstvo i razvod", "iz državnih matica"),
    ("Status hrvatskog branitelja", "iz Registra hrvatskih branitelja"),
    ("Školovanje i upis", "iz e-Matica i Informacijskog sustava studentskih prava"),
    ("Mirovinski podaci", "iz registra mirovinskog osiguranja"),
]

# Sto se ipak vadi rukom — i tocno gdje. (naslov, gdje, kako)
PAPIRI = [
    ("Korisničko ime i lozinka za AAI@EduHr",
     "Tvoj fakultet, administrator informacijskog sustava",
     "Ne izdaje se centralno nego na matičnom učilištu — referada zna uputiti "
     "kome. Preuzima se osobno, uz OIB i indeks, a i zaboravljena lozinka se "
     "mijenja osobno. Zato ovo rješavaj tjednima prije, ne na dan prijave."),

    ("Ili prijava preko e-Građana",
     "gov.hr/e-gradjani",
     "Ako se već prijavljuješ mobilnim bankarstvom ili osobnom iskaznicom s "
     "čipom, pristup imaš. To je brži put od AAI-ja ako ti on ne radi."),

    ("Rodni list brata ili sestre",
     "e-Građani, usluga e-Matične knjige",
     "Zatražiš elektronički zapis i stigne ti u korisnički pretinac. Dovoljna je "
     "i najjednostavnija razina prijave. Treba samo ako prijavljuješ "
     "braću ili sestre u školovanju, jer oni nose bodove."),

    ("Potvrda o školovanju brata ili sestre",
     "Škola ili fakultet koji pohađaju",
     "Vadi je osoba na koju glasi, u svojoj referadi ili tajništvu škole. "
     "Traje nekoliko minuta, ali netko mora otići."),

    ("Smrtni list roditelja",
     "Matični ured",
     "Preko e-Građana dostupni su rodni i vjenčani list; smrtni se i dalje vadi "
     "u matičnom uredu, u bilo kojem, ne nužno mjestu rođenja."),

    ("Sudska odluka o razvodu roditelja",
     "Presuda koju roditelji već imaju",
     "Ako je primjerak izgubljen, preslika se traži na sudu koji je donio "
     "presudu. Razvod nosi bodove u socio-ekonomskoj kategoriji."),

    ("Potvrda o skrbništvu ili smještaju",
     "Hrvatski zavod za socijalni rad, područni ured prema prebivalištu",
     "To je ustanova koja je naslijedila centre za socijalnu skrb. Popis "
     "područnih ureda je na socskrb.hr."),

    ("Rješenje o priznatom statusu iz Domovinskog rata",
     "Upravno tijelo koje je status priznalo",
     "Za kategoriju D-1. Traži se ondje gdje je rješenje izvorno izdano — "
     "najčešće u županijskom upravnom odjelu nadležnom za branitelje."),

    ("Potvrda o kategorizaciji sportaša",
     "Hrvatski olimpijski odbor",
     "HOO vodi Registar kategoriziranih sportaša. Ako si u njemu, potvrda nosi "
     "dodatne bodove."),

    ("Potvrda o upisu na doktorski studij",
     "Referada matičnog učilišta",
     "Samo za kategoriju P. Za preddiplomski i diplomski studij upis se dohvaća "
     "automatski, pa potvrdu ne trebaš."),

    ("Potvrda o prihodima ostvarenima u inozemstvu",
     "Porezna uprava te države",
     "Hrvatski registri vide samo prihode u Hrvatskoj. Ako je netko iz kućanstva "
     "radio u inozemstvu, taj se dio dokazuje sam."),
]

VREMENSKA = [
    ("14.10.", "objavljen natječaj, u 12:00"),
    ("4.11.", "istekao rok prijave, u 12:00"),
    ("do 25.10.", "javni poziv za STEM stipendije"),
    ("do 15.", "isplata svakog mjeseca"),
]


def _iz_podataka():
    """Procita output.json i vrati (otvoren, rok, poveznica) za MZO izvor.

    Vraca (False, "", "") ako natjecaj nije otvoren ili ako se podaci ne
    mogu procitati. Namjerno ne dira iznose ni broj stipendija — scraper
    ih vraca kao jednu recenicu u kojoj su pomijesane STEM i socio brojke,
    pa bi automatsko citanje lako objavilo krivu brojku.
    """
    try:
        with open(PODACI, encoding="utf-8") as f:
            zapisi = json.load(f)
    except (OSError, ValueError):
        return False, "", ""

    kljuc = MZO_SOCIO.rstrip("/")
    for r in zapisi:
        if (r.get("url") or "").rstrip("/") != kljuc:
            continue
        if not (r.get("status") or "").startswith("OTVORENO"):
            return False, "", ""
        rok = (r.get("rok_tekst") or "").strip().rstrip(".")
        # "4. listopada 2025. do 12.00 sati" -> "4. listopada 2025. do 12:00"
        rok = re.sub(r"(\d{1,2})[.:](\d{2})\s*(sati|h)?$", r"\1:\2", rok)
        return True, rok, r.get("url") or MZO_SOCIO
    return False, "", ""


def izbor(tu):
    """Traka s dvije drzavne stipendije. `tu` je "socio" ili "stem"."""
    socio = (f'<b>Niži socio-ekonomski status</b>'
             f'<small>{IZNOS} mjesečno · {BROJ_STIPENDIJA} stipendija · '
             f'prema prihodu kućanstva i uspjehu</small>')
    stem = (f'<b>STEM područja</b>'
            f'<small>{STEM_OSTALI} ili {STEM_NASTAVNICKI} mjesečno · '
            f'{STEM_BROJ} stipendija · prema studijskom programu i uspjehu</small>')
    a = (f'<span class="tu">{socio}</span>' if tu == "socio"
         else f'<a href="drzavna-stipendija.html">{socio}</a>')
    b = (f'<span class="tu">{stem}</span>' if tu == "stem"
         else f'<a href="stem-stipendije.html">{stem}</a>')
    return (f'<p class="pod" style="margin-bottom:.2rem"><b>Državne '
            f'stipendije su dva odvojena natječaja.</b> Prijavljuju se '
            f'zasebno i izlaze u različito vrijeme.</p>'
            f'<div class="izbor">{a}{b}</div>')


def _blok_otvoreno(zupanije, ukupno):
    """Popis zupanija s brojem otvorenih natjecaja.

    `zupanije` je [(ime, slug, broj_lokalnih), ...] iz web.py — koliko je
    natjecaja raspisano bas u toj zupaniji, bez onih za cijelu Hrvatsku.
    S njima bi svaka zupanija imala istih devet i brojka ne bi govorila
    nista. Zupanijska stranica ih prikazuje i broji, pa tekst ispod
    naslova kaze sto ovdje broj znaci.

    `ukupno` je stvaran broj otvorenih natjecaja; NE zbraja se iz brojeva
    po zupanijama.

    Vraca "" kad nema sto pokazati, pa stranica ostaje kakva je bila."""
    if not zupanije or not ukupno:
        return ""
    veze = "".join(
        f'<a href="zupanija/{sl}.html">{ime.replace(" županija", "")}'
        + (f'<span>{n}</span>' if n else '') + '</a>'
        for ime, sl, n in zupanije)
    je = oblik(ukupno, "otvoren je", "otvorena su", "otvoreno je")
    nat = oblik(ukupno, "natječaj", "natječaja", "natječaja")
    return f"""<div class="sada">
  <b>{"Ovo je otvoreno sada" if REZULTATI else "Dok čekaš rang-listu — ovo je otvoreno sada"}</b>
  <p>Gradovi i županije raspisuju svoje stipendije kroz listopad i
     studeni, neovisno o državnoj. {je.capitalize()} {ukupno} {nat}.
     Broj uz županiju je koliko ih je raspisano baš ondje — uz njih
     svima vrijede i natječaji za cijelu Hrvatsku.</p>
  <div class="popis-z">{veze}</div>
</div>"""


def _naslov_i_opis():
    """Naslov i opis stranice prema fazi natjecaja.

    Naslov je ono sto covjek vidi u Googleu. Do 9.11.2026. stajao je
    "kad kreću prijave" i kad su prijave vec bile zatvorene: stranica je bila
    na 2.-5. mjestu za "drzavna stipendija 2026", a klikalo ju je 3-6 %
    onih koji su je vidjeli. Nakon roka ljudi traze rezultate i rang-listu
    ("rezultati drzavne stipendije 2026"), pa naslov mora reci da je to tu."""
    danas = date.today().isoformat()
    if REZULTATI:
        return ("Rezultati državne stipendije 2026./2027. — rang-lista objavljena",
                "Rang-liste za državnu stipendiju objavljene su " +
                REZULTATI["objavljeno"] + " Uvjete prihvaćaš u VIDRI do " +
                REZULTATI["prihvat_do"] + " — kako, s kojim računom i rok "
                "za prigovor.")
    if OTVOREN and ROK_ISO and danas > ROK_ISO:
        return ("Državna stipendija 2026./2027. — rezultati, rang-lista i isplata",
                "Prijave za državnu stipendiju zatvorene su " +
                ROK.split(" do ")[0] + " Kad izlazi rang-lista, kako je prihvatiti, "
                "rok za prigovor i kad stiže prva isplata od 200 €.")
    if OTVOREN:
        return ("Državna stipendija 2026./2027. — prijave do " +
                ROK.split(" do ")[0] + ", uvjeti i iznos",
                "Prijave za državnu stipendiju su otvorene do " + ROK +
                ". Kako se prijaviti u VIDRI korak po korak, što pripremiti, "
                "tko ima pravo i koliko iznosi.")
    return ("Državna stipendija 2026./2027. — kad kreću prijave, uvjeti i iznos",
            "Kako se prijaviti na državnu stipendiju: korak po korak, što "
            "pripremiti, koliko iznosi i kad se očekuje natječaj. Provjereno na "
            "stranicama Ministarstva znanosti, obrazovanja i mladih.")


def _blok_stanja(zupanije=(), ukupno=0):
    """Plavi okvir na vrhu — sam se prebaci kad scraper uhvati natjecaj."""
    citan_otvoren, citan_rok, citana_veza = _iz_podataka()
    otvoren = citan_otvoren if OTVOREN is None else OTVOREN
    rok_txt = ROK or citan_rok
    veza = POVEZNICA or citana_veza

    if REZULTATI:
        r = REZULTATI
        if date.today().isoformat() <= r["prihvat_iso"]:
            hitno = (f'<strong>Ako si na rang-listi, uvjete moraš prihvatiti do '
                     f'{r["prihvat_do"]}</strong> \u2014 inače se smatra da '
                     f'stipendiju ne prihvaćaš. ')
        else:
            hitno = (f'Rok za prihvat uvjeta bio je {r["prihvat_do"]}. ')
        return f"""<div class="stanje">
  <div class="txt">
    <b>Rang-liste su objavljene \u2014 {r["objavljeno"]}</b>
    <span>{hitno}Prijavi se u <a href="https://vidra.srce.hr" target="_blank"
      rel="noopener" style="display:inline;background:none;color:var(--plava);
      padding:0;font-weight:600">VIDRU</a>, otvori <em>Moje prijave \u2192
      Aktivne prijave</em>, upiši IBAN svog tekućeg računa i potvrdi uvjete.
      Ako ti je račun blokiran, prvo u Fini otvori zaštićeni račun.
      Stipendiju je dobilo {r["dodijeljeno"]}. Tko je nije dobio, može
      pisani prigovor poslati poštom Ministarstvu do {r["prigovor_do"]}
      (vrijedi datum na pošti). Isplata je 9 rata po 200,00 eura i
      počinje najkasnije 31. prosinca.</span>
  </div>
  <a href="{r["veza"]}" target="_blank" rel="noopener"
     data-goatcounter-click="rezultati-drzavna">Pogledaj rang-liste &rarr;</a>
</div>""" + _blok_otvoreno(zupanije, ukupno)

    if otvoren and ROK_ISO and date.today().isoformat() > ROK_ISO:
        return f"""<div class="stanje">
  <div class="txt">
    <b>Prijave su zatvorene \u2014 \u010deka se rang-lista</b>
    <span>Rok je bio {rok_txt or ROK}. Ministarstvo rang-liste objavljuje na
      svojim stranicama; datum nije unaprijed odre\u0111en. <strong>Od objave
      rang-liste ima\u0161 sedam dana da u sustavu prihvati\u0161 uvjete
      stipendiranja</strong> \u2014 tko to ne u\u010dini, smatra se da
      stipendiju ne prihva\u0107a. Prigovor se podnosi u roku od osam dana od
      objave. Isplata je 9 rata po 200,00 eura i po\u010dinje najkasnije
      31. prosinca.</span>
  </div>
  <a href="https://whatsapp.com/channel/0029Vb8yRo75Ui2aMzBAjv1a"
     target="_blank" rel="noopener">Javi mi kad izađe &rarr;</a>
</div>""" + _blok_otvoreno(zupanije, ukupno)

    if otvoren:
        rok = f" Rok prijave je <strong>{rok_txt}</strong>." if rok_txt else ""
        kolko = f" Dodjeljuje se {BROJ} stipendija." if BROJ else ""
        gumb = (f'<a href="{veza}" target="_blank" rel="noopener">'
                f'Otvori natječaj &rarr;</a>') if veza else ""
        return f"""<div class="stanje">
  <div class="txt">
    <b>Natječaj je objavljen — prijave su otvorene</b>
    <span>Prijavljuje se elektronički, kroz sustav VIDRA.{rok}{kolko}</span>
  </div>
  {gumb}
</div>"""
    return """<div class="stanje">
  <div class="txt">
    <b>Natječaj za 2026./2027. još nije objavljen</b>
    <span>Ministar ga po pravilu raspisuje do 15. listopada. Prošle je godine
      izašao 14. listopada. Javimo ti na WhatsAppu istoga dana.</span>
  </div>
  <a href="https://whatsapp.com/channel/0029Vb8yRo75Ui2aMzBAjv1a"
     target="_blank" rel="noopener">Obavijesti me &rarr;</a>
</div>"""


def stranica(mapa, broj_izvora, vrijeme, zupanije=(), ukupno=0):
    """Napise docs/drzavna-stipendija.html.

    `zupanije` je [(ime, slug, broj_otvorenih), ...], `ukupno` broj
    otvorenih natjecaja; koriste se samo kad su prijave za drzavnu
    zatvorene."""
    blok_stanja = _blok_stanja(zupanije, ukupno)
    import stem as _stem  # kasni uvoz: stem.py uvozi ovaj modul
    if _stem.zatvoren():
        stem_uvod = ('Ako studiraš u STEM području, postoji drugi javni poziv, '
                     's većim iznosom i vlastitim rang-listama. '
                     f'<strong>Prijave su zatvorene {_stem.ROK.split(" do ")[0]}'
                     '</strong> ' + ('Rang-liste su objavljene '
                     + _stem.REZULTATI['objavljeno'] + ' '
                     if getattr(_stem, 'REZULTATI', None)
                     else 'Čeka se rang-lista. '))
        stem_cetvrta = ('<div><b>zatvoreno</b>'
                        f'<span>rok je bio {_stem.ROK.split(" do ")[0]}</span></div>')
        stem_biljeska = ('Poziv je objavljen ' + _stem.OTVOREN_OD +
                         ', a broj stipendija ministar je odlukom od '
                         '23. rujna 2026. odredio na ' + STEM_BROJ +
                         ', za razdoblje od listopada 2026. do lipnja 2027., '
                         'u devet rata.')
    elif _stem.OTVOREN:
        stem_uvod = (f'Ako studiraš u STEM području, postoji drugi javni poziv, '
                     f's većim iznosom i vlastitim rang-listama. '
                     f'<strong>Prijave su otvorene do {_stem.ROK}.</strong> ')
        stem_cetvrta = (f'<div><b>{_stem.ROK.split(" do ")[0].replace(" 2026.", "")}</b>'
                        f'<span>rok prijave za STEM, do 12:00</span></div>')
        stem_biljeska = ('Poziv je objavljen ' + _stem.OTVOREN_OD +
                         ', a broj stipendija ministar je odlukom od '
                         '23. rujna 2026. odredio na ' + STEM_BROJ +
                         ', za razdoblje od listopada 2026. do lipnja 2027., '
                         'u devet rata.')
    else:
        stem_uvod = ('Ako studiraš u STEM području, postoji drugi javni poziv, '
                     's većim iznosom i vlastitim rang-listama. '
                     'Prijavljuje se zasebno i izlazi kasnije od ovoga. ')
        stem_cetvrta = ('<div><b>do 25.10.</b>'
                        '<span>rok da ministar raspiše poziv</span></div>')
        stem_biljeska = ('Broj je poznat prije poziva — ministar ga je odlukom '
                         'od 23. rujna 2026. odredio na ' + STEM_BROJ +
                         ' stipendija, za razdoblje od listopada 2026. do '
                         'lipnja 2027., u devet rata.')
    koraci = ""
    for i, (naslov, odlomci, upozorenje) in enumerate(KORACI, 1):
        tijelo = "".join(f"<p>{o}</p>" for o in odlomci)
        if upozorenje:
            tijelo += f'<div class="upoz">{upozorenje}</div>'
        koraci += (f'<li><span class="kbroj">{i}</span>'
                   f'<h3>{naslov}</h3>{tijelo}</li>')

    sam = "".join(
        f'<li>{_kvacica()}<div><strong>{n}</strong><small>{o}</small></div></li>'
        for n, o in SAM_DOHVACA)

    papiri = "".join(
        f'<div class="papir"><h3>{n}</h3>'
        f'<p class="gdje">{g}</p><p>{k}</p></div>'
        for n, g, k in PAPIRI)

    crta = "".join(f'<div><b>{d}</b><span>{o}</span></div>' for d, o in VREMENSKA)

    bod_prihod = "".join(f'<tr><td>{r}</td><td class="b">{b}</td></tr>'
                         for r, b in BODOVI_PRIHOD)
    bod_ostalo = "".join(f'<tr><td class="b">{b}</td><td>{o}</td></tr>'
                         for b, o in BODOVI_OSTALO)
    ne_moze = "".join(f"<li>{x}</li>" for x in NE_MOGU)

    html = glava(*_naslov_i_opis(), CSS)
    html += navigacija("drzavna")
    # Poziv na obavijesti ide i ovdje. Ovo je adresa koja ide u medije i u
    # WhatsApp kanal, pa je cesto prva stranica koju covjek vidi — a dosad
    # na njoj nije bilo nacina da ostavi mail.
    try:
        from obavijesti import poziv as _poziv_obavijesti
        # Dok se ceka rang-lista, ljudi na ovu stranicu dolaze po rezultate,
        # pa poziv obecava upravo to (mail o rang-listi ide svim pretplatnicima).
        if REZULTATI:
            prijava = _poziv_obavijesti(
                naslov="Javimo ti kad se otvori natječaj za tebe",
                opis="Državna je gotova, ali gradovi, županije i tvrtke "
                     "raspisuju stipendije kroz cijelu godinu. Ostavi mail i "
                     "odaberi županiju: javimo ti kad se otvori natječaj koji "
                     "te se tiče. Ne šaljemo ništa drugo.")
        elif OTVOREN and ROK_ISO and date.today().isoformat() > ROK_ISO:
            prijava = _poziv_obavijesti(
                naslov="Javimo ti čim izađe rang-lista",
                opis="Ostavi mail i odaberi županiju: javljamo ti rezultate "
                     "državne stipendije, a poslije i natječaje za tvoj grad "
                     "i županiju. Ne šaljemo ništa drugo.")
        else:
            prijava = _poziv_obavijesti()
    except Exception:
        prijava = ""

    html += f"""<main class="w"><section class="ds">
<h1>Državna stipendija</h1>
<p class="lead">Najveći natječaj za stipendije u Hrvatskoj. Ove akademske
godine dodjeljuje se {BROJ_STIPENDIJA} stipendija po {IZNOS} mjesečno, kroz
devet rata. Ovdje je kako se prijaviti, korak po korak.</p>

{izbor("socio")}

{blok_stanja}

<div class="cifre">
  <div><b>{IZNOS}</b><span>mjesečno</span></div>
  <div><b>{RATA}</b><span>mjesečnih rata</span></div>
  <div><b>{UKUPNO}</b><span>ukupno po godini</span></div>
  <div><b>{BROJ_STIPENDIJA}</b><span>stipendija ove godine</span></div>
</div>

{prijava}

<h2>Tko se može prijaviti</h2>
<p class="pod">Redoviti studenti na visokim učilištima u Hrvatskoj. Natječaj ima
tri odvojene kategorije, sa zasebnim rang-listama.</p>
<div class="tko">
  <div>
    <div class="ozn">Kategorija E</div>
    <b>Slabiji socio-ekonomski status</b>
    <p>Prosječni mjesečni prihodi po članu kućanstva ne prelaze 160 %
       proračunske osnovice. Najveća kategorija.</p>
  </div>
  <div>
    <div class="ozn">Kategorija D-1</div>
    <b>Djeca iz Domovinskog rata</b>
    <p>Djeca poginulih, umrlih ili nestalih osoba, te vojni i civilni invalidi
       rata i civilni invalidi iz Domovinskog rata.</p>
  </div>
  <div>
    <div class="ozn">Kategorija P</div>
    <b>Invaliditet i skrbništvo</b>
    <p>Studenti s invaliditetom i oni koji su bili pod skrbništvom ili imaju
       pravo na smještaj — na doktorskim studijima.</p>
  </div>
</div>

<h2>Kako se prijaviti</h2>
<p class="pod">Cijela prijava je elektronička. Ovih pet koraka vrijedi za sve
kategorije.</p>
<ol class="koraci">{koraci}</ol>

<h2 id="papiri">Koje papire trebaš i gdje se vade</h2>
<p class="pod">Prvo dobra vijest: većinu toga ne moraš nigdje vaditi. Čim se
prijaviš, sustav sam povuče podatke iz državnih registara.</p>
<ul class="spremi">{sam}</ul>

<p class="pod" style="margin-top:1.6rem">Rukom se prilaže samo ono što u
registrima ne piše. Za većinu studenata to je malo ili ništa — popis ispod je
redom po tome koliko se često traži.</p>
<div class="papiri">{papiri}</div>

<h2>Kako se boduje</h2>
<p class="pod">Bodovi odlučuju tko dobiva stipendiju u kategoriji E. Prvo se
boduje prihod po članu kućanstva, a onda se na to <b>zbraja</b> sve ostalo što
se na tebe odnosi. Kod istog broja bodova prednost ima niži prihod.</p>

<table class="bod">
  <tr><th>Prihod po članu kućanstva</th><th>Bodovi</th></tr>
  {bod_prihod}
</table>

<p class="pod" style="margin-top:1.6rem">Na to se dodaje:</p>
<table class="bod">
  {bod_ostalo}
</table>

<p class="pod" style="margin-top:1.6rem"><b>Tko se ne može prijaviti</b>, ni u
jednoj kategoriji:</p>
<ul class="ne-moze">{ne_moze}</ul>

<p class="pod">Za kategoriju D-1 prag prihoda je stroži — {PRAG_D1} po članu
kućanstva umjesto {PRAG_E}.</p>

<h2>STEM stipendije su odvojen natječaj</h2>
<p class="pod">{stem_uvod}<a href="stem-stipendije.html"><b>Sve o STEM stipendijama &rarr;</b></a></p>
<div class="cifre">
  <div><b>{STEM_NASTAVNICKI}</b><span>mjesečno, nastavnički STEM studiji</span></div>
  <div><b>{STEM_OSTALI}</b><span>mjesečno, ostali STEM studiji</span></div>
  <div><b>{STEM_BROJ}</b><span>stipendija ove godine</span></div>
  {stem_cetvrta}
</div>
<p class="pod">{stem_biljeska}</p>

<p class="pod" style="margin-top:1.4rem"><b>Prije svega ostalog provjeri je li
tvoj studij na popisu.</b> „STEM” ovdje nije isto što i tehnički fakultet —
vrijedi službeni Izvadak studijskih programa koji Ministarstvo objavljuje uz
poziv. Studiji su iz biotehničkog, tehničkog, biomedicinskog i prirodnog
područja, uz dio informatičkih. Ako tvog programa nema na popisu, prijava ne
prolazi bez obzira na ocjene.</p>

<p class="pod"><b>Nastavnički STEM studiji se ne natječu.</b> Njima stipendija
pripada svima koji zadovolje uvjete iz pravilnika. Tek se ostatak dijeli po
rang-listama, i to po unaprijed određenim postocima:</p>
<ul class="spremi">
  <li>30 % — prva godina prijediplomskog, integriranog i stručnog kratkog studija</li>
  <li>40 % — više godine prijediplomskog i druga godina stručnog kratkog studija</li>
  <li>10 % — više godine integriranog prijediplomskog i diplomskog studija</li>
  <li>10 % — prva godina diplomskog studija</li>
  <li>10 % — druga godina diplomskog studija</li>
</ul>

<p class="pod">Prijava se predaje u Sustavu državnih stipendija, elektronički.
Rang-liste Ministarstvo objavljuje najkasnije 60 dana od zatvaranja poziva.</p>

<h2>Kako je išlo prošle godine</h2>
<p class="pod">Datumi iz natječaja za 2025./2026. Ovogodišnji mogu biti drugi,
ali razmaci su obično slični.</p>
<div class="crta">{crta}</div>

<h2>Gdje to piše</h2>
<p class="pod">Sve na ovoj stranici prepisano je s ovih adresa. Prije prijave
provjeri ih sam — vrijedi ono što piše u natječaju, ne ovdje.</p>
<ul class="izvori">
  <li><a href="{MZO_SOCIO}" target="_blank" rel="noopener">Ministarstvo — državne
      stipendije za studente nižega socio-ekonomskog statusa</a></li>
  <li><a href="{MZO_STEM}" target="_blank" rel="noopener">Ministarstvo — državne
      stipendije u STEM područjima</a></li>
  <li><a href="{STEM_ODLUKA}" target="_blank" rel="noopener">Odluka o broju
      STEM stipendija za 2026./2027. (PDF)</a></li>
  <li><a href="{STEM_IZVADAK}" target="_blank" rel="noopener">Izvadak studijskih
      programa koji se priznaju kao STEM (XLSX)</a></li>
  <li><a href="{MZO_NATJECAJ}" target="_blank" rel="noopener">Natječaj za
      2025./2026. — prošlogodišnji tekst s rokovima</a></li>
  <li><a href="{SUSTAV}" target="_blank" rel="noopener">VIDRA — sustav u kojem
      se predaje prijava</a></li>
</ul>

<p class="napomena">Ovu stranicu održavamo ručno, a podatke provjeravamo na
stranicama ministarstva. Dok novi natječaj ne izađe, sve brojke odnose se na
akademsku godinu 2025./2026. i mogu se promijeniti. Ako uočiš da je nešto
zastarjelo, javi nam i ispravit ćemo.</p>
</section>
{prijava}
</main>"""
    html += podnozje(broj_izvora, vrijeme)
    put = os.path.join(mapa, "drzavna-stipendija.html")
    open(put, "w", encoding="utf-8").write(html)
    return "drzavna-stipendija.html"
