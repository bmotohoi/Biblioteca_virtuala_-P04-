from __future__ import annotations
import os
import unittest
from datetime import date

from backend import CatalogDB
from models import (
    BookNotFoundError,
    BookUnavailableError,
    InvalidBookDataError,
    LibraryError,
)
from services import ServiciuBiblioteca


class TestServiciuBiblioteca(unittest.TestCase):
    def setUp(self):
        self.test_db = "test_services_temp.db"
        if os.path.exists(self.test_db):
            os.remove(self.test_db)
        self.db = CatalogDB(self.test_db)
        self.db.populeaza_date_demo()
        self.serviciu = ServiciuBiblioteca(self.db)

    def tearDown(self):
        if os.path.exists(self.test_db):
            os.remove(self.test_db)

    def test_imprumut_carte_disponibila(self):
        azi = date(2026, 12, 5)
        carte = self.serviciu.imprumuta_carte("B01", zile_imprumut=14, data_curenta=azi)

        self.assertFalse(carte.disponibila)
        self.assertEqual(carte.termen_returnare, "2026-12-19")


        din_db = self.db.obtine_carte("B01")
        self.assertFalse(din_db.disponibila)
        self.assertEqual(din_db.termen_returnare, "2026-12-19")

        istoric = self.serviciu.obtine_istoric("B01")
        self.assertEqual(len(istoric), 1)
        self.assertEqual(istoric[0]["actiune"], "IMPRUMUTAT")
        self.assertEqual(istoric[0]["termen_limita"], "2026-12-19")

    def test_blocare_imprumut_carte_deja_imprumutata_si_integritate_db(self):
        self.serviciu.imprumuta_carte("B01", zile_imprumut=14, data_curenta=date(2026, 12, 5))

        with self.assertRaises(BookUnavailableError):
            self.serviciu.imprumuta_carte("B01", zile_imprumut=7, data_curenta=date(2026, 12, 6))

        din_db = self.db.obtine_carte("B01")
        self.assertFalse(din_db.disponibila)
        self.assertEqual(din_db.termen_returnare, "2026-12-19")
        self.assertEqual(len(self.serviciu.obtine_istoric("B01")), 1)

    def test_imprumut_durata_invalida_si_carte_inexistenta(self):
        with self.assertRaises(InvalidBookDataError):
            self.serviciu.imprumuta_carte("B01", zile_imprumut=0)
        with self.assertRaises(InvalidBookDataError):
            self.serviciu.imprumuta_carte("B01", zile_imprumut=-5)
        with self.assertRaises(BookNotFoundError):
            self.serviciu.imprumuta_carte("B99")

    def test_returnare_la_timp(self):
        self.serviciu.imprumuta_carte("B02", zile_imprumut=14, data_curenta=date(2026, 12, 1))

        rezultat = self.serviciu.returneaza_carte("B02", data_curenta=date(2026, 12, 15))

        self.assertTrue(rezultat["la_timp"])
        self.assertEqual(rezultat["zile_intarziere"], 0)
        self.assertTrue(rezultat["carte"].disponibila)
        self.assertIsNone(rezultat["carte"].termen_returnare)

        istoric = self.serviciu.obtine_istoric("B02")
        self.assertEqual(len(istoric), 2)
        self.assertEqual(istoric[0]["actiune"], "RETURNAT")
        self.assertEqual(istoric[0]["la_timp"], 1)

    def test_returnare_cu_intarziere(self):
        self.serviciu.imprumuta_carte("B03", zile_imprumut=10, data_curenta=date(2026, 12, 1))

        rezultat = self.serviciu.returneaza_carte("B03", data_curenta=date(2026, 12, 14))

        self.assertFalse(rezultat["la_timp"])
        self.assertEqual(rezultat["zile_intarziere"], 3)

        istoric = self.serviciu.obtine_istoric("B03")
        self.assertEqual(istoric[0]["actiune"], "RETURNAT")
        self.assertEqual(istoric[0]["la_timp"], 0)

    def test_returnare_carte_deja_disponibila(self):
        with self.assertRaises(LibraryError):
            self.serviciu.returneaza_carte("B04", data_curenta=date(2026, 12, 5))
        self.assertEqual(len(self.serviciu.obtine_istoric("B04")), 0)

    def test_prelungire_termen(self):
        self.serviciu.imprumuta_carte("B06", zile_imprumut=14, data_curenta=date(2026, 12, 1))
        actualizata = self.serviciu.prelungeste_termen("B06", zile_extra=7, data_curenta=date(2026, 12, 10))

        self.assertEqual(actualizata.termen_returnare, "2026-12-22")

        istoric = self.serviciu.obtine_istoric("B06")
        self.assertEqual(istoric[0]["actiune"], "PRELUNGIT")
        self.assertEqual(istoric[0]["termen_limita"], "2026-12-22")

        with self.assertRaises(LibraryError):
            self.serviciu.prelungeste_termen("B04", zile_extra=5)
        with self.assertRaises(InvalidBookDataError):
            self.serviciu.prelungeste_termen("B06", zile_extra=0)

    def test_carti_intarziate_si_aproape_de_termen(self):
        self.serviciu.imprumuta_carte("B07", zile_imprumut=2, data_curenta=date(2026, 12, 5))

        azi = date(2026, 12, 5)
        intarziate = self.serviciu.obtine_carti_intarziate(data_curenta=azi)
        aproape = self.serviciu.obtine_carti_aproape_de_termen(zile_prag=3, data_curenta=azi)

        self.assertEqual(len(intarziate), 1)
        self.assertEqual(intarziate[0]["carte"].id_carte, "B05")
        self.assertEqual(intarziate[0]["zile_intarziere"], 4)

        self.assertEqual(len(aproape), 1)
        self.assertEqual(aproape[0]["carte"].id_carte, "B07")
        self.assertEqual(aproape[0]["zile_ramase"], 2)

    def test_statistici(self):
        self.serviciu.imprumuta_carte("B01", zile_imprumut=10, data_curenta=date(2026, 12, 1))
        self.serviciu.returneaza_carte("B01", data_curenta=date(2026, 12, 5))

        self.serviciu.imprumuta_carte("B02", zile_imprumut=2, data_curenta=date(2026, 12, 1))
        self.serviciu.returneaza_carte("B02", data_curenta=date(2026, 12, 5))

        stats = self.serviciu.statistici(data_curenta=date(2026, 12, 5))
        self.assertEqual(stats["total_carti"], 8)
        self.assertEqual(stats["disponibile"], 7)
        self.assertEqual(stats["imprumutate"], 1)
        self.assertEqual(stats["intarziate"], 1)
        self.assertEqual(stats["total_returnari"], 2)
        self.assertEqual(stats["rata_returnari_la_timp"], 50.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)