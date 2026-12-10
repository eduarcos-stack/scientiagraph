-- =============================================================================
-- SCIENTIAGRAPH — MODELO RELACIONAL FÍSICO (PostgreSQL 17 / Supabase)
-- Versão: 1.1 (Dual Backend SQLite + PostgreSQL — 29 tabelas + RLS)
-- Referência conceitual: Bloco II + Especificação ScientiaGraph (§3–§11).
-- =============================================================================

-- GRUPO A — GOVERNANÇA, HISTÓRICO DE EXECUÇÃO E DIVERGÊNCIAS METODOLÓGICAS

CREATE TABLE IF NOT EXISTS public.execucao_pipeline (
    run_id              TEXT PRIMARY KEY,
    started_at          TEXT NOT NULL,
    finished_at         TEXT,
    stage               TEXT NOT NULL CHECK (stage IN (
                            'scan', 'compatibility', 'bronze_ingest',
                            'silver_load', 'validate', 'deduplicate',
                            'normalize', 'disambiguate', 'semantic',
                            'gold_build', 'export', 'full_sprint1'
                        )),
    status              TEXT NOT NULL CHECK (status IN ('running', 'completed', 'failed', 'aborted')),
    source_folder       TEXT,
    config_hash         TEXT NOT NULL,
    code_version        TEXT NOT NULL,
    summary_json        TEXT,
    notes               TEXT
);

CREATE TABLE IF NOT EXISTS public.divergencia_metodologica (
    div_id                  TEXT PRIMARY KEY,
    categoria               TEXT NOT NULL CHECK (categoria IN ('metodologica', 'estrutural')),
    codigo                  TEXT NOT NULL UNIQUE,
    titulo                  TEXT NOT NULL,
    descricao               TEXT NOT NULL,
    fontes_conflitantes     TEXT NOT NULL,
    status                  TEXT NOT NULL DEFAULT 'aberta' CHECK (status IN (
                                'aberta', 'configuravel_em_sistema', 'decidida_pesquisador'
                            )),
    decisao_pesquisador     TEXT,
    decidido_por            TEXT,
    decidido_em             TEXT,
    created_at              TEXT NOT NULL
);

-- GRUPO B — CAMADA BRONZE (FONTES ORIGINAIS IMUTÁVEIS, INVENTÁRIO E SHA-256)

CREATE TABLE IF NOT EXISTS public.bronze_arquivo (
    arquivo_id              TEXT PRIMARY KEY,
    run_id                  TEXT NOT NULL REFERENCES public.execucao_pipeline(run_id),
    caminho_relativo        TEXT NOT NULL,
    caminho_absoluto        TEXT NOT NULL,
    nome_arquivo            TEXT NOT NULL,
    extensao                TEXT NOT NULL,
    tamanho_bytes           BIGINT NOT NULL CHECK (tamanho_bytes >= 0),
    sha256                  TEXT NOT NULL,
    parent_zip_arquivo_id   TEXT REFERENCES public.bronze_arquivo(arquivo_id),
    caminho_no_zip          TEXT,
    papel_detectado         TEXT NOT NULL CHECK (papel_detectado IN (
                                'planilha_principal', 'pacote_zip', 'entrada_pre_auditoria',
                                'csv_tabela', 'csv_consolidado', 'controle_auditoria',
                                'config_json', 'dado_bruto', 'outro'
                            )),
    periodico_inferido      TEXT,
    eh_duplicata_conteudo   INTEGER NOT NULL DEFAULT 0 CHECK (eh_duplicata_conteudo IN (0, 1)),
    canonical_arquivo_id    TEXT REFERENCES public.bronze_arquivo(arquivo_id),
    ingested_at             TEXT NOT NULL,
    UNIQUE (caminho_absoluto, caminho_no_zip)
);

CREATE INDEX IF NOT EXISTS idx_bronze_arquivo_sha256 ON public.bronze_arquivo(sha256);
CREATE INDEX IF NOT EXISTS idx_bronze_arquivo_papel ON public.bronze_arquivo(papel_detectado);
CREATE INDEX IF NOT EXISTS idx_bronze_arquivo_periodico ON public.bronze_arquivo(periodico_inferido);
CREATE INDEX IF NOT EXISTS idx_bronze_arquivo_run_id ON public.bronze_arquivo(run_id);

