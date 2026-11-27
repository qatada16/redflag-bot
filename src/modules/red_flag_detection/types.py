"""Shared result type for the Phase 2 agent. Both teammates code against it, so change it only together."""

from __future__ import annotations

from dataclasses import dataclass, field

from src.guidelines import Chunk  # Phase 1 dataclass: one section of the ESI or IITT guideline


@dataclass
class TriageResult:
    esi: int                                    # 1 (most urgent) to 5, after the safety step
    risk_score: int                             # 0 to 100
    rationale: str                              # step-by-step reasoning, for the doctor only
    citations: list[str] = field(default_factory=list)       # Chunk ids the answer relied on
    esi_before_safety: int | None = None        # what the LLM said before the safety step
    escalated: bool = False                     # True if the safety step raised the level
    patient_message: str = ""                   # short WhatsApp text: no diagnosis, no treatment
    soap: dict = field(default_factory=dict)    # subjective, objective, assessment, plan
    retrieved: list[Chunk] = field(default_factory=list)     # what retrieval returned
    meta: dict = field(default_factory=dict)    # model, latency, use_rag, errors
