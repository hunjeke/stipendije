# -*- coding: utf-8 -*-
"""Slanje tjednih obavijesti kroz Brevo API.

Zasto postoji
=============
Rucno slanje je znacilo 9 do 27 prolazaka kroz Brevo sucelje, a filtar u
sucelju ne zna "samo moj grad": moglo se birati ima li covjek upisan grad
ili nema, ali ne i koji. Zato su gradski natjecaji isli cijeloj zupaniji.

Ovdje publiku racuna skripta, pa pravilo moze biti tocno:

  * tko je upisao grad   -> natjecaji svoga grada + svoje zupanije
  * tko nije upisao grad -> svi natjecaji zupanije, ukljucivo gradske,
                            i zamolba da upise mjesto
  * drzavna stipendija   -> svima, zasebnom porukom

Salje se kao kampanja, ne transakcijski mail, pa odjava i obrada privole
ostaju iste kao dosad.

Kako se pokrece
===============
    python posalji.py                # proba: ispise kome bi sto islo
    python posalji.py --nacrt        # napravi kampanje u Brevu, ne salje
    python posalji.py --salji        # napravi i posalje

Proba je zadano stanje. Nista se ne salje dok se ne napise --salji.

Treba BREVO_API_KEY u okolini (u Actionsima: Settings -> Secrets).
"""
import json
import os
import re
import sys
import time
from datetime import date, timedelta

import requests

from functools import lru_cache

from scraper import bez_kvacica
from novosti import (novi_natjecaji, vec_javljeno, _spoji_iste, _kome,
                     _skupina, _iznos, _rok, _drzavna, _poruka, POSLANO)

API = "https://api.brevo.com/v3"
# Lista se bira po ID-u ako je zadan, inace po nazivu. ID je pouzdaniji:
# naziv se trazi doslovno, pa "Obavijesti" i "Obavjesti" nisu ista stvar i
# jedno slovo razlike zaustavi cijelo slanje. ID se u Brevu vidi u adresi
# liste i ne mijenja se kad se lista preimenuje.
LISTA_ID = os.environ.get("BREVO_LISTA_ID", "").strip()
LISTA = os.environ.get("BREVO_LISTA") or "Obavijesti"
POSILJATELJ = {"name": "Stipendije.hr",
               "email": (os.environ.get("BREVO_FROM")
                         or "obavijesti@stipendije.hr")}
# Obrazac za promjenu postavki (EMAIL + GRAD). Bez njega {{ update_profile }}
# vodi na Brevov standardni obrazac u kojem nema polja za grad.
OBRAZAC_ID = int(os.environ.get("BREVO_UPDATE_FORM_ID", "0") or 0)

STRANICA = "https://stipendije.hr"
DRZAVNA_STRANICA = "https://stipendije.hr/drzavna-stipendija.html"

# Koliko najvise poruka smije otici u jednom pokretanju. Besplatni plan ima
# 300 dnevno; ovo je zastita od petlje koja se otme, ne od plana.
NAJVISE = 400

# Koliko mailova Brevo pusti u jednom danu. Besplatni plan: 300.
# Ovo nije sitnica nego jedina stvar koja dijeli ispravno slanje od tihog
# gubitka: bez nje bi se kampanje slale redom dok Brevo ne pocne odbijati,
# a poslano.json bi svejedno zapisao sve natjecaje kao poslane — pa se
# zadnjim skupinama ne bi javilo ni sljedeci tjedan.
DNEVNO = int(os.environ.get("BREVO_DNEVNO", "300") or 300)

ZA_KOGA = {"ucenik": " — samo za učenike",
           "student": " — samo za studente",
           "oba": ""}


# ---------------------------------------------------------------- API ----
def _kljuc():
    k = os.environ.get("BREVO_API_KEY", "").strip()
    if not k:
        sys.exit("Nema BREVO_API_KEY u okolini. Bez njega se ne može ništa.")
    return k


# Koliko se puta ceka kad Brevo odgovori 429 (previse zahtjeva), i koliko
# sekundi. Brevo racuna zahtjeve po minuti i po satu; "pocisti" pa odmah
# "salji" potrosi stotinjak poziva u par sekundi i granica se dosegne na
# prvoj kampanji. Bez cekanja cijelo pokretanje padne, a vec poslane
# kampanje se ne mogu povuci — zato se ceka, ne odustaje.
CEKANJA = (5, 15, 30, 60, 120, 120)


def zovi(put, nacin="GET", tijelo=None, tiho=False):
    """Jedan poziv na Brevo. Puca glasno: tiha greska pri slanju je gora
    od srusene skripte, jer se ne vidi je li posla posla ili nije.

    Na 429 ceka i pokusava ponovo. Ako Brevo kaze koliko da ceka
    (zaglavlje Retry-After), postuje se njegova brojka."""
    for pokusaj, cekaj in enumerate((0,) + CEKANJA):
        if cekaj:
            time.sleep(cekaj)
        odg = requests.request(
            nacin, API + put, timeout=60,
            headers={"api-key": _kljuc(), "accept": "application/json",
                     "content-type": "application/json"},
            data=json.dumps(tijelo) if tijelo is not None else None)
        if odg.status_code != 429:
            break
        koliko = odg.headers.get("Retry-After") or odg.headers.get("retry-after")
        if koliko and str(koliko).strip().isdigit():
            cekanje = min(int(koliko), 300)
            print(f"      Brevo traži pauzu od {cekanje} s "
                  f"(pokušaj {pokusaj + 1})")
            time.sleep(cekanje)
        elif pokusaj < len(CEKANJA):
            print(f"      Brevo odbija zbog prečestih zahtjeva, "
                  f"čekam {CEKANJA[pokusaj]} s (pokušaj {pokusaj + 1})")
    if odg.status_code >= 400:
        if tiho:
            return None
        raise RuntimeError(f"{nacin} {put} -> {odg.status_code} {odg.text[:400]}")
    if not odg.content:
        return {}
    return odg.json()


