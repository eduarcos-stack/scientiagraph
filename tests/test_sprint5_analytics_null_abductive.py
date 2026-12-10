"""Testes automatizados do Sprint 5 (trajetórias, endogenia, coautoria, sensibilidade, modelo nulo e módulo abdutivo)."""

from __future__ import annotations

from pathlib import Path

from scientiagraph.cli import (
    run_sprint1_pipeline,
    run_sprint2_pipeline,
    run_sprint3_gold_pipeline,
    run_sprint5_analytics_pipeline,
)
from scientiagraph.db.connection import connect_db
from scientiagraph.gold.abductive import (
    AbductiveHypothesisInput,
    EmpiricalEvidenceItem,
    list_abductive_hypotheses,
    save_abductive_hypothesis,
)
from scientiagraph.gold.presence import load_periodization_scheme
from scientiagraph.gold.sensitivity_and_null import run_permutation_null_model
from tests.test_sprint3_gold_and_gephi import _build_gold_fixture_folder


def test_sprint5_analytics_null_reproducibility_and_abductive(tmp_path: Path) -> None:
    folder = _build_gold_fixture_folder(tmp_path)
    db_path = tmp_path / "s5.db"

    run_sprint1_pipeline([folder], db_path, tmp_path / "r1")
    run_sprint2_pipeline(db_path, tmp_path / "rev", tmp_path / "or", tmp_path / "r2")
    run_sprint3_gold_pipeline(db_path, tmp_path / "gold", tmp_path / "r3", esquema_id="bienal_2016_2025")

    res = run_sprint5_analytics_pipeline(
        db_path, tmp_path / "r5", esquema_id="bienal_2016_2025", n_permutations=50, seed=123
    )

    # 1. Trajetórias: Autor A em P1->P2 está em EB e passa a {EB, II} -> expansao; Autor B passa de {EB} para {II} -> migracao; Autor C sai -> saida
    tr_p1_p2 = next(t for t in res["trajetorias_e_indicadores"]["trajetorias_por_transicao"] if t["transicao"] == "P1_P2")
    assert tr_p1_p2["expansao"] == 1
    assert tr_p1_p2["migracao"] == 1
    assert tr_p1_p2["saida"] == 1

    # 2. Endogenia editorial: em EB, Autor A tem afiliação UFSC (editora de EB) e Autor B tem UFES (não editora)
    endo_eb = next(e for e in res["endogenia_editorial"]["por_periodico"] if e["sigla"] == "eb")
    assert endo_eb["ocorrencias_com_afiliacao"] == 7
    assert endo_eb["ocorrencias_endogenas"] == 5  # 5 artigos do Autor A (UFSC)
    assert endo_eb["pct_endogenia_sobre_conhecidas"] == round(100.0 * 5 / 7, 2)

    # 3. Rede de coautoria e comunidades
    assert res["rede_coautoria"]["nos_autores"] == 3
    assert res["rede_coautoria"]["arestas_coautoria"] == 1  # A <-> B

    # 4. Sensibilidade inclui os 4 cenários
    assert set(res["analise_sensibilidade"]["cenarios"].keys()) == {
        "corpus_atual_completo",
        "corpus_atual_apenas_orcid",
        "subconjunto_estrito_6_enunciado",
        "subconjunto_estrito_6_apenas_orcid",
    }

    # 5. Modelo nulo por permutação é 100% reproduzível com a mesma semente e p-valor em (0, 1]
    conn = connect_db(db_path)
    scheme = load_periodization_scheme(conn, "bienal_2016_2025")
    null_repeat = run_permutation_null_model(conn, scheme, n_permutations=50, seed=123)
    assert null_repeat["por_transicao"] == res["modelo_nulo_permutacao"]["por_transicao"]
    for row in null_repeat["por_transicao"]:
        assert 0.0 < row["p_valor_empirico_bilateral"] <= 1.0

    # 6. Módulo abdutivo separa evidências, hipótese, concorrentes e testes complementares
    assert Path(res["quadro_abdutivo_md"]).exists()
    hips = list_abductive_hypotheses(conn)
    assert len(hips) == 4  # 4 hipóteses candidatas do Bloco I pré-registradas como 'em_avaliacao'
    assert all(h["status"] == "em_avaliacao" for h in hips)

    custom_id = save_abductive_hypothesis(
        conn,
        AbductiveHypothesisInput(
            titulo="Teste de hipótese abdutiva customizada",
            evidencias_empiricas=[EmpiricalEvidenceItem(fonte="Gold", indicador="Jaccard", valor="0.67")],
            hipotese_explicativa="Sobreposição elevada entre EB e II reflete comunidade compartilhada.",
            hipoteses_concorrentes=["Coincidência decorrente do pequeno tamanho da amostra de teste."],
            testes_complementares=["Ampliar para os 17 periódicos completos."],
            autor="tester",
        ),
    )
    assert custom_id.startswith("HIP-")
    assert len(list_abductive_hypotheses(conn)) == 5
    conn.close()