CREATE TABLE IF NOT EXISTS public.bronze_esquema_aba (
    esquema_id                          TEXT PRIMARY KEY,
    arquivo_id                          TEXT NOT NULL REFERENCES public.bronze_arquivo(arquivo_id),
    aba_ou_tabela                       TEXT NOT NULL,
    papel_aba                           TEXT,
    n_linhas                            INTEGER NOT NULL CHECK (n_linhas >= 0),
    n_colunas                           INTEGER NOT NULL CHECK (n_colunas >= 0),
    colunas_json                        TEXT NOT NULL,
    mapeamento_json                     TEXT NOT NULL,
    colunas_nao_mapeadas_json           TEXT NOT NULL,
    colunas_obrigatorias_faltantes_json TEXT NOT NULL,
    status_compatibilidade              TEXT NOT NULL CHECK (status_compatibilidade IN (
                                            'compativel', 'compativel_com_aliases',
                                            'incompativel', 'informativa'
                                        )),
    observacoes                         TEXT,
    inspected_at                        TEXT NOT NULL,
    UNIQUE (arquivo_id, aba_ou_tabela)
);

CREATE TABLE IF NOT EXISTS public.bronze_registro_bruto (
    bruto_id        TEXT PRIMARY KEY,
    arquivo_id      TEXT NOT NULL REFERENCES public.bronze_arquivo(arquivo_id),
    aba_ou_tabela   TEXT NOT NULL,
    numero_linha    INTEGER NOT NULL CHECK (numero_linha >= 1),
    chave_origem    TEXT,
    payload_json    TEXT NOT NULL,
    row_sha256      TEXT NOT NULL,
    ingested_at     TEXT NOT NULL,
    UNIQUE (arquivo_id, aba_ou_tabela, numero_linha)
);

CREATE INDEX IF NOT EXISTS idx_bronze_bruto_arquivo_aba ON public.bronze_registro_bruto(arquivo_id, aba_ou_tabela);
CREATE INDEX IF NOT EXISTS idx_bronze_bruto_chave ON public.bronze_registro_bruto(chave_origem);

-- GRUPO C — CAMADA SILVER: AUTORIDADES E ENTIDADES CONCEITUAIS (BLOCO II)

