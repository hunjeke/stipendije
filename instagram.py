# -*- coding: utf-8 -*-
"""
instagram.py — automatske objave i odgovori na Instagramu (@stipendije.hr)

Objave su reelsi (video od slajdova, bez glazbe — API ne dopusta
Instagramovu glazbu):
  ponedjeljak  "Rokovi koji isticu" u iducih 16 dana
  cetvrtak     "Kviz": koji grad daje najvecu stipendiju — glasa se u
               komentarima (A/B/C), rezultati i tocan odgovor idu sutradan
               kao komentar
Zavrsni slajd se izmjenjuje po tjednu (iskustva, preporuke, podijeli).
Ista objava se ne ponavlja: ako se rokovi ili kviz ne bi promijenili od
prosle objave te vrste, ne objavljuje se nista.
--komentari svaki sat objavi rezultate kviza i odgovori na komentare u
kojima netko napise svoj grad (popisom otvorenih natjecaja).

Nacini:
    python instagram.py --provjera          racun vezan uz token, ne objavljuje
    python instagram.py --priprema [vrsta]  slajdovi i video u docs/igobjave/<datum>/
                                            vrsta: rokovi | kviz (zadano po danu)
    python instagram.py --objavi            objavi danas pripremljeni reel
    python instagram.py --komentari         odgovori na nove komentare

Tajne: IG_TOKEN (system-user token, ne istjece) i IG_USER_ID.
Pravila za slajdove (Erik): gore samo logo, bez donjeg teksta, bez broja
slajda i bez adrese — umjesto adrese "Link u opisu profila".
"""
import json
import os
import re
import subprocess
import sys
import time
from datetime import date, timedelta

import requests

MAPA = "docs/igobjave"
BAZA_WEB = "https://stipendije.hr/igobjave"
VERZIJA = "v21.0"
DANA_NAPRIJED = 16
NAJMANJE = 3
PO_SLAJDU = 7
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


def _post(url, **data):
    data["access_token"] = _token()
    r = requests.post(url, data=data, timeout=60)
    d = r.json() if r.content else {}
    if r.status_code != 200 or "error" in d:
        raise RuntimeError(f"Instagram je odbio ({r.status_code}): "
                           f"{json.dumps(d, ensure_ascii=False)[:400]}")
    return d


def racun():
    """(baza_api, ig_id, korisnicko_ime)."""
    fb = f"https://graph.facebook.com/{VERZIJA}"
    ig_id = (os.environ.get("IG_USER_ID") or "").strip()
    if not ig_id:
        sys.exit("Nema IG_USER_ID.")
    for baza in (fb, f"https://graph.instagram.com/{VERZIJA}"):
        k, d = _get(f"{baza}/{ig_id}", fields="id,username")
        if k == 200 and d.get("id"):
            return baza, d["id"], d.get("username")
        print(f"  {baza.split('/')[2]}: {k} {json.dumps(d, ensure_ascii=False)[:200]}")
    sys.exit("IG_USER_ID je postavljen, ali ga token ne vidi.")


# --------------------------------------------------------------- podaci ----
DRZAVE = {"švicarsk": "Švicarska", "bavarsk": "Bavarska", "kine": "Kina",
          "rumunjsk": "Rumunjska", "slovačk": "Slovačka", "slovack": "Slovačka",
          "česk": "Češka", "mađarsk": "Mađarska", "austrij": "Austrija",
          "japan": "Japan", "francusk": "Francuska", "njemačk": "Njemačka"}


def _eur(z):
    """Najveci mjesecni iznos. Godisnji iznos s poznatim brojem mjeseci
    preracuna se u mjesecni ("2.400 EUR godisnje, 10 x 240" -> 240), inace
    je kartica Sveucilista u Zagrebu na slajdu ostajala bez iznosa (12/2026)."""
    m = []
    for i in (z.get("iznosi") or []):
        eur, r = i.get("eur"), (i.get("razdoblje") or "")
        if not eur:
            continue
        if r == "mjesecno":
            m.append(eur)
        elif r == "godisnje" and i.get("mjeseci"):
            m.append(eur / i["mjeseci"])
    return int(round(max(m))) if m else 0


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


