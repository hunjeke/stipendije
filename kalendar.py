# -*- coding: utf-8 -*-
"""
Stranica "Kada izlaze natjecaji": za svaki grad, opcinu i zupaniju kad je
natjecaj bio otvoren ove sezone. Izvan sezone (prosinac - kolovoz) je to
jedina stranica koja odgovara na pitanje "kad mogu ocekivati natjecaj" i
uz nju stoji poziv na mail obavijest.

Podaci su iz arhiva (natjecaji.json). Dva datuma:
  - rok: procitan iz natjecaja, pouzdan;
  - "kod nas od": dan kad je provjera prvi put vidjela natjecaj. Arhiv
    postoji od listopada 2026., pa je za natjecaje koji su vec tada bili
    otvoreni taj datum dan pocetka arhiva, a ne dan objave — takav se ne
    prikazuje.
"""
import os
from datetime import date, datetime

# lokativ: "rok u listopadu"
MJESECI = ["", "siječnju", "veljači", "ožujku", "travnju", "svibnju",
           "lipnju", "srpnju", "kolovozu", "rujnu", "listopadu", "studenom",
           "prosincu"]

CSS_DOD = """
.kal-mj{display:grid;grid-template-columns:repeat(auto-fill,minmax(8.5rem,1fr));
  gap:.6rem;margin:1rem 0 1.6rem;max-width:44rem}
.kal-mj div{border:1px solid var(--linija);background:var(--karta);padding:.7rem .8rem}
.kal-mj b{display:block;font-family:"PublicSans",sans-serif;font-size:1.35rem}
.kal-mj span{font-size:.82rem;color:var(--tinta-2)}
.kal-t{width:100%;border-collapse:collapse;margin:.4rem 0 1.4rem;font-size:.92rem}
.kal-t th{text-align:left;font-weight:600;font-size:.78rem;color:var(--tinta-2);
  border-bottom:1.5px solid var(--tinta);padding:.4rem .5rem}
.kal-t td{border-bottom:1px solid var(--linija);padding:.55rem .5rem;vertical-align:top}
.kal-t td a{color:var(--plava)}
.kal-t .dat{white-space:nowrap}
@media(max-width:600px){.kal-t th:nth-child(3),.kal-t td:nth-child(3){display:none}}
"""


def _d(iso):
    try:
        d = datetime.strptime(iso[:10], "%Y-%m-%d")
        return f"{d.day}.{d.month}.{d.year}."
    except (ValueError, TypeError):
        return ""


def stranica(mapa, arhiv, glava, navigacija, podnozje, broj_izvora, vrijeme,
             oblik, esc, opisna=None, css=""):
    danas = date.today()
    y = danas.year if danas.month >= 9 else danas.year - 1
    od = f"{y}-07-01"
    sezona = f"{y}./{y + 1}."

    zapisi, vidjeno = [], set()
    for z in arhiv.values():
        rok = z.get("rok_iso") or ""
        s = z.get("slug") or ""
        if rok < od or not s or s in vidjeno:
            continue
        if opisna and opisna(z):
            continue
        vidjeno.add(s)
        zapisi.append(z)
    if not zapisi:
        return None

    pocetak = min((z.get("prvi_put") or "9999") for z in zapisi)

    po_mj = {}
    for z in zapisi:
        po_mj.setdefault(z["rok_iso"][:7], 0)
        po_mj[z["rok_iso"][:7]] += 1
    mjeseci = "".join(
        f'<div><b>{n}</b><span>rok u {MJESECI[int(ym[5:7])]} '
        f'{ym[:4]}.</span></div>' for ym, n in sorted(po_mj.items()))
    jesen = sum(n for ym, n in po_mj.items()
                if ym[5:7] in ("09", "10", "11"))
    udio = round(100 * jesen / len(zapisi))

    def red(z):
        mjesto = z.get("podrucje") or z.get("zupanija") or ""
        s = z["slug"]
        naslov = esc(z.get("naslov") or z.get("izvor_naziv") or "Natječaj")
        if os.path.exists(os.path.join(mapa, "natjecaj", f"{s}.html")):
            naslov = f'<a href="natjecaj/{s}.html">{naslov}</a>'
        pp = z.get("prvi_put") or ""
        od_kad = _d(pp) if pp and pp > pocetak else "—"
        return (f"<tr><td>{esc(mjesto)}</td><td>{naslov}</td>"
                f'<td class="dat">{od_kad}</td>'
                f'<td class="dat">{_d(z["rok_iso"])}</td></tr>')

    glava_t = ("<tr><th>Mjesto</th><th>Natječaj</th><th>Kod nas od</th>"
               "<th>Rok</th></tr>")
    po_zup = {}
    for z in zapisi:
        zup = z.get("zupanija") or "Cijela Hrvatska"
        po_zup.setdefault(zup, []).append(z)

    def kljuc_zup(k):
        return (k == "Cijela Hrvatska", k.replace("Š", "Sz").replace("Č", "Cz"))

    sekcije = ""
    for zup in sorted(po_zup, key=kljuc_zup):
        lst = sorted(po_zup[zup], key=lambda z: (z["rok_iso"],
                                                 z.get("podrucje") or ""))
        sekcije += (f'<h2 id="{esc(zup.lower().replace(" ", "-"))}">{esc(zup)}'
                    f' ({len(lst)})</h2>'
                    f'<table class="kal-t">{glava_t}'
                    + "".join(red(z) for z in lst) + "</table>")

    try:
        from obavijesti import poziv as _poziv
        poziv = _poziv(naslov="Javimo ti kad izađe sljedeći",
                       opis="Odaberi županiju i javimo ti mailom čim se "
                            "otvori natječaj za tvoj grad ili županiju. "
                            "Ne šaljemo ništa drugo.")
    except Exception:
        poziv = ""

    naslov = "Kada izlaze natječaji za stipendije — gradovi i županije"
    opis = (f"Kad su gradovi, općine i županije raspisali natječaje za "
            f"stipendije {sezona} i do kada su trajali. Većina se otvara "
            f"ujesen — ostavi mail i javimo ti kad izađe sljedeći.")
    n = len(zapisi)
    html = glava(naslov, opis, css + CSS_DOD)
    html += navigacija("natjecaji")
    html += f"""<main class="w"><section class="sk">
<h1>Kada izlaze natječaji za stipendije</h1>
<p class="lead">Gradovi, općine i županije natječaje raspisuju svake godine,
uglavnom u isto doba. Ovo su natječaji iz sezone {sezona}: od {n}
{oblik(n, 'natječaja', 'natječaja', 'natječaja')} koje pratimo, njih
{udio} % imalo je rok u rujnu, listopadu ili studenom.</p>
{poziv}
<h2>Rokovi po mjesecima, sezona {sezona}</h2>
<div class="kal-mj">{mjeseci}</div>
<p class="uz">„Kod nas od” je dan kad se natječaj pojavio na stipendije.hr;
provjeravamo izvore dvaput tjedno, pa je to obično nekoliko dana nakon
objave. Za natječaje koji su bili otvoreni prije listopada {y}. taj datum
ne znamo. Rokovi se iz godine u godinu malo pomiču — točan rok uvijek piše
u novom natječaju.</p>
{sekcije}
{poziv}
<a class="prijelaz" href="./">Trenutno otvoreni natječaji &rarr;</a>
</section></main>"""
    html += podnozje(broj_izvora, vrijeme)
    with open(os.path.join(mapa, "kada-izlaze-natjecaji.html"), "w",
              encoding="utf-8") as f:
        f.write(html)
    return n