CREATE TABLE IF NOT EXISTS public.instituicao (
    ins_id              TEXT PRIMARY KEY,
    nome_canonico       TEXT NOT NULL,
    sigla               TEXT,
    variantes_json      TEXT NOT NULL DEFAULT '[]',
    pais                TEXT,
    uf                  TEXT,
    ror_id              TEXT,
    openalex_id         TEXT,
    categoria_admin     TEXT CHECK (categoria_admin IS NULL OR categoria_admin IN (
                            'federal', 'estadual', 'privada', 'internacional', 'outra'
                        )),
    status_curadoria    TEXT NOT NULL DEFAULT 'pendente' CHECK (status_curadoria IN (
                            'pendente', 'em_revisao', 'aprovado', 'mesclado', 'inativo'
                        )),
    revisado_por        TEXT,
    revisado_em         TEXT,
    ativo               INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_instituicao_ror ON public.instituicao(ror_id);
CREATE INDEX IF NOT EXISTS idx_instituicao_sigla ON public.instituicao(sigla);

CREATE TABLE IF NOT EXISTS public.periodico (
    per_id                          TEXT PRIMARY KEY,
    sigla                           TEXT NOT NULL UNIQUE,
    prefixo_id                      TEXT NOT NULL,
    titulo                          TEXT NOT NULL,
    issn_impresso                   TEXT,
    issn_eletronico                 TEXT,
    id_brapci                       TEXT,
    ins_editora_id                  TEXT REFERENCES public.instituicao(ins_id),
    instituicao_editora_original    TEXT,
    qualis_2017_2020                TEXT,
    qualis_2021_2024                TEXT,
    qualis_data_consulta            TEXT,
    url_portal                      TEXT,
    endpoint_oai                    TEXT,
    versao_ojs                      TEXT,
    in_corpus_17                    INTEGER NOT NULL DEFAULT 1 CHECK (in_corpus_17 IN (0, 1)),
    in_strict_6_subset              INTEGER NOT NULL DEFAULT 0 CHECK (in_strict_6_subset IN (0, 1)),
    c5_tolerancia_flag              INTEGER NOT NULL DEFAULT 0 CHECK (c5_tolerancia_flag IN (0, 1)),
    nota_cobertura                  TEXT,
    created_at                      TEXT NOT NULL,
    updated_at                      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.fasciculo (
    fas_id                  TEXT PRIMARY KEY,
    per_id                  TEXT NOT NULL REFERENCES public.periodico(per_id),
    fas_chave_natural       TEXT NOT NULL,
    rotulo_original         TEXT NOT NULL,
    ano                     INTEGER CHECK (ano IS NULL OR (ano BETWEEN 1900 AND 2100)),
    volume                  TEXT,
    numero                  TEXT,
    dossie_titulo           TEXT,
    url_edicao              TEXT,
    n_artigos_informado     INTEGER,
    arquivo_origem_id       TEXT REFERENCES public.bronze_arquivo(arquivo_id),
    created_at              TEXT NOT NULL,
    UNIQUE (per_id, fas_chave_natural)
);

CREATE INDEX IF NOT EXISTS idx_fasciculo_per_ano ON public.fasciculo(per_id, ano);

CREATE TABLE IF NOT EXISTS public.artigo (
    art_id                  TEXT PRIMARY KEY,
    per_id                  TEXT NOT NULL REFERENCES public.periodico(per_id),
    fas_id                  TEXT REFERENCES public.fasciculo(fas_id),
    id_editorial_principal  TEXT NOT NULL,
    titulo_original         TEXT NOT NULL,
    titulo_normalizado      TEXT,
    titulo_en               TEXT,
    ano                     INTEGER CHECK (ano IS NULL OR (ano BETWEEN 1900 AND 2100)),
    data_publicacao         TEXT,
    secao_original          TEXT,
    tipo_documental         TEXT,
    em_dossie               INTEGER NOT NULL DEFAULT 0 CHECK (em_dossie IN (0, 1)),
    doi_original            TEXT,
    doi_normalizado         TEXT,
    doi_fonte               TEXT,
    id_oai                  TEXT,
    url_artigo              TEXT,
    idioma_original         TEXT,
    idioma_iso639_1         TEXT,
    paginas                 TEXT,
    n_autores_informado     INTEGER,
    n_autores_observado     INTEGER DEFAULT 0,
    elegivel_flag           INTEGER NOT NULL DEFAULT 1 CHECK (elegivel_flag IN (0, 1)),
    em_revisao_duplicata    INTEGER NOT NULL DEFAULT 0 CHECK (em_revisao_duplicata IN (0, 1)),
    fonte                   TEXT,
    fonte_registro          TEXT,
    data_coleta             TEXT,
    extracao_metodo         TEXT,
    status_validacao        TEXT NOT NULL DEFAULT 'pendente' CHECK (status_validacao IN (
                                'pendente', 'confirmado', 'divergente', 'ausente na fonte', 'incerto'
                            )),
    validado_por            TEXT,
    created_at              TEXT NOT NULL,
    updated_at              TEXT NOT NULL,
    UNIQUE (per_id, id_editorial_principal)
);

CREATE INDEX IF NOT EXISTS idx_artigo_per_ano ON public.artigo(per_id, ano);
CREATE INDEX IF NOT EXISTS idx_artigo_fas_id ON public.artigo(fas_id);
CREATE INDEX IF NOT EXISTS idx_artigo_doi_norm ON public.artigo(doi_normalizado);
CREATE INDEX IF NOT EXISTS idx_artigo_oai ON public.artigo(id_oai);
CREATE INDEX IF NOT EXISTS idx_artigo_titulo_norm ON public.artigo(titulo_normalizado);

CREATE TABLE IF NOT EXISTS public.registro_editorial_original (
    reg_ed_id                   TEXT PRIMARY KEY,
    per_id                      TEXT NOT NULL REFERENCES public.periodico(per_id),
    fas_id                      TEXT REFERENCES public.fasciculo(fas_id),
    art_id                      TEXT REFERENCES public.artigo(art_id),
    arquivo_id                  TEXT NOT NULL REFERENCES public.bronze_arquivo(arquivo_id),
    bruto_id                    TEXT NOT NULL REFERENCES public.bronze_registro_bruto(bruto_id),
    id_editorial_original       TEXT NOT NULL,
    titulo_original             TEXT,
    titulo_en_original          TEXT,
    autores_texto_original      TEXT,
    n_autores_informado         INTEGER,
    kw_pt_original              TEXT,
    kw_outros_original          TEXT,
    doi_original                TEXT,
    doi_normalizado             TEXT,
    doi_fonte                   TEXT,
    data_publicacao_original    TEXT,
    secao_original              TEXT,
    edicao_original             TEXT,
    titulo_edicao_original      TEXT,
    url_edicao_original         TEXT,
    ano_original                TEXT,
    ano_extraido                INTEGER,
    volume_original             TEXT,
    numero_original             TEXT,
    paginas_original            TEXT,
    idioma_original             TEXT,
    idioma_iso639_1             TEXT,
    url_artigo_original         TEXT,
    id_oai_original             TEXT,
    fontes_original             TEXT,
    data_coleta                 TEXT,
    extracao_metodo             TEXT,
    status_validacao            TEXT NOT NULL DEFAULT 'pendente' CHECK (status_validacao IN (
                                    'pendente', 'confirmado', 'divergente', 'ausente na fonte', 'incerto'
                                )),
    validado_por                TEXT,
    elegibilidade_status        TEXT NOT NULL DEFAULT 'elegivel' CHECK (elegibilidade_status IN (
                                    'elegivel', 'revisao_humana', 'inelegivel'
                                )),
    extras_json                 TEXT NOT NULL DEFAULT '{}',
    ingested_at                 TEXT NOT NULL,
    UNIQUE (arquivo_id, id_editorial_original)
);

CREATE INDEX IF NOT EXISTS idx_reg_ed_art_id ON public.registro_editorial_original(art_id);
CREATE INDEX IF NOT EXISTS idx_reg_ed_per_id ON public.registro_editorial_original(per_id);
CREATE INDEX IF NOT EXISTS idx_reg_ed_bruto_id ON public.registro_editorial_original(bruto_id);

CREATE TABLE IF NOT EXISTS public.autor (
    aut_id                  TEXT PRIMARY KEY,
    nome_canonico           TEXT NOT NULL,
    variantes_json          TEXT NOT NULL DEFAULT '[]',
    orcid                   TEXT UNIQUE,
    lattes_id               TEXT,
    brapci_id               TEXT,
    desambiguacao_metodo    TEXT CHECK (desambiguacao_metodo IS NULL OR desambiguacao_metodo IN (
                                'nao_desambiguado', 'orcid', 'coautores_afiliacao', 'revisao_humana', 'autoridade_externa'
                            )),
    status_curadoria        TEXT NOT NULL DEFAULT 'pendente' CHECK (status_curadoria IN (
                                'pendente', 'em_revisao', 'aprovado', 'mesclado', 'inativo'
                            )),
    revisado_por            TEXT,
    revisado_em             TEXT,
    ativo                   INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
    created_at              TEXT NOT NULL,
    updated_at              TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_autor_nome ON public.autor(nome_canonico);

CREATE TABLE IF NOT EXISTS public.ocorrencia_autoria (
    oco_id                  TEXT PRIMARY KEY,
    id_autoria_original     TEXT NOT NULL,
    art_id                  TEXT NOT NULL REFERENCES public.artigo(art_id),
    reg_ed_id               TEXT NOT NULL REFERENCES public.registro_editorial_original(reg_ed_id),
    aut_id                  TEXT REFERENCES public.autor(aut_id),
    ordem                   INTEGER NOT NULL CHECK (ordem >= 1),
    nome_original           TEXT NOT NULL,
    nome_oai_original       TEXT,
    nome_normalizado        TEXT,
    afiliacao_original      TEXT,
    afiliacao_ausente       INTEGER NOT NULL DEFAULT 0 CHECK (afiliacao_ausente IN (0, 1)),
    n_afiliacoes_informado  INTEGER,
    fonte_afiliacao         TEXT,
    orcid_original          TEXT,
    orcid_normalizado       TEXT,
    orcid_valido_iso7064    INTEGER CHECK (orcid_valido_iso7064 IS NULL OR orcid_valido_iso7064 IN (0, 1)),
    fonte_orcid             TEXT,
    fonte                   TEXT,
    fonte_registro          TEXT,
    data_coleta             TEXT,
    extracao_metodo         TEXT,
    status_validacao        TEXT NOT NULL DEFAULT 'pendente' CHECK (status_validacao IN (
                                'pendente', 'confirmado', 'divergente', 'ausente na fonte', 'incerto'
                            )),
    validado_por            TEXT,
    arquivo_id              TEXT NOT NULL REFERENCES public.bronze_arquivo(arquivo_id),
    bruto_id                TEXT NOT NULL REFERENCES public.bronze_registro_bruto(bruto_id),
    UNIQUE (reg_ed_id, id_autoria_original)
);

CREATE INDEX IF NOT EXISTS idx_oco_art_id ON public.ocorrencia_autoria(art_id);
CREATE INDEX IF NOT EXISTS idx_oco_aut_id ON public.ocorrencia_autoria(aut_id);
CREATE INDEX IF NOT EXISTS idx_oco_orcid_norm ON public.ocorrencia_autoria(orcid_normalizado);
CREATE INDEX IF NOT EXISTS idx_oco_nome_norm ON public.ocorrencia_autoria(nome_normalizado);

CREATE TABLE IF NOT EXISTS public.ocorrencia_instituicao (
    oco_ins_id                  TEXT PRIMARY KEY,
    oco_id                      TEXT NOT NULL REFERENCES public.ocorrencia_autoria(oco_id),
    ordem_afiliacao             INTEGER NOT NULL CHECK (ordem_afiliacao >= 1),
    afiliacao_segmento_original TEXT NOT NULL,
    afiliacao_normalizada       TEXT,
    ins_id                      TEXT REFERENCES public.instituicao(ins_id),
    eh_vinculo_discente         INTEGER NOT NULL DEFAULT 0 CHECK (eh_vinculo_discente IN (0, 1)),
    peso_fracionado             DOUBLE PRECISION,
    metodo_segmentacao          TEXT NOT NULL DEFAULT 'integral',
    metodo_reconciliacao        TEXT,
    origem_camada               TEXT NOT NULL DEFAULT 'observado' CHECK (origem_camada IN (
                                    'observado', 'normalizado', 'inferido', 'derivado'
                                )),
    status_validacao            TEXT NOT NULL DEFAULT 'pendente' CHECK (status_validacao IN (
                                    'pendente', 'confirmado', 'divergente', 'ausente na fonte', 'incerto'
                                )),
    validado_por                TEXT,
    UNIQUE (oco_id, ordem_afiliacao)
);

CREATE INDEX IF NOT EXISTS idx_oco_ins_ins_id ON public.ocorrencia_instituicao(ins_id);
CREATE INDEX IF NOT EXISTS idx_oco_ins_oco_id ON public.ocorrencia_instituicao(oco_id);

CREATE TABLE IF NOT EXISTS public.categoria_tematica (
    cat_id                  TEXT PRIMARY KEY,
    rotulo                  TEXT NOT NULL UNIQUE,
    definicao               TEXT,
    vocabulario_versao      TEXT NOT NULL DEFAULT 'v1',
    ativa                   INTEGER NOT NULL DEFAULT 1 CHECK (ativa IN (0, 1)),
    aprovada_por            TEXT,
    aprovada_em             TEXT,
    created_at              TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.termo_autoridade (
    termo_aut_id            TEXT PRIMARY KEY,
    termo_normalizado       TEXT NOT NULL UNIQUE,
    idioma_canonico         TEXT,
    variantes_json          TEXT NOT NULL DEFAULT '[]',
    cat_id                  TEXT REFERENCES public.categoria_tematica(cat_id),
    status_curadoria        TEXT NOT NULL DEFAULT 'pendente' CHECK (status_curadoria IN (
                                'pendente', 'em_revisao', 'aprovado', 'inativo'
                            )),
    revisado_por            TEXT,
    revisado_em             TEXT,
    created_at              TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_termo_aut_cat_id ON public.termo_autoridade(cat_id);

CREATE TABLE IF NOT EXISTS public.palavra_chave (
    pal_id                  TEXT PRIMARY KEY,
    art_id                  TEXT NOT NULL REFERENCES public.artigo(art_id),
    reg_ed_id               TEXT NOT NULL REFERENCES public.registro_editorial_original(reg_ed_id),
    ordem                   INTEGER NOT NULL CHECK (ordem >= 1),
    termo_original          TEXT NOT NULL,
    termo_normalizado       TEXT,
    termo_aut_id            TEXT REFERENCES public.termo_autoridade(termo_aut_id),
    cat_id                  TEXT REFERENCES public.categoria_tematica(cat_id),
    idioma_declarado        TEXT,
    idioma_iso639_1         TEXT,
    flag_termo_composto     INTEGER NOT NULL DEFAULT 0 CHECK (flag_termo_composto IN (0, 1)),
    fonte                   TEXT,
    fonte_registro          TEXT,
    data_coleta             TEXT,
    extracao_metodo         TEXT,
    status_validacao        TEXT NOT NULL DEFAULT 'pendente' CHECK (status_validacao IN (
                                'pendente', 'confirmado', 'divergente', 'ausente na fonte', 'incerto'
                            )),
    validado_por            TEXT,
    arquivo_id              TEXT NOT NULL REFERENCES public.bronze_arquivo(arquivo_id),
    bruto_id                TEXT NOT NULL REFERENCES public.bronze_registro_bruto(bruto_id),
    UNIQUE (reg_ed_id, ordem, termo_original)
);

CREATE INDEX IF NOT EXISTS idx_kw_art_id ON public.palavra_chave(art_id);
CREATE INDEX IF NOT EXISTS idx_kw_termo_norm ON public.palavra_chave(termo_normalizado);
CREATE INDEX IF NOT EXISTS idx_kw_termo_aut_id ON public.palavra_chave(termo_aut_id);

CREATE TABLE IF NOT EXISTS public.termo_titulo (
    ter_id                  TEXT PRIMARY KEY,
    art_id                  TEXT NOT NULL REFERENCES public.artigo(art_id),
    termo                   TEXT NOT NULL,
    termo_aut_id            TEXT REFERENCES public.termo_autoridade(termo_aut_id),
    cat_id                  TEXT REFERENCES public.categoria_tematica(cat_id),
    criterio_selecao        TEXT NOT NULL,
    origem_camada           TEXT NOT NULL DEFAULT 'derivado' CHECK (origem_camada = 'derivado'),
    created_at              TEXT NOT NULL,
    UNIQUE (art_id, termo)
);

-- GRUPO D — VALIDAÇÃO, RECONCILIAÇÃO, CURADORIA REVERSÍVEL E CACHES

CREATE TABLE IF NOT EXISTS public.achado_validacao (
    achado_id           TEXT PRIMARY KEY,
    run_id              TEXT NOT NULL REFERENCES public.execucao_pipeline(run_id),
    entidade_tipo       TEXT NOT NULL CHECK (entidade_tipo IN (
                            'arquivo', 'periodico', 'fasciculo', 'artigo',
                            'registro_editorial', 'ocorrencia_autoria', 'palavra_chave'
                        )),
    entidade_id         TEXT NOT NULL,
    per_id              TEXT REFERENCES public.periodico(per_id),
    regra_codigo        TEXT NOT NULL,
    severidade          TEXT NOT NULL CHECK (severidade IN ('erro', 'alerta', 'info')),
    campo               TEXT,
    valor_observado     TEXT,
    mensagem            TEXT NOT NULL,
    status_resolucao    TEXT NOT NULL DEFAULT 'aberto' CHECK (status_resolucao IN (
                            'aberto', 'revisado', 'ignorado_justificado', 'corrigido'
                        )),
    created_at          TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_achado_run ON public.achado_validacao(run_id);
CREATE INDEX IF NOT EXISTS idx_achado_regra ON public.achado_validacao(regra_codigo, severidade);
CREATE INDEX IF NOT EXISTS idx_achado_per ON public.achado_validacao(per_id);
CREATE INDEX IF NOT EXISTS idx_achado_entidade ON public.achado_validacao(entidade_id);

CREATE TABLE IF NOT EXISTS public.candidato_reconciliacao (
    cand_id                 TEXT PRIMARY KEY,
    run_id                  TEXT NOT NULL REFERENCES public.execucao_pipeline(run_id),
    tipo_reconciliacao      TEXT NOT NULL CHECK (tipo_reconciliacao IN (
                                'duplicata_artigo', 'desambiguacao_autor',
                                'reconciliacao_instituicao', 'equivalencia_termo',
                                'classificacao_tematica'
                            )),
    entidade_a_id           TEXT NOT NULL,
    entidade_b_id           TEXT NOT NULL,
    score_deterministico    DOUBLE PRECISION NOT NULL,
    regra_disparo           TEXT NOT NULL,
    evidencias_json         TEXT NOT NULL,
    sugestao_ia_json        TEXT,
    status                  TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN (
                                'pendente', 'aprovado', 'rejeitado', 'adiado', 'revertido'
                            )),
    created_at              TEXT NOT NULL,
    updated_at              TEXT NOT NULL,
    UNIQUE (tipo_reconciliacao, entidade_a_id, entidade_b_id)
);

CREATE INDEX IF NOT EXISTS idx_cand_tipo_status ON public.candidato_reconciliacao(tipo_reconciliacao, status);

CREATE TABLE IF NOT EXISTS public.decisao_curadoria (
    decisao_id                  TEXT PRIMARY KEY,
    cand_id                     TEXT REFERENCES public.candidato_reconciliacao(cand_id),
    entidade_tipo               TEXT NOT NULL,
    entidade_id                 TEXT NOT NULL,
    acao                        TEXT NOT NULL,
    estado_anterior_json        TEXT NOT NULL,
    estado_novo_json            TEXT NOT NULL,
    justificativa               TEXT NOT NULL,
    evidencia_fonte             TEXT,
    responsavel                 TEXT NOT NULL,
    origem                      TEXT NOT NULL CHECK (origem IN (
                                    'humano', 'regra_deterministica', 'openrefine', 'importacao_auditoria'
                                )),
    revertida                   INTEGER NOT NULL DEFAULT 0 CHECK (revertida IN (0, 1)),
    revertida_por_decisao_id    TEXT REFERENCES public.decisao_curadoria(decisao_id),
    decidido_em                 TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_decisao_entidade ON public.decisao_curadoria(entidade_tipo, entidade_id);

CREATE TABLE IF NOT EXISTS public.historico_openrefine (
    or_id               TEXT PRIMARY KEY,
    projeto_nome        TEXT NOT NULL,
    alvo_entidade       TEXT NOT NULL CHECK (alvo_entidade IN ('autor', 'instituicao', 'palavra_chave', 'categoria')),
    operacoes_json      TEXT NOT NULL,
    operacoes_sha256    TEXT NOT NULL UNIQUE,
    responsavel         TEXT NOT NULL,
    importado_em        TEXT NOT NULL,
    notas               TEXT
);

CREATE TABLE IF NOT EXISTS public.cache_semantico_llm (
    cache_hash          TEXT PRIMARY KEY,
    tarefa              TEXT NOT NULL,
    prompt_versao       TEXT NOT NULL,
    modelo              TEXT NOT NULL,
    temperatura         DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    input_json          TEXT NOT NULL,
    output_json         TEXT NOT NULL,
    valido_schema       INTEGER NOT NULL CHECK (valido_schema IN (0, 1)),
    duracao_ms          INTEGER,
    created_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.cache_reconciliacao_externa (
    cache_hash      TEXT PRIMARY KEY,
    provedor        TEXT NOT NULL CHECK (provedor IN ('ror', 'orcid', 'crossref', 'openalex', 'wikidata')),
    consulta_chave  TEXT NOT NULL,
    url_requisicao  TEXT NOT NULL,
    status_http     INTEGER NOT NULL DEFAULT 200,
    resposta_json   TEXT NOT NULL,
    consultado_em   TEXT NOT NULL
);

-- GRUPO E — CAMADA GOLD (PRODUTOS ANALÍTICOS DERIVADOS E CONFIGURÁVEIS)

CREATE TABLE IF NOT EXISTS public.esquema_periodizacao (
    esquema_id          TEXT PRIMARY KEY,
    nome                TEXT NOT NULL,
    descricao           TEXT,
    source_reference    TEXT,
    eh_padrao           INTEGER NOT NULL DEFAULT 0 CHECK (eh_padrao IN (0, 1)),
    periodos_json       TEXT NOT NULL,
    jaccard_range_json  TEXT NOT NULL,
    created_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.gold_presenca (
    presenca_id         TEXT PRIMARY KEY,
    run_id              TEXT NOT NULL REFERENCES public.execucao_pipeline(run_id),
    esquema_id          TEXT NOT NULL REFERENCES public.esquema_periodizacao(esquema_id),
    entidade_tipo       TEXT NOT NULL CHECK (entidade_tipo IN ('autor', 'instituicao', 'categoria')),
    entidade_id         TEXT NOT NULL,
    per_id              TEXT NOT NULL REFERENCES public.periodico(per_id),
    periodo_codigo      TEXT NOT NULL,
    n_artigos           INTEGER NOT NULL,
    n_ocorrencias       INTEGER NOT NULL,
    peso_fracionado     DOUBLE PRECISION
);

CREATE INDEX IF NOT EXISTS idx_gold_presenca_lookup ON public.gold_presenca(esquema_id, entidade_tipo, periodo_codigo, per_id);

CREATE TABLE IF NOT EXISTS public.gold_movimentacao (
    mov_id              TEXT PRIMARY KEY,
    run_id              TEXT NOT NULL REFERENCES public.execucao_pipeline(run_id),
    esquema_id          TEXT NOT NULL REFERENCES public.esquema_periodizacao(esquema_id),
    entidade_tipo       TEXT NOT NULL CHECK (entidade_tipo IN ('autor', 'instituicao', 'categoria')),
    entidade_id         TEXT NOT NULL,
    periodo_origem      TEXT NOT NULL,
    periodo_destino     TEXT NOT NULL,
    per_origem_id       TEXT NOT NULL REFERENCES public.periodico(per_id),
    per_destino_id      TEXT NOT NULL REFERENCES public.periodico(per_id),
    eh_circulacao_nova  INTEGER NOT NULL CHECK (eh_circulacao_nova IN (0, 1)),
    CHECK (per_origem_id <> per_destino_id)
);

CREATE INDEX IF NOT EXISTS idx_gold_mov_transicao ON public.gold_movimentacao(esquema_id, entidade_tipo, periodo_origem, periodo_destino);

CREATE TABLE IF NOT EXISTS public.gold_jaccard (
    jac_id                      TEXT PRIMARY KEY,
    run_id                      TEXT NOT NULL REFERENCES public.execucao_pipeline(run_id),
    esquema_id                  TEXT NOT NULL REFERENCES public.esquema_periodizacao(esquema_id),
    entidade_tipo               TEXT NOT NULL CHECK (entidade_tipo IN ('autor', 'instituicao', 'categoria')),
    periodo_escopo              TEXT NOT NULL,
    per_a_id                    TEXT NOT NULL REFERENCES public.periodico(per_id),
    per_b_id                    TEXT NOT NULL REFERENCES public.periodico(per_id),
    n_a                         INTEGER NOT NULL,
    n_b                         INTEGER NOT NULL,
    intersecao                  INTEGER NOT NULL,
    uniao                       INTEGER NOT NULL,
    jaccard                     DOUBLE PRECISION NOT NULL,
    coeficiente_sobreposicao    DOUBLE PRECISION
);

CREATE INDEX IF NOT EXISTS idx_gold_jaccard_esquema ON public.gold_jaccard(esquema_id, entidade_tipo);

CREATE TABLE IF NOT EXISTS public.gold_layout_no (
    layout_id       TEXT PRIMARY KEY,
    esquema_id      TEXT NOT NULL REFERENCES public.esquema_periodizacao(esquema_id),
    per_id          TEXT NOT NULL REFERENCES public.periodico(per_id),
    x               DOUBLE PRECISION NOT NULL,
    y               DOUBLE PRECISION NOT NULL,
    algoritmo       TEXT NOT NULL,
    seed            INTEGER NOT NULL,
    locked          INTEGER NOT NULL DEFAULT 1 CHECK (locked IN (0, 1)),
    UNIQUE (esquema_id, per_id)
);

CREATE TABLE IF NOT EXISTS public.gold_hipotese_abdutiva (
    hip_id                          TEXT PRIMARY KEY,
    titulo                          TEXT NOT NULL,
    evidencias_empiricas_json       TEXT NOT NULL,
    hipotese_explicativa            TEXT NOT NULL,
    hipoteses_concorrentes_json     TEXT NOT NULL,
    testes_complementares_json      TEXT NOT NULL,
    status                          TEXT NOT NULL DEFAULT 'em_avaliacao' CHECK (status IN (
                                        'em_avaliacao', 'corroborada', 'refutada', 'inconclusiva'
                                    )),
    autor                           TEXT NOT NULL,
    created_at                      TEXT NOT NULL,
    updated_at                      TEXT NOT NULL
);

-- =============================================================================
-- SEGURANÇA SUPABASE: RLS habilitado em todas as 29 tabelas em `public`
-- O backend Streamlit conecta via Postgres owner (`DATABASE_URL`), nunca via
-- PostgREST `anon`/`authenticated`; revogamos grants públicos como defesa em profundidade.
-- =============================================================================
DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'execucao_pipeline', 'divergencia_metodologica', 'bronze_arquivo',
        'bronze_esquema_aba', 'bronze_registro_bruto', 'instituicao',
        'periodico', 'fasciculo', 'artigo', 'registro_editorial_original',
        'autor', 'ocorrencia_autoria', 'ocorrencia_instituicao',
        'categoria_tematica', 'termo_autoridade', 'palavra_chave',
        'termo_titulo', 'achado_validacao', 'candidato_reconciliacao',
        'decisao_curadoria', 'historico_openrefine', 'cache_semantico_llm',
        'cache_reconciliacao_externa', 'esquema_periodizacao', 'gold_presenca',
        'gold_movimentacao', 'gold_jaccard', 'gold_layout_no',
        'gold_hipotese_abdutiva'
    ]
    LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', tbl);
        EXECUTE format('REVOKE ALL ON TABLE public.%I FROM anon, authenticated', tbl);
    END LOOP;
END
$$;
