from typing import Any, TypedDict


class SupercondPayload(TypedDict):
    """Итоговая структура payload, которая записывается в arxiv_paper.payload."""

    tc_K: float | None
    type: str | None
    material: list[str]
    dimensionality: str | None
    unconventional: bool | None
    debye_frequency: list[Any]
    material_status: str