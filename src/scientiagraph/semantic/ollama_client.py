"""Cliente local para Ollama com cache por hash SHA-256, temperatura zero, schema JSON e proteção sem swap."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Optional

import yaml
from pydantic import BaseModel, Field, ValidationError

from scientiagraph.config import default_config_dir
from scientiagraph.db.connection import utc_now_iso
from scientiagraph.semantic.memory_guard import (
    InsufficientMemoryError,
    MemorySnapshot,
    assert_memory_ready_no_swap,
    get_memory_snapshot,
)
from scientiagraph.semantic.prompts import TASK_SCHEMAS, build_prompt_messages


class OllamaGenerationConfig(BaseModel):
    temperature: float = 0.0
    num_ctx: int = 2048
    num_predict: int = 384
    seed: int = 42


class OllamaMemoryGuardConfig(BaseModel):
    enforce_no_swap: bool = True
    min_free_ram_mb_by_model: dict[str, float] = Field(default_factory=dict)
    default_min_free_ram_mb: float = 3200.0
    max_commit_over_phys_ratio: float = 1.05


class OllamaConfig(BaseModel):
    base_url: str = "http://127.0.0.1:11434"
    timeout_seconds: int = 120
    primary_model: str = "qwen2.5:3b-instruct-q4_K_M"
    eval_model: str = "qwen2.5:3b-instruct-q8_0"
    generation: OllamaGenerationConfig = Field(default_factory=OllamaGenerationConfig)
    ollama_env: dict[str, str] = Field(default_factory=dict)
    memory_guard: OllamaMemoryGuardConfig = Field(default_factory=OllamaMemoryGuardConfig)

    def min_ram_for(self, model: str) -> float:
        return float(
            self.memory_guard.min_free_ram_mb_by_model.get(
                model, self.memory_guard.default_min_free_ram_mb
            )
        )


def load_ollama_config(config_dir: Optional[Path] = None) -> OllamaConfig:
    cdir = Path(config_dir) if config_dir else default_config_dir()
    p = cdir / "ollama.yaml"
    with p.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    return OllamaConfig(**raw)


def compute_semantic_cache_hash(
    task: str,
    prompt_version: str,
    model: str,
    temperature: float,
    input_payload: dict[str, Any],
) -> str:
    canonical = json.dumps(
        {
            "task": task,
            "prompt_version": prompt_version,
            "model": model,
            "temperature": round(float(temperature), 4),
            "input": input_payload,
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class SemanticCallResult(BaseModel):
    cache_hash: str
    task: str
    prompt_version: str
    model: str
    from_cache: bool
    valid_schema: bool
    output: Optional[dict[str, Any]] = None
    raw_error: Optional[str] = None
    duracao_ms: int = 0


TransportFn = Callable[[str, dict[str, Any], int], dict[str, Any]]


def _default_http_post(url: str, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


class LocalOllamaClient:
    """Cliente local auditável e seguro para o Ollama (sem alterar tabelas canônicas)."""

    def __init__(
        self,
        config: Optional[OllamaConfig] = None,
        transport: Optional[TransportFn] = None,
        memory_provider: Optional[Callable[[], MemorySnapshot]] = None,
    ) -> None:
        self.config = config or load_ollama_config()
        self._transport = transport or _default_http_post
        self._memory_provider = memory_provider or get_memory_snapshot

    def check_health(self) -> dict[str, Any]:
        """Verifica RAM disponível (sem swap), acessibilidade do servidor Ollama e modelos instalados."""
        snap = self._memory_provider()
        primary = self.config.primary_model
        eval_m = self.config.eval_model
        ram_ok_primary = snap.avail_phys_mb >= self.config.min_ram_for(primary)
        ram_ok_eval = snap.avail_phys_mb >= self.config.min_ram_for(eval_m)

        server_reachable = False
        installed_models: list[str] = []
        server_error: Optional[str] = None

        try:
            url = f"{self.config.base_url.rstrip('/')}/api/tags"
            with urllib.request.urlopen(url, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                installed_models = [m.get("name", "") for m in data.get("models", []) if isinstance(m, dict)]
                server_reachable = True
        except Exception as exc:
            server_error = str(exc)

        return {
            "base_url": self.config.base_url,
            "server_reachable": server_reachable,
            "server_error": server_error,
            "installed_models": installed_models,
            "primary_model": primary,
            "primary_model_installed": primary in installed_models,
            "eval_model": eval_m,
            "eval_model_installed": eval_m in installed_models,
            "required_ollama_env": self.config.ollama_env,
            "memory": snap.model_dump(),
            "ram_ready_primary_no_swap": ram_ok_primary,
            "ram_ready_eval_no_swap": ram_ok_eval,
            "min_free_ram_mb": {
                primary: self.config.min_ram_for(primary),
                eval_m: self.config.min_ram_for(eval_m),
            },
        }

    def run_task(
        self,
        conn: sqlite3.Connection,
        task: str,
        input_payload: dict[str, Any],
        *,
        model: Optional[str] = None,
    ) -> SemanticCallResult:
        """Executa tarefa semântica delimitada com cache SHA-256, guardião de RAM e validação Pydantic."""
        model_name = model or self.config.primary_model
        temp = 0.0  # Temperatura zero obrigatória (§8)
        prompt_version, system_prompt, user_prompt = build_prompt_messages(task, input_payload)
        cache_hash = compute_semantic_cache_hash(task, prompt_version, model_name, temp, input_payload)

        # 1. Consulta cache persistido por hash antes de qualquer chamada ao modelo
        cached = conn.execute(
            "SELECT output_json, valido_schema, duracao_ms FROM cache_semantico_llm WHERE cache_hash = ?",
            (cache_hash,),
        ).fetchone()
        if cached:
            valid = bool(cached["valido_schema"])
            parsed = json.loads(cached["output_json"]) if valid else None
            return SemanticCallResult(
                cache_hash=cache_hash,
                task=task,
                prompt_version=prompt_version,
                model=model_name,
                from_cache=True,
                valid_schema=valid,
                output=parsed,
                raw_error=None if valid else cached["output_json"],
                duracao_ms=int(cached["duracao_ms"] or 0),
            )

        # 2. Verificação de memória física (interrupção segura sem swap)
        if self.config.memory_guard.enforce_no_swap:
            snap = self._memory_provider()
            assert_memory_ready_no_swap(
                model_name=model_name,
                min_free_ram_mb=self.config.min_ram_for(model_name),
                snapshot=snap,
            )

        # 3. Chamada ao Ollama (/api/chat) com temperatura 0, num_ctx=2048 e formato JSON
        schema_cls = TASK_SCHEMAS[task]
        req_payload = {
            "model": model_name,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": temp,
                "num_ctx": self.config.generation.num_ctx,
                "num_predict": self.config.generation.num_predict,
                "seed": self.config.generation.seed,
            },
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }

        t0 = time.perf_counter()
        url = f"{self.config.base_url.rstrip('/')}/api/chat"
        resp = self._transport(url, req_payload, self.config.timeout_seconds)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)

        content = ""
        if isinstance(resp, dict):
            msg = resp.get("message")
            if isinstance(msg, dict):
                content = str(msg.get("content") or "").strip()
            elif "response" in resp:
                content = str(resp.get("response") or "").strip()

        # 4. Validação estrita do JSON contra o schema Pydantic da tarefa
        valid_schema = False
        validated_dict: Optional[dict[str, Any]] = None
        err_msg: Optional[str] = None

        try:
            raw_obj = json.loads(content)
            validated = schema_cls.model_validate(raw_obj)
            validated_dict = validated.model_dump()
            valid_schema = True
            stored_out = json.dumps(validated_dict, ensure_ascii=False, sort_keys=True)
        except (json.JSONDecodeError, ValidationError, TypeError) as exc:
            err_msg = f"Resposta LLM rejeitada pelo schema Pydantic ({type(exc).__name__}): {exc}"
            stored_out = json.dumps({"error": err_msg, "raw_content": content[:1000]}, ensure_ascii=False)

        conn.execute(
            """
            INSERT OR REPLACE INTO cache_semantico_llm (
                cache_hash, tarefa, prompt_versao, modelo, temperatura,
                input_json, output_json, valido_schema, duracao_ms, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cache_hash,
                task,
                prompt_version,
                model_name,
                temp,
                json.dumps(input_payload, ensure_ascii=False, sort_keys=True),
                stored_out,
                1 if valid_schema else 0,
                elapsed_ms,
                utc_now_iso(),
            ),
        )
        conn.commit()

        return SemanticCallResult(
            cache_hash=cache_hash,
            task=task,
            prompt_version=prompt_version,
            model=model_name,
            from_cache=False,
            valid_schema=valid_schema,
            output=validated_dict,
            raw_error=err_msg,
            duracao_ms=elapsed_ms,
        )
