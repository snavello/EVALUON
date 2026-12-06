"""Tests del glosario de códigos (`tools/glosario.py`)."""
import tempfile
import unittest
from pathlib import Path

import glosario


class RequisitosTest(unittest.TestCase):
    def spec(self, text):
        root = Path(tempfile.mkdtemp())
        folder = root / "specs" / "999-prueba"
        folder.mkdir(parents=True)
        (folder / "spec.md").write_text(text, encoding="utf-8")
        return root

    def test_requisito_en_tabla(self):
        root = self.spec("| ID | Requisito |\n|---|---|\n| REQ-901 | Dice algo |\n")
        rows = glosario.req_rows(root)
        self.assertEqual([(r["codigo"], r["que"]) for r in rows], [("REQ-901", "Dice algo")])

    def test_requisito_en_vineta(self):
        """Las specs sin tabla definen el requisito como «- **REQ-NNN · Título.** texto»."""
        root = self.spec("- **REQ-902 · La opinión dice qué falta.** En todo punto, sigue el texto.\n")
        rows = glosario.req_rows(root)
        self.assertEqual([(r["codigo"], r["que"]) for r in rows],
                         [("REQ-902", "La opinión dice qué falta")])

    def test_un_requisito_se_lista_una_vez(self):
        root = self.spec("| ID | Requisito |\n|---|---|\n| REQ-903 | En tabla |\n\n"
                         "- **REQ-903 · En viñeta.** repetido\n")
        self.assertEqual(len(glosario.req_rows(root)), 1)


if __name__ == "__main__":
    unittest.main()