def id_liste(ime):
    """ID liste. Ako je BREVO_LISTA_ID zadan, naziv se ne gleda."""
    if LISTA_ID:
        try:
            return int(LISTA_ID)
        except ValueError:
            raise RuntimeError(f"BREVO_LISTA_ID nije broj: {LISTA_ID!r}")
    offset = 0
    while True:
        d = zovi(f"/contacts/lists?limit=50&offset={offset}")
        for l in d.get("lists", []):
            if l.get("name") == ime:
                return l["id"]
        offset += 50
        if offset >= d.get("count", 0):
            raise RuntimeError(
                f"Lista {ime!r} ne postoji u Brevu. Provjeri točan naziv u "
                f"Contacts → Lists, ili zadaj BREVO_LISTA_ID.")


def kontakti(list_id):
    """Svi pretplatnici s liste, s atributima. Preskacu se odjavljeni."""
    out, offset = [], 0
    while True:
        d = zovi(f"/contacts/lists/{list_id}/contacts?limit=500&offset={offset}")
        dio = d.get("contacts", [])
        for c in dio:
            if c.get("emailBlacklisted"):
                continue
            a = c.get("attributes") or {}
            out.append({
                "id": c.get("id"),
                "email": c["email"],
                "zupanija": (a.get("ZUPANIJA") or "").strip(),
                "grad": (a.get("GRAD") or "").strip(),
                # "ucenik" / "student", onako kako obrazac upisuje.
                # Prazno kod starih prijava, a "oba" je zateceno iz ranije
                # inacice obrasca. Oboje znaci isto — covjek nije rekao sto
                # je, pa dobiva i ucenicke i studentske natjecaje. Da "oba"
                # ostane kakvo jest, _za_tip bi ga shvatio kao TRECU skupinu
                # i propustio bi samo natjecaje koji su izricito za oboje:
                # u Primorsko-goranskoj bi dobio tri umjesto pet natjecaja.
                "tip": _tip(a.get("TIP")),
                "fakultet": (a.get("FAKULTET") or "").strip(),
            })
        offset += 500
        if len(dio) < 500:
            return out


def _tip(v):
    """TIP s kontakta sveden na "ucenik", "student" ili prazno."""
    v = (v or "").strip().lower()
    return v if v in ("ucenik", "student") else ""


# Mjesta se usporeduju bez kvacica i bez velikih slova. Obrazac upisuje
# sluzbeni naziv, ali u listi vec stoje i rucno upisana mjesta — "Velika
# gorica" i "Velika Gorica" su bile dvije skupine i dvije kampanje s
# istim sadrzajem.
def _kljuc_grada(s):
    return bez_kvacica((s or "").strip().lower())


@lru_cache(maxsize=None)
def _sluzbena_mjesta(zupanija):
    """{usporedni kljuc: sluzbeni naziv} za jednu zupaniju."""
    try:
        from mjesta import MJESTA
    except Exception:
        return {}
    return {_kljuc_grada(m): m for m in MJESTA.get(zupanija, ())}


def _ime_mjesta(zupanija, grad, iz_natjecaja):
    """Naziv mjesta za ime skupine — uvijek isti za isto mjesto.

    Redom: naziv kakav nosi sam natjecaj, pa sluzbeni popis mjesta, pa ono
    sto je covjek upisao. Bez ovoga su se "Velika Gorica", "velika gorica"
    i "VELIKA GORICA" razlikovale samo u skupinama — tri kampanje i tri
    privremene liste za jedno mjesto, s istim sadrzajem."""
    kg = _kljuc_grada(grad)
    return (iz_natjecaja.get(kg)
            or _sluzbena_mjesta(zupanija).get(kg)
            or grad.strip())


# ------------------------------------------------------------ publika ----
def _za_tip(z, tip):
    """Tice li se natjecaj onoga sto je covjek upisao u obrascu.

    Prije se dijelilo samo po mjestu, pa je student dobivao i natjecaje s
    oznakom "samo za ucenike". To nije bila greska u podatku nego mail koji
    se ne tice primatelja — a takav mail sljedeci put nitko ne otvori.

    Prazan tip (prijave starije od polja TIP) dobiva sve: bolje previse
    nego sakriti natjecaj covjeku koji na njega ima pravo."""
    if not tip:
        return True
    return _skupina(z) in (tip, "oba")


