"""Domínio alg. NÃO compara com o verificador original (ver relatório do T4a)."""

import math
import os
import tempfile
import unittest
from pathlib import Path

from dominios import alg
from nucleo.laco import passo
from nucleo.linhagem import Linhagem
from nucleo.trava import laco_ocupado

OFICINA = Path.home() / "projeto_alg" / "oficina"  # só leitura

FIB = """\
from numba import njit


@njit
def calcular(n):
    a = 0
    b = 1
    for _ in range(n):
        a, b = b, (a + b) % 1000000007
    return a
"""

FIB_LOG = """\
from numba import njit


@njit
def calcular(n):
    a = 0
    b = 1
    bit = 62
    while bit >= 0:
        c = a * ((2 * b - a + 1000000007) % 1000000007) % 1000000007
        d = (a * a % 1000000007 + b * b % 1000000007) % 1000000007
        if (n >> bit) & 1:
            a, b = d, (c + d) % 1000000007
        else:
            a, b = c, d
        bit -= 1
    return a
"""


def res(ok=True, tempo=None):
    metricas = {"status": "ok" if ok else "resposta_errada"}
    if tempo is not None:
        metricas["tempo_ms"] = tempo
    return {"ok": ok, "metricas": metricas, "erro": None if ok else "errou"}


def primos_ate(n):
    return [k for k in range(2, n + 1) if all(k % d for d in range(2, math.isqrt(k) + 1))]


