import json
import os
import tempfile
import unittest

from nucleo.linhagem import Linhagem, hash_codigo


class TesteLinhagem(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.caminho = os.path.join(tmp.name, "sub", "tentativas.jsonl")
        self.l = Linhagem(self.caminho)

    def registrar(self, codigo, pais=()):
        return self.l.registrar(dominio="brinquedo", pais=list(pais), modelo="falso",
                                ideia="i", codigo=codigo, status="perdeu", metricas={"t": 1})

    def test_grava_pais_hash_e_campos(self):
        a = self.registrar("x = 1")
        b = self.registrar("x = 2", pais=[a["id"]])
        with open(self.caminho, encoding="utf-8") as arq:
            linhas = [json.loads(linha) for linha in arq]
        self.assertEqual(linhas, [a, b])
        self.assertEqual(set(b), {"id", "dominio", "pais", "modelo", "ideia", "hash",
                                  "status", "metricas", "data"})
        self.assertEqual(b["pais"], [a["id"]])
        self.assertNotEqual(a["id"], b["id"])
        self.assertRegex(b["hash"], r"^[0-9a-f]{64}$")
        self.assertEqual(self.l.ler(), linhas)

    def test_ler_sem_arquivo(self):
        self.assertEqual(self.l.ler(), [])

    def test_hash_ignora_espaco_e_comentario(self):
        a = hash_codigo("def f(x):\n    return x*x\n")
        b = hash_codigo("# oi\ndef f( x ):\n\n        return x  *  x   # fim\n")
        self.assertEqual(a, b)
        self.assertNotEqual(a, hash_codigo("def f(x):\n    return x+x\n"))

    def test_hash_de_codigo_com_erro_de_sintaxe(self):
        self.assertEqual(hash_codigo("def f(:  \n\n"), hash_codigo("def f(:\n"))
        self.assertRegex(hash_codigo("\x00"), r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