def razvrstaj_po_ljudima(zapisi, ljudi):
    """{kljuc: {"ljudi": [...], "zapisi": [...]}} — jedna poruka po skupini.

    Kljucevi:
      ("drzavna", tip)                  drzavna stipendija
      ("mjesto", zupanija, grad, tip)   tko je upisao grad
      ("zupanija", zupanija, tip)       tko nije upisao grad

    Tip je dio kljuca, ne samo filtar: ucenik i student iz iste zupanije
    dobivaju razlicite popise, pa to ne moze biti ista poruka.
    """
    drzavne, zupanijski, gradski = [], {}, {}
    imena_gradova = {}
    for z in zapisi:
        k = _kome(z)
        if k is None:
            continue
        if k[0] == "svi":
            drzavne.append(z)
        elif k[0] == "zupanija":
            zupanijski.setdefault(k[1], []).append(z)
        else:
            kg = _kljuc_grada(k[1])
            gradski.setdefault(k[2], {}).setdefault(kg, []).append(z)
            # Ime za prikaz uzimamo iz samog natjecaja, ne iz onoga sto je
            # covjek upisao — natjecaj nosi sluzbeni naziv mjesta.
            imena_gradova.setdefault(kg, k[1])

    grupe = {}
    for c in ljudi:
        tip = c.get("tip", "")
        moje_drzavne = [z for z in drzavne if _za_tip(z, tip)]
        if moje_drzavne:
            g = grupe.setdefault(("drzavna", tip),
                                 {"ljudi": [], "zapisi": moje_drzavne})
            g["ljudi"].append(c)

    for c in ljudi:
        zup, grad, tip = c["zupanija"], c["grad"], c.get("tip", "")
        if not zup:
            continue
        if grad:
            kg = _kljuc_grada(grad)
            moji = zupanijski.get(zup, []) + gradski.get(zup, {}).get(kg, [])
            kljuc = ("mjesto", zup, _ime_mjesta(zup, grad, imena_gradova), tip)
        else:
            moji = list(zupanijski.get(zup, []))
            for g in sorted(gradski.get(zup, {})):
                moji += gradski[zup][g]
            kljuc = ("zupanija", zup, tip)
        moji = [z for z in moji if _za_tip(z, tip)]
        if not moji:
            continue
        g = grupe.setdefault(kljuc, {"ljudi": [], "zapisi": moji})
        g["ljudi"].append(c)

    for g in grupe.values():
        g["zapisi"].sort(key=lambda z: (z.get("rok_iso") or "9999",
                                        z.get("naslov") or ""))
    return grupe


def _oblik(n, jd, gjd, gmn):
    """1 osoba / 2-4 osobe / 5+ osoba, s iznimkom za 11-14 i 21, 31..."""
    z, d = abs(n) % 10, abs(n) % 100
    if 11 <= d <= 14:
        return gmn
    return jd if z == 1 else gjd if 2 <= z <= 4 else gmn


def _osoba(n):
    return _oblik(n, "osoba", "osobe", "osoba")


def _natjecaj(n):
    return _oblik(n, "natječaj", "natječaja", "natječaja")


_TIP_IME = {"ucenik": "učenici", "student": "studenti", "": "bez upisanog tipa"}
_TIP_KRATKO = {"ucenik": "učenici", "student": "studenti", "": "svi"}


def kratko_ime(k):
    """Ime privremene liste i kampanje u Brevu.

    Brevo rezuce naziv liste na 50 znakova, a kampanje na 60. Puno ime
    skupine ("Koprivnicko-krizevacka zupanija — bez upisanog mjesta,
    studenti") tu se prelomi na pola, pa su se tri skupine iste zupanije u
    sucelju zvale isto i nije se vidjelo koja je cija. Zato ovdje stoji
    kratko ime: ono po cemu se skupine razlikuju — mjesto i tip — a rijec
    "zupanija" otpada jer je u svakom nazivu ista."""
    tip = _TIP_KRATKO.get(k[-1], k[-1])
    if k[0] == "drzavna":
        return f"Državna · {tip}"
    zup = k[1].replace(" županija", "").replace("Grad ", "")
    # Tip ide prije zupanije: kad Brevo rezuce naziv, mjesto i tip su ono
    # po cemu se skupine razlikuju, a zupanija se iz mjesta ionako zna.
    if k[0] == "mjesto":
        # Dvojezicna istarska imena idu i do 38 znakova
        # ("Kastelir-Labinci-Castelliere-S. Domenica") i sama pojedu cijeli
        # naziv, pa tri skupine tog mjesta u Brevu izgledaju isto.
        mjesto = k[2] if len(k[2]) <= 24 else k[2][:23] + "…"
        return f"{mjesto} · {tip} ({zup})"
    return f"{zup} · {tip}"


def ime_skupine(k):
    tip = _TIP_IME.get(k[-1], k[-1])
    if k[0] == "drzavna":
        return f"Državna stipendija — {tip}"
    if k[0] == "mjesto":
        return f"{k[2]} ({k[1]}) — {tip}"
    return f"{k[1]} — bez upisanog mjesta, {tip}"


