"""Guardião de memória física (operação sem swap com interrupção segura — §8)."""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path
from typing import Optional

from pydantic import BaseModel


class InsufficientMemoryError(RuntimeError):
    """Lançada quando não há RAM física suficiente para executar o Ollama sem swap."""


class MemorySnapshot(BaseModel):
    total_phys_mb: float
    avail_phys_mb: float
    used_phys_mb: float
    total_pagefile_mb: Optional[float] = None
    avail_pagefile_mb: Optional[float] = None
    swap_used_est_mb: Optional[float] = None
    platform: str


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def get_memory_snapshot() -> MemorySnapshot:
    """Lê memória física disponível no sistema operacional sem dependências externas."""
    if sys.platform == "win32":
        stat = _MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        ok = ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))  # type: ignore[attr-defined]
        if not ok:
            raise OSError("Falha ao consultar GlobalMemoryStatusEx no Windows.")
        mb = 1024.0 * 1024.0
        total_phys = stat.ullTotalPhys / mb
        avail_phys = stat.ullAvailPhys / mb
        used_phys = total_phys - avail_phys
        total_pf = stat.ullTotalPageFile / mb
        avail_pf = stat.ullAvailPageFile / mb
        used_commit = total_pf - avail_pf
        swap_est = max(0.0, used_commit - used_phys)
        return MemorySnapshot(
            total_phys_mb=round(total_phys, 1),
            avail_phys_mb=round(avail_phys, 1),
            used_phys_mb=round(used_phys, 1),
            total_pagefile_mb=round(total_pf, 1),
            avail_pagefile_mb=round(avail_pf, 1),
            swap_used_est_mb=round(swap_est, 1),
            platform="win32",
        )

    # Fallback POSIX (/proc/meminfo)
    meminfo_path = Path("/proc/meminfo")
    if meminfo_path.exists():
        kv: dict[str, float] = {}
        for line in meminfo_path.read_text(encoding="utf-8").splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                parts = v.strip().split()
                if parts and parts[0].isdigit():
                    kv[k.strip()] = float(parts[0]) / 1024.0
        total_phys = kv.get("MemTotal", 0.0)
        avail_phys = kv.get("MemAvailable", kv.get("MemFree", 0.0))
        swap_total = kv.get("SwapTotal", 0.0)
        swap_free = kv.get("SwapFree", 0.0)
        return MemorySnapshot(
            total_phys_mb=round(total_phys, 1),
            avail_phys_mb=round(avail_phys, 1),
            used_phys_mb=round(max(0.0, total_phys - avail_phys), 1),
            total_pagefile_mb=round(swap_total, 1),
            avail_pagefile_mb=round(swap_free, 1),
            swap_used_est_mb=round(max(0.0, swap_total - swap_free), 1),
            platform=os.name,
        )

    raise RuntimeError(f"Plataforma não suportada para verificação de memória física: {sys.platform}")


def assert_memory_ready_no_swap(
    model_name: str,
    min_free_ram_mb: float,
    snapshot: Optional[MemorySnapshot] = None,
) -> MemorySnapshot:
    """Interrompe com segurança se a RAM física livre for insuficiente para operar sem swap."""
    snap = snapshot or get_memory_snapshot()
    if snap.avail_phys_mb < min_free_ram_mb:
        raise InsufficientMemoryError(
            f"Interrupção segura (sem swap): RAM física disponível ({snap.avail_phys_mb:.1f} MB) "
            f"é inferior ao mínimo exigido ({min_free_ram_mb:.1f} MB) para o modelo '{model_name}'."
        )
    return snap
