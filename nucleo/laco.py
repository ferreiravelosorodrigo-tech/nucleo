"""Um passo do laço: propor, validar, avaliar em lote, decidir, registrar."""

from typing import Callable

from nucleo.contrato import Dominio
from nucleo.linhagem import Linhagem


def _montar_texto(dominio: Dominio, campeao: dict | None) -> str:
    partes = [dominio.descrever()]
    if campeao:
        partes.append("Campeão atual:\n" + campeao["codigo"])
        if campeao.get("resultado"):
            partes.append(dominio.resumir(campeao["resultado"]))
    return "\n\n".join(partes)


def passo(dominio: Dominio, propor: Callable[[str], list[str]], campeao: dict | None,
          linhagem: Linhagem, *, modelo: str = "", ideia: str = "",
          contexto: dict | None = None) -> dict | None:
    """Devolve o campeão: dict com id, codigo e resultado (ou None se não há).

    O resultado do campeão é o medido neste lote, nas mesmas condições dos
    candidatos.
    """
    candidatos = list(propor(_montar_texto(dominio, campeao)))
    recusas = [dominio.validar(c) for c in candidatos]
    validos = [i for i, motivo in enumerate(recusas) if motivo is None]

    resultados = {}
    atual = None  # resultado do campeão antigo neste lote
    if validos:
        lote = [candidatos[i] for i in validos]
        if campeao:
            lote.insert(0, campeao["codigo"])
        medidos = list(dominio.avaliar(lote, contexto or {}))
        if len(medidos) != len(lote):
            raise ValueError(f"avaliar devolveu {len(medidos)} resultados para {len(lote)} códigos")
        if campeao:
            atual = medidos.pop(0)
        resultados = dict(zip(validos, medidos))

    vencedor = None
    # campeão que falhou neste lote não serve de régua
    a_bater = atual if atual and atual["ok"] else None
    # todos disputam com o mesmo campeão; entre os que o batem, o domínio prefere um
    for i, resultado in resultados.items():
        if resultado["ok"] and (a_bater is None or dominio.melhor(resultado, a_bater)):
            if vencedor is None or dominio.preferir(resultado, resultados[vencedor]):
                vencedor = i

    pais = [campeao["id"]] if campeao and campeao.get("id") else []
    novo = {**campeao, "resultado": atual} if atual else campeao
    for i, codigo in enumerate(candidatos):
        if recusas[i] is not None:
            status, metricas = "invalido", {"erro": recusas[i]}
        else:
            resultado = resultados[i]
            metricas = dict(resultado["metricas"])
            if resultado["erro"]:
                metricas["erro"] = resultado["erro"]
            status = "campeao" if i == vencedor else "perdeu" if resultado["ok"] else "falhou"
        tentativa = linhagem.registrar(
            dominio=type(dominio).__name__, pais=pais, modelo=modelo, ideia=ideia,
            codigo=codigo, status=status, metricas=metricas)
        if i == vencedor:
            novo = {"id": tentativa["id"], "codigo": codigo, "resultado": resultados[i]}
    return novo
