import os
import tempfile
import time
import unittest
from pathlib import Path

from nucleo import trava


class TesteTrava(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.a = Path(tmp.name, "a")
        self.b = Path(tmp.name, "b")
        self.a.mkdir()
        self.b.mkdir()

    def criar(self, caminho, idade_s):
        caminho.write_text("{}")
        quando = time.time() - idade_s
        os.utime(caminho, (quando, quando))

    def ocupado(self):
        return trava.laco_ocupado([self.a, self.b, self.a / "nao_existe"])

    def test_sem_trava(self):
        self.assertFalse(self.ocupado())

    def test_trava_com_pulso_recente(self):
        self.criar(self.b / "rodar_ate.trava", 100)
        self.assertTrue(self.ocupado())

    def test_trava_vencida(self):
        self.criar(self.a / "rodar_ate.trava", 200)
        self.assertFalse(self.ocupado())

    def test_so_consulta_nao_cria_nada(self):
        self.ocupado()
        self.assertEqual(list(self.a.iterdir()) + list(self.b.iterdir()), [])

    def test_pastas_vem_da_variavel_de_ambiente(self):
        self.assertEqual(trava.pastas_vigiadas({"NUCLEO_TRAVAS": f"{self.a}:{self.b}"}), [self.a, self.b])

    def test_sem_variavel_vigia_o_projeto_alg(self):
        self.assertEqual([p.name for p in trava.pastas_vigiadas({})], ["projeto_alg"])


if __name__ == "__main__":
    unittest.main()
