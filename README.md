# nucleo

Um laço único para **evoluir código com modelos de linguagem**, com verificação determinística e o código do modelo rodando isolado.

O modelo propõe código em texto. O núcleo valida (AST), executa numa caixa sem rede e sem acesso à home, e um verificador exato decide se o candidato é inválido, falhou, perdeu ou virou campeão. Cada tentativa fica gravada com os pais, o hash do código e as métricas (linhagem). Volta ao modelo só um resumo curto.

Nasceu para juntar num só lugar laços que eu já rodava separados (otimização de algoritmos em Python/Numba medida em outra máquina, com um "vigia" contra ganho falso). Foi construído em etapas, com testes antes de cada uma.

## Peças

| Arquivo | O que faz |
|---|---|
| `nucleo/contrato.py` | O que um domínio precisa oferecer: `descrever`, `validar`, `avaliar`, `resumir`, `melhor` |
| `nucleo/laco.py` | Um passo do laço: propor, validar, avaliar em lote, decidir, registrar |
| `nucleo/linhagem.py` | Registro de cada tentativa (pais, hash, status, métricas) |
| `nucleo/caixa.py` | Caixa `bwrap` para o código do modelo: `/usr` e o Python só leitura, só a pasta de trabalho gravável, sem rede (nem localhost), sem ver processos e sem as variáveis do processo pai. Sem `bwrap`, recusa: nunca roda solto |
| `nucleo/trava.py` | Não deixa o núcleo rodar junto com outros laços que estão medindo tempo na mesma CPU (pastas em `NUCLEO_TRAVAS`) |
| `dominios/brinquedo.py` | Domínio de teste: o código define `f(x)` que deve valer `x*x` |
| `dominios/alg.py` | Domínio real: `calcular(n)` em Numba, resposta exata obrigatória, o mais rápido vence (margem de 5%), com limite de tempo e de RAM dentro da caixa |
| `sql/001_nucleo.sql` | Esquema PostgreSQL da linhagem (`nucleo.tentativas`) |

## Segurança do código gerado

Checagem por AST e `python -I` **não** isolam arquivo nem rede, então o código do modelo só roda dentro da caixa. Os testes de `testes/test_caixa.py` rodam um "espião" lá dentro que tenta ler a home e as chaves SSH, abrir a internet e o banco local, gravar fora da pasta e listar processos; o teste só passa se tudo isso for bloqueado. Também confere que o limite de RAM vale para o código dentro da caixa.

## Rodar os testes

Só biblioteca padrão do Python (3.11+). O domínio `alg` precisa de `numpy` e `numba` (variável `NUCLEO_PYTHON` aponta o interpretador). Os testes da caixa precisam do `bwrap` funcionando; sem ele, são pulados.

```bash
python3 -m unittest discover -s testes -v
```

## Estado

Em desenvolvimento (dezembro de 2026). O laço completo ainda não substituiu os laços originais; o tempo medido aqui é local e informativo.

## Licença

MIT.
