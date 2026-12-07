-- Esquema do núcleo (PostgreSQL): a linhagem de todas as tentativas, de qualquer domínio.
-- Tudo num esquema próprio ("nucleo"); nenhuma tabela existente (memoria_*, embeddings_*, biblioteca_*) é tocada.
BEGIN;
CREATE SCHEMA IF NOT EXISTS nucleo;

-- Rastreio de algoritmos: cada tentativa de qualquer domínio, com os pais e a impressão do código.
CREATE TABLE nucleo.tentativas (
    id          bigserial PRIMARY KEY,
    criado_em   timestamptz NOT NULL DEFAULT now(),
    dominio     text        NOT NULL,                 -- ex.: alg, brinquedo
    problema    text        NOT NULL DEFAULT '',      -- ex.: soma_totiente; '' quando o domínio tem um só
    pais        bigint[]    NOT NULL DEFAULT '{}',    -- ids de nucleo.tentativas
    modelo      text        NOT NULL DEFAULT '',
    ideia       text        NOT NULL DEFAULT '',
    hash_codigo char(64)    NOT NULL CHECK (hash_codigo ~ '^[0-9a-f]{64}$'),
    codigo      text        NOT NULL,
    status      text        NOT NULL CHECK (status IN ('invalido', 'falhou', 'perdeu', 'campeao')),
    metricas    jsonb       NOT NULL DEFAULT '{}',
    maquina     text        NOT NULL DEFAULT ''       -- ex.: maquina-a@0-3; vazio quando não mede tempo
);
CREATE INDEX tentativas_dominio_idx ON nucleo.tentativas (dominio, problema, criado_em);
CREATE INDEX tentativas_hash_idx    ON nucleo.tentativas (hash_codigo);

COMMIT;