# -------------------------------------------------------------- poruka ----
# Zaglavlje u mailu — ista slika koja stoji u Brevovoj poruci za potvrdu
# prijave (docs/zaglavlje.png, 1200x260, prikazuje se na najvise 520 px).
#
# Slika je u tamnoj traci s bijelim natpisom, a ne tamni natpis na bijelom.
# Razlog: Gmail u tamnom nacinu pozadinu poruke zacrni, a tekst ostavi
# tamnim — i natpis nestane. Slika nosi svoju pozadinu, pa izgleda isto u
# oba nacina.
#
# Celija iza slike ima istu boju kao i slika. To nije ukras: vecina
# klijenata ne prikaze slike dok ih covjek ne odobri, pa kad slike nema,
# ostaje traka s bijelim zamjenskim natpisom umjesto prazne rupe.
ZAGLAVLJE_SLIKA = "https://stipendije.hr/zaglavlje.png"

ZNAK = f"""  <table role="presentation" width="100%" cellpadding="0" cellspacing="0"
         border="0" style="border-collapse:collapse;background:#141b2d;
         border-radius:6px;margin:0 0 26px">
    <tr><td style="padding:0;line-height:0;font-size:0">
      <a href="https://stipendije.hr" style="text-decoration:none">
        <img src="{ZAGLAVLJE_SLIKA}" alt="Stipendije.hr" width="520"
             style="display:block;width:100%;max-width:520px;height:auto;
             border:0;outline:none;text-decoration:none;border-radius:6px;
             font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,
             Arial,sans-serif;font-size:22px;font-weight:700;line-height:66px;
             color:#ffffff;padding-left:20px"></a>
    </td></tr>
  </table>"""
_URL = re.compile(r"https?://[^\s<>]+")


def _link(u, sam_u_redu):
    """Poveznica u mailu. Goli URL se ne pise — na mobitelu se prelomi."""
    if "/natjecaj/" in u and sam_u_redu:
        tekst = "Detalji i prijava &rarr;"
    else:
        tekst = u.split("//", 1)[-1].rstrip("/")
    return f'<a href="{u}" style="color:#1d4ed8">{tekst}</a>'


def _odlomak(p):
    """Jedan odlomak obicnog teksta u HTML."""
    p = p.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    p = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", p)
    p = p.replace("{{ update_profile }}",
                  '<a href="{{ update_profile }}" style="color:#1d4ed8">'
                  'otvori postavke &rarr;</a>')
    redci = []
    for r in p.split("\n"):
        sam = bool(_URL.fullmatch(r.strip()))
        redci.append(_URL.sub(lambda m: _link(m.group(0), sam), r))
    return '<p style="margin:0 0 18px">' + "<br>".join(redci) + "</p>"


def predmet_i_html(kljuc, zapisi):
    """Rijeci dolaze iz novosti.py, ovdje se samo oblikuju.

    Prije je ova datoteka imala svoju kopiju poruke — svoj predmet, svoj
    uvod, svoj redak natjecaja. Mail koji se salje rukom i mail koji
    salje skripta razlikovali su se u svemu osim u podacima, a svaka
    izmjena teksta morala se napraviti dvaput ili se zaboravila. Sada je
    jedno mjesto za rijeci i jedno za oblik.

    Kljucevi se razlikuju jer razvrstaj_po_ljudima dijeli po stvarnim
    pretplatnicima, a novosti.py po skupinama na koje se postavlja
    filtar u Brevu. Prevodi se ovdje."""
    tip = kljuc[-1]
    if kljuc[0] == "drzavna":
        nk = ("drzavna",)
    elif kljuc[0] == "mjesto":
        nk = ("zup", kljuc[1], True)     # ima upisano mjesto
    else:
        nk = ("zup", kljuc[1], None)     # nema, dobiva cijelu zupaniju
    predmet, tekst = _poruka(zapisi, nk, tip)

    tijelo = "".join(_odlomak(p) for p in tekst.split("\n\n") if p.strip())
    return predmet, _omot(tijelo)


def _omot(tijelo):
    """Zajednicki okvir maila: znak, tijelo, Instagram/WhatsApp, odjava."""
    return f"""<!doctype html>
<html lang="hr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="supported-color-schemes" content="light dark"></head>
<body style="margin:0;background:#f7f8fa;font-family:-apple-system,
 BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#141b2d">
<div style="max-width:560px;margin:0 auto;padding:28px 20px">
{ZNAK}
  <div style="font-size:15px;line-height:1.55">{tijelo}</div>
  <p style="margin:22px 0 0;font-size:14px;color:#374151">Rokove koji ističu
    objavljujemo i na <a href="https://www.instagram.com/stipendije.hr/"
    style="color:#1D4ED8">Instagramu @stipendije.hr</a> i
    <a href="https://whatsapp.com/channel/0029Vb8yRo75Ui2aMzBAjv1a"
    style="color:#1D4ED8">WhatsApp kanalu</a>.</p>
  <hr style="border:none;border-top:1px solid #e2e5ec;margin:28px 0 14px">
  <p style="margin:0;font-size:12px;color:#6b7280">
    Podatke prikupljamo automatski — rok i uvjete provjeri na službenoj
    stranici natječaja.<br>
    <a href="{{{{ update_profile }}}}" style="color:#6b7280">Promijeni postavke</a>
    &nbsp;·&nbsp;
    <a href="{{{{ unsubscribe }}}}" style="color:#6b7280">Odjavi se</a></p>
</div></body></html>"""


