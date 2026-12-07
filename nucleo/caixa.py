"""T6b (05/12/2026): caixa para o código do modelo (bwrap).

Dentro da caixa: /usr só leitura, o Python escolhido (e o venv dele, só ele) só leitura, a pasta de
trabalho gravável e nada mais da home. Sem rede (nem localhost), sem ver processos de fora, sem as
variáveis do pai (o chamador passa o ambiente mínimo). Sem bwrap funcionando, recusa: nunca roda solto.
"""

import functools
import shutil
import subprocess
import sys
from pathlib import Path

BWRAP = "/usr/local/bin/bwrap"  # cópia com o perfil AppArmor bwrap-claude (userns liberado)


class SemCaixa(RuntimeError):
    """bwrap ausente ou sem permissão: o código do modelo não roda."""


def _raizes_do_python(python: str) -> list[Path]:
    """Pastas que o Python precisa enxergar além de /usr: o venv dele (não a pasta do projeto)."""
    p = Path(python)
    raizes = []
    if p.parent.name == "bin" and (p.parent.parent / "pyvenv.cfg").exists():
        raizes.append(p.parent.parent)                      # ex.: ~/projeto_alg/.venv
    alvo = p.resolve()
    if not str(alvo).startswith("/usr/"):
        raizes.append(alvo.parent.parent)                   # ex.: ~/anaconda3
    return raizes


def envolver(cmd: list[str], pasta: str, python: str, bwrap: str = BWRAP) -> list[str]:
    if not Path(bwrap).exists():
        raise SemCaixa(f"{bwrap} não existe")
    pasta = str(Path(pasta).resolve())
    args = [bwrap, "--unshare-all", "--die-with-parent", "--new-session",
            "--ro-bind", "/usr", "/usr",
            "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
            "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/sbin", "/sbin",
            "--ro-bind-try", "/etc/ld.so.cache", "/etc/ld.so.cache",
            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
            "--hostname", "caixa"]
    for raiz in _raizes_do_python(python):
        args += ["--ro-bind", str(raiz), str(raiz)]
    args += ["--bind", pasta, pasta, "--chdir", pasta, "--"]
    return args + list(cmd)


@functools.lru_cache(maxsize=1)
def disponivel(bwrap: str = BWRAP) -> bool:
    """True se a caixa sobe neste ambiente (no sandbox do executor pode não subir)."""
    if not Path(bwrap).exists() or not shutil.which("true"):
        return False
    try:
        p = subprocess.run(envolver(["/usr/bin/true"], "/tmp", sys.executable, bwrap),
                           capture_output=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return False
    return p.returncode == 0
