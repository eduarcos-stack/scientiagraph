"""Testes automatizados do Sprint 4 (Camada Semântica Local — Ollama, memória sem swap, cache e isolamento)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from scientiagraph.cli import run_sprint1_pipeline, run_sprint2_pipeline
from scientiagraph.config import AppConfig
from scientiagraph.db.connection import connect_db, init_db
from scientiagraph.semantic.assistant import assist_pending_candidates, evaluate_models_q4_vs_q8
from scientiagraph.semantic.memory_guard import (
    InsufficientMemoryError,
    MemorySnapshot,
    assert_memory_ready_no_swap,
)
from scientiagraph.semantic.ollama_client import LocalOllamaClient, load_ollama_config
from tests.conftest import build_sample_workbook


def test_ollama_config_matches_mandatory_spec() -> None:
    cfg = load_ollama_config()
    assert cfg.primary_model == "qwen2.5:3b-instruct-q4_K_M"
    assert cfg.eval_model == "qwen2.5:3b-instruct-q8_0"
    assert cfg.generation.temperature == 0.0
    assert cfg.generation.num_ctx == 2048
    assert cfg.ollama_env == {
        "OLLAMA_NUM_PARALLEL": "1",
        "OLLAMA_MAX_LOADED_MODELS": "1",
        "OLLAMA_FLASH_ATTENTION": "1",
        "OLLAMA_KV_CACHE_TYPE": "q8_0",
        "OLLAMA_CONTEXT_LENGTH": "2048",
    }


def test_memory_guard_aborts_safely_without_swap() -> None:
    low_snap = MemorySnapshot(
        total_phys_mb=8192.0, avail_phys_mb=1200.0, used_phys_mb=6992.0, platform="win32"
    )
    with pytest.raises(InsufficientMemoryError):
        assert_memory_ready_no_swap("qwen2.5:3b-instruct-q4_K_M", 2800.0, snapshot=low_snap)

    ok_snap = MemorySnapshot(
        total_phys_mb=16384.0, avail_phys_mb=6400.0, used_phys_mb=9984.0, platform="win32"
    )
    res = assert_memory_ready_no_swap("qwen2.5:3b-instruct-q4_K_M", 2800.0, snapshot=ok_snap)
    assert res.avail_phys_mb == 6400.0


def test_ollama_client_cache_schema_validation_and_canonical_immutability(
    tmp_path: Path, app_config: AppConfig
) -> None:
    folder = tmp_path / "sem_corpus"
    folder.mkdir()
    build_sample_workbook(
        folder / "PBL3_eb_2015-2025_parcial.xlsx",
        artigos_rows=[
            ["EB-1", "Estudo A", "Ana Silva", 1, "Co-autoria", None, "10.5007/1", "2020-01-01", "Artigos", "v. 25 (2020)", None, "https://eb/1", 2020, "25", "1", "1-10", "por", None, "https://eb/a1", "oai:1", "oai_dc", "2026-10-23", "oai_dc"],
            ["EB-2", "Estudo B", "Beto Costa", 1, "Coautoria", None, "10.5007/2", "2021-01-01", "Artigos", "v. 26 (2021)", None, "https://eb/2", 2021, "26", "1", "1-10", "por", None, "https://eb/a2", "oai:2", "oai_dc", "2026-10-23", "oai_dc"],
        ],
        autorias_rows=[
            ["EB-1-A1", "EB-1", 1, "Ana Silva", "Silva, Ana", "Universidade Federal do Espírito Santo (UFES)", 1, "oai_marcxml", "0000-0002-1825-0097", "pagina", "2026-10-23"],
            ["EB-2-A1", "EB-2", 1, "Beto Costa", "Costa, Beto", "UFES", 1, "oai_marcxml", "0000-0001-5109-3700", "pagina", "2026-10-23"],
        ],
        kw_rows=[
            ["EB-1", 1, "Co-autoria", "pt-BR", "oai_dc", "2026-10-23"],
            ["EB-2", 1, "Coautoria", "pt-BR", "oai_dc", "2026-10-23"],
        ],
        edicoes_rows=[
            ["v. 25 (2020)", "https://eb/1", 1],
            ["v. 26 (2021)", "https://eb/2", 1],
        ],
    )

    db_path = tmp_path / "sem.db"
    run_sprint1_pipeline([folder], db_path, tmp_path / "r1")
    run_sprint2_pipeline(db_path, tmp_path / "rev", tmp_path / "or", tmp_path / "r2")

    conn = connect_db(db_path)

    # Snapshot canônico ANTES da IA (Princípio 3: IA nunca altera tabelas canônicas!)
    def _canonical_snapshot() -> dict[str, Any]:
        return {
            "artigo": [dict(r) for r in conn.execute("SELECT * FROM artigo ORDER BY art_id")],
            "autor": [dict(r) for r in conn.execute("SELECT * FROM autor ORDER BY aut_id")],
            "instituicao": [dict(r) for r in conn.execute("SELECT * FROM instituicao ORDER BY ins_id")],
            "oco_ins": [dict(r) for r in conn.execute("SELECT * FROM ocorrencia_instituicao ORDER BY oco_ins_id")],
            "kw": [dict(r) for r in conn.execute("SELECT * FROM palavra_chave ORDER BY pal_id")],
        }

    before_snap = _canonical_snapshot()

    calls: list[dict[str, Any]] = []

    def fake_transport(url: str, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
        calls.append(payload)
        assert payload["options"]["temperature"] == 0.0
        assert payload["options"]["num_ctx"] == 2048
        assert payload["format"] == "json"
        return {
            "message": {
                "content": json.dumps(
                    {
                        "mesma_instituicao": "sim",
                        "confianca": 0.94,
                        "nome_canonico_sugerido": "Universidade Federal do Espírito Santo",
                        "sigla_sugerida": "UFES",
                        "eh_hierarquia_interna": False,
                        "justificativa_curta": "UFES corresponde à sigla da Universidade Federal do Espírito Santo.",
                        "requer_revisao_humana": True,
                    }
                )
            }
        }

    ok_mem = lambda: MemorySnapshot(total_phys_mb=16384.0, avail_phys_mb=8000.0, used_phys_mb=8384.0, platform="win32")
    client = LocalOllamaClient(load_ollama_config(), transport=fake_transport, memory_provider=ok_mem)

    # 1ª chamada: vai ao transporte e grava em cache_semantico_llm + candidato_reconciliacao.sugestao_ia_json
    r1 = assist_pending_candidates(conn, client, tipo_reconciliacao="reconciliacao_instituicao", limit=5)
    assert r1["processados"] >= 1
    assert r1["validos_schema"] == r1["processados"]
    assert r1["cache_hits"] == 0
    assert len(calls) == r1["processados"]

    # 2ª chamada idêntica: 100% cache hit, ZERO novas chamadas de rede!
    r2 = assist_pending_candidates(conn, client, tipo_reconciliacao="reconciliacao_instituicao", limit=5)
    assert r2["cache_hits"] == r2["processados"]
    assert len(calls) == r1["processados"]

    # Avaliação comparativa q4_K_M vs q8_0
    eval_res = evaluate_models_q4_vs_q8(conn, client, tipo_reconciliacao="reconciliacao_instituicao", sample_size=5)
    assert eval_res["primary_model"] == "qwen2.5:3b-instruct-q4_K_M"
    assert eval_res["eval_model"] == "qwen2.5:3b-instruct-q8_0"
    assert eval_res["taxa_concordancia_pct"] == 100.0

    # Tabelas canônicas permanecem 100% IDÊNTICAS após todas as execuções da IA
    assert _canonical_snapshot() == before_snap

    # Teste de rejeição de resposta malformada pelo schema Pydantic
    bad_client = LocalOllamaClient(
        load_ollama_config(),
        transport=lambda u, p, t: {"message": {"content": '{"mesma_instituicao": "talvez", "requer_revisao_humana": false}'}},
        memory_provider=ok_mem,
    )
    bad_res = bad_client.run_task(conn, "reconciliacao_institucional", {"a": "X", "b": "Y"})
    assert bad_res.valid_schema is False
    assert bad_res.output is None
    assert bad_res.raw_error is not None
    conn.close()
