from __future__ import annotations

from backend import CatalogDB
from gui import BibliotecaApp
from import_api import descarca_carti_openlibrary
from services import ServiciuBiblioteca


def main() -> None:
    db = CatalogDB("biblioteca.db")

    if not db.obtine_toate_cartile():
        try:
            carti_api = descarca_carti_openlibrary(200)
            db.adauga_carti_bulk(carti_api)
        except Exception:
            pass
        db.populeaza_date_demo()

    serviciu = ServiciuBiblioteca(db)
    app = BibliotecaApp(db, serviciu)
    app.mainloop()


if __name__ == "__main__":
    main()