def otvoreni():
    """Otvoreni natjecaji (isti izbor kao za mail), bez pomoci obiteljima."""
    from novosti import novi_natjecaji
    _a, _p, otv, _n = novi_natjecaji()
    out = []
    for z in otv.values():
        if "obitelj" in (z.get("naslov") or "").lower():
            continue
        out.append({"rok": z.get("rok_iso") or "", "ime": _ime(z), "eur": _eur(z),
                    "naslov": z.get("naslov") or "",
                    "podrucje": z.get("podrucje") or "",
                    "zupanija": z.get("zupanija") or "", "slug": z.get("slug")})
    return out


def rokovi():
    danas = date.today().isoformat()
    do = (date.today() + timedelta(days=DANA_NAPRIJED)).isoformat()
    vidjeno, red = set(), []
    for n in sorted(otvoreni(), key=lambda n: (n["rok"], n["ime"])):
        if danas <= n["rok"] <= do and (n["rok"], n["ime"]) not in vidjeno:
            vidjeno.add((n["rok"], n["ime"]))
            red.append(n)
    return red


def kviz():
    """Lokalni natjecaji s mjesecnim iznosom, najveci prvi, jedan po mjestu."""
    po_mjestu = {}
    for n in otvoreni():
        if n["eur"] and n["podrucje"] and n["podrucje"] != "Cijela Hrvatska":
            if n["eur"] > po_mjestu.get(n["podrucje"], {}).get("eur", 0):
                po_mjestu[n["podrucje"]] = n
    return sorted(po_mjestu.values(), key=lambda n: -n["eur"])


# --------------------------------------------------------------- slajdovi ----
# Reel je 1080x1920; tekst je u sigurnoj zoni (gore 260, dolje 380 px) da ga
# Instagramove tipke ne prekriju.
CSS = """<!doctype html><meta charset=utf-8><style>
@font-face{font-family:PublicSans;src:url(../../f/publicsans-800.woff2);font-weight:800}
@font-face{font-family:PublicSans;src:url(../../f/publicsans-400.woff2);font-weight:400}
@font-face{font-family:PublicSans;src:url(../../f/publicsans-600.woff2);font-weight:600}
@font-face{font-family:PublicSans;src:url(../../f/publicsans-500.woff2);font-weight:500}
*{box-sizing:border-box;margin:0}
body{width:1080px;height:1920px;background:#F2F4F8;color:#141B2D;font-family:PublicSans,sans-serif;
 padding:260px 84px 380px;display:flex;flex-direction:column}
body.tamno{background:#1D4ED8;color:#fff}
.marka{font-family:PublicSans;font-weight:800;font-size:40px;letter-spacing:-.02em}
.marka span{color:#1D4ED8}.tamno .marka span{color:#fff;opacity:.7}
main{flex:1;display:flex;flex-direction:column;justify-content:center}
h1{font-family:PublicSans;font-weight:800;font-size:108px;line-height:1.03;letter-spacing:-.03em}
h2{font-family:PublicSans;font-weight:800;font-size:76px;line-height:1.06;letter-spacing:-.025em;margin-bottom:44px}
p{font-size:48px;line-height:1.4;color:#565F76}.tamno p{color:#E3EAFB}
ul{list-style:none;padding:0}li{display:flex;justify-content:space-between;gap:30px;font-size:44px;
 padding:24px 0;border-bottom:2px solid #DBE0EA}li b{font-family:PublicSans;font-variant-numeric:tabular-nums;font-weight:500;color:#1D4ED8;font-size:40px;white-space:nowrap}
li span{font-weight:600}
.opc{font-family:PublicSans;font-weight:800;font-size:76px;line-height:1.5}
.velik{font-family:PublicSans;font-weight:800;font-size:200px;line-height:1;letter-spacing:-.04em}
.url{font-family:PublicSans;font-weight:800;font-size:76px;margin-top:30px;border-bottom:6px solid #fff;display:inline-block;padding-bottom:6px}
</style>"""


def _s(tijelo, tamno=False):
    return (CSS + f'<body class="{"tamno" if tamno else ""}"><div class=marka>'
            f'Stipendije<span>.hr</span></div><main>{tijelo}</main>')


def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;")


def _li(red, desno):
    return "<ul>" + "".join(f"<li><span>{_esc(a)}</span><b>{_esc(desno(n))}</b></li>"
                            for a, n in red) + "</ul>"


