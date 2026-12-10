"""Carregamento e validação Pydantic das configurações YAML do ScientiaGraph."""

from __future__ import annotations

import hashlib
import json
import unicodedata
from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, Field


def normalize_token(text: str) -> str:
    """Normaliza string para comparação de aliases (minúsculas, sem acento, espaços simples)."""
    raw = unicodedata.normalize("NFKD", str(text or ""))
    no_accents = "".join(ch for ch in raw if not unicodedata.combining(ch))
    return " ".join(no_accents.lower().strip().split())


class JournalEntry(BaseModel):
    per_id: str
    sigla: str
    prefixo_id: str
    titulo: str
    issn_eletronico: Optional[str] = None
    issn_impresso: Optional[str] = None
    instituicao_editora: Optional[str] = None
    qualis_2017_2020: Optional[str] = None
    qualis_2021_2024: Optional[str] = None
    url_portal: Optional[str] = None
    endpoint_oai: Optional[str] = None
    in_corpus_17: bool = True
    in_strict_6_subset: bool = False
    c5_tolerancia_flag: bool = False
    nota_cobertura: Optional[str] = None
    aliases: list[str] = Field(default_factory=list)


class JournalsRegistryConfig(BaseModel):
    journals: list[JournalEntry]

    def by_sigla(self) -> dict[str, JournalEntry]:
        return {j.sigla.lower(): j for j in self.journals}

    def corpus_17_siglas(self) -> list[str]:
        return sorted(j.sigla for j in self.journals if j.in_corpus_17)

    def infer_sigla(self, text: str) -> Optional[str]:
        """Infere a sigla do periódico a partir de nome de arquivo, prefixo de ID ou título."""
        norm = normalize_token(text)
        norm_spaced = " ".join(
            norm.replace("_", " ").replace("-", " ").replace(".", " ").replace("(", " ").replace(")", " ").split()
        )
        # Primeiro testa correspondência por prefixo/sigla em fronteiras de palavra
        tokens = set(norm_spaced.split())
        for j in self.journals:
            if j.sigla.lower() in tokens or j.prefixo_id.lower() in tokens:
                return j.sigla
        # Depois testa aliases mais longos (mais específicos primeiro)
        candidates: list[tuple[int, str]] = []
        for j in self.journals:
            for alias in j.aliases + [j.titulo]:
                na = " ".join(normalize_token(alias).replace("_", " ").replace("-", " ").split())
                if len(na) >= 4 and na in norm_spaced:
                    candidates.append((len(na), j.sigla))
        if candidates:
            candidates.sort(reverse=True)
            return candidates[0][1]
        return None


class SheetMapping(BaseModel):
    aliases: list[str]
    required_fields: list[str] = Field(default_factory=list)
    columns: dict[str, list[str]] = Field(default_factory=dict)

    def resolve_column(self, raw_header: str) -> Optional[str]:
        target = normalize_token(raw_header)
        if not target:
            return None
        for canonical, alias_list in self.columns.items():
            for alias in alias_list:
                if normalize_token(alias) == target:
                    return canonical
        return None


class ColumnMappingsConfig(BaseModel):
    sheets: dict[str, SheetMapping]

    def resolve_sheet_role(self, sheet_name: str) -> Optional[str]:
        target = normalize_token(sheet_name)
        for role, cfg in self.sheets.items():
            for alias in cfg.aliases:
                if normalize_token(alias) == target:
                    return role
        return None


class PeriodDefinition(BaseModel):
    code: str
    label: str
    start_year: int
    end_year: int


class PeriodizationScheme(BaseModel):
    nome: str
    descricao: str
    source_reference: str
    jaccard_year_range: tuple[int, int]
    periods: list[PeriodDefinition]


class PeriodizationsConfig(BaseModel):
    default_scheme: str
    schemes: dict[str, PeriodizationScheme]


class YearRangeConfig(BaseModel):
    min_year: int = 2015
    max_year: int = 2025


class SectionsRulesConfig(BaseModel):
    ineligible_patterns: list[str] = Field(default_factory=list)
    review_required_patterns: list[str] = Field(default_factory=list)
    dossier_patterns: list[str] = Field(default_factory=list)


class CoverageThresholdsConfig(BaseModel):
    keywords_pt_warning_pct: float = 90.0
    affiliation_bias_warning_pct: float = 50.0
    doi_info_pct: float = 80.0
    issue_url_warning_pct: float = 95.0


class DeduplicationConfig(BaseModel):
    title_similarity_threshold: float = 92.0
    cross_journal_title_threshold: float = 95.0


class ValidationRulesConfig(BaseModel):
    corpus_year_range: YearRangeConfig = Field(default_factory=YearRangeConfig)
    absence_sentinels: list[str] = Field(default_factory=list)
    sections: SectionsRulesConfig = Field(default_factory=SectionsRulesConfig)
    coverage_thresholds: CoverageThresholdsConfig = Field(default_factory=CoverageThresholdsConfig)
    deduplication: DeduplicationConfig = Field(default_factory=DeduplicationConfig)
    language_map: dict[str, str] = Field(default_factory=dict)

    def sentinel_set(self) -> set[str]:
        return {normalize_token(s) for s in self.absence_sentinels}


class AppConfig(BaseModel):
    config_dir: Path
    journals: JournalsRegistryConfig
    mappings: ColumnMappingsConfig
    periodizations: PeriodizationsConfig
    validation_rules: ValidationRulesConfig
    config_hash: str


def default_config_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "config"


def load_config(config_dir: Optional[Path] = None) -> AppConfig:
    cdir = Path(config_dir) if config_dir else default_config_dir()

    def _read_yaml(name: str) -> dict:
        p = cdir / name
        with p.open("r", encoding="utf-8") as fh:
            return yaml.safe_load(fh) or {}

    journals_raw = _read_yaml("journals_registry.yaml")
    mappings_raw = _read_yaml("column_mappings.yaml")
    periodizations_raw = _read_yaml("periodizations.yaml")
    validation_raw = _read_yaml("validation_rules.yaml")

    combined = json.dumps(
        {
            "journals": journals_raw,
            "mappings": mappings_raw,
            "periodizations": periodizations_raw,
            "validation": validation_raw,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    cfg_hash = hashlib.sha256(combined.encode("utf-8")).hexdigest()

    return AppConfig(
        config_dir=cdir,
        journals=JournalsRegistryConfig(**journals_raw),
        mappings=ColumnMappingsConfig(**mappings_raw),
        periodizations=PeriodizationsConfig(**periodizations_raw),
        validation_rules=ValidationRulesConfig(**validation_raw),
        config_hash=cfg_hash,
    )
