from datetime import date, timedelta
from backend import CatalogDB
from models import BookUnavailableError, Carte, InvalidBookDataError, LibraryError


class ServiciuBiblioteca:
    def __init__(self, db: CatalogDB):
        self.db = db

    def imprumuta_carte(
        self,
        id_carte: str,
        zile_imprumut: int = 14,
        data_curenta: date | None = None,
    ) -> Carte:
        if not isinstance(zile_imprumut, int) or zile_imprumut <= 0:
            raise InvalidBookDataError("Durata împrumutului trebuie să fie un număr pozitiv de zile.")

        carte = self.db.obtine_carte(id_carte)
        if not carte.disponibila:
            raise BookUnavailableError(
                f"Cartea '{carte.titlu}' este deja împrumutată (termen: {carte.termen_returnare})."
            )

        azi = data_curenta or date.today()
        termen = azi + timedelta(days=zile_imprumut)
        termen_str = termen.isoformat()

        carte_actualizata = self.db.actualizeaza_carte(
            carte.id_carte,
            disponibila=False,
            termen_returnare=termen_str,
        )
        self.db.adauga_intrare_istoric(
            id_carte=carte.id_carte,
            actiune="IMPRUMUTAT",
            data_actiune=azi.isoformat(),
            termen_limita=termen_str,
            la_timp=None,
        )
        return carte_actualizata

    def returneaza_carte(
        self,
        id_carte: str,
        data_curenta: date | None = None,
    ) -> dict:
        carte = self.db.obtine_carte(id_carte)
        if carte.disponibila:
            raise LibraryError(f"Cartea '{carte.titlu}' este deja disponibilă în bibliotecă.")

        azi = data_curenta or date.today()
        termen_vechi = carte.termen_returnare

        if termen_vechi:
            data_termen = date.fromisoformat(termen_vechi)
            zile_intarziere = max(0, (azi - data_termen).days)
            la_timp = zile_intarziere == 0
        else:
            zile_intarziere = 0
            la_timp = True

        carte_actualizata = self.db.actualizeaza_carte(
            carte.id_carte,
            disponibila=True,
            termen_returnare=None,
        )
        self.db.adauga_intrare_istoric(
            id_carte=carte.id_carte,
            actiune="RETURNAT",
            data_actiune=azi.isoformat(),
            termen_limita=termen_vechi,
            la_timp=la_timp,
        )
        return {
            "carte": carte_actualizata,
            "data_returnare": azi.isoformat(),
            "termen_limita": termen_vechi,
            "la_timp": la_timp,
            "zile_intarziere": zile_intarziere,
        }

    def prelungeste_termen(
        self,
        id_carte: str,
        zile_extra: int = 7,
        data_curenta: date | None = None,
    ) -> Carte:
        if not isinstance(zile_extra, int) or zile_extra <= 0:
            raise InvalidBookDataError("Numărul de zile pentru prelungire trebuie să fie pozitiv.")

        carte = self.db.obtine_carte(id_carte)
        if carte.disponibila:
            raise LibraryError(f"Cartea '{carte.titlu}' nu este împrumutată, deci nu i se poate prelungi termenul.")

        azi = data_curenta or date.today()
        baza_termen = date.fromisoformat(carte.termen_returnare) if carte.termen_returnare else azi
        termen_nou = (baza_termen + timedelta(days=zile_extra)).isoformat()

        carte_actualizata = self.db.actualizeaza_carte(
            carte.id_carte,
            termen_returnare=termen_nou,
        )
        self.db.adauga_intrare_istoric(
            id_carte=carte.id_carte,
            actiune="PRELUNGIT",
            data_actiune=azi.isoformat(),
            termen_limita=termen_nou,
            la_timp=None,
        )
        return carte_actualizata

    def obtine_carti_imprumutate(self) -> list[Carte]:
        return [c for c in self.db.obtine_toate_cartile() if not c.disponibila]

    def obtine_carti_intarziate(self, data_curenta: date | None = None) -> list[dict]:
        azi = data_curenta or date.today()
        intarziate = []

        for carte in self.obtine_carti_imprumutate():
            if not carte.termen_returnare:
                continue
            data_termen = date.fromisoformat(carte.termen_returnare)
            if azi > data_termen:
                intarziate.append({
                    "carte": carte,
                    "zile_intarziere": (azi - data_termen).days,
                })

        intarziate.sort(key=lambda x: -x["zile_intarziere"])
        return intarziate

    def obtine_carti_aproape_de_termen(
        self,
        zile_prag: int = 3,
        data_curenta: date | None = None,
    ) -> list[dict]:
        azi = data_curenta or date.today()
        aproape = []

        for carte in self.obtine_carti_imprumutate():
            if not carte.termen_returnare:
                continue
            data_termen = date.fromisoformat(carte.termen_returnare)
            zile_ramase = (data_termen - azi).days
            if 0 <= zile_ramase <= zile_prag:
                aproape.append({
                    "carte": carte,
                    "zile_ramase": zile_ramase,
                })

        aproape.sort(key=lambda x: x["zile_ramase"])
        return aproape

    def obtine_istoric(self, id_carte: str | None = None) -> list[dict]:
        if id_carte is not None:
            self.db.obtine_carte(id_carte)  # validează că ID-ul există
        return self.db.obtine_istoric(id_carte)

    def statistici(self, data_curenta: date | None = None) -> dict:
        toate = self.db.obtine_toate_cartile()
        imprumutate = [c for c in toate if not c.disponibila]
        intarziate = self.obtine_carti_intarziate(data_curenta)

        istoric = self.db.obtine_istoric()
        returnari = [h for h in istoric if h["actiune"] == "RETURNAT"]
        la_timp = [h for h in returnari if h["la_timp"] == 1]

        rata_la_timp = round((len(la_timp) / len(returnari)) * 100, 1) if returnari else 100.0

        return {
            "total_carti": len(toate),
            "disponibile": len(toate) - len(imprumutate),
            "imprumutate": len(imprumutate),
            "intarziate": len(intarziate),
            "total_returnari": len(returnari),
            "rata_returnari_la_timp": rata_la_timp,
        }