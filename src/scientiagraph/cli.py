"""Interface de linha de comando (CLI) do ScientiaGraph — Sprint 1 (Ingestão Bronze e Validação Silver)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

from scientiagraph.bronze.compatibility import inspect_compatibility
from scientiagraph.bronze.ingestor import ingest_bronze
from scientiagraph.bronze.scanner import scan_folder
from scientiagraph.config import load_config
from scientiagraph.contracts import ScanRequest
from scientiagraph.db.connection import connect_db, finish_run, init_db, start_run
from scientiagraph.db.migrator import export_postgres_to_sqlite, migrate_sqlite_to_postgres
from scientiagraph.gold.abductive import export_abductive_markdown, seed_bloco1_candidate_hypotheses
from scientiagraph.gold.analytics import (
    compute_author_trajectories,
    compute_editorial_endogeneity,
    compute_temporal_evolution,
)
from scientiagraph.gold.gephi_exporter import export_gold_products
from scientiagraph.gold.jaccard import build_jaccard_matrix
from scientiagraph.gold.movements import build_movement_networks
from scientiagraph.gold.networks_extra import (
    build_coauthorship_and_circulation_correlation,
    build_institutional_collaboration_network,
    build_thematic_affinity_and_journal_communities,
)
from scientiagraph.gold.presence import build_author_presence, load_periodization_scheme
from scientiagraph.gold.sensitivity_and_null import (
    run_permutation_null_model,
    run_sensitivity_analysis,
)
from scientiagraph.semantic.assistant import assist_pending_candidates, evaluate_models_q4_vs_q8
from scientiagraph.semantic.ollama_client import LocalOllamaClient, load_ollama_config
from scientiagraph.silver.author_disambiguator import run_author_disambiguation
from scientiagraph.silver.curation import (
    export_sprint1_human_review_package,
    record_methodological_decision,
)
from scientiagraph.silver.deduplicator import detect_bibliographic_duplicates
from scientiagraph.silver.loader import load_to_silver
from scientiagraph.silver.normalizers import (
    normalize_institutions_deterministic,
    normalize_keywords_deterministic,
)
from scientiagraph.silver.openrefine_bridge import (
    export_openrefine_tables,
    import_openrefine_history,
    import_openrefine_institutions_csv,
)
from scientiagraph.silver.parser import parse_principal_workbook
from scientiagraph.silver.validators import run_deterministic_validation
from scientiagraph.ui.pdf_exporter import export_all_project_reports_to_pdf
from scientiagraph.ui.visualizations import (
    export_matplotlib_4_networks_panel,
    export_matplotlib_jaccard_heatmap,
)


def run_sprint1_pipeline(
    source_folders: list[Path],
    db_path: Path,
    report_dir: Path,
    config_dir: Optional[Path] = None,
    inspect_zips: bool = True,
) -> dict:
    """Executa ponta a ponta o pipeline determinístico do Sprint 1 de modo idempotente."""
    config = load_config(config_dir)
    conn = connect_db(db_path)
    init_db(conn, config)

    folders_str = " ; ".join(str(p.resolve()) for p in source_folders)
    run_id = start_run(conn, stage="full_sprint1", config_hash=config.config_hash, source_folder=folders_str)

    try:
        all_scan_summaries = []
        all_compat_reports = []
        all_bronze_summaries = []
        all_datasets = []

        for folder in source_folders:
            scan_res = scan_folder(ScanRequest(source_folder=folder, inspect_zips=inspect_zips), config.journals)
            compat_rep = inspect_compatibility(scan_res, config)
            bronze_sum = ingest_bronze(conn, run_id, scan_res, compat_rep, ingest_raw_rows=True)

            all_scan_summaries.append(scan_res.model_dump())
            all_compat_reports.append(compat_rep.model_dump())
            all_bronze_summaries.append(bronze_sum.model_dump())

            principal_files = [
                df
                for df in scan_res.files
                if df.papel_detectado == "planilha_principal"
                and df.extensao == ".xlsx"
                and not df.eh_duplicata_conteudo
            ]
            for df in principal_files:
                all_datasets.append(parse_principal_workbook(df, config))

        silver_sum = load_to_silver(conn, run_id, all_datasets, config)
        val_rep = run_deterministic_validation(conn, run_id, config)
        dedup_rep = detect_bibliographic_duplicates(conn, run_id, config)

        result = {
            "run_id": run_id,
            "db_path": str(db_path.resolve()) if isinstance(db_path, Path) else "postgresql://***",
            "source_folders": [str(p.resolve()) for p in source_folders],
            "bronze": all_bronze_summaries,
            "compatibility": [
                {
                    "source_folder": c["source_folder"],
                    "total_files_inspected": c["total_files_inspected"],
                    "compatible_files": c["compatible_files"],
                    "incompatible_files": c["incompatible_files"],
                    "journal_coverage_detected": c["journal_coverage_detected"],
                    "missing_corpus_17_journals": c["missing_corpus_17_journals"],
                    "warnings": c["warnings"],
                }
                for c in all_compat_reports
            ],
            "silver": silver_sum.model_dump(),
            "validation": {
                "total_findings": val_rep.total_findings,
                "by_severity": val_rep.by_severity,
                "by_rule": val_rep.by_rule,
                "journals_count": len(val_rep.journal_metrics),
            },
            "deduplication": dedup_rep.model_dump(),
        }

        report_dir.mkdir(parents=True, exist_ok=True)
        (report_dir / "compatibilidade_relatorio.json").write_text(
            json.dumps(all_compat_reports, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (report_dir / "validacao_relatorio.json").write_text(
            json.dumps(val_rep.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (report_dir / "sprint1_resumo.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        finish_run(conn, run_id, status="completed", summary=result)
        return result
    except Exception as exc:
        finish_run(conn, run_id, status="failed", notes=str(exc))
        raise
    finally:
        conn.close()


def run_sprint2_pipeline(
    db_path: Path,
    review_dir: Path,
    openrefine_dir: Path,
    report_dir: Path,
    config_dir: Optional[Path] = None,
) -> dict:
    """Executa o pipeline determinístico do Sprint 2 (autores, instituições, termos, revisão e OpenRefine)."""
    config = load_config(config_dir)
    conn = connect_db(db_path)
    init_db(conn, config)
    run_id = start_run(conn, stage="disambiguate", config_hash=config.config_hash)

    try:
        aut_res = run_author_disambiguation(conn, run_id)
        ins_res = normalize_institutions_deterministic(conn, run_id)
        kw_res = normalize_keywords_deterministic(conn, run_id)
        review_pkg = export_sprint1_human_review_package(conn, review_dir)
        or_pkg = export_openrefine_tables(conn, openrefine_dir)

        summary = {
            "run_id": run_id,
            "db_path": str(db_path.resolve()) if isinstance(db_path, Path) else "postgresql://***",
            "authors": aut_res,
            "institutions": ins_res,
            "keywords": kw_res,
            "human_review_package": review_pkg,
            "openrefine_export": or_pkg,
        }
        report_dir.mkdir(parents=True, exist_ok=True)
        (report_dir / "sprint2_resumo.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        finish_run(conn, run_id, status="completed", summary=summary)
        return summary
    except Exception as exc:
        finish_run(conn, run_id, status="failed", notes=str(exc))
        raise
    finally:
        conn.close()


def run_sprint3_gold_pipeline(
    db_path: Path,
    gold_dir: Path,
    report_dir: Path,
    esquema_id: str = "bienal_2016_2025",
    only_orcid_confirmed: bool = False,
    only_strict_6: bool = False,
    config_dir: Optional[Path] = None,
) -> dict:
    """Executa o pipeline da Camada Gold (presença, redes direcionadas, Jaccard 17x17 e exportação Gephi)."""
    config = load_config(config_dir)
    conn = connect_db(db_path)
    init_db(conn, config)
    run_id = start_run(conn, stage="gold_build", config_hash=config.config_hash, notes=f"esquema={esquema_id}")

    try:
        scheme = load_periodization_scheme(conn, esquema_id)
        pres_res = build_author_presence(
            conn,
            run_id,
            scheme,
            only_orcid_confirmed=only_orcid_confirmed,
            only_strict_6=only_strict_6,
        )
        mov_res = build_movement_networks(conn, run_id, scheme, only_strict_6=only_strict_6)
        jac_res = build_jaccard_matrix(
            conn,
            run_id,
            scheme,
            only_orcid_confirmed=only_orcid_confirmed,
            only_strict_6=only_strict_6,
        )
        exp_res = export_gold_products(conn, esquema_id, mov_res, jac_res, gold_dir)

        # Estatística de curadoria dos autores usados (transparência metodológica)
        aut_cur = conn.execute(
            """
            SELECT desambiguacao_metodo, COUNT(*) AS n
            FROM autor WHERE ativo = 1
            GROUP BY desambiguacao_metodo
            """
        ).fetchall()

        summary = {
            "run_id": run_id,
            "db_path": str(db_path.resolve()) if isinstance(db_path, Path) else "postgresql://***",
            "esquema_id": esquema_id,
            "filtros": {
                "only_orcid_confirmed": only_orcid_confirmed,
                "only_strict_6": only_strict_6,
            },
            "status_curadoria_autores": {r["desambiguacao_metodo"] or "nulo": r["n"] for r in aut_cur},
            "presence": pres_res,
            "movements": {
                "total_movimentacoes_individuais": mov_res["total_movimentacoes_individuais"],
                "global_scales": mov_res["global_scales"],
                "transitions_summary": [
                    {
                        "transicao": t["transicao_codigo"],
                        "label": f"{t['label_origem']} -> {t['label_destino']}",
                        "total_movimentacoes": t["total_movimentacoes_autores"],
                        "circulacao_nova": t["total_circulacao_nova"],
                        "total_arestas": t["total_arestas"],
                    }
                    for t in mov_res["transitions"]
                ],
            },
            "jaccard": {
                "periodo_escopo": jac_res["periodo_escopo"],
                "dimensao_matriz": jac_res["dimensao_matriz"],
                "periodicos_com_dados": jac_res["periodicos_com_dados"],
                "periodicos_sem_dados_auditados": jac_res["periodicos_sem_dados_auditados"],
                "autores_por_periodico": jac_res["autores_por_periodico"],
                "top_10_pares_jaccard": jac_res["top_10_pares_jaccard"],
            },
            "exports": exp_res,
        }

        report_dir.mkdir(parents=True, exist_ok=True)
        (report_dir / f"sprint3_gold_{esquema_id}.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        finish_run(conn, run_id, status="completed", summary=summary)
        return summary
    except Exception as exc:
        finish_run(conn, run_id, status="failed", notes=str(exc))
        raise
    finally:
        conn.close()


def run_sprint5_analytics_pipeline(
    db_path: Path,
    report_dir: Path,
    esquema_id: str = "bienal_2016_2025",
    n_permutations: int = 200,
    seed: int = 42,
    fractional_coauthorship: bool = False,
    include_student_ties: bool = True,
    config_dir: Optional[Path] = None,
) -> dict:
    """Executa análises complementares, sensibilidade, modelo nulo por permutação e quadro abdutivo (Sprint 5)."""
    config = load_config(config_dir)
    conn = connect_db(db_path)
    init_db(conn, config)
    run_id = start_run(conn, stage="gold_build", config_hash=config.config_hash, notes=f"analytics_s5:{esquema_id}")

    try:
        scheme = load_periodization_scheme(conn, esquema_id)
        trajectories = compute_author_trajectories(conn, scheme)
        endogeneity = compute_editorial_endogeneity(conn, include_student_ties=include_student_ties)
        temporal = compute_temporal_evolution(conn)
        coauthorship = build_coauthorship_and_circulation_correlation(
            conn, scheme, fractional_weight=fractional_coauthorship
        )
        institutional = build_institutional_collaboration_network(
            conn, scheme, include_student_ties=include_student_ties
        )
        thematic_comms = build_thematic_affinity_and_journal_communities(conn, scheme)
        sensitivity = run_sensitivity_analysis(conn, scheme)
        null_model = run_permutation_null_model(
            conn, scheme, n_permutations=n_permutations, seed=seed
        )
        seeded_hips = seed_bloco1_candidate_hypotheses(conn)

        report_dir.mkdir(parents=True, exist_ok=True)
        abductive_md = export_abductive_markdown(conn, report_dir / "quadro_abdutivo.md")

        summary = {
            "run_id": run_id,
            "esquema_id": esquema_id,
            "trajetorias_e_indicadores": trajectories,
            "endogenia_editorial": endogeneity,
            "evolucao_temporal": temporal,
            "rede_coautoria": coauthorship,
            "rede_institucional": institutional,
            "afinidade_tematica_e_comunidades": thematic_comms,
            "analise_sensibilidade": sensitivity,
            "modelo_nulo_permutacao": null_model,
            "hipoteses_abdutivas_registradas": seeded_hips,
            "quadro_abdutivo_md": str(abductive_md.resolve()),
        }
        (report_dir / f"sprint5_analytics_{esquema_id}.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        finish_run(conn, run_id, status="completed", summary={"run_id": run_id, "esquema_id": esquema_id})
        return summary
    except Exception as exc:
        finish_run(conn, run_id, status="failed", notes=str(exc))
        raise
    finally:
        conn.close()


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="scientiagraph",
        description="ScientiaGraph — Plataforma de Curadoria e Análise de Redes Científicas",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("ingest-validate", help="Sprint 1: varredura, compatibilidade, carga Bronze/Silver, validação e deduplicação")
    p_run.add_argument("--source", action="append", required=True, help="Pasta de entrada (pode ser repetida para múltiplas pastas)")
    p_run.add_argument("--db", default="data/scientiagraph.db", help="Caminho do banco SQLite")
    p_run.add_argument("--reports", default="data/reports", help="Diretório para relatórios JSON")
    p_run.add_argument("--config-dir", default=None, help="Diretório alternativo de arquivos YAML")
    p_run.add_argument("--no-zips", action="store_true", help="Não inspecionar conteúdo interno de pacotes ZIP")

    p_s2 = sub.add_parser("reconcile-deterministic", help="Sprint 2: desambiguação determinística de autores, instituições, termos, pacote de revisão humana e exportação OpenRefine")
    p_s2.add_argument("--db", default="data/scientiagraph.db", help="Caminho do banco SQLite")
    p_s2.add_argument("--review-dir", default="data/revisao_humana", help="Diretório do pacote de validação humana")
    p_s2.add_argument("--openrefine-dir", default="data/openrefine", help="Diretório dos CSVs para OpenRefine")
    p_s2.add_argument("--reports", default="data/reports", help="Diretório para relatórios JSON")
    p_s2.add_argument("--config-dir", default=None, help="Diretório alternativo de arquivos YAML")

    p_s3 = sub.add_parser("build-gold", help="Sprint 3: tabela de presença, 4 redes direcionadas, Jaccard 17x17 e exportação Gephi/Parquet")
    p_s3.add_argument("--db", default="data/scientiagraph.db", help="Caminho do banco SQLite")
    p_s3.add_argument("--gold-dir", default="data/gold", help="Diretório de exportação dos produtos Gold e Gephi")
    p_s3.add_argument("--reports", default="data/reports", help="Diretório para relatórios JSON")
    p_s3.add_argument("--scheme", default="bienal_2016_2025", help="Esquema de periodização (ex.: bienal_2016_2025, qualis_2015_2025)")
    p_s3.add_argument("--only-orcid", action="store_true", help="Sensibilidade: considerar apenas autores confirmados por ORCID")
    p_s3.add_argument("--only-strict-6", action="store_true", help="Sensibilidade: restringir aos 6 periódicos do critério estrito Qualis")
    p_s3.add_argument("--config-dir", default=None, help="Diretório alternativo de arquivos YAML")

    p_dec = sub.add_parser("record-decision", help="Registra decisão do pesquisador sobre divergência metodológica")
    p_dec.add_argument("--db", default="data/scientiagraph.db")
    p_dec.add_argument("--code", required=True, help="Código da divergência (ex: DIV-M3, DIV-M4)")
    p_dec.add_argument("--decision", required=True, help="Texto da decisão do pesquisador")
    p_dec.add_argument("--by", default="pesquisador", help="Responsável pela decisão")

    p_orh = sub.add_parser("import-openrefine-history", help="Importa JSON de histórico de operações do OpenRefine")
    p_orh.add_argument("--db", default="data/scientiagraph.db")
    p_orh.add_argument("--project", required=True)
    p_orh.add_argument("--target", required=True, choices=["autor", "instituicao", "palavra_chave", "categoria"])
    p_orh.add_argument("--json", required=True)
    p_orh.add_argument("--by", default="pesquisador")
    p_orh.add_argument("--notes", default=None)

    p_ori = sub.add_parser("import-openrefine-institutions", help="Importa CSV reconciliado de instituições do OpenRefine")
    p_ori.add_argument("--db", default="data/scientiagraph.db")
    p_ori.add_argument("--csv", required=True)
    p_ori.add_argument("--by", default="pesquisador")

    p_sc = sub.add_parser("semantic-check", help="Sprint 4: verifica RAM sem swap, servidor Ollama local e modelos q4_K_M / q8_0")
    p_sc.add_argument("--config-dir", default=None)

    p_sa = sub.add_parser("semantic-assist", help="Sprint 4: gera sugestões semânticas delimitadas para candidatos pendentes (sem alterar corpus canônico)")
    p_sa.add_argument("--db", default="data/scientiagraph.db")
    p_sa.add_argument("--type", required=True, choices=["reconciliacao_instituicao", "equivalencia_termo", "desambiguacao_autor", "duplicata_artigo"])
    p_sa.add_argument("--limit", type=int, default=20)
    p_sa.add_argument("--model", default=None)
    p_sa.add_argument("--config-dir", default=None)

    p_se = sub.add_parser("semantic-eval", help="Sprint 4: avaliação comparativa qwen2.5:3b-instruct-q4_K_M vs q8_0")
    p_se.add_argument("--db", default="data/scientiagraph.db")
    p_se.add_argument("--type", default="reconciliacao_instituicao", choices=["reconciliacao_instituicao", "equivalencia_termo", "desambiguacao_autor", "duplicata_artigo"])
    p_se.add_argument("--sample", type=int, default=10)
    p_se.add_argument("--config-dir", default=None)

    p_s5 = sub.add_parser("run-analytics", help="Sprint 5: trajetórias, endogenia, coautoria, comunidades, sensibilidade, modelo nulo e interpretação abdutiva")
    p_s5.add_argument("--db", default="data/scientiagraph.db")
    p_s5.add_argument("--reports", default="data/reports")
    p_s5.add_argument("--scheme", default="bienal_2016_2025")
    p_s5.add_argument("--permutations", type=int, default=200)
    p_s5.add_argument("--seed", type=int, default=42)
    p_s5.add_argument("--fractional-coauthorship", action="store_true")
    p_s5.add_argument("--exclude-student-ties", action="store_true")
    p_s5.add_argument("--config-dir", default=None)

    p_fig = sub.add_parser("export-figures", help="Sprint 6: exporta figuras científicas 300 DPI (4 redes comparáveis e matriz Jaccard 17×17)")
    p_fig.add_argument("--db", default="data/scientiagraph.db")
    p_fig.add_argument("--gold-dir", default="data/gold")
    p_fig.add_argument("--scheme", default="bienal_2016_2025")
    p_fig.add_argument("--min-weight", type=int, default=5)
    p_fig.add_argument("--dpi", type=int, default=300)

    p_pdf = sub.add_parser("export-reports-pdf", help="Exporta todos os relatórios Markdown (docs/ e data/reports/) para PDF (A4)")
    p_pdf.add_argument("--db", default="data/scientiagraph.db")
    p_pdf.add_argument("--docs-dir", default="docs")
    p_pdf.add_argument("--reports", default="data/reports")
    p_pdf.add_argument("--pdf-docs-dir", default="docs/pdf")
    p_pdf.add_argument("--scheme", default="bienal_2016_2025")

    p_m2p = sub.add_parser("migrate-sqlite-to-postgres", help="Migra banco SQLite local para PostgreSQL (Supabase/Neon)")
    p_m2p.add_argument("--sqlite", default="data/scientiagraph.db")
    p_m2p.add_argument("--pg-url", required=True, help="Connection string postgresql://...")
    p_m2p.add_argument("--skip-bronze-raw", action="store_true", help="Omitir bronze_registro_bruto para economizar espaço na nuvem")

    p_p2s = sub.add_parser("export-postgres-to-sqlite", help="Congela snapshot do PostgreSQL em nuvem para SQLite local (Bloco VI)")
    p_p2s.add_argument("--pg-url", required=True, help="Connection string postgresql://...")
    p_p2s.add_argument("--sqlite-out", default="data/scientiagraph_snapshot_cloud.db")
    p_p2s.add_argument("--skip-bronze-raw", action="store_true")

    args = parser.parse_args(argv)
    if args.command == "ingest-validate":
        res = run_sprint1_pipeline(
            source_folders=[Path(s) for s in args.source],
            db_path=Path(args.db),
            report_dir=Path(args.reports),
            config_dir=Path(args.config_dir) if args.config_dir else None,
            inspect_zips=not args.no_zips,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "reconcile-deterministic":
        res = run_sprint2_pipeline(
            db_path=Path(args.db),
            review_dir=Path(args.review_dir),
            openrefine_dir=Path(args.openrefine_dir),
            report_dir=Path(args.reports),
            config_dir=Path(args.config_dir) if args.config_dir else None,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "build-gold":
        res = run_sprint3_gold_pipeline(
            db_path=Path(args.db),
            gold_dir=Path(args.gold_dir),
            report_dir=Path(args.reports),
            esquema_id=args.scheme,
            only_orcid_confirmed=args.only_orcid,
            only_strict_6=args.only_strict_6,
            config_dir=Path(args.config_dir) if args.config_dir else None,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "record-decision":
        conn = connect_db(Path(args.db))
        try:
            record_methodological_decision(conn, args.code, args.decision, responsavel=args.by)
            print(json.dumps({"code": args.code, "status": "decidida_pesquisador", "decision": args.decision}, ensure_ascii=False))
            return 0
        finally:
            conn.close()

    if args.command == "import-openrefine-history":
        conn = connect_db(Path(args.db))
        try:
            res = import_openrefine_history(conn, args.project, args.target, Path(args.json), args.by, args.notes)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        finally:
            conn.close()

    if args.command == "import-openrefine-institutions":
        conn = connect_db(Path(args.db))
        try:
            res = import_openrefine_institutions_csv(conn, Path(args.csv), args.by)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        finally:
            conn.close()

    if args.command == "semantic-check":
        cfg = load_ollama_config(Path(args.config_dir) if args.config_dir else None)
        client = LocalOllamaClient(cfg)
        print(json.dumps(client.check_health(), ensure_ascii=False, indent=2))
        return 0

    if args.command == "semantic-assist":
        cfg = load_ollama_config(Path(args.config_dir) if args.config_dir else None)
        client = LocalOllamaClient(cfg)
        conn = connect_db(Path(args.db))
        try:
            res = assist_pending_candidates(conn, client, tipo_reconciliacao=args.type, limit=args.limit, model=args.model)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        finally:
            conn.close()

    if args.command == "semantic-eval":
        cfg = load_ollama_config(Path(args.config_dir) if args.config_dir else None)
        client = LocalOllamaClient(cfg)
        conn = connect_db(Path(args.db))
        try:
            res = evaluate_models_q4_vs_q8(conn, client, tipo_reconciliacao=args.type, sample_size=args.sample)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        finally:
            conn.close()

    if args.command == "run-analytics":
        res = run_sprint5_analytics_pipeline(
            db_path=Path(args.db),
            report_dir=Path(args.reports),
            esquema_id=args.scheme,
            n_permutations=args.permutations,
            seed=args.seed,
            fractional_coauthorship=args.fractional_coauthorship,
            include_student_ties=not args.exclude_student_ties,
            config_dir=Path(args.config_dir) if args.config_dir else None,
        )
        # Imprime resumo compacto na stdout (relatório completo fica salvo no JSON)
        print(
            json.dumps(
                {
                    "run_id": res["run_id"],
                    "esquema_id": res["esquema_id"],
                    "trajetorias_agregadas": res["trajetorias_e_indicadores"]["trajetorias_agregadas"],
                    "coautoria": {k: v for k, v in res["rede_coautoria"].items() if k != "top_10_autores_centrais"},
                    "sensibilidade": res["analise_sensibilidade"]["cenarios"],
                    "modelo_nulo_transicoes": res["modelo_nulo_permutacao"]["por_transicao"],
                    "quadro_abdutivo_md": res["quadro_abdutivo_md"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.command == "export-figures":
        conn = connect_db(Path(args.db))
        try:
            fig_dir = Path(args.gold_dir) / args.scheme / "figuras"
            p_nets = export_matplotlib_4_networks_panel(
                conn,
                args.scheme,
                fig_dir / "redes_movimentacao_4_paineis.png",
                min_edge_weight=args.min_weight,
                dpi=args.dpi,
            )
            p_jac = export_matplotlib_jaccard_heatmap(
                conn,
                args.scheme,
                fig_dir / "matriz_jaccard_17x17.png",
                dpi=args.dpi,
            )
            print(
                json.dumps(
                    {
                        "esquema_id": args.scheme,
                        "redes_4_paineis_png": str(p_nets.resolve()),
                        "matriz_jaccard_png": str(p_jac.resolve()),
                        "dpi": args.dpi,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        finally:
            conn.close()

    if args.command == "export-reports-pdf":
        from scientiagraph.ui.pages_analysis import build_reproducibility_report_markdown

        reports_dir = Path(args.reports)
        reports_dir.mkdir(parents=True, exist_ok=True)
        conn = connect_db(Path(args.db))
        try:
            rep_md = build_reproducibility_report_markdown(conn, args.scheme)
            (reports_dir / f"relatorio_reprodutibilidade_{args.scheme}.md").write_text(rep_md, encoding="utf-8")
            export_abductive_markdown(conn, reports_dir / "quadro_abdutivo.md")
        finally:
            conn.close()

        exported = export_all_project_reports_to_pdf(
            Path(args.docs_dir),
            reports_dir,
            Path(args.pdf_docs_dir),
        )
        print(json.dumps({"total_pdfs": len(exported), "arquivos": exported}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "migrate-sqlite-to-postgres":
        res = migrate_sqlite_to_postgres(
            Path(args.sqlite),
            args.pg_url,
            include_bronze_raw=not args.skip_bronze_raw,
            progress_cb=lambda tbl, n: print(f"  [migração] {tbl}: {n} linhas", file=sys.stderr),
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "export-postgres-to-sqlite":
        res = export_postgres_to_sqlite(
            args.pg_url,
            Path(args.sqlite_out),
            include_bronze_raw=not args.skip_bronze_raw,
            progress_cb=lambda tbl, n: print(f"  [snapshot] {tbl}: {n} linhas", file=sys.stderr),
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
