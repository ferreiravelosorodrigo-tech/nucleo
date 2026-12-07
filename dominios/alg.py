"""Domínio alg: calcular(n) em numba, resposta exata obrigatória, tempo menor vence.

Portado (copiado e adaptado) do projeto_alg: AST de evolucao_v2.checar_codigo mais o
limite de tabela literal da oficina, harness, casos, tempo limite, limite de RAM,
margem de 5% e teste de alcance. Régua remota (SSH) não faz parte: o tempo medido aqui
é local e informativo.

O candidato roda com `python -I`, o que NÃO isola arquivo nem rede.

Precisa de um Python com numpy e numba: argumento `python`, variável NUCLEO_PYTHON, o
venv do projeto_alg (só executado, com -B) ou o interpretador atual, nesta ordem.
"""

import ast
import json
import math
import os
import random
import secrets
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Callable

from nucleo import caixa

from nucleo.contrato import Dominio

REPETICOES = 7
ALVO_AMOSTRA_MS = 20
TIMEOUT_S = 60
LIMITE_MEMORIA_MB = 2048
MARGEM_MELHORA = 0.05
PAUSA_RESFRIAMENTO_S = 5
LIMITE_CHECAGEM_ALCANCE_S = 3.0
MAX_ELEMENTOS_LITERAIS = 300

IMPORTS_PERMITIDOS = {"numpy", "numba", "math"}
NOMES_PROIBIDOS = {"open", "exec", "eval", "compile", "__import__", "globals", "locals", "vars",
                   "getattr", "setattr", "delattr", "input", "breakpoint", "objmode", "exit", "quit"}
CONSTRUTORES_PERMITIDOS = {"array", "asarray", "int8", "int16", "int32", "int64", "uint8", "uint16",
                           "uint32", "uint64", "float32", "float64", "bool_"}
DECORADORES_NUMBA = {"njit", "jit"}


