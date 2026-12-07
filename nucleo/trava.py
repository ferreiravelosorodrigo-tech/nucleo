"""Consulta a exclusão do revezador (rodar_ate.py). O núcleo não cria trava nos projetos."""

import os
import time
from pathlib import Path


def pastas_vigiadas(ambiente=None) -> list:
    """Pastas onde procurar `*.trava`: NUCLEO_TRAVAS (separadas por ':') ou ~/projeto_alg."""
    valor = (os.environ if ambiente is None else ambiente).get("NUCLEO_TRAVAS", "")
    return [Path(p).expanduser() for p in valor.split(":") if p] or [Path.home() / "projeto_alg"]


VALIDADE_S = 180  # o dono pulsa a cada 60 s; sem pulso por 3 min a trava venceu


def laco_ocupado(pastas=None) -> bool:
    """True se há `*.trava` com pulso recente em alguma pasta (mesma regra do rodar_ate.py)."""
    for pasta in pastas_vigiadas() if pastas is None else pastas:
        try:
            for arq in Path(pasta).glob("*.trava"):
                if time.time() - arq.stat().st_mtime < VALIDADE_S:
                    return True
        except OSError:
            pass
    return False
