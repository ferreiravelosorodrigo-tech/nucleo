"""Domínio de teste: o código define f(x), que deve valer x*x.

A checagem por AST e o `python3 -I` não são um sandbox: não isolam arquivo nem
rede. Servem para o brinquedo, não para código hostil.
"""

import ast
import json
import secrets
import subprocess
import sys

from nucleo.contrato import Dominio

VALORES = [-7, -1, 0, 1, 2, 3, 10, 1234]
TEMPO_LIMITE = 5.0  # segundos por código; contexto["tempo_limite"] muda
MARGEM = 0.05       # ganho mínimo de tempo para trocar o campeão

# getattr e companhia entram porque contornariam a proibição de atributos "__".
PROIBIDOS = {"open", "exec", "eval", "__import__", "os", "sys", "subprocess",
             "compile", "getattr", "setattr", "delattr", "globals", "locals",
             "vars", "input", "breakpoint"}
# Atributos de quadro, gerador e traceback dão acesso aos builtins sem usar "__".
PREFIXOS_INTERNOS = ("gi_", "f_", "cr_", "ag_", "tb_", "co_")

# Roda no filho. Ele só devolve os valores; quem confere é o pai.
_HARNESS = r"""
import json, sys, time
pedido = json.load(sys.stdin)
try:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
except (ImportError, ValueError, OSError):
    pass

class Nulo:
    def write(self, texto):
        return len(texto)
    def flush(self):
        pass

saida, sys.stdout = sys.stdout, Nulo()
try:
    espaco = {"__name__": "candidato"}
    exec(compile(pedido["codigo"], "<candidato>", "exec"), espaco)
    f = espaco["f"]
    valores = [f(x) for x in pedido["valores"]]
    tempos = []
    for _ in range(5):
        inicio = time.perf_counter()
        for _ in range(200):
            for x in pedido["valores"]:
                f(x)
        tempos.append(time.perf_counter() - inicio)
    resposta = json.dumps({"valores": valores, "tempo_s": min(tempos)})
except BaseException as e:
    resposta = json.dumps({"erro": type(e).__name__ + ": " + str(e)[:200]})
saida.write("\n" + pedido["marcador"] + resposta + "\n")
"""


def _falha(erro: str, metricas: dict | None = None) -> dict:
    return {"ok": False, "metricas": metricas or {}, "erro": " ".join(erro.split())}


class Brinquedo(Dominio):
    def descrever(self) -> str:
        return ("Escreva em Python uma função f(x) que devolva x*x para inteiros, "
                "o mais rápido possível. Só o módulo math pode ser importado.")

    def validar(self, codigo: str) -> str | None:
        try:
            arvore = ast.parse(codigo)
        except (SyntaxError, ValueError, RecursionError) as e:
            return f"código não compila: {e}"
        for no in ast.walk(arvore):
            if isinstance(no, ast.Import):
                for alias in no.names:
                    if alias.name != "math":
                        return f"import proibido: {alias.name}"
            elif isinstance(no, ast.ImportFrom):
                if no.module != "math" or no.level:
                    return f"import proibido: {'.' * no.level}{no.module or ''}"
                for alias in no.names:
                    if "__" in alias.name:
                        return f"import proibido: {alias.name}"
            elif isinstance(no, ast.Name):
                if no.id in PROIBIDOS or no.id.startswith("__"):
                    return f"nome proibido: {no.id}"
            elif isinstance(no, (ast.Attribute, ast.MatchClass)):
                nomes = [no.attr] if isinstance(no, ast.Attribute) else no.kwd_attrs
                for nome in nomes:
                    if "__" in nome or nome.startswith(PREFIXOS_INTERNOS):
                        return f"atributo proibido: {nome}"
        if not any(isinstance(no, ast.FunctionDef) and no.name == "f" for no in arvore.body):
            return "o código precisa definir f(x)"
        return None

    def avaliar(self, codigos: list[str], contexto: dict) -> list[dict]:
        limite = contexto.get("tempo_limite", TEMPO_LIMITE)
        return [self._avaliar_um(codigo, limite) for codigo in codigos]

    def _avaliar_um(self, codigo: str, limite: float) -> dict:
        motivo = self.validar(codigo)
        if motivo:
            return _falha(motivo)
        marcador = secrets.token_hex(16)
        pedido = json.dumps({"codigo": codigo, "valores": VALORES, "marcador": marcador})
        try:
            processo = subprocess.run(
                [sys.executable, "-I", "-c", _HARNESS], input=pedido, capture_output=True,
                text=True, errors="replace", timeout=limite, env={})
        except subprocess.TimeoutExpired:
            return _falha(f"tempo limite de {limite}s estourado")
        _, achou, resto = processo.stdout.rpartition(marcador)
        if not achou:
            return _falha(f"processo terminou sem resposta (código {processo.returncode})")
        resposta = json.loads(resto)
        if "erro" in resposta:
            return _falha(resposta["erro"])
        total = len(VALORES)
        errados = [(x, y) for x, y in zip(VALORES, resposta["valores"])
                   if type(y) not in (int, float) or y != x * x]
        metricas = {"corretos": total - len(errados), "total": total,
                    "tempo_s": resposta["tempo_s"]}
        if errados:
            x, y = errados[0]
            return _falha(f"f({x}) deu {y!r:.80}, esperado {x * x}", metricas)
        return {"ok": True, "metricas": metricas, "erro": None}

    def resumir(self, resultado: dict) -> str:
        if not resultado["ok"]:
            return "falhou: " + " ".join(str(resultado["erro"]).split())
        m = resultado["metricas"]
        return f"ok: {m.get('corretos')}/{m.get('total')} certos, {m['tempo_s'] * 1000:.3f} ms"

    def melhor(self, a: dict, b: dict) -> bool:
        if not a["ok"]:
            return False
        if not b["ok"]:
            return True
        return a["metricas"]["tempo_s"] < b["metricas"]["tempo_s"] * (1 - MARGEM)