class TesteRespostasExatas(unittest.TestCase):
    def test_contra_forca_bruta(self):
        fib = [0, 1]
        for _ in range(300):
            fib.append(fib[-1] + fib[-2])
        for n in list(range(60)) + [120, 121, 300]:
            primos = primos_ate(n)
            esperado = {
                "contar_primos": len(primos),
                "soma_primos": sum(primos),
                "soma_divisores": sum(d * (n // d) for d in range(1, n + 1)),
                "soma_totiente": sum(1 for k in range(1, n + 1) for j in range(1, k + 1)
                                     if math.gcd(j, k) == 1),
                "fibonacci_mod": fib[n] % 1_000_000_007,
            }
            for nome, valor in esperado.items():
                self.assertEqual(alg.PROBLEMAS[nome].resposta(n), valor, (nome, n))

    def test_valores_conhecidos_grandes(self):
        p = alg.PROBLEMAS
        self.assertEqual(p["contar_primos"].resposta(10**8), 5_761_455)
        self.assertEqual(p["contar_primos"].resposta(10**12), 37_607_912_018)
        self.assertEqual(p["soma_primos"].resposta(2_000_000), 142_913_828_922)
        self.assertEqual(p["soma_totiente"].resposta(10**6), 303_963_552_392)


class TesteValidarDescreverMelhor(unittest.TestCase):
    def setUp(self):
        self.d = alg.Alg("fibonacci_mod")

    def test_aceita(self):
        self.assertIsNone(self.d.validar(FIB))

    def test_recusa(self):
        casos = {
            "def calcular(n):\n    return 0\n": "@njit",
            "import os\n" + FIB: "import proibido",
            FIB + "\nprint(1)\n": "fora das funções",
            FIB.replace("a = 0", "a = open('x')"): "uso proibido",
            "T = (" + "1," * 301 + ")\n" + FIB: "tabela literal",
            "def (": "SyntaxError",
            "x = 1\0": "",
        }
        for codigo, trecho in casos.items():
            motivo = self.d.validar(codigo)
            self.assertIsNotNone(motivo, codigo[:40])
            self.assertIn(trecho, motivo)

    def test_descrever_sem_caminho_da_maquina(self):
        for nome in alg.PROBLEMAS:
            texto = alg.Alg(nome).descrever()
            self.assertIn("calcular(n)", texto)
            self.assertNotIn(str(Path.home()), texto)

    def test_problema_desconhecido(self):
        with self.assertRaises(KeyError):
            alg.Alg("nao_existe")

    def test_melhor(self):
        m = self.d.melhor
        self.assertTrue(m(res(tempo=9.4), res(tempo=10.0)))
        self.assertFalse(m(res(tempo=9.6), res(tempo=10.0)))   # margem de 5%
        self.assertFalse(m(res(ok=False, tempo=1.0), res(tempo=10.0)))
        self.assertTrue(m(res(tempo=10.0), res(ok=False)))
        self.assertFalse(m(res(), res(tempo=10.0)))            # sem tempo não troca

    def test_recusado_nao_executa(self):
        r = self.d.avaliar(["import os\n" + FIB], {})[0]
        self.assertEqual((r["ok"], r["metricas"]["status"]), (False, "rejeitado"))

    def test_interpretador_sem_numba_e_erro_do_ambiente(self):
        d = alg.Alg("fibonacci_mod", python="/bin/false")
        with self.assertRaises(RuntimeError):
            d.avaliar([FIB], {})


class TesteEscolhaDoCampeao(unittest.TestCase):
    """Entre os que batem o campeão pela margem, vence o mais rápido (como no alg)."""

    def escolher(self, tempos, campeao_ms):
        d = alg.Alg("fibonacci_mod")
        d.validar = lambda codigo: None
        d.avaliar = lambda codigos, contexto: [res(tempo=float(c)) for c in codigos]
        campeao = None if campeao_ms is None else {"id": "pai", "codigo": campeao_ms,
                                                   "resultado": None}
        with tempfile.TemporaryDirectory() as tmp:
            linhagem = Linhagem(os.path.join(tmp, "t.jsonl"))
            return passo(d, lambda texto: tempos, campeao, linhagem)["codigo"]

    def test_vence_o_mais_rapido_e_nao_o_primeiro(self):
        self.assertEqual(self.escolher(["9.0", "8.9"], "10"), "8.9")
        self.assertEqual(self.escolher(["8.9", "9.0"], "10"), "8.9")

    def test_sem_campeao_vence_o_mais_rapido(self):
        self.assertEqual(self.escolher(["9.0", "8.9"], None), "8.9")

    def test_quem_nao_bate_a_margem_nao_leva(self):
        self.assertEqual(self.escolher(["9.6", "9.7"], "10"), "10")


@unittest.skipIf(laco_ocupado(), "há um laço medindo nesta CPU (trava viva)")
class TesteAvaliar(unittest.TestCase):
    def setUp(self):
        self.d = alg.Alg("fibonacci_mod")

    def test_certo_errado_e_ordem_do_lote(self):
        errado = FIB.replace("return a", "return a + 1")
        r = self.d.avaliar([errado, FIB_LOG], {"semente": 1})
        self.assertEqual([x["ok"] for x in r], [False, True])
        self.assertEqual(r[0]["metricas"]["status"], "resposta_errada")
        self.assertNotIn("tempo_ms", r[1]["metricas"])

    def test_mede_tempo_e_confere_alcance(self):
        # acerta no treino (n <= 1e8) e erra além dele
        so_treino = FIB_LOG.replace("    return a\n",
                                    "    if n > 100000000:\n        return 0\n    return a\n")
        r = self.d.avaliar([FIB_LOG, so_treino],
                           {"medir_tempo": True, "pausa_s": 0, "semente": 1})
        self.assertTrue(r[0]["ok"], r[0])
        self.assertGreater(r[0]["metricas"]["tempo_ms"], 0)
        self.assertEqual((r[1]["ok"], r[1]["metricas"]["status"]), (False, "erro_alcance"))

    def test_contexto_escolhe_o_problema(self):
        r = alg.Alg("soma_primos").avaliar([FIB_LOG], {"problema": "fibonacci_mod"})
        self.assertTrue(r[0]["ok"], r[0])

    def test_tempo_limite(self):
        preso = FIB.replace("    return a", "    while True:\n        a += 1\n    return a")
        r = self.d.avaliar([preso], {"tempo_limite": 5})[0]
        self.assertEqual((r["ok"], r["metricas"]["status"]), (False, "timeout"))


@unittest.skipIf(laco_ocupado(), "há um laço medindo nesta CPU (trava viva)")
@unittest.skipUnless(OFICINA.is_dir(), "sem ~/projeto_alg")
class TesteCampeoes(unittest.TestCase):
    def test_os_cinco_campeoes_passam(self):
        for nome in alg.PROBLEMAS:
            with self.subTest(nome):
                codigo = (OFICINA / nome / "melhor.py").read_text(encoding="utf-8")
                d = alg.Alg(nome)
                self.assertIsNone(d.validar(codigo))
                r = d.avaliar([codigo], {"semente": 1})[0]
                self.assertTrue(r["ok"], r)


if __name__ == "__main__":
    unittest.main()