# Zavrsni slajd i poziv u opisu se izmjenjuju po tjednu, da objave ne
# zavrsavaju uvijek isto (Erik: "repetitivno je").
ZAVRSECI = [
    ("Je li ti stipendije.hr pomogla doći do stipendije?",
     "Napiši u komentar",
     "Svako iskustvo nam pomaže da stranica bude bolja.",
     "Je li ti stipendije.hr pomogla doći do stipendije? Napiši nam svoje iskustvo "
     "u komentar 👇"),
    ("Što bi nam preporučio?",
     "Napiši u komentar",
     "Natječaj koji nam nedostaje, ideja za stranicu ili što ti je zasmetalo.",
     "Imaš preporuku za stranicu ili znaš natječaj koji nam nedostaje? Napiši u "
     "komentar 👇"),
    ("Znaš nekoga tko se treba prijaviti?",
     "Pošalji mu ovu objavu",
     "Rokovi su često samo 15 dana, a za većinu natječaja ljudi saznaju prekasno.",
     "Pošalji ovu objavu nekome tko se treba prijaviti 🙌"),
]


def _zavrsetak():
    return ZAVRSECI[date.today().isocalendar()[1] % len(ZAVRSECI)]


def _zavrsni():
    n, crta, p, _opis = _zavrsetak()
    return _s(f"<h1>{_esc(n)}</h1><div class=url>{_esc(crta)}</div>"
              f'<p style="margin-top:56px">{_esc(p)} Svi rokovi su na stranici, '
              "link u opisu profila.</p>", True)


def slajdovi_rokovi():
    red = rokovi()
    if len(red) < NAJMANJE:
        return None, None, None
    z = date.fromisoformat(red[-1]["rok"])
    granica = f"{z.day}. {MJESECI[z.month]}"
    html = [(_s(f'<h1>Do {granica} ističe {len(red)} natječaja za stipendije.</h1>'
                '<p style="margin-top:56px;font-size:54px">Je li tvoj grad na popisu?</p>', True), 3)]
    for i in range(0, len(red), PO_SLAJDU):
        dio = [(n["ime"] + (f" — {n['eur']} €" if n["eur"] else ""), n)
               for n in red[i:i + PO_SLAJDU]]
        html.append((_s(f"<h2>{'Rokovi koji ističu' if i == 0 else 'I još'}</h2>"
                        + _li(dio, lambda n: _datum(n["rok"]))), 5))
    html.append((_zavrsni(), 4))
    popis = " · ".join(f"{n['ime']} {_datum(n['rok'])}" for n in red)
    opis = (f"⏰ Do {granica} ističe {len(red)} natječaja za stipendije.\n\n{popis}\n\n"
            f"{_zavrsetak()[3]}\n\nSve rokove, iznose i upute nađeš preko linka u opisu profila.\n\n"
            "#stipendije #stipendija #studenti #srednjaskola #studij #hrvatska")
    return html, opis, {"potpis": sorted(n["slug"] or n["ime"] for n in red)}


