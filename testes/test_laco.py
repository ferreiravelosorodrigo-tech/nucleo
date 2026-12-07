import os
import tempfile
import unittest

from nucleo.contrato import Dominio
from nucleo.laco import passo
from nucleo.linhagem import Linhagem, hash_codigo


class Falso(Dominio):
    """Código é um número; maior é melhor; "ruim" é inválido e negativo falha."""

    def __init__(self):
        self.lotes = []

    def descrever(self):
        return "DESCRICAO"

    def validar(self, codigo):
        return "proibido" if codigo == "ruim" else None

    def avaliar(self, codigos, contexto):
        self.lotes.append((list(codigos), contexto))
        return [{"ok": int(c) >= 0, "metricas": {"v": int(c)},
                 "erro": None if int(c) >= 0 else "negativo"} for c in codigos]

    def resumir(self, resultado):
        return "RESUMO %s" % resultado["metricas"]["v"]

    def melhor(self, a, b):
        return a["ok"] and a["metricas"]["v"] > b["metricas"].get("v", -10)


class TesteLaco(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.l = Linhagem(os.path.join(tmp.name, "t.jsonl"))
        self.d = Falso()
        self.campeao = {"id": "pai", "codigo": "5", "resultado": None}

    def rodar(self, propostas, campeao):
        return passo(self.d, lambda texto: propostas, campeao, self.l,
                     modelo="falso", ideia="ideia", contexto={"k": 1})

    def status(self):
        return [t["status"] for t in self.l.ler()]

    def test_troca_pelo_melhor_do_lote_e_registra_tudo(self):
        novo = self.rodar(["7", "9", "3", "-1", "ruim"], self.campeao)
        self.assertEqual(novo["codigo"], "9")
        self.assertEqual(self.d.lotes, [(["5", "7", "9", "3", "-1"], {"k": 1})])
        regs = self.l.ler()
        self.assertEqual(self.status(), ["perdeu", "campeao", "perdeu", "falhou", "invalido"])
        self.assertEqual([r["hash"] for r in regs],
                         [hash_codigo(c) for c in ["7", "9", "3", "-1", "ruim"]])
        for r in regs:
            self.assertEqual((r["pais"], r["dominio"], r["modelo"], r["ideia"]),
                             (["pai"], "Falso", "falso", "ideia"))
        self.assertEqual(novo["id"], regs[1]["id"])
        self.assertEqual(regs[3]["metricas"], {"v": -1, "erro": "negativo"})
        self.assertEqual(regs[4]["metricas"], {"erro": "proibido"})

    def test_mantem_campeao_quando_melhor_nao_manda(self):
        novo = self.rodar(["5", "4"], self.campeao)
        self.assertEqual((novo["id"], novo["codigo"]), ("pai", "5"))
        self.assertEqual(novo["resultado"]["metricas"], {"v": 5})
        self.assertEqual(self.status(), ["perdeu", "perdeu"])

    def test_quem_decide_e_o_dominio(self):
        self.d.melhor = lambda a, b: False
        self.assertEqual(self.rodar(["100"], self.campeao)["codigo"], "5")

    def test_sem_campeao_o_primeiro_ok_vira_campeao(self):
        novo = self.rodar(["-1", "2", "1"], None)
        self.assertEqual(novo["codigo"], "2")
        self.assertEqual(self.status(), ["falhou", "campeao", "perdeu"])
        self.assertEqual(self.l.ler()[0]["pais"], [])

    def test_nada_valido_nao_avalia(self):
        self.assertIs(self.rodar(["ruim"], self.campeao), self.campeao)
        self.assertIs(self.rodar([], self.campeao), self.campeao)
        self.assertEqual(self.d.lotes, [])
        self.assertEqual(self.status(), ["invalido"])

    def test_campeao_que_falha_no_lote_nao_barra_candidato_bom(self):
        self.d.melhor = lambda a, b: False  # nenhuma comparação com o campeão quebrado
        novo = self.rodar(["7"], {"id": "pai", "codigo": "-3", "resultado": None})
        self.assertEqual(novo["codigo"], "7")
        self.assertEqual(self.status(), ["campeao"])

    def test_texto_para_o_modelo(self):
        textos = []
        campeao = {"id": "pai", "codigo": "5",
                   "resultado": {"ok": True, "metricas": {"v": 5}, "erro": None}}

        def propor(texto):
            textos.append(texto)
            return []

        passo(self.d, propor, campeao, self.l)
        for trecho in ("DESCRICAO", "5", "RESUMO 5"):
            self.assertIn(trecho, textos[0])

    def test_lote_com_tamanho_errado_e_erro(self):
        self.d.avaliar = lambda codigos, contexto: []
        with self.assertRaises(ValueError):
            self.rodar(["7"], self.campeao)


if __name__ == "__main__":
    unittest.main()
