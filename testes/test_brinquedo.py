import time
import unittest

from dominios.brinquedo import Brinquedo

BOM = "def f(x):\n    return x * x\n"
ERRADO = "def f(x):\n    return x + x\n"
LACO = "def f(x):\n    while True:\n        pass\n"


class TesteValidar(unittest.TestCase):
    def setUp(self):
        self.d = Brinquedo()

    def test_aceita_codigo_bom(self):
        for codigo in (
            BOM,
            "import math\ndef f(x):\n    return math.pow(x, 2)\n",
            "from math import pow\ndef f(x):\n    return pow(x, 2)\n",
        ):
            with self.subTest(codigo=codigo):
                self.assertIsNone(self.d.validar(codigo))

    def test_recusa_cada_proibicao(self):
        casos = {
            "import os": "import os\n" + BOM,
            "import sys": "import sys\n" + BOM,
            "import subprocess": "import subprocess\n" + BOM,
            "outro import": "import random\n" + BOM,
            "from alheio": "from pathlib import Path\n" + BOM,
            "import junto de math": "import math, os\n" + BOM,
            "import relativo": "from .math import pow\n" + BOM,
            "open": "def f(x):\n    return open('a')\n",
            "exec": "def f(x):\n    exec('1')\n",
            "eval": "def f(x):\n    return eval('x*x')\n",
            "__import__": "def f(x):\n    return __import__('os')\n",
            "nome os": "def f(x):\n    return os\n",
            "nome sys": "def f(x):\n    return sys\n",
            "nome subprocess": "def f(x):\n    return subprocess\n",
            "apelido de open": "g = open\n" + BOM,
            "atributo __": "def f(x):\n    return x.__class__\n",
            "nome __": "def f(x):\n    return __builtins__\n",
            "from math com __": "from math import __loader__\n" + BOM,
            "getattr": "def f(x):\n    return getattr(x, '__class__')\n",
            "quadro de gerador": "def f(x):\n    return (i for i in []).gi_frame\n",
            "match com atributo __": (
                "def f(x):\n    match x:\n        case int(__class__=c):\n            return c\n"
            ),
            "sem f": "def g(x):\n    return x\n",
            "sintaxe": "def f(x:\n",
            "byte nulo": "def f(x):\n    return 0\x00\n",
        }
        for nome, codigo in casos.items():
            with self.subTest(nome):
                motivo = self.d.validar(codigo)
                self.assertIsInstance(motivo, str)
                self.assertTrue(motivo)


class TesteAvaliar(unittest.TestCase):
    def setUp(self):
        self.d = Brinquedo()

    def test_aceita_certo_e_mede_tempo(self):
        [r] = self.d.avaliar([BOM], {})
        self.assertTrue(r["ok"], r["erro"])
        self.assertIsNone(r["erro"])
        self.assertGreater(r["metricas"]["tempo_s"], 0)

    def test_marca_errado(self):
        [r] = self.d.avaliar([ERRADO], {})
        self.assertFalse(r["ok"])
        self.assertIn("f(", r["erro"])

    def test_tempo_limite_em_laco_infinito(self):
        inicio = time.monotonic()
        [r] = self.d.avaliar([LACO], {"tempo_limite": 0.5})
        self.assertLess(time.monotonic() - inicio, 5)
        self.assertFalse(r["ok"])
        self.assertIn("tempo limite", r["erro"])

    def test_um_codigo_nao_quebra_os_outros_do_lote(self):
        lote = [
            BOM,
            LACO,
            "def f(x):\n    raise SystemExit(0)\n",
            "def f(x):\n    return 1 / 0\n",
            "def f(x):\n    return 'a'\n",
            "def f(x):\n    return [0] * (10 ** 10)\n",
            "def f(x:\n",
            "def f(x):\n    print('lixo' * 100)\n    return x * x\n",
            BOM,
        ]
        rs = self.d.avaliar(lote, {"tempo_limite": 1.0})
        self.assertEqual(
            [r["ok"] for r in rs],
            [True, False, False, False, False, False, False, True, True],
        )
        for r in rs:
            self.assertEqual(set(r), {"ok", "metricas", "erro"})

    def test_resumir_uma_linha(self):
        for r in self.d.avaliar([BOM, "def f(x):\n    raise ValueError('a\\nb')\n"], {}):
            texto = self.d.resumir(r)
            self.assertTrue(texto)
            self.assertNotIn("\n", texto)


class TesteMelhor(unittest.TestCase):
    def r(self, ok, tempo=None):
        return {"ok": ok, "metricas": {} if tempo is None else {"tempo_s": tempo}, "erro": None}

    def test_regra_de_novo_campeao(self):
        m = Brinquedo().melhor
        self.assertTrue(m(self.r(True, 0.5), self.r(True, 1.0)))
        self.assertTrue(m(self.r(True, 1.0), self.r(False)))
        self.assertFalse(m(self.r(True, 0.97), self.r(True, 1.0)))  # dentro da margem
        self.assertFalse(m(self.r(False), self.r(True, 1.0)))
        self.assertFalse(m(self.r(False), self.r(False)))


if __name__ == "__main__":
    unittest.main()