def slajdovi_kviz():
    red = kviz()
    if len(red) < 3:
        return None, None, None
    prvi = red[0]
    # druga dva odgovora iz sredine i s kraja popisa, da pitanje nije ocito
    ostali = red[1:3] if len(red) < 5 else [red[len(red) // 2], red[-1]]
    ponudeno = sorted([prvi] + ostali, key=lambda n: n["podrucje"])
    slova = "ABC"
    tocno = slova[ponudeno.index(prvi)]
    opc = "".join(f"<div class=opc>{slova[i]}) {_esc(n['podrucje'])}</div>"
                  for i, n in enumerate(ponudeno))
    top = red[:5]
    html = [
        (_s('<h2>Kviz</h2><h1 style="font-size:92px">Koji grad trenutno daje najveću '
            'stipendiju?</h1><div style="margin-top:60px">' + opc + "</div>", True), 6),
        # Bez storyja (Erik 12/2026): anketu u storyju API ne moze dodati, a
        # rucni story se propustao. Glasa se samo u komentarima.
        (_s('<h1>Napiši odgovor u komentar</h1><div class=opc style="font-size:150px;'
            'color:#1D4ED8;margin:30px 0">A, B ili C?</div>'
            '<p>Točan odgovor objavljujemo sutra u komentarima.</p>'), 6),
    ]
    opis = ("🧠 Kviz: koji grad trenutno daje najveću stipendiju?\n\n"
            + "\n".join(f"{slova[i]}) {n['podrucje']}" for i, n in enumerate(ponudeno))
            + "\n\nNapiši A, B ili C u komentar. "
            "Točan odgovor objavljujemo sutra 👇\n\nSvi natječaji i rokovi su preko linka u opisu profila.\n\n"
            "#stipendije #stipendija #studenti #srednjaskola #studij #kviz")
    dodatno = {"potpis": [prvi["podrucje"], prvi["eur"]],
               "tocno": tocno,
               "opcije": [n["podrucje"] for n in ponudeno],
               "odgovor": f"{prvi['podrucje']}, {prvi['eur']} € mjesečno "
                          f"(najviši iznos u natječaju), rok {_datum(prvi['rok'])}",
               "top": [f"{n['podrucje']} {n['eur']} €" for n in top]}
    return html, opis, dodatno


GLAZBA = "glazba"   # mp3/m4a podloge koje smijemo koristiti; prazno = tihi reel


def _podloga():
    """Jedna od pjesama iz mape glazba/, svaki dan druga (redom po datumu)."""
    if not os.path.isdir(GLAZBA):
        return None
    pjesme = sorted(f for f in os.listdir(GLAZBA)
                    if f.lower().endswith((".mp3", ".m4a", ".aac", ".wav")))
    if not pjesme:
        return None
    return os.path.join(GLAZBA, pjesme[date.today().toordinal() % len(pjesme)])


def _video(slike, trajanja, izlaz):
    """Slajdovi u MP4 (H.264, 30 fps). Zvuk: pjesma iz glazba/ ako postoji
    (ponavlja se do kraja videa, utisa se zadnju sekundu i pol), inace tisina.
    Instagram API ne moze dodati glazbu iz Instagramove knjiznice, pa je
    podloga ugradena u sam video (12/2026)."""
    popis = izlaz + ".txt"
    with open(popis, "w") as f:
        for s, t in zip(slike, trajanja):
            f.write(f"file '{os.path.abspath(s)}'\nduration {t}\n")
        f.write(f"file '{os.path.abspath(slike[-1])}'\n")
    ukupno = sum(float(t) for t in trajanja)
    pjesma = _podloga()
    if pjesma:
        zvuk = ["-stream_loop", "-1", "-i", pjesma]
        af = ["-af", f"volume=0.8,afade=t=in:d=0.5,"
                     f"afade=t=out:st={max(0.0, ukupno - 1.5):.2f}:d=1.5"]
        print(f"  glazba: {os.path.basename(pjesma)}")
    else:
        zvuk = ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
        af = []
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", popis] + zvuk + ["-t", f"{ukupno:.2f}", "-map", "0:v",
                    "-map", "1:a", "-vf",
                    "scale=1080:1920:flags=lanczos,fps=30,format=yuv420p"] + af + [
                    # Stalna brzina 6 Mbit/s. S "-crf 20" mirni slajdovi
                    # izasli su na ~100 kbit/s, a Instagram takav video
                    # dodatno sazme pa tekst bude mutan (12/2026).
                    "-c:v", "libx264", "-preset", "slow", "-tune", "stillimage",
                    "-b:v", "6M", "-minrate", "6M", "-maxrate", "6M",
                    "-bufsize", "6M", "-x264-params", "nal-hrd=cbr:force-cfr=1",
                    "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
                    "-movflags", "+faststart", izlaz], check=True)
    os.remove(popis)


def _prosle(vrsta):
    """Objavljene objave iste vrste, najnovija prva: [(mapa, objava)]."""
    out = []
    if not os.path.isdir(MAPA):
        return out
    for dan in sorted(os.listdir(MAPA), reverse=True):
        m = os.path.join(MAPA, dan)
        p = os.path.join(m, "objava.json")
        if os.path.exists(p) and os.path.exists(os.path.join(m, "objavljeno.txt")):
            o = json.load(open(p, encoding="utf-8"))
            if o.get("vrsta") == vrsta:
                out.append((m, o))
    return out


