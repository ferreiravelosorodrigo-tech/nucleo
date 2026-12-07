"""Registro das tentativas em JSONL (o Postgres entra no T3)."""

import ast
import hashlib
import json
import os
import uuid
from datetime import datetime, timezone


def hash_codigo(codigo: str) -> str:
    """sha256 do código normalizado: espaços e comentários não contam."""
    try:
        normal = ast.dump(ast.parse(codigo))
    except (SyntaxError, ValueError, RecursionError):
        # Sem árvore, só dá para ignorar linhas vazias e espaços no fim.
        normal = "\n".join(l.rstrip() for l in codigo.splitlines() if l.strip())
    return hashlib.sha256(normal.encode("utf-8", "surrogatepass")).hexdigest()


class Linhagem:
    def __init__(self, caminho: str):
        self.caminho = caminho

    def registrar(self, *, dominio: str, pais: list, modelo: str, ideia: str,
                  codigo: str, status: str, metricas: dict) -> dict:
        tentativa = {
            "id": uuid.uuid4().hex,
            "dominio": dominio,
            "pais": list(pais),
            "modelo": modelo,
            "ideia": ideia,
            "hash": hash_codigo(codigo),
            "status": status,
            "metricas": metricas,
            "data": datetime.now(timezone.utc).isoformat(),
        }
        pasta = os.path.dirname(self.caminho)
        if pasta:
            os.makedirs(pasta, exist_ok=True)
        with open(self.caminho, "a", encoding="utf-8") as arq:
            arq.write(json.dumps(tentativa) + "\n")
        return tentativa

    def ler(self) -> list[dict]:
        if not os.path.exists(self.caminho):
            return []
        with open(self.caminho, encoding="utf-8") as arq:
            return [json.loads(linha) for linha in arq if linha.strip()]
