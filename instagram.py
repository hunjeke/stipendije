# -*- coding: utf-8 -*-
"""
instagram.py — automatske objave na Instagram (@stipendije.hr)

Dvaput tjedno (vidi .github/workflows/instagram.yml) napravi karusel
"Rokovi koji isticu" iz istih podataka koje koriste stranica i mail, spremi
slajdove u docs/igobjave/<datum>/ (Instagram sliku mora povuci s javne
adrese, pa idu na stipendije.hr) i objavi ga preko Instagram API-ja.

Nacini:
    python instagram.py --provjera   pokaze koji je racun vezan uz token, ne objavljuje
    python instagram.py --priprema   napravi slajdove i opis u docs/igobjave/<datum>/
    python instagram.py --objavi     objavi karusel iz docs/igobjave/<datum>/

Token je tajna IG_TOKEN (system-user token iz Meta aplikacije "Stipendije.hr",
ne istjece). ID Instagram racuna trazi se iz samog tokena.

Pravila za slajdove (dogovoreno s Erikom): gore samo logo "Stipendije.hr",
bez donjeg teksta, bez broja slajda i bez adrese — umjesto adrese
"Link u opisu profila" (poveznice u objavi nisu klikabilne).
"""
import json
import os
import re
import sys
import time
from datetime import date, timedelta

import requests

MAPA = "docs/igobjave"
BAZA_WEB = "https://stipendije.hr/igobjave"
VERZIJA = "v21.0"
DANA_NAPRIJED = 16          # koji rokovi ulaze u objavu
NAJMANJE = 3                # manje od ovoga — ne objavljuje se nista
PO_SLAJDU = 8               # redaka na slajdu s popisom
MJESECI = ["", "siječnja", "veljače", "ožujka", "travnja", "svibnja", "lipnja",
           "srpnja", "kolovoza", "rujna", "listopada", "studenoga", "prosinca"]


# ------------------------------------------------------------------ API ----
def _token():
    t = (os.environ.get("IG_TOKEN") or "").strip()
    if not t:
        sys.exit("Nema IG_TOKEN (GitHub -> Settings -> Secrets -> Actions).")
    return t


def _get(url, **params):
    params["access_token"] = _token()
    r = requests.get(url, params=params, timeout=30)
    try:
        return r.status_code, r.json()
    except ValueError:
        return r.status_code, {"greska": r.text[:300]}


def racun():
    """(baza_api, ig_id, korisnicko_ime).

    Ako je postavljena tajna IG_USER_ID, koristi nju. Inace pokusava naci
    racun iz tokena; svaki odgovor se ispisuje, da se vidi sto token smije."""
    fb = f"https://graph.facebook.com/{VERZIJA}"
    ig_id = (os.environ.get("IG_USER_ID") or "").strip()
    if ig_id:
        for baza in (fb, f"https://graph.instagram.com/{VERZIJA}"):
            k, d = _get(f"{baza}/{ig_id}", fields="id,username")
            print(f"  {baza.split('/')[2]} /{ig_id}: {k} {json.dumps(d, ensure_ascii=False)[:200]}")
            if k == 200 and d.get("id"):
                return baza, d["id"], d.get("username")
        sys.exit("IG_USER_ID je postavljen, ali ga token ne vidi.")
    pokusaji = [
        (f"https://graph.instagram.com/{VERZIJA}/me", {"fields": "user_id,username"}),
        (f"{fb}/me", {"fields": "id,name"}),
        (f"{fb}/me/accounts", {"fields": "name,instagram_business_account{id,username}"}),
        (f"{fb}/me/businesses", {"fields": "id,name,owned_instagram_accounts{id,username},"
                                           "instagram_accounts{id,username}"}),
    ]
    for url, par in pokusaji:
        k, d = _get(url, **par)
        print(f"  {url.split('.com')[1]}: {k} {json.dumps(d, ensure_ascii=False)[:300]}")
        if k != 200:
            continue
        if d.get("user_id"):
            return f"https://graph.instagram.com/{VERZIJA}", str(d["user_id"]), d.get("username")
        for s in d.get("data", []):
            ig = s.get("instagram_business_account")
            if ig:
                return fb, ig["id"], ig.get("username")
            for kljuc in ("owned_instagram_accounts", "instagram_accounts"):
                for ig in (s.get(kljuc) or {}).get("data", []):
                    return fb, ig["id"], ig.get("username")
    sys.exit("Iz tokena se ne da naci Instagram racun — postavi tajnu IG_USER_ID.")


# --------------------------------------------------------------- podaci ----
def _iznos(z):
    m = [i.get("eur") for i in (z.get("iznosi") or [])
         if i.get("eur") and (i.get("razdoblje") or "") == "mjesecno"]
    return f" — {int(max(m))} €" if m else ""