def _ponavlja_se(vrsta, potpis):
    """Rokovi: nema nijednog natjecaja kojeg nije bilo u prosloj objavi.
    Kviz: isti tocan odgovor (grad i iznos) kao prosli put."""
    prosle = _prosle(vrsta)
    if not prosle or not prosle[0][1].get("potpis"):
        return False
    staro = prosle[0][1]["potpis"]
    if vrsta == "rokovi":
        return set(potpis) <= set(staro)
    return list(potpis) == list(staro)


def _story_ankete(mapa, d):
    """Slika za Story s anketom. Anketu (naljepnicu) API ne podrzava, pa je
    Erik dodaje rucno: slika ima prazno mjesto za naljepnicu."""
    opc = "".join(f"<div class=opc style='font-size:64px'>{'ABC'[i]}) {_esc(o)}</div>"
                  for i, o in enumerate(d["opcije"]))
    h = _s('<h2>Kviz</h2><h1 style="font-size:88px">Koji grad trenutno daje najveću '
           'stipendiju?</h1><div style="margin-top:40px">' + opc + "</div>"
           '<div style="height:420px"></div>', True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        s = b.new_page(viewport={"width": 1080, "height": 1920})
        put = os.path.abspath(os.path.join(mapa, "story.html"))
        open(put, "w", encoding="utf-8").write(h)
        s.goto("file://" + put)
        s.wait_for_timeout(400)
        s.screenshot(path=os.path.join(mapa, "story.png"))
        os.remove(put)
        b.close()


def priprema(vrsta=None):
    vrsta = vrsta or ("kviz" if date.today().weekday() == 3 else "rokovi")
    html, opis, dodatno = (slajdovi_kviz if vrsta == "kviz" else slajdovi_rokovi)()
    if not html:
        print(f"Premalo podataka za '{vrsta}' — nema objave.")
        return None
    if _ponavlja_se(vrsta, dodatno["potpis"]):
        print(f"'{vrsta}' bi bio isti kao prosla objava te vrste — nema objave.")
        return None
    dan = date.today().isoformat()
    mapa = os.path.join(MAPA, dan)
    os.makedirs(mapa, exist_ok=True)
    from playwright.sync_api import sync_playwright
    slike = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        s = b.new_page(viewport={"width": 1080, "height": 1920},
                       device_scale_factor=2)  # ostriji rubovi slova
        for i, (h, _t) in enumerate(html, 1):
            put = os.path.abspath(os.path.join(mapa, f"s{i}.html"))
            open(put, "w", encoding="utf-8").write(h)
            s.goto("file://" + put)
            s.wait_for_timeout(400)
            slika = os.path.join(mapa, f"slajd-{i}.png")
            s.screenshot(path=slika)
            os.remove(put)
            slike.append(slika)
        b.close()
    _video(slike, [t for _h, t in html], os.path.join(mapa, "reel.mp4"))
    json.dump(dict(dodatno, vrsta=vrsta, opis=opis),
              open(os.path.join(mapa, "objava.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"Pripremljen reel '{vrsta}' ({len(slike)} slajdova) u {mapa}")
    return mapa


# ---------------------------------------------------------------- objava ----
def _cekaj(baza, cid, pokusaja=60):
    for _ in range(pokusaja):
        k, d = _get(f"{baza}/{cid}", fields="status_code")
        st = d.get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            sys.exit(f"Spremnik {cid}: {st} {json.dumps(d, ensure_ascii=False)[:300]}")
        time.sleep(10)
    sys.exit(f"Spremnik {cid} nije gotov ni nakon {pokusaja * 10} s")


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
    print(f"Racun: @{ime}")
    adresa = f"{BAZA_WEB}/{dan}/reel.mp4"
    for _ in range(40):                       # video mora biti javan
        if requests.head(adresa, timeout=20).status_code == 200:
            break
        time.sleep(15)
    else:
        sys.exit(f"Video nije javan ni nakon 10 min: {adresa}")
    try:
        k = _post(f"{baza}/{ig}/media", media_type="REELS", video_url=adresa,
                  caption=o["opis"], share_to_feed="true")
        _cekaj(baza, k["id"])
        p = _post(f"{baza}/{ig}/media_publish", creation_id=k["id"])
    except RuntimeError as e:
        sys.exit(str(e))
    open(gotovo, "w").write(f"{p.get('id')}\n")
    print(f"Objavljeno: {o['vrsta']} {p.get('id')}")


# -------------------------------------------------------------- komentari ----
def _bez(s):
    from scraper import bez_kvacica
    return bez_kvacica(s or "").lower()


def _mjesta():
    """[(normalizirani naziv, ime za odgovor, zupanija)], dulji nazivi prvi."""
    from mjesta import MJESTA
    out = [("zagreb", "Zagreb", "Grad Zagreb")]
    for zup, popis in MJESTA.items():
        out.append((_bez(zup.replace(" županija", "")), zup, zup))
        out.append((_bez(zup), zup, zup))
        for m in popis:
            ime = m.split("-")[0]
            for dio in {m, ime}:
                out.append((_bez(dio), ime, zup))
    return sorted(out, key=lambda x: -len(x[0]))


def _uzorak(norm):
    """Regex koji hvata naziv i u padezima: "varazdin" -> varazdina,
    "velika gorica" -> velike gorice. Svaka rijec gubi zadnje slovo i smije
    dobiti do tri nova."""
    rijeci = re.sub(r"[^a-z0-9 ]", " ", norm).split()
    if not rijeci or sum(len(r) for r in rijeci) < 4:
        return None
    def rijec(r):
        if len(r) <= 4:
            return re.escape(r)
        osnove = {r[:-1]}
        # nepostojano a: Sisak -> Sisku, Bakar -> Bakru
        if r[-2] == "a" and r[-1] not in "aeiou":
            osnove.add(r[:-2] + r[-1])
        return "(?:" + "|".join(re.escape(o) for o in osnove) + ")[a-z]{0,3}"
    dijelovi = [rijec(r) for r in rijeci]
    return re.compile(r"\b" + r"\s+".join(dijelovi) + r"\b")


def _nadji_mjesto(tekst, mjesta):
    t = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", _bez(tekst)))
    for norm, ime, zup in mjesta:
        u = _uzorak(norm)
        if u and u.search(t):
            return ime, zup
    return None


def _kratko(naslov):
    n = re.sub(r"\s*\d{4}\.\s*/?\s*\d{0,4}\.?", "", naslov or "").strip(" .–—-")
    return n if len(n) <= 60 else n[:57].rsplit(" ", 1)[0] + "…"


def _odgovor(ime, zup, otv):
    if ime == zup:                                    # napisao je zupaniju
        lista = [n for n in otv if n["zupanija"] == zup or n["podrucje"] == zup]
    else:
        lista = [n for n in otv if _bez(n["podrucje"]) == _bez(ime)
                 or n["podrucje"] == zup]
    lista.sort(key=lambda n: n["rok"])
    if not lista:
        return (f"{ime}: trenutno nema otvorenog natječaja. Čim se otvori, javljamo — "
                "prijavi se na obavijesti mailom preko linka u opisu profila 🙌")
    dijelovi = []
    for n in lista[:3]:
        iznos = f"{n['eur']} €, " if n["eur"] else ""
        tko = n["podrucje"] if n["podrucje"] not in (ime, "Cijela Hrvatska") else ""
        dijelovi.append(f"{_kratko(n['naslov'])}{' – ' + tko if tko else ''} "
                        f"({iznos}rok {_datum(n['rok'])})")
    vise = f" i još {len(lista) - 3}" if len(lista) > 3 else ""
    return (f"{ime}: otvoreno je {len(lista)} — " + "; ".join(dijelovi) + vise
            + ". Sve detalje i upute za prijavu nađeš preko linka u opisu profila 🙌")


_GLAS = re.compile(r"^\W*(?:odgovor|glasam|mislim)?\W*([abc])\W*$")


def _svi_komentari(baza, media_id):
    out, url = [], f"{baza}/{media_id}/comments"
    par = {"fields": "id,text,username,replies{username,text}", "limit": 50}
    for _ in range(6):
        k, c = _get(url, **par)
        if k != 200:
            print(f"  komentari {media_id}: {k} {json.dumps(c, ensure_ascii=False)[:200]}")
            break
        out += c.get("data", [])
        nxt = (c.get("paging") or {}).get("next")
        if not nxt:
            break
        url, par = nxt, {}
    return out


def rezultati_kviza(baza, ja):
    """Dan nakon kviza objavi komentar s rezultatima glasanja i tocnim odgovorom."""
    from datetime import datetime, timezone
    objavljeno = 0
    for mapa, o in _prosle("kviz"):
        gotovo = os.path.join(mapa, "otkriveno.txt")
        if os.path.exists(gotovo) or not o.get("tocno"):
            continue
        mid = open(os.path.join(mapa, "objavljeno.txt")).read().strip()
        k, m = _get(f"{baza}/{mid}", fields="timestamp")
        if k != 200 or not m.get("timestamp"):
            continue
        kad = datetime.strptime(m["timestamp"][:19], "%Y-%m-%dT%H:%M:%S").replace(
            tzinfo=timezone.utc)
        if (datetime.now(timezone.utc) - kad).total_seconds() < 20 * 3600:
            continue
        glasovi = {"a": 0, "b": 0, "c": 0}
        for kom in _svi_komentari(baza, mid):
            if kom.get("username") == ja:
                continue
            g = _GLAS.match(_bez(kom.get("text")))
            if g:
                glasovi[g.group(1)] += 1
        n = sum(glasovi.values())
        tekst = ""
        if n >= 3:
            tekst = ("📊 Glasovi u komentarima: " + " · ".join(
                f"{x.upper()} {round(100 * glasovi[x] / n)}%" for x in "abc")
                + f" ({n} glasova).\n\n")
        tekst += (f"Točan odgovor je {o['tocno']}) {o['odgovor']}.\n\n"
                  "Najveće otvorene stipendije: " + " · ".join(o.get("top") or [])
                  + "\n\nSve detalje nađeš preko linka u opisu profila 🙌")
        try:
            _post(f"{baza}/{mid}/comments", message=tekst)
        except RuntimeError as e:
            print(f"  ! rezultati kviza: {e}")
            continue
        open(gotovo, "w").write(f"{n}\n")
        objavljeno += 1
        print(f"  rezultati kviza objavljeni ({n} glasova)")
    return objavljeno


def komentari():
    baza, ig, ja = racun()
    rezultati_kviza(baza, ja)
    mjesta = _mjesta()
    otv = [n for n in otvoreni() if n["rok"] >= date.today().isoformat()]
    k, d = _get(f"{baza}/{ig}/media", fields="id,timestamp", limit=8)
    if k != 200:
        sys.exit(f"Ne mogu procitati objave: {k} {d}")
    odgovoreno = 0
    for m in d.get("data", []):
        svi = _svi_komentari(baza, m["id"])
        # Na isti grad odgovara se samo jednom po objavi (Erik: "bude previse").
        # Vec odgovoreni gradovi citaju se iz nasih odgovora: pocinju s "Grad:".
        vec = set()
        for kom in svi:
            for r in (kom.get("replies") or {}).get("data", []):
                if r.get("username") == ja and ":" in (r.get("text") or ""):
                    vec.add(_bez(r["text"].split(":", 1)[0]))
        for kom in svi:
            if kom.get("username") == ja:
                continue
            if any(r.get("username") == ja
                   for r in (kom.get("replies") or {}).get("data", [])):
                continue
            nadeno = _nadji_mjesto(kom.get("text"), mjesta)
            if not nadeno or _bez(nadeno[0]) in vec:
                continue
            vec.add(_bez(nadeno[0]))
            try:
                _post(f"{baza}/{kom['id']}/replies",
                      message=_odgovor(nadeno[0], nadeno[1], otv))
                odgovoreno += 1
                print(f"  odgovoreno ({nadeno[0]})")
            except RuntimeError as e:
                print(f"  ! {e}")
            time.sleep(3)
    print(f"Odgovoreno na {odgovoreno} komentara.")


if __name__ == "__main__":
    if "--provjera" in sys.argv:
        baza, ig, ime = racun()
        print(f"Token radi. Racun: @{ime}, API {baza}")
        print(f"Rokova: {len(rokovi())}, mjesta za kviz: {len(kviz())}")
    elif "--priprema" in sys.argv:
        v = next((a for a in sys.argv if a in ("rokovi", "kviz")), None)
        priprema(v)
    elif "--objavi" in sys.argv:
        objavi()
    elif "--komentari" in sys.argv:
        komentari()
    else:
        print(__doc__)