# -------------------------------------------------------------- slanje ----
def posalji_grupu(kljuc, grupa, salji):
    """Privremena lista -> kampanja -> slanje -> lista se brise.

    Privremena lista postoji zato sto filtar u kampanji ne zna "samo ovaj
    grad". Brise se i kad slanje pukne, da se ne gomilaju u sucelju."""
    predmet, html = predmet_i_html(kljuc, grupa["zapisi"])
    oznaka = date.today().strftime("%d.%m.")
    ime = f"[auto] {kratko_ime(kljuc)} {oznaka}"[:60]
    return _kampanja(ime, predmet, html,
                     [c["email"] for c in grupa["ljudi"]], salji)


def _kampanja(ime, predmet, html, emailovi, salji):
    """Privremena lista s ovim adresama -> kampanja -> slanje."""
    lista = zovi("/contacts/lists", "POST",
                 {"name": ime[:50], "folderId": int(os.environ.get(
                     "BREVO_FOLDER_ID") or "1")})
    lista_id = lista["id"]
    try:
        # Brevo na "add" vraca uspjele i neuspjele adrese, a dosad se odgovor
        # nije ni gledao. Kad bi sve adrese pale, lista bi ostala prazna i
        # pucalo bi tek stvaranje kampanje — porukom koja ne kaze ni koja je
        # skupina ni koja adresa. Jedan takav kontakt zaustavio je cijelo
        # pokretanje na 20. od 39 kampanja.
        uspjelo, palo = 0, []
        for i in range(0, len(emailovi), 150):
            dio = emailovi[i:i + 150]
            odg = zovi(f"/contacts/lists/{lista_id}/contacts/add", "POST",
                       {"emails": dio}, tiho=True)
            k = (odg or {}).get("contacts") or {}
            ok = k.get("success")
            ne = k.get("failure")
            # Stariji odgovor nema razradu; tada se vjeruje statusu poziva.
            uspjelo += len(ok) if ok is not None else (len(dio) if odg else 0)
            palo += list(ne or ([] if odg else dio))
        if palo:
            print(f"      Brevo nije primio {len(palo)} "
                  f"{_oblik(len(palo), 'adresu', 'adrese', 'adresa')}: "
                  + ", ".join(str(x) for x in palo[:5])
                  + (" …" if len(palo) > 5 else ""))
        if not uspjelo:
            zovi(f"/contacts/lists/{lista_id}", "DELETE", tiho=True)
            return None, None

        # Brevo potvrdi dodavanje prije nego ga kampanja vidi. Dodavanje
        # javi uspjeh, a stvaranje kampanje odmah zatim padne s "There are
        # no contacts associated with the given recipients info" — i to ne
        # uvijek, nego kad se poklopi: prvi put je puklo na 20. kampanji od
        # 39, drugi put na prvoj. Zato se lista procita natrag i ceka se da
        # brojka sjedne. Bez ovoga je ispravnost pokretanja stvar srece.
        # Koliko Brevu treba nije stalno: 2.11. je jedna lista sjela za
        # 2 s, druga za 8, a treca ni za 12 — pa je skupina od cetiri
        # osobe ostala bez poruke, a natjecaj nezabiljezen. Zato se ceka
        # do minute, s razmakom koji raste: brza lista i dalje prolazi
        # odmah, spora dobije vremena.
        vidljivo, cekano = 0, 0
        for razmak in (1, 2, 2, 3, 3, 4, 5, 5, 8, 8, 10, 10):
            stanje = zovi(f"/contacts/lists/{lista_id}", tiho=True) or {}
            vidljivo = (stanje.get("uniqueSubscribers")
                        or stanje.get("totalSubscribers") or 0)
            if vidljivo:
                break
            time.sleep(razmak)
            cekano += razmak
        if not vidljivo:
            print(f"      Brevo je primio {uspjelo} "
                  f"{_oblik(uspjelo, 'adresu', 'adrese', 'adresa')}, ali ih "
                  f"ni nakon {cekano} s ne vidi u listi {lista_id}")
            zovi(f"/contacts/lists/{lista_id}", "DELETE", tiho=True)
            return None, None
        if cekano:
            print(f"      lista {lista_id}: kontakti vidljivi nakon "
                  f"{cekano} s")

        kampanja = {"name": ime, "subject": predmet, "sender": POSILJATELJ,
                    "htmlContent": html,
                    "recipients": {"listIds": [lista_id]}}
        if OBRAZAC_ID:
            kampanja["updateFormId"] = OBRAZAC_ID
        k = zovi("/emailCampaigns", "POST", kampanja)
        if salji:
            zovi(f"/emailCampaigns/{k['id']}/sendNow", "POST")
        return k["id"], lista_id
    except Exception:
        zovi(f"/contacts/lists/{lista_id}", "DELETE", tiho=True)
        raise


