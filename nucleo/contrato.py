"""Contrato que todo domínio cumpre."""

from abc import ABC, abstractmethod


class Dominio(ABC):
    @abstractmethod
    def descrever(self) -> str:
        """Texto que o modelo lê."""

    @abstractmethod
    def validar(self, codigo: str) -> str | None:
        """None se o código pode ser executado; senão, o motivo da recusa."""

    @abstractmethod
    def avaliar(self, codigos: list[str], contexto: dict) -> list[dict]:
        """Avalia em lote. Um dict por código, na ordem: ok, metricas, erro."""

    @abstractmethod
    def resumir(self, resultado: dict) -> str:
        """Uma linha sobre o resultado."""

    @abstractmethod
    def melhor(self, a: dict, b: dict) -> bool:
        """True se o resultado `a` deve tomar o lugar do campeão `b`."""

    def preferir(self, a: dict, b: dict) -> bool:
        """Entre dois que batem o campeão, True se `a` é o escolhido em vez de `b`."""
        return self.melhor(a, b)