# ============================== respostas exatas ==============================
def _lucy(n: int, soma: bool) -> int:
    """Lucy_Hedgehog: soma (ou quantidade) dos primos <= n."""
    if n < 2:
        return 0
    r = math.isqrt(n)
    if soma:
        peq = [v * (v + 1) // 2 - 1 for v in range(r + 1)]
        gde = [0] + [(n // i) * (n // i + 1) // 2 - 1 for i in range(1, r + 1)]
    else:
        peq = [v - 1 for v in range(r + 1)]
        gde = [0] + [n // i - 1 for i in range(1, r + 1)]
    peq[0] = 0
    for p in range(2, r + 1):
        if peq[p] == peq[p - 1]:
            continue
        sp, p2, peso = peq[p - 1], p * p, p if soma else 1
        for i in range(1, min(r, n // p2) + 1):
            ip = i * p
            x = gde[ip] if ip <= r else peq[n // ip]
            gde[i] -= peso * (x - sp)
        for v in range(r, p2 - 1, -1):
            peq[v] -= peso * (peq[v // p] - sp)
    return gde[1]


# π(10^k) dos n de alcance: o Lucy em Python puro levaria minutos neles
_PI_CONHECIDO = {10**9: 50_847_534, 10**10: 455_052_511, 10**11: 4_118_054_813,
                 10**12: 37_607_912_018}


@lru_cache(maxsize=4096)
def contar_primos(n: int) -> int:
    return _PI_CONHECIDO[n] if n in _PI_CONHECIDO else _lucy(n, False)


@lru_cache(maxsize=4096)
def soma_primos(n: int) -> int:
    return _lucy(n, True)


@lru_cache(maxsize=4096)
def soma_totiente(n: int) -> int:
    """Φ(n) pela identidade soma(Φ(n//d), d=1..n) = n(n+1)/2."""
    if n < 1:
        return 0
    limite = min(n, max(math.isqrt(n), int(n ** (2.0 / 3.0))))
    phi = list(range(limite + 1))
    for p in range(2, limite + 1):
        if phi[p] == p:
            for m in range(p, limite + 1, p):
                phi[m] -= phi[m] // p
    peq = [0] * (limite + 1)
    for v in range(1, limite + 1):
        peq[v] = peq[v - 1] + phi[v]
    k = n // (limite + 1)
    if k == 0:
        return peq[n]
    grandes = [0] * (k + 1)
    for i in range(k, 0, -1):
        v = n // i
        total = v * (v + 1) // 2
        d = 2
        while d <= v:
            q = v // d
            e = v // q
            total -= (e - d + 1) * (peq[q] if q <= limite else grandes[i * d])
            d = e + 1
        grandes[i] = total
    return grandes[1]


def soma_divisores(n: int) -> int:
    total, d = 0, 1
    while d <= n:
        q = n // d
        e = n // q
        total += q * (d + e) * (e - d + 1) // 2
        d = e + 1
    return total


def fibonacci_mod(n: int) -> int:
    m = 1_000_000_007
    a, b = 0, 1
    for bit in bin(n)[2:]:
        c = a * ((2 * b - a) % m) % m
        d = (a * a + b * b) % m
        a, b = (d, (c + d) % m) if bit == "1" else (c, d)
    return a


# ================================== problemas ==================================
@dataclass(frozen=True)
class Problema:
    n_bench: int
    descricao: str
    cuidados: str
    casos_fixos: tuple
    resposta: Callable[[int], int]
    alcance: tuple


_CASOS_TN = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 15, 16, 24, 25, 48, 49, 97, 100, 120, 121,
             960, 961, 1000, 7919, 9409, 65536, 994_009, 999_983, 1_000_000)
_CASOS_FIB = (0, 1, 2, 3, 4, 5, 10, 20, 50, 90, 91, 92, 93, 100, 1000, 65535, 65536, 999_983,
              1_000_000)
_CUIDADO_PRIMOS = ("Cuidado com índice fora do array, com n = 0, 1, 2, com n primo (o limite é "
                   "inclusivo) e com n quadrado perfeito (a fronteira da raiz).")

PROBLEMAS = {
    "contar_primos": Problema(
        100_000_000,
        "calcular(n) recebe um inteiro 0 <= n <= 100_000_000 e retorna π(n), a QUANTIDADE de "
        "primos p com 2 <= p <= n (n INCLUSIVO). Para n < 2 retorna 0. Exemplo: "
        "calcular(100) = 25.",
        _CUIDADO_PRIMOS, _CASOS_TN, contar_primos, (10**9, 10**10, 10**11, 10**12)),
    "soma_totiente": Problema(
        10_000_000,
        "calcular(n) recebe um inteiro 0 <= n <= 10_000_000 e retorna φ(1) + φ(2) + ... + "
        "φ(n), onde φ(k) (totiente de Euler) é a quantidade de inteiros 1 <= j <= k com "
        "mdc(j, k) = 1 (φ(1) = 1, φ(6) = 2). Para n = 0 retorna 0. Exemplo: calcular(10) = 32.",
        "Cuidado com n = 0 e 1, com n quadrado perfeito, com a fronteira entre a tabela pequena "
        "e os valores grandes (se houver) e com estouro de int64 em produtos intermediários.",
        _CASOS_TN, soma_totiente, (10**8, 10**9)),
    "soma_primos": Problema(
        10_000_000,
        "calcular(n) recebe um inteiro 0 <= n <= 10_000_000 e retorna a soma de todos os primos "
        "p com 2 <= p <= n (n INCLUSIVO). Para n < 2 retorna 0. Exemplo: calcular(10) = 17.",
        _CUIDADO_PRIMOS, _CASOS_TN, soma_primos, (10**8, 10**9)),
    "soma_divisores": Problema(
        10_000_000,
        "calcular(n) recebe um inteiro 0 <= n <= 10_000_000 e retorna σ(1) + σ(2) + ... + σ(n), "
        "onde σ(k) é a soma de todos os divisores positivos de k (σ(6) = 1+2+3+6 = 12). Para "
        "n = 0 retorna 0. Exemplo: calcular(10) = 87.",
        "Cuidado com n = 0 e 1, com n quadrado perfeito (a fronteira da raiz) e com estouro de "
        "int64: na soma de uma PA, multiplique tudo e divida por 2 só no fim (a divisão é exata).",
        _CASOS_TN, soma_divisores, (10**8, 10**9)),
    "fibonacci_mod": Problema(
        100_000_000,
        "calcular(n) recebe um inteiro 0 <= n <= 100_000_000 e retorna F(n) mod 1_000_000_007, "
        "com F(0) = 0, F(1) = 1 e F(k) = F(k-1) + F(k-2). Exemplo: calcular(10) = 55.",
        "Reduza mod 1_000_000_007 depois de CADA produto (o produto de dois restos cabe em "
        "int64, o de três não) e nunca deixe um resto negativo.",
        _CASOS_FIB, fibonacci_mod, (10**9, 10**12, 10**15, 10**18)),
}


def _casos_validacao(p: Problema, rng) -> list[int]:
    n = p.n_bench
    aleatorios = [rng.randrange(1_000, min(1_000_000, n)) for _ in range(4)]
    return list(p.casos_fixos) + aleatorios + [rng.randrange(n // 10, n + 1),
                                               max(2, n - rng.randrange(0, 1000))]


def _casos_medicao(p: Problema, rng) -> list[int]:
    return [max(2, p.n_bench - rng.randrange(0, 1000)) for _ in range(REPETICOES)]


# ============================== validação (AST) ==============================
def _nome(no):
    if isinstance(no, ast.Attribute):
        return no.attr
    if isinstance(no, ast.Name):
        return no.id
    return ""


def _eh_constante(no):
    """Expressão que não executa nada pesado: literais, tipos e np.array(literais)."""
    if isinstance(no, (ast.Constant, ast.Name, ast.Attribute)):
        return True
    if isinstance(no, (ast.Tuple, ast.List, ast.Set)):
        return all(_eh_constante(e) for e in no.elts)
    if isinstance(no, ast.UnaryOp):
        return _eh_constante(no.operand)
    if isinstance(no, ast.BinOp):
        return _eh_constante(no.left) and _eh_constante(no.right)
    if isinstance(no, ast.Call):
        return (_nome(no.func) in CONSTRUTORES_PERMITIDOS
                and all(_eh_constante(a) for a in no.args)
                and all(_eh_constante(k.value) for k in no.keywords))
    return False


def _checar_codigo(codigo):
    try:
        arvore = ast.parse(codigo)
    except SyntaxError as e:
        return f"SyntaxError na linha {e.lineno}: {e.msg}"

    tem_calcular = False
    for no in arvore.body:
        if isinstance(no, (ast.Import, ast.ImportFrom)):
            continue
        if isinstance(no, ast.FunctionDef):
            if no.name == "calcular":
                tem_calcular = True
                if not any(_nome(d.func if isinstance(d, ast.Call) else d) in DECORADORES_NUMBA
                           for d in no.decorator_list):
                    return "a função calcular precisa do decorador @njit"
            padroes = no.args.defaults + [d for d in no.args.kw_defaults if d is not None]
            if not all(_eh_constante(d) for d in padroes):
                return (f"valor padrão de argumento em {no.name}() executa código "
                        "(pré-cálculo é proibido)")
            continue
        if isinstance(no, (ast.Assign, ast.AnnAssign)):
            if no.value is None or _eh_constante(no.value):
                continue
            return (f"linha {no.lineno}: fora das funções só constantes literais "
                    "(nada de pré-calcular no import)")
        if isinstance(no, ast.Expr) and isinstance(no.value, ast.Constant):
            continue  # docstring
        return (f"linha {no.lineno}: comando '{type(no).__name__}' não é permitido "
                "fora das funções")
    if not tem_calcular:
        return "não existe a função calcular(n) no nível do módulo"

    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            modulos = [a.name for a in no.names]
        elif isinstance(no, ast.ImportFrom):
            modulos = [no.module or "."]
        else:
            modulos = []
        for m in modulos:
            if m.split(".")[0] not in IMPORTS_PERMITIDOS:
                return f"import proibido: '{m}' (permitidos: numpy, numba, math)"
        if isinstance(no, ast.Name) and no.id in NOMES_PROIBIDOS:
            return f"uso proibido de '{no.id}'"
        if isinstance(no, ast.Attribute) and (no.attr in NOMES_PROIBIDOS
                                              or no.attr.startswith("__")):
            return f"acesso proibido a '{no.attr}'"
        if isinstance(no, (ast.Global, ast.Nonlocal)):
            return "global/nonlocal não é permitido"

    # regra a mais da oficina: tabela literal enorme é decorar respostas
    for no in ast.walk(arvore):
        if isinstance(no, (ast.List, ast.Tuple, ast.Set, ast.Dict)):
            elementos = len(no.keys) if isinstance(no, ast.Dict) else len(no.elts)
            if elementos > MAX_ELEMENTOS_LITERAIS:
                return (f"linha {no.lineno}: tabela literal com {elementos} elementos (máximo "
                        f"{MAX_ELEMENTOS_LITERAIS}); calcule dentro de calcular()")
    return None


# ============================== execução isolada ==============================
# A resposta sai numa linha com marcador aleatório: um print do candidato não se passa por ela.
HARNESS = r'''
import gc, importlib.util, json, os, re, sys, time, traceback

CAMINHO = os.path.normcase(os.path.abspath(sys.argv[1]))


def resumo_erro(e):
    msg = f"{type(e).__name__}: {e}"
    msg = re.sub(r"\x1b\[[0-9;]*m", "", msg)
    msg = re.sub(r"Failed in \w+ mode pipeline \(step: [^)]*\)\s*", "", msg)
    msg = re.sub(r'File "[^"]*", line (\d+)', r"linha \1", msg)
    quadros = [q for q in traceback.extract_tb(e.__traceback__)
               if os.path.normcase(os.path.abspath(q.filename)) == CAMINHO]
    if quadros:
        q = quadros[-1]
        msg = f"linha {q.lineno}: `{(q.line or '').strip()}` -> {msg}"
    return " ".join(msg.split())[:900]


def onde_falhou(calcular, n):
    py = getattr(calcular, "py_func", None)
    if py is None or n > 2000:
        return ""
    try:
        py(n)
    except Exception as e:
        return " | rodando em Python puro: " + resumo_erro(e)
    return ""


def main():
    caminho_codigo, caminho_casos, marcador = sys.argv[1:4]
    with open(caminho_casos, encoding="utf-8") as f:
        spec_casos = json.load(f)
    casos, alvo_ns = spec_casos["casos"], int(spec_casos["alvo_ms"] * 1e6)

    def responder(**dados):
        sys.stdout.write("\n" + marcador + json.dumps(dados) + "\n")
        sys.stdout.flush()

    try:
        spec = importlib.util.spec_from_file_location("candidato", caminho_codigo)
        modulo = importlib.util.module_from_spec(spec)
        sys.modules["candidato"] = modulo  # sem isto, recursão em @njit não resolve o símbolo
        spec.loader.exec_module(modulo)
        calcular = modulo.calcular
    except (Exception, SystemExit) as e:
        return responder(status="erro_import", erro=resumo_erro(e))

    import numpy as np
    try:
        from numba.core.errors import NumbaError
    except Exception:
        NumbaError = ()

    t0 = time.perf_counter()
    try:
        calcular(10)  # compila o JIT fora da medição
    except (Exception, SystemExit) as e:
        if isinstance(e, NumbaError):
            return responder(status="erro_compilacao", erro="calcular(10) -> " + resumo_erro(e))
        return responder(status="erro_execucao",
                         erro="calcular(10) -> " + resumo_erro(e) + onde_falhou(calcular, 10))
    compilacao_s = time.perf_counter() - t0

    tempos, erradas = [], []
    gc.disable()
    try:
        for n, esperado in casos:
            try:
                chamadas = 0
                t0 = time.perf_counter_ns()
                while True:
                    obtido = calcular(n)
                    chamadas += 1
                    decorrido = time.perf_counter_ns() - t0
                    if decorrido >= alvo_ns:
                        break
                dt = decorrido / chamadas
            except (Exception, SystemExit) as e:
                return responder(status="erro_execucao",
                                 erro=f"calcular({n}) -> " + resumo_erro(e)
                                      + onde_falhou(calcular, n))
            if isinstance(obtido, bool) or not isinstance(obtido, (int, np.integer)):
                return responder(status="resposta_errada",
                                 erro=f"calcular({n}) retornou {type(obtido).__name__} "
                                      f"({obtido!r}); precisa ser inteiro")
            if int(obtido) != esperado:
                erradas.append(f"calcular({n}) retornou {int(obtido)}, o correto é {esperado}")
                if len(erradas) >= 3:
                    break
                continue
            tempos.append(dt / 1e6)
    finally:
        gc.enable()
    if erradas:
        return responder(status="resposta_errada", erro="; ".join(erradas))
    responder(status="ok", compilacao_s=compilacao_s, tempos_ms=tempos)

main()
'''


def _rss_mb(pid: int) -> float:
    """RAM do processo e de todos os descendentes (o código do modelo roda dentro do bwrap)."""
    total, fila, vistos = 0.0, [pid], set()
    while fila:
        atual = fila.pop()
        if atual in vistos:
            continue
        vistos.add(atual)
        try:
            with open(f"/proc/{atual}/statm") as arq:
                total += int(arq.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / (1024 * 1024)
            for tarefa in Path(f"/proc/{atual}/task").iterdir():
                filhos = (tarefa / "children").read_text().split()
                fila.extend(int(f) for f in filhos)
        except (OSError, ValueError):
            continue
    return total


def rodar_isolado(cmd, env, cwd, timeout, limite_mb=None):
    """Executa com timeout e limite de RAM (Linux). Devolve (rc, stdout, stderr, motivo)."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", errors="replace", env=env, cwd=cwd)
    motivo = []
    limite = limite_mb or LIMITE_MEMORIA_MB

    def vigiar():
        try:
            while proc.poll() is None:
                if _rss_mb(proc.pid) > limite:
                    motivo.append(("memoria", f"passou de {limite} MB de RAM"))
                    proc.kill()
                    return
                time.sleep(0.05)
        except (OSError, IndexError, ValueError):
            pass

    threading.Thread(target=vigiar, daemon=True).start()
    try:
        saida, erro = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        saida, erro = proc.communicate()
        motivo.append(("timeout", f"passou de {timeout}s"))
    finally:
        if proc.poll() is None:
            proc.kill()
    return proc.returncode, saida, erro, (motivo[0] if motivo else None)


def _python_padrao() -> str:
    venv = Path.home() / "projeto_alg" / ".venv" / "bin" / "python"
    return os.environ.get("NUCLEO_PYTHON") or (str(venv) if venv.exists() else sys.executable)


def _falha(status: str, erro: str, metricas: dict | None = None) -> dict:
    return {"ok": False, "metricas": {**(metricas or {}), "status": status}, "erro": erro}


# ================================== domínio ==================================
class Alg(Dominio):
    def __init__(self, problema: str = "contar_primos", python: str | None = None):
        PROBLEMAS[problema]  # KeyError se não existe
        self.problema = problema
        self.python = python or _python_padrao()
        self._ambiente_conferido = False

    def descrever(self) -> str:
        """Só o problema: o código do campeão quem acrescenta é o laço."""
        p = PROBLEMAS[self.problema]
        return (f"{p.descricao}\n{p.cuidados}\n"
                "Escreva calcular(n) com @njit (numba), devolvendo sempre um inteiro. Imports "
                "permitidos: numpy, numba, math. A resposta tem de ser exata; entre as exatas, "
                "vence a mais rápida.")

    def validar(self, codigo: str) -> str | None:
        try:
            return _checar_codigo(codigo)
        except (ValueError, RecursionError) as e:
            return f"código não compila: {e}"

    def _conferir_ambiente(self):
        """Sem numpy/numba o defeito é do ambiente, não do candidato."""
        if self._ambiente_conferido:
            return
        try:
            rc = subprocess.run([self.python, "-I", "-B", "-c", "import numpy, numba"],
                                capture_output=True, timeout=TIMEOUT_S).returncode
        except (OSError, subprocess.TimeoutExpired):
            rc = -1
        if rc != 0:
            raise RuntimeError(f"{self.python} não importa numpy e numba; defina NUCLEO_PYTHON")
        self._ambiente_conferido = True

    def _executar(self, pasta, codigo, problema, ns, *, boundscheck, alvo_ms=0, timeout):
        ident = secrets.token_hex(4)
        arq_codigo = Path(pasta, f"cand_{ident}.py")
        arq_casos = Path(pasta, f"casos_{ident}.json")
        arq_codigo.write_text(codigo, encoding="utf-8")
        arq_casos.write_text(json.dumps(
            {"casos": [[n, problema.resposta(n)] for n in ns], "alvo_ms": alvo_ms}),
            encoding="utf-8")
        marcador = "@@" + secrets.token_hex(8) + "@@"
        # ambiente mínimo: nada de chaves ou senhas do processo pai
        env = {k: v for k, v in os.environ.items() if k == "PATH" or k.startswith("NUMBA_")}
        env.pop("NUMBA_BOUNDSCHECK", None)
        env["NUMBA_DISABLE_ERROR_MESSAGE_HIGHLIGHTING"] = "1"
        env["NUMBA_CACHE_DIR"] = str(Path(pasta, "numba_cache"))
        if boundscheck:
            env["NUMBA_BOUNDSCHECK"] = "1"
        cmd = [self.python, "-I", "-B", "-X", "utf8", str(Path(pasta, "harness.py")),
               str(arq_codigo), str(arq_casos), marcador]
        cmd = caixa.envolver(cmd, pasta, self.python)  # T6b: sem rede, sem home, sem .env
        rc, saida, erro, motivo = rodar_isolado(cmd, env, str(pasta), timeout)
        if motivo:
            return {"status": motivo[0], "erro": motivo[1]}
        for linha in reversed(saida.splitlines()):
            if linha.startswith(marcador):
                return json.loads(linha[len(marcador):])
        ultimas = " | ".join(erro.strip().splitlines()[-4:])
        return {"status": "crash",
                "erro": f"o processo morreu (código {rc}) sem responder. {ultimas}"[:600]}

    def avaliar(self, codigos: list[str], contexto: dict) -> list[dict]:
        """Valida todos (resposta exata) e, com medir_tempo, mede os aprovados no mesmo lote.

        contexto: problema, medir_tempo, semente, tempo_limite, pausa_s.
        """
        p = PROBLEMAS[contexto.get("problema") or self.problema]
        rng = random.Random(contexto.get("semente"))
        timeout = contexto.get("tempo_limite", TIMEOUT_S)
        recusas = [self.validar(c) for c in codigos]
        resultados = [None if m is None else _falha("rejeitado", m) for m in recusas]
        if all(resultados):
            return resultados
        self._conferir_ambiente()
        with tempfile.TemporaryDirectory(prefix="nucleo_alg_") as pasta:
            Path(pasta, "harness.py").write_text(HARNESS, encoding="utf-8")
            for i, codigo in enumerate(codigos):
                if resultados[i]:
                    continue
                r = self._executar(pasta, codigo, p, _casos_validacao(p, rng),
                                   boundscheck=True, timeout=timeout)
                if r["status"] == "ok":
                    resultados[i] = {"ok": True, "erro": None, "metricas": {
                        "status": "ok", "compilacao_s": r["compilacao_s"]}}
                else:
                    resultados[i] = _falha(r["status"], r.get("erro", ""))
            if contexto.get("medir_tempo"):
                self._medir(pasta, codigos, resultados, p, rng, timeout,
                            contexto.get("pausa_s", PAUSA_RESFRIAMENTO_S))
        return resultados

    def _medir(self, pasta, codigos, resultados, p, rng, timeout, pausa_s):
        aprovados = [i for i, r in enumerate(resultados) if r["ok"]]
        rng.shuffle(aprovados)  # sem vantagem para quem é medido primeiro
        time.sleep(pausa_s)
        for i in aprovados:
            r = self._executar(pasta, codigos[i], p, _casos_medicao(p, rng), boundscheck=False,
                               alvo_ms=ALVO_AMOSTRA_MS, timeout=timeout)
            if r["status"] != "ok":
                resultados[i] = _falha(r["status"], "na medição: " + r.get("erro", ""))
                continue
            resultados[i]["metricas"]["tempo_ms"] = statistics.median(r["tempos_ms"])
            resultados[i]["metricas"]["tempo_min_ms"] = min(r["tempos_ms"])
        # alcance só depois de medir todo o lote, para não esquentar a CPU no meio
        for i in aprovados:
            if resultados[i]["ok"]:
                self._conferir_alcance(pasta, codigos[i], resultados, i, p, timeout)

    def _conferir_alcance(self, pasta, codigo, resultados, i, p, timeout):
        """Quem erra com n maior que o do treino não pode ser campeão."""
        metricas = resultados[i]["metricas"]
        alvos = [n for n in p.alcance
                 if metricas["tempo_ms"] / 1000 * n / p.n_bench <= LIMITE_CHECAGEM_ALCANCE_S]
        if not alvos:
            return
        r = self._executar(pasta, codigo, p, [alvos[-1]], boundscheck=False, timeout=timeout)
        if r["status"] != "ok":
            resultados[i] = _falha(
                "erro_alcance", f"n = {alvos[-1]}: {r['status']} - {r.get('erro', '')[:140]}",
                metricas)

    def resumir(self, resultado: dict) -> str:
        m = resultado["metricas"]
        if not resultado["ok"]:
            return f"falhou ({m.get('status')}): " + " ".join(str(resultado["erro"]).split())[:300]
        if "tempo_ms" in m:
            return f"ok: resposta exata, {m['tempo_ms']:.4f} ms (medida local, informativa)"
        return "ok: resposta exata (tempo não medido)"

    def melhor(self, a: dict, b: dict) -> bool:
        if not a["ok"]:
            return False
        if not b["ok"]:
            return True
        ta, tb = a["metricas"].get("tempo_ms"), b["metricas"].get("tempo_ms")
        if ta is None or tb is None:
            return False
        return ta < tb * (1 - MARGEM_MELHORA)

    def preferir(self, a: dict, b: dict) -> bool:
        """Entre os que já bateram o campeão vence o mais rápido, sem margem."""
        ta, tb = a["metricas"].get("tempo_ms"), b["metricas"].get("tempo_ms")
        return ta is not None and tb is not None and ta < tb
