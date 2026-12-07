from __future__ import annotations

import json
import urllib.request

from backend import CatalogDB
from models import Carte, InvalidBookDataError

GENURI = [
    ("science_fiction", "SF"),
    ("programming", "IT"),
    ("classic_literature", "Roman"),
    ("history", "Istorie"),
    ("fantasy", "Fantasy"),
]


def descarca_carti_openlibrary(tinta: int = 1000) -> list[Carte]:
    carti: list[Carte] = []
    vazute: set[tuple[str, str]] = set()
    pe_gen = (tinta // len(GENURI)) + 50  # marjă pentru duplicate/date incomplete

    for slug_api, nume_gen in GENURI:
        url = f"https://openlibrary.org/subjects/{slug_api}.json?limit={pe_gen}"
        req = urllib.request.Request(url, headers={"User-Agent": "BibliotecaVirtualaP04/1.0"})

        with urllib.request.urlopen(req, timeout=20) as resp:
            date = json.loads(resp.read().decode("utf-8"))

        for work in date.get("works", []):
            if len(carti) >= tinta:
                return carti

            titlu = (work.get("title") or "").strip()
            autori = work.get("authors") or []
            autor = (autori[0].get("name") or "").strip() if autori else ""
            an = work.get("first_publish_year")

            if not titlu or not autor:
                continue
            if not isinstance(an, int) or not (1450 <= an <= 2100):
                an = 2000

            cheie = (titlu.lower(), autor.lower())
            if cheie in vazute:
                continue
            vazute.add(cheie)

            id_carte = f"B{len(carti) + 1:04d}"
            try:
                carti.append(Carte(id_carte, titlu, autor, nume_gen, an))
            except InvalidBookDataError:
                continue

    return carti


if __name__ == "__main__":
    print("Se descarcă 1000 de cărți de pe Open Library...")
    carti = descarca_carti_openlibrary(1000)

    db = CatalogDB("biblioteca.db")
    adaugate = db.adauga_carti_bulk(carti)
    print(f"Gata! Au fost salvate {adaugate} cărți în biblioteca.db.")