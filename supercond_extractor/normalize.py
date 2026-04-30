from typing import Any, Mapping

from .models import SupercondPayload


def normalize_payload(payload: Mapping[str, Any]) -> SupercondPayload:
    """Приводит результат экстракторов к стабильной структуре JSONB

    Экстракторы могут вернуть неполные данные или значения не того типа.
    Эта функция гарантирует, что перед записью в БД payload всегда имеет
    одинаковый набор полей и ожидаемые типы значений.
    """

    material = payload.get("material")
    if not isinstance(material, list):
        material = []

    material_status = payload.get("material_status")
    if not material_status:
        material_status = "done" if material else "material_not_found"

    debye_frequency = payload.get("debye_frequency") or []
    if not isinstance(debye_frequency, list):
        debye_frequency = [debye_frequency]

    return {
        "tc_K": payload.get("tc_K"),
        "type": payload.get("type"),
        "material": material,
        "dimensionality": payload.get("dimensionality"),
        "unconventional": payload.get("unconventional"),
        "debye_frequency": debye_frequency,
        "material_status": str(material_status),
    }


def payload_status(payload: Mapping[str, Any]) -> str:
    """Возвращает статус обработки статьи для таблицы arxiv_processing_status."""

    return str(
        payload.get("material_status")
        or ("done" if payload.get("material") else "material_not_found")
    )