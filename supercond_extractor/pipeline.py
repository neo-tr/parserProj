from typing import Any

from .extractors.article_type import extract_article_type
from .extractors.debye import extract_debye_frequency
from .extractors.dimensionality import extract_dimensionality
from .extractors.material import (
    detect_material_status,
    extract_ranked_materials,
    postprocess_material_selection,
)
from .extractors.temperature import extract_tc_K
from .extractors.unconventional import extract_unconventional


def extract_payload(text: str) -> dict[str, Any]:
    """Извлекает поля payload из подготовленного текста статьи.

    Эта функция объединяет отдельные экстракторы в общий пайплайн.
    Финальная нормализация структуры выполняется отдельно в normalize_payload()
    перед записью результата в PostgreSQL.

    Порядок важен:
    сначала выбирается материал, затем предварительно извлекается Tc,
    после этого выбор материала уточняется с учетом найденной температуры,
    и затем Tc извлекается повторно уже с финальным статусом материала.
    """

    ranked_materials = extract_ranked_materials(text)
    material, material_status = detect_material_status(text, ranked_materials)

    # Предварительное значение Tc используется для уточнения выбора материала
    tc_K = extract_tc_K(text, material=material, material_status=material_status)

    material, material_status = postprocess_material_selection(
        text=text,
        material=material,
        material_status=material_status,
        ranked_materials=ranked_materials,
        tc_value=tc_K,
    )

    # Финальное значение Tc извлекается после уточнения material_status
    tc_K = extract_tc_K(text, material=material, material_status=material_status)

    return {
        "tc_K": tc_K,
        "type": extract_article_type(text),
        "material": material,
        "dimensionality": extract_dimensionality(text),
        "unconventional": extract_unconventional(text),
        "debye_frequency": extract_debye_frequency(text),
        "material_status": material_status,
    }