DRZAVE = {"švicarsk": "Švicarska", "bavarsk": "Bavarska", "kine": "Kina",
          "rumunjsk": "Rumunjska", "slovačk": "Slovačka", "slovack": "Slovačka",
          "česk": "Češka", "mađarsk": "Mađarska", "austrij": "Austrija",
          "japan": "Japan", "francusk": "Francuska", "njemačk": "Njemačka"}


def _ime(z):
    p = z.get("podrucje") or ""
    if p and p != "Cijela Hrvatska":
        return p
    izvor = (z.get("izvor_naziv") or "").split(" — ")[0].strip()
    if izvor.startswith(("Sveučilište", "Zaklada", "Grad ", "HEP", "INA")):
        return izvor
    n = (z.get("naslov") or "").lower()
    for k, v in DRZAVE.items():
        if k in n:
            return f"{v}, studij"
    n = re.sub(r"\s*\d{4}\./?\d{0,4}\.?", "", z.get("naslov") or "").strip()
    return n[:30] or "Natječaj"


def _datum(iso):
    d = date.fromisoformat(iso)
    return f"{d.day}.{d.month}."


def rokovi():
    """Otvoreni natjecaji s rokom u iducih DANA_NAPRIJED dana, po roku."""
    from novosti import novi_natjecaji
    _arhiv, _poslano, otvoreni, _novi = novi_natjecaji()
    danas = date.today().isoformat()
    do = (date.today() + timedelta(days=DANA_NAPRIJED)).isoformat()
    out = []
    for z in otvoreni.values():
        r = z.get("rok_iso") or ""
        # pomoc obiteljima nije stipendija za ucenika ili studenta
        if "obitelj" in (z.get("naslov") or "").lower():
            continue
        if danas <= r <= do:
            out.append((r, _ime(z) + _iznos(z)))
    # isti grad s istim rokom samo jednom
    vidjeno, red = set(), []
    for r, ime in sorted(out):
        if (r, ime) not in vidjeno:
            vidjeno.add((r, ime))
            red.append((r, ime))
    return red


# --------------------------------------------------------------- slajdovi ----
CSS = """<!doctype html><meta charset=utf-8><style>
@font-face{font-family:Bricolage;src:url(../../f/bricolage-800.woff2);font-weight:800}
@font-face{font-family:Plex;src:url(../../f/plex-400.woff2);font-weight:400}
@font-face{font-family:Plex;src:url(../../f/plex-600.woff2);font-weight:600}
@font-face{font-family:PlexMono;src:url(../../f/plexmono-500.woff2);font-weight:500}
*{box-sizing:border-box;margin:0}
body{width:1080px;height:1350px;background:#F2F4F8;color:#141B2D;font-family:Plex,sans-serif;
 padding:90px 84px;display:flex;flex-direction:column}
body.tamno{background:#1D4ED8;color:#fff}
.marka{font-family:Bricolage;font-weight:800;font-size:40px;letter-spacing:-.02em}
.marka span{color:#1D4ED8}.tamno .marka span{color:#fff;opacity:.7}
main{flex:1;display:flex;flex-direction:column;justify-content:center}
h1{font-family:Bricolage;font-weight:800;font-size:104px;line-height:1.03;letter-spacing:-.03em}
h2{font-family:Bricolage;font-weight:800;font-size:72px;line-height:1.06;letter-spacing:-.025em;margin-bottom:40px}
p{font-size:46px;line-height:1.4;color:#565F76}.tamno p{color:#E3EAFB}
ul{list-style:none;padding:0}li{display:flex;justify-content:space-between;gap:30px;font-size:42px;
 padding:22px 0;border-bottom:2px solid #DBE0EA}li b{font-family:PlexMono;font-weight:500;color:#1D4ED8;font-size:38px;white-space:nowrap}
li span{font-weight:600}
.url{font-family:Bricolage;font-weight:800;font-size:72px;margin-top:30px;border-bottom:6px solid #fff;display:inline-block;padding-bottom:6px}
</style>"""


def _slajd(tijelo, tamno=False):
    return (CSS + f'<body class="{"tamno" if tamno else ""}"><div class=marka>'
            f'Stipendije<span>.hr</span></div><main>{tijelo}</main>')


def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;")