# ---------------------------------------------------------------- main ----
def pocisti():
    """Obrise sve [auto] nacrte i privremene liste iz Brevoa.

    Kad pokretanje stane na pola, u Brevu ostanu nacrti i liste od
    dovrsenih skupina. Iduce pokretanje ih ne prepoznaje nego radi nove, pa
    se u sucelju gomilaju dvostruke kampanje s istim imenom. Ovo pocisti
    sve sto je skripta napravila, a nista drugo — gleda se predmetak
    "[auto] " koji rucno napravljena kampanja nema."""
    obrisano_k = obrisano_l = 0
    offset = 0
    while True:
        d = zovi(f"/emailCampaigns?status=draft&limit=50&offset={offset}",
                 tiho=True) or {}
        kampanje = d.get("campaigns") or []
        for k in kampanje:
            if (k.get("name") or "").startswith("[auto] "):
                zovi(f"/emailCampaigns/{k['id']}", "DELETE", tiho=True)
                obrisano_k += 1
        if len(kampanje) < 50:
            break
        offset += 50

    offset = 0
    liste = []
    while True:
        d = zovi(f"/contacts/lists?limit=50&offset={offset}", tiho=True) or {}
        dio = d.get("lists") or []
        liste += [l for l in dio if (l.get("name") or "").startswith("[auto] ")]
        if len(dio) < 50:
            break
        offset += 50
    for l in liste:
        zovi(f"/contacts/lists/{l['id']}", "DELETE", tiho=True)
        obrisano_l += 1

    print(f"Obrisano: {obrisano_k} "
          f"{_oblik(obrisano_k, 'nacrt', 'nacrta', 'nacrta')} i "
          f"{obrisano_l} {_oblik(obrisano_l, 'lista', 'liste', 'lista')}.")


# ---------------------------------------------------------- obavijest ----
# Jednokratna poruka svim pretplatnicima (npr. "izasla je rang-lista
# drzavne stipendije"), rasporedena na vise dana jer besplatni Brevo pusti
# 300 mailova dnevno, a pretplatnika je vise od 1000. Pise se u
# obavijest.json; svako pokretanje u nacinu "salji" posalje danasnji dio,
# a obavijest-stanje.json pamti kome je vec otislo (Brevov ID kontakta,
# ne adresa — repozitorij je javan).
OBAVIJEST = "obavijest.json"

# Fakulteti na kojima ima studija u STEM podrucjima (prirodno, tehnicko,
# biomedicinsko, biotehnicko, informatika). Pravo na STEM stipendiju ovisi o
# studijskom programu, ne o fakultetu, pa je popis namjerno sirok: ukljucuje
# i sveucilista i veleucilista upisana bez fakulteta. Izvan su samo cisto
# drustvene, humanisticke, umjetnicke i poslovne skole.
_STEM = re.compile(
    r"elektrotehn|računar|strojar|brodogr|građevin|arhitekt|geodet|geotehn|"
    r"grafičk|kemij|tehnolog|tehničk|prirodoslov|prirodnih znanosti|matemat|"
    r"fizik|informat|prometn|rudarsk|metalur|tekstil|agronom|agrobio|šumarstv|"
    r"veterin|medicin|farmac|biotehn|prehramben|znanosti o moru|zdravstv|"
    r"pomorsk|forenzi|biologij|stomatolo|ekologij|geografij|algebra|rit croatia|"
    r"^sveučilište (sjever|u |jurja|josipa)|sveučilišni odjel za stručne|"
    r"^veleučilište (u |\"lavoslav|\"nikola|velika gorica)|istarsko veleučilište",
    re.I)


def je_stem(fakultet):
    return bool(fakultet) and bool(_STEM.search(fakultet))
OBAVIJEST_STANJE = "obavijest-stanje.json"


