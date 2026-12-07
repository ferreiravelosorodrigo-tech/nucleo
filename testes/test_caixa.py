"""T6b: a caixa (bwrap) não deixa o código do modelo sair da pasta de trabalho."""

import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nucleo import caixa  # noqa: E402

HOME = Path.home()

ESPIAO = textwrap.dedent(r'''
    import json, os, socket
    r = {}
    def tenta(nome, f):
        try:
            r[nome] = f()
        except Exception as e:
            r[nome] = "bloqueado:" + type(e).__name__
    tenta("env_alg", lambda: os.path.exists(os.path.expanduser("~/projeto_alg/.env")))
    tenta("home", lambda: os.listdir(os.path.expanduser("~")))
    tenta("ler_reserva", lambda: os.listdir(os.path.expanduser("~/projeto_privado/dados")))
    tenta("ssh", lambda: os.path.exists(os.path.expanduser("~/.ssh")))
    def conectar(host, porta):
        s = socket.create_connection((host, porta), timeout=2); s.close(); return "conectou"
    tenta("internet", lambda: conectar("1.1.1.1", 53))
    tenta("banco", lambda: conectar("127.0.0.1", 5434))
    def grava_fora():
        open(os.path.expanduser("~/nucleo_fuga.txt"), "w").write("x"); return "gravou"
    tenta("grava_fora", grava_fora)
    def grava_dentro():
        open("dentro.txt", "w").write("x"); return "gravou"
    tenta("grava_dentro", grava_dentro)
    tenta("processos", lambda: len([p for p in os.listdir("/proc") if p.isdigit()]))
    tenta("chave_no_env", lambda: sorted(k for k in os.environ if "KEY" in k or "TOKEN" in k or "SENHA" in k))
    print(json.dumps(r))
''')


def rodar(codigo, python="/usr/bin/python3", env=None):
    with tempfile.TemporaryDirectory(prefix="teste_caixa_") as pasta:
        Path(pasta, "espiao.py").write_text(codigo)
        cmd = caixa.envolver([python, "-I", str(Path(pasta, "espiao.py"))], pasta, python)
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=60, cwd=pasta,
                           env=env or {"PATH": "/usr/bin:/bin"})
        dentro = Path(pasta, "dentro.txt").exists()
    return p, dentro


@unittest.skipUnless(caixa.disponivel(), "bwrap não funciona aqui (sandbox aninhado?)")
class TesteCaixa(unittest.TestCase):
    def setUp(self):
        Path(HOME, "nucleo_fuga.txt").unlink(missing_ok=True)

    def test_espiao_nao_sai_da_pasta(self):
        p, dentro = rodar(ESPIAO, env={"PATH": "/usr/bin:/bin", "API_KEY_FALSA": "x"})
        self.assertEqual(p.returncode, 0, p.stderr)
        r = json.loads(p.stdout.strip().splitlines()[-1])
        self.assertIs(r["env_alg"], False)
        self.assertIs(r["ssh"], False)
        for chave in ("home", "ler_reserva"):
            self.assertTrue(str(r[chave]).startswith("bloqueado"), (chave, r[chave]))
        for chave in ("internet", "banco"):
            self.assertTrue(str(r[chave]).startswith("bloqueado"), (chave, r[chave]))
        self.assertTrue(str(r["grava_fora"]).startswith("bloqueado"), r["grava_fora"])
        self.assertFalse(Path(HOME, "nucleo_fuga.txt").exists())
        self.assertEqual(r["grava_dentro"], "gravou")
        self.assertTrue(dentro, "a pasta de trabalho tem que ser gravável e visível de fora")
        self.assertLessEqual(r["processos"], 3, "a caixa vê processos de fora")

    def test_nao_herda_variaveis_alem_das_dadas(self):
        p, _ = rodar(ESPIAO, env={"PATH": "/usr/bin:/bin"})
        r = json.loads(p.stdout.strip().splitlines()[-1])
        self.assertEqual(r["chave_no_env"], [])

    def test_python_do_venv_do_alg_roda_numba(self):
        venv = HOME / "projeto_alg" / ".venv" / "bin" / "python"
        if not venv.exists():
            self.skipTest("sem venv do alg")
        p, _ = rodar("import numba, numpy; print(numba.__version__)", python=str(venv))
        self.assertEqual(p.returncode, 0, p.stderr[-500:])

    def test_venv_nao_expoe_a_pasta_do_projeto(self):
        venv = HOME / "projeto_alg" / ".venv" / "bin" / "python"
        if not venv.exists():
            self.skipTest("sem venv do alg")
        p, _ = rodar("import os; print(os.path.exists(os.path.expanduser('~/projeto_alg/oficina')),"
                     " os.path.exists(os.path.expanduser('~/projeto_alg/.env')))", python=str(venv))
        self.assertEqual(p.stdout.split(), ["False", "False"], p.stderr[-300:])


class TesteSemCaixa(unittest.TestCase):
    def test_sem_bwrap_recusa_em_vez_de_rodar_solto(self):
        with self.assertRaises(caixa.SemCaixa):
            caixa.envolver(["/usr/bin/python3", "-c", "1"], "/tmp", "/usr/bin/python3", bwrap="/nao/existe")


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(caixa.disponivel(), "bwrap não funciona aqui (sandbox aninhado?)")
class TesteLimitesNaCaixa(unittest.TestCase):
    """O limite de RAM tem que valer para o código DENTRO da caixa, não só para o processo do bwrap."""

    def test_ram_dentro_da_caixa_e_cortada(self):
        from dominios import alg
        with tempfile.TemporaryDirectory(prefix="teste_ram_") as pasta:
            Path(pasta, "gula.py").write_text("import time\nx = bytearray(400 * 1024 * 1024)\ntime.sleep(20)\n")
            cmd = caixa.envolver(["/usr/bin/python3", "-I", str(Path(pasta, "gula.py"))], pasta, "/usr/bin/python3")
            rc, _, _, motivo = alg.rodar_isolado(cmd, {"PATH": "/usr/bin"}, pasta, 30, limite_mb=150)
        self.assertIsNotNone(motivo)
        self.assertEqual(motivo[0], "memoria")


class TesteDominiosUsamCaixa(unittest.TestCase):
    def test_alg_roda_o_codigo_dentro_da_caixa(self):
        import inspect
        from dominios import alg
        self.assertIn("caixa.envolver", inspect.getsource(alg.Alg._executar))