def priprema():
    red = rokovi()
    if len(red) < NAJMANJE:
        print(f"Samo {len(red)} rokova u iducih {DANA_NAPRIJED} dana — nema objave.")
        return None
    dan = date.today().isoformat()
    mapa = os.path.join(MAPA, dan)
    os.makedirs(mapa, exist_ok=True)
    zadnji = date.fromisoformat(red[-1][0])
    granica = f"{zadnji.day}. {MJESECI[zadnji.month]}"
    html = [_slajd(f'<h1>Do {granica} ističe {len(red)} natječaja za stipendije.</h1>'
                   '<p style="margin-top:56px;font-size:50px">Provjeri je li tvoj grad na popisu.</p>',
                   True)]
    for i in range(0, len(red), PO_SLAJDU):
        dio = red[i:i + PO_SLAJDU]
        naslov = "Rokovi koji ističu" if i == 0 else "I još"
        html.append(_slajd(f"<h2>{naslov}</h2><ul>" + "".join(
            f"<li><span>{_esc(ime)}</span><b>{_datum(r)}</b></li>" for r, ime in dio)
            + "</ul>"))
    html.append(_slajd('<h1>Sve rokove poredane po datumu nađeš na stranici.</h1>'
                       '<div class=url>Link u opisu profila</div>'
                       '<p style="margin-top:56px">Pošalji nekome tko se treba prijaviti.</p>',
                       True))
    html = html[:10]                      # Instagram karusel: najvise 10

    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        s = b.new_page(viewport={"width": 1080, "height": 1350})
        for i, h in enumerate(html, 1):
            put = os.path.abspath(os.path.join(mapa, f"s{i}.html"))
            open(put, "w", encoding="utf-8").write(h)
            s.goto("file://" + put)
            s.wait_for_timeout(400)
            s.screenshot(path=os.path.join(mapa, f"slajd-{i}.jpg"), type="jpeg", quality=92)
            os.remove(put)
        b.close()

    popis = " · ".join(f"{ime.split(' — ')[0]} {_datum(r)}" for r, ime in red)
    opis = (f"⏰ Do {granica} ističe {len(red)} natječaja za stipendije — provjeri je li "
            f"tvoj grad na popisu.\n\n{popis}\n\nSve rokove poredane po datumu, s iznosima i "
            "uputama: link u opisu profila\n\nPošalji nekome tko se treba prijaviti 🙌\n\n"
            "#stipendije #stipendija #studenti #srednjaskola #studij #hrvatska")
    json.dump({"slajdova": len(html), "opis": opis},
              open(os.path.join(mapa, "objava.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"Pripremljeno {len(html)} slajdova za {len(red)} rokova u {mapa}")
    return mapa


# ---------------------------------------------------------------- objava ----
def _post(url, **data):
    data["access_token"] = _token()
    r = requests.post(url, data=data, timeout=60)
    d = r.json() if r.content else {}
    if r.status_code != 200 or "error" in d:
        sys.exit(f"Instagram je odbio ({r.status_code}): {json.dumps(d, ensure_ascii=False)[:400]}")
    return d


def _cekaj(baza, cid):
    for _ in range(30):
        k, d = _get(f"{baza}/{cid}", fields="status_code")
        st = d.get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            sys.exit(f"Spremnik {cid}: {st}")
        time.sleep(5)
    sys.exit(f"Spremnik {cid} nije gotov ni nakon 150 s")


def objavi():
    dan = date.today().isoformat()
    put = os.path.join(MAPA, dan, "objava.json")
    if not os.path.exists(put):
        print("Za danas nema pripremljene objave — nista se ne objavljuje.")
        return
    gotovo = os.path.join(MAPA, dan, "objavljeno.txt")
    if os.path.exists(gotovo):
        print("Danasnja objava je vec objavljena.")
        return
    o = json.load(open(put, encoding="utf-8"))
    baza, ig, ime = racun()
    print(f"Racun: @{ime} ({ig})")
    adrese = [f"{BAZA_WEB}/{dan}/slajd-{i}.jpg" for i in range(1, o["slajdova"] + 1)]
    # slike moraju biti javne prije nego ih Instagram povuce
    for a in adrese:
        for _ in range(40):
            if requests.head(a, timeout=20).status_code == 200:
                break
            time.sleep(15)
        else:
            sys.exit(f"Slika nije javna ni nakon 10 min: {a}")
    djeca = []
    for a in adrese:
        d = _post(f"{baza}/{ig}/media", image_url=a, is_carousel_item="true")
        djeca.append(d["id"])
    for c in djeca:
        _cekaj(baza, c)
    k = _post(f"{baza}/{ig}/media", media_type="CAROUSEL",
              children=",".join(djeca), caption=o["opis"])
    _cekaj(baza, k["id"])
    p = _post(f"{baza}/{ig}/media_publish", creation_id=k["id"])
    open(gotovo, "w").write(f"{p.get('id')}\n")
    print(f"Objavljeno: {p.get('id')}")


if __name__ == "__main__":
    if "--provjera" in sys.argv:
        baza, ig, ime = racun()
        print(f"Token radi. Racun: @{ime}, ID {ig}, API {baza}")
        print(f"Rokova za objavu: {len(rokovi())}")
    elif "--priprema" in sys.argv:
        priprema()
    elif "--objavi" in sys.argv:
        objavi()
    else:
        print(__doc__)