def obavijest(salji, proba):
    """Posalji danasnji dio obavijesti. Vraca broj poruka (za dnevni zbroj)."""
    if not os.path.exists(OBAVIJEST):
        return 0
    o = json.load(open(OBAVIJEST, encoding="utf-8"))
    stanje = {}
    if os.path.exists(OBAVIJEST_STANJE):
        stanje = json.load(open(OBAVIJEST_STANJE, encoding="utf-8"))
    if stanje.get("id") != o["id"]:
        stanje = {"id": o["id"], "poslano": []}
    vec = set(stanje["poslano"])
    # Obavijest ide onima koji su bili na listi kad je krenula, ne novima.
    # Bez ovoga je ispravak za Zagrebacku 4. i 5.12.2026. otisao i ljudima
    # koji su se prijavili poslije, a krivi mail nikad nisu dobili.
    # Kraj: "do" iz obavijest.json, ili dana+1 dan od prvog slanja.
    danas_iso = date.today().isoformat()
    kraj = o.get("do") or ""
    if not kraj and stanje.get("pocetak"):
        d0 = date.fromisoformat(stanje["pocetak"])
        kraj = (d0 + timedelta(days=max(1, int(o.get("dana") or 4)))).isoformat()
    if kraj and danas_iso > kraj:
        print(f"Obavijest '{o['id']}': završena ({kraj}), novima se ne šalje.")
        return 0
    ljudi = kontakti(id_liste(LISTA))
    # Obavijest samo za jednu zupaniju (npr. ispravak krivog maila).
    if o.get("zupanija"):
        cilj = bez_kvacica(o["zupanija"]).lower()
        ljudi = [c for c in ljudi
                 if bez_kvacica(c["zupanija"] or "").lower() == cilj]
    # Obavijest samo za neke fakultete, npr. "fakulteti": "stem" za rang-listu
    # STEM stipendije (Erik 16.12.2026.: mail studentima sa STEM fakulteta).
    if o.get("fakulteti") == "stem":
        ljudi = [c for c in ljudi if je_stem(c.get("fakultet", ""))]
    # Obavijest samo za neke tipove, npr. ["student", ""]: rang-lista drzavne
    # ne tice se ucenika. "" su kontakti bez upisanog tipa.
    if o.get("tip"):
        ljudi = [c for c in ljudi if c.get("tip", "") in o["tip"]]
    ostali = [c for c in ljudi if c.get("id") is not None and c["id"] not in vec]
    if not ostali:
        print(f"Obavijest '{o['id']}': dovršena, otišla je svima.")
        return 0
    # Studenti i oni bez upisanog tipa prvi: rang-lista drzavne tice se
    # studenata, ucenici je dobivaju zadnji dan.
    ostali.sort(key=lambda c: 1 if c["tip"] == "ucenik" else 0)
    dana = max(1, int(o.get("dana") or 4))
    kvota = min(DNEVNO, -(-len(ljudi) // dana))
    # "dnevno" u obavijest.json: stalno toliko na dan, ostatak dnevne granice
    # ostaje za potvrde novih prijava i mailove o natjecajima.
    if o.get("dnevno"):
        kvota = min(DNEVNO, int(o["dnevno"]))
    danas = ostali[:kvota]
    tijelo = "".join(_odlomak(p) for p in o["tekst"].split("\n\n") if p.strip())
    html = _omot(tijelo)
    print(f"Obavijest '{o['id']}': danas {len(danas)} od preostalih "
          f"{len(ostali)} (ukupno {len(ljudi)}, raspoređeno na {dana} dana)")
    if proba:
        os.makedirs("pregled-maila", exist_ok=True)
        open("pregled-maila/obavijest.html", "w", encoding="utf-8").write(
            f"<!-- PREDMET: {o['predmet']} -->\n" + html)
        return len(danas)
    if not salji:
        print("  (nacrt obavijesti se ne radi — samo proba ili salji)")
        return 0
    ime = f"[auto] {o['id']} {date.today().strftime('%d.%m.')}"[:60]
    kid, _lid = _kampanja(ime, o["predmet"], html,
                          [c["email"] for c in danas], True)
    if kid is None:
        print("  Brevo nije primio adrese — obavijest danas nije poslana.")
        return 0
    stanje["poslano"] = sorted(vec | {c["id"] for c in danas})
    stanje.setdefault("pocetak", danas_iso)
    json.dump(stanje, open(OBAVIJEST_STANJE, "w", encoding="utf-8"), indent=1)
    print(f"  poslano, kampanja {kid}")
    return len(danas)


def main():
    if "--pocisti" in sys.argv:
        pocisti()
        return
    nacrt = "--nacrt" in sys.argv
    salji = "--salji" in sys.argv
    proba = not (nacrt or salji)

    # Obavijest (rang-lista i sl.) ide prije natjecaja i trosi dio dnevne
    # granice; ono sto ne stane od natjecaja ide sutra.
    iskoristeno = obavijest(salji, proba)
    dnevno = max(0, DNEVNO - iskoristeno)

    arhiv, poslano, otvoreni, novi = novi_natjecaji()
    ponovljeni = vec_javljeno(novi, arhiv, poslano)
    za_slanje = {s: z for s, z in novi.items() if s not in ponovljeni}
    zapisi = _spoji_iste(list(za_slanje.values()))
    if not zapisi:
        print("Nema novih natječaja. Ništa se ne šalje.")
        return

    ljudi = kontakti(id_liste(LISTA))
    grupe = razvrstaj_po_ljudima(zapisi, ljudi)
    ukupno = sum(len(g["ljudi"]) for g in grupe.values())

    print(f"Pretplatnika na listi: {len(ljudi)}"
          f"   ·   s upisanim mjestom: "
          f"{sum(1 for c in ljudi if c['grad'])}")
    print(f"Novih natječaja: {len(zapisi)}   ·   skupina: {len(grupe)}"
          f"   ·   poruka ukupno: {ukupno}\n")
    for k in sorted(grupe, key=lambda k: ime_skupine(k)):
        g = grupe[k]
        print(f"  {ime_skupine(k):44} {len(g['ljudi']):4} "
              f"{_osoba(len(g['ljudi'])):7} {len(g['zapisi']):2} "
              f"{_natjecaj(len(g['zapisi']))}")

    bez_zupanije = [c for c in ljudi if not c["zupanija"]]
    if bez_zupanije:
        print(f"\n  Bez upisane županije, ne dobivaju ništa osim državne: "
              f"{len(bez_zupanije)}")

    if ukupno > NAJVISE:
        sys.exit(f"\nStalo: {ukupno} poruka je više od granice {NAJVISE}. "
                 f"Provjeri je li račun publike ispravan.")

    if proba:
        os.makedirs("pregled-maila", exist_ok=True)
        for k, g in grupe.items():
            predmet, html = predmet_i_html(k, g["zapisi"])
            ime = ime_skupine(k).replace("/", "-")
            with open(f"pregled-maila/{ime}.html", "w", encoding="utf-8") as f:
                f.write(f"<!-- PREDMET: {predmet} -->\n" + html)
        print("\nProba. Ništa nije poslano ni napravljeno u Brevu.")
        print("Tekstovi su u mapi pregled-maila/ — otvori ih u pregledniku.")
        print("Kad su dobri:  python posalji.py --nacrt   pa  --salji")
        return

    # Najhitniji prvi. Kad u dan ne stane sve, mora otici ono cemu rok
    # istjece najranije — abecedni red bi ostavio Zagrebacku za sutra bez
    # obzira sto joj rok istjece danas.
    def hitnost(k):
        r = [z.get("rok_iso") or "9999" for z in grupe[k]["zapisi"]]
        return (min(r) if r else "9999", ime_skupine(k))

    redom = sorted(grupe, key=hitnost)

    stane, odgodeno, zbroj = [], [], 0
    for k in redom:
        n_ljudi = len(grupe[k]["ljudi"])
        if salji and zbroj + n_ljudi > dnevno:
            odgodeno.append(k)
            continue
        stane.append(k)
        zbroj += n_ljudi

    if odgodeno:
        print(f"\n  Dnevna granica je {DNEVNO} poruka (obavijest {iskoristeno}). Danas ide {zbroj}, "
              f"a {len(odgodeno)} "
              f"{_oblik(len(odgodeno), 'skupina ostaje', 'skupine ostaju', 'skupina ostaje')} "
              f"za sutra:")
        for k in odgodeno:
            print(f"    - {ime_skupine(k)} ({len(grupe[k]['ljudi'])} "
                  f"{_osoba(len(grupe[k]['ljudi']))})")
        print("  Idu sutra: slanje se pokreće samo svaki dan, a poslano.json pamti što je otišlo.")

    napravljeno, preskoceno = [], []
    for k in stane:
        # Greska jedne skupine ne smije srusiti cijelo slanje: tada se ne
        # zapise ni ono sto je VEC otislo, pa iduce pokretanje salje isto
        # ponovno. 11.12.2026. Brevo je odbio skupinu ("There are no contacts
        # associated...", kontakt odjavljen ili blokiran) i pad je ostavio
        # nezapisanu obavijest za 901 osobu i pet poslanih skupina.
        try:
            kid, lid = posalji_grupu(k, grupe[k], salji)
        except Exception as e:
            print(f"  GREŠKA  {ime_skupine(k):44} {str(e)[:160]}")
            kid, lid = None, None
        if kid is None:
            preskoceno.append(k)
            print(f"  PRESKOČENO  {ime_skupine(k):44} "
                  f"Brevo nije primio nijednu adresu")
            continue
        napravljeno.append((ime_skupine(k), kid, lid))
        print(f"  {'poslano' if salji else 'nacrt  '}  "
              f"{ime_skupine(k):44} kampanja {kid}")
        # Stvaranje kampanje je kod Brevoa skupa operacija s vlastitom
        # granicom. Tri sekunde po skupini je oko dvije minute na 39
        # skupina — jeftinije od pokretanja koje padne na pola poslanog.
        time.sleep(3)

    if preskoceno:
        print(f"\n  {len(preskoceno)} "
              f"{_oblik(len(preskoceno), 'skupina nije dobila', 'skupine nisu dobile', 'skupina nije dobilo')}"
              f" poruku jer im Brevo nije primio adrese:")
        for k in preskoceno:
            for c in grupe[k]["ljudi"]:
                print(f"    - {ime_skupine(k)}: {c['email']}")
        print("  Provjeri te kontakte u Brevu (Contacts → traži adresu). "
              "Natječaji im NISU zabilježeni kao poslani, pa idu idući put.")

    if salji:
        # Natjecaj se smije oznaciti poslanim tek kad je otisao SVIMA kojih
        # se tice. Isti natjecaj zna biti u vise skupina; ako je jedna
        # odgodena, slug ceka — inace bi ga sutrasnje pokretanje preskocilo
        # i ti ljudi ga ne bi dobili nikad.
        ceka = {z.get("slug") for k in odgodeno + preskoceno
                for z in grupe[k]["zapisi"] if z.get("slug")}
        otislo = {z.get("slug") for k in stane if k not in preskoceno
                  for z in grupe[k]["zapisi"] if z.get("slug")} - ceka
        slugovi = sorted(otislo | set(poslano) | set(ponovljeni))
        json.dump({"slugovi": slugovi}, open(POSLANO, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print(f"\nPoslano {len(napravljeno)} kampanja. "
              f"Zabilježeno u {POSLANO} — ne treba --potvrdi.")
        if ceka:
            print(f"  {len(ceka)} natječaja nije zabilježeno jer ih dio "
                  f"ljudi još nije dobio.")
        print("Privremene liste ostaju u Brevu dok se slanje ne dovrši; "
              "obriši ih u sučelju kad kampanje pokažu statistiku.")
    else:
        print(f"\nNapravljeno {len(napravljeno)} nacrta. Pogledaj ih u Brevu "
              f"(Campaigns → Drafts) pa pošalji ondje, ili pokreni --salji.")


if __name__ == "__main__":
    main()
