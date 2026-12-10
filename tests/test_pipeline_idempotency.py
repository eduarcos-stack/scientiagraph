"""Testes de idempotência e reprocessamento incremental ponta a ponta (Sprint 1)."""

from __future__ import annotations

from pathlib import Path

from scientiagraph.cli import run_sprint1_pipeline
from scientiagraph.db.connection import connect_db
from tests.conftest import build_sample_workbook


def test_sprint1_pipeline_is_idempotent_and_preserves_stable_ids(
    sample_input_folder: Path, tmp_path: Path
) -> None:
    db_path = tmp_path / "sg.db"
    rep_dir = tmp_path / "reports"

    r1 = run_sprint1_pipeline([sample_input_folder], db_path, rep_dir)
    conn = connect_db(db_path)
    art_ids_1 = sorted(r[0] for r in conn.execute("SELECT art_id FROM artigo").fetchall())
    oco_ids_1 = sorted(r[0] for r in conn.execute("SELECT oco_id FROM ocorrencia_autoria").fetchall())
    bruto_cnt_1 = conn.execute("SELECT COUNT(*) FROM bronze_registro_bruto").fetchone()[0]
    conn.close()

    assert len(art_ids_1) == 2  # EB-1001 + ATOZ-2001 (ZIP duplicado não duplicou!)
    assert len(oco_ids_1) == 3

    # Segunda execução idêntica sobre a mesma pasta
    r2 = run_sprint1_pipeline([sample_input_folder], db_path, rep_dir)
    conn = connect_db(db_path)
    art_ids_2 = sorted(r[0] for r in conn.execute("SELECT art_id FROM artigo").fetchall())
    oco_ids_2 = sorted(r[0] for r in conn.execute("SELECT oco_id FROM ocorrencia_autoria").fetchall())
    bruto_cnt_2 = conn.execute("SELECT COUNT(*) FROM bronze_registro_bruto").fetchone()[0]
    runs_cnt = conn.execute("SELECT COUNT(*) FROM execucao_pipeline WHERE status = 'completed'").fetchone()[0]
    conn.close()

    assert art_ids_1 == art_ids_2
    assert oco_ids_1 == oco_ids_2
    assert bruto_cnt_1 == bruto_cnt_2
    assert runs_cnt == 2
    assert r1["run_id"] != r2["run_id"]
    assert (rep_dir / "compatibilidade_relatorio.json").exists()
    assert (rep_dir / "validacao_relatorio.json").exists()

    # Terceira execução incremental adicionando um novo periódico (IES)
    inc_folder = tmp_path / "incremental_ies"
    inc_folder.mkdir()
    build_sample_workbook(
        inc_folder / "PBL3_ies_2015-2025_parcial.xlsx",
        artigos_rows=[
            [
                "IES-3001", "Informação e sociedade em perspectiva longitudinal",
                "Carlos Lima", 1, "Informação", None, "https://doi.org/10.22478/ufpb.ies.3001",
                "2022-05-01", "Relatos de Pesquisa", "v. 32 (2022)", None,
                "https://periodicos.ufpb.br/index.php/ies/issue/view/300", 2022, "32", None, "1-18",
                "por", None, "https://periodicos.ufpb.br/index.php/ies/article/view/3001",
                "oai:ies:3001", "oai_dc", "2026-10-28", "oai_dc",
            ]
        ],
        autorias_rows=[
            ["IES-3001-A1", "IES-3001", 1, "Carlos Lima", "Lima, Carlos", "UFPB", 1, "oai_marcxml", None, None, "2026-10-28"]
        ],
        kw_rows=[["IES-3001", 1, "Informação", "pt-BR", "oai_dc", "2026-10-28"]],
        edicoes_rows=[["v. 32 (2022)", "https://periodicos.ufpb.br/index.php/ies/issue/view/300", 1]],
    )

    run_sprint1_pipeline([inc_folder], db_path, rep_dir)
    conn = connect_db(db_path)
    art_ids_3 = sorted(r[0] for r in conn.execute("SELECT art_id FROM artigo").fetchall())
    conn.close()

    assert len(art_ids_3) == 3
    assert set(art_ids_1).issubset(set(art_ids_3))
