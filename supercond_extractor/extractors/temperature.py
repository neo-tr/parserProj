import re

from .material import (
    VALID_FAMILY_MATERIALS,
    detect_material_status,
    extract_materials,
)

# --------------------------------------------------------------------------
# Регэкспы для поиска Tc и температурных контекстов
# ---------------------------------------------------------------------------

_TEMP_NUMBER_K_RE = re.compile(r'(?<![A-Za-z0-9])([+-]?\d+(?:\.\d+)?)\s*K\b', re.I)

_DIRECT_TC_PATTERNS = [
    re.compile(r'\bT\s*_?\s*c\s*[:=]\s*([+-]?\d+(?:\.\d+)?)\s*K\b', re.I),
    re.compile(r'\bTc\s*[:=]\s*([+-]?\d+(?:\.\d+)?)\s*K\b', re.I),
    re.compile(r'\b(?:critical|transition)\s+temperature(?:\s+is|\s+of|\s*=|\s*:)?\s*([+-]?\d+(?:\.\d+)?)\s*K\b', re.I),
    re.compile(r'\bsuperconduct(?:ing|ivity)?\s+transition(?:\s+temperature)?(?:\s+is|\s+of|\s+at|\s*=|\s*:)?\s*([+-]?\d+(?:\.\d+)?)\s*K\b', re.I),
    re.compile(r'\bsuperconductor\s+with\s+(?:a\s+)?T\s*_?\s*c\s*[:=]?\s*([+-]?\d+(?:\.\d+)?)\s*K\b', re.I),
    re.compile(r'\bbecomes?\s+superconduct(?:ing)?\s+(?:below|at)\s*([+-]?\d+(?:\.\d+)?)\s*K\b', re.I),
    re.compile(r'\bonset\s+of\s+superconduct(?:ivity|ing)(?:\s+is|\s+at|\s*=|\s*:)?\s*([+-]?\d+(?:\.\d+)?)\s*K\b', re.I),
    re.compile(r'\bT\s*_?\s*c\s+of\s+([+-]?\d+(?:\.\d+)?)\s*K\b', re.I),
]

_TC_CUE_RE = re.compile(
    r'\b(?:T\s*_?\s*c|Tc|critical\s+temperature|transition\s+temperature|'
    r'superconduct(?:ing|ivity)?\s+transition(?:\s+temperature)?|'
    r'becomes?\s+superconduct(?:ing)?\s+(?:below|at)|'
    r'onset\s+of\s+superconduct(?:ivity|ing))\b',
    re.I,
)

_RANGE_CONTEXT_RE = re.compile(r'\b(?:temperature\s+range|range|from|between|within)\b', re.I)
_ROOM_CONTEXT_RE = re.compile(r'\b(?:room\s+temperature|ambient\s+temperature|at\s+room\s+temperature|RT\b)\b', re.I)
_PROCESS_CONTEXT_RE = re.compile(
    r'\b(?:anneal(?:ed|ing)?|heat(?:ed|ing)?\s+treatment|heated\s+to|grown\s+at|grown\b|growth\s+temperature|'
    r'sinter(?:ed|ing)?|calcined|baked|dried|prepared\s+at|preparation\s+temperature|fired\s+at|melted|sealed\s+at)\b',
    re.I,
)
_MEASURED_AT_RE = re.compile(r'\b(?:measured|performed|taken|recorded|obtained|carried\s+out|collected)\s+at\b', re.I)
_PROPERTY_AT_T_RE = re.compile(
    r'\b(?:thermopower|seebeck|resistivity|resistance|conductivity|susceptibility|magnetization|'
    r'specific\s+heat|heat\s+capacity|entropy|hall\s+coefficient|density\s+of\s+states|DOS)\b',
    re.I,
)
_PROPERTY_FUNC_TEMP_RE = re.compile(r'\b(?:S|R|ρ|rho|χ|chi|M|C(?:p)?|κ|kappa)\s*\(\s*\d+(?:\.\d+)?\s*K\s*\)', re.I)
_DERIVATIVE_PROP_RE = re.compile(r'(?:dS/dT|dR/dT|dρ/dT|drho/dT|dχ/dT|dM/dT|dC/dT)', re.I)
_NON_TC_MEASUREMENT_CUES_RE = re.compile(
    r'\b(?:thermopower|seebeck|resistivity|resistance|conductivity|susceptibility|magnetization|'
    r'specific\s+heat|heat\s+capacity|hall\s+coefficient|nernst|transport|curve|slope)\b',
    re.I,
)
_COMPARATIVE_TEMP_RE = re.compile(r'\b(?:above|below|under|over|near|around|up\s+to|down\s+to)\s*\d+(?:\.\d+)?\s*K\b', re.I)
_TEMP_SWEEP_RE = re.compile(r'\b(?:temperature\s+range|range\s+\d+(?:\.\d+)?\s*(?:-|–|—|to)\s*\d+(?:\.\d+)?\s*K|measurements?\s+were\s+performed\s+in\s+the\s+temperature\s+range)\b', re.I)
_BIB_NOISE_RE = re.compile(r'\b(?:phys\.\s+rev\.|et\s+al\.?|vol\.|received|accepted|doi)\b', re.I)
_DEBYE_CONTEXT_RE = re.compile(r'\b(?:Debye\s+(?:temperature|temp\.?|frequency)|Theta\s*_?D|theta\s*_?D|omega\s*_?D)\b|Θ\s*_?D|ω\s*_?D', re.I)
_FREQ_ENERGY_RE = re.compile(r'\b(?:THz|GHz|MHz|meV|eV|cm\^-?1)\b', re.I)
_AT_TEMP_RE = re.compile(r'\bat\s+\d+(?:\.\d+)?\s*K\b', re.I)
_RANGE_NEAR_NUMBER_RE = re.compile(r'\d+(?:\.\d+)?\s*(?:-|–|—|to)\s*\d+(?:\.\d+)?\s*K|\d+(?:\.\d+)?\s*K\s*(?:-|–|—|to)\s*\d+(?:\.\d+)?\s*K', re.I)

def _strip_reference_tail_tc(text: str) -> str:
    if not text:
        return text
    m = re.search(r'\b(?:References|Bibliography)\b', text, re.I)
    return text[:m.start()] if m else text

def _is_bad_context(window: str) -> bool:
    low = window.lower()
    has_property_measure = bool(
        _PROPERTY_FUNC_TEMP_RE.search(window)
        or _DERIVATIVE_PROP_RE.search(window)
        or _NON_TC_MEASUREMENT_CUES_RE.search(window)
        or 'μv/k' in low
        or 'uv/k' in low
    )
    comparative_property_temp = bool(_COMPARATIVE_TEMP_RE.search(window) and has_property_measure)
    temp_sweep_property = bool(_TEMP_SWEEP_RE.search(window) and has_property_measure)
    return bool(
        _ROOM_CONTEXT_RE.search(window)
        or _PROCESS_CONTEXT_RE.search(window)
        or _MEASURED_AT_RE.search(window)
        or _PROPERTY_FUNC_TEMP_RE.search(window)
        or (_PROPERTY_AT_T_RE.search(window) and _AT_TEMP_RE.search(window))
        or _DERIVATIVE_PROP_RE.search(window)
        or _DEBYE_CONTEXT_RE.search(window)
        or _FREQ_ENERGY_RE.search(window)
        or _BIB_NOISE_RE.search(window)
        or comparative_property_temp
        or temp_sweep_property
        or 'μv/k' in low
        or 'uv/k' in low
    )

def _range_context(text: str, start_i: int, end_i: int, window: str) -> bool:
    local = text[max(0, start_i - 40): min(len(text), end_i + 40)]
    if _RANGE_NEAR_NUMBER_RE.search(local):
        return True
    if _COMPARATIVE_TEMP_RE.search(local) and (_DERIVATIVE_PROP_RE.search(window) or _NON_TC_MEASUREMENT_CUES_RE.search(window)):
        return True
    if _RANGE_CONTEXT_RE.search(window) or _TEMP_SWEEP_RE.search(window):
        nearby = re.findall(r'\d+(?:\.\d+)?\s*K', local, re.I)
        if len(nearby) >= 2:
            return True
    return False

def _valid_temp_value(val: float) -> bool:
    if val <= 0:
        return False
    if val > 5000:
        return False
    if abs(val - round(val)) < 1e-9 and 1900 <= int(round(val)) <= 2100:
        return False
    return True


# ---------------------------------------------------------------------------
#  Выбор кандидатов с учетом найденного материала
# ---------------------------------------------------------------------------

_NUM = r"(?:\d{1,3}(?:\.\d+)?)"

def _html_to_plain(text: str | None) -> str:
    """Удаляет HTML-теги из формулы или текста"""

    return re.sub(r"<[^>]+>", "", text or "")


_DIRECT_PATTERNS_LOCAL = [
    re.compile(r"\bT\s*[_\-\{\(\[]?\s*c\s*[\}\)\]]?\s*(?:=|≈|~|of|:)?\s*(" + _NUM + r")\s*K\b", re.I),
    re.compile(r"\bT\s*[_\-\{\(\[]?\s*c\s*[\}\)\]]?\s*(?:=|≈|~|of|:)?\s*(" + _NUM + r")\b", re.I),
    re.compile(r"\bcritical temperature\s*(?:T\s*[_\-\{\(\[]?\s*c\s*[\}\)\]]?)?\s*(?:=|≈|~|of|:)?\s*(" + _NUM + r")\s*K\b", re.I),
    re.compile(r"\bsuperconducting transition temperature\s*(?:=|≈|~|of|:)?\s*(" + _NUM + r")\s*K\b", re.I),
    re.compile(r"\btransition temperature\s*(?:=|≈|~|of|:)?\s*(" + _NUM + r")\s*K\b", re.I),
]


_STRONG_TC_CUE_RE = re.compile(
    r"\b(?:"
    r"T\s*[_\-\{\(\[]?\s*c\s*[\}\)\]]?|Tc|"
    r"critical temperature|"
    r"superconducting transition(?: temperature)?|"
    r"transition temperature|"
    r"superconducting critical temperature"
    r")\b",
    re.I,
)

_SOFT_SC_CUE_RE = re.compile(
    r"\b(?:superconduct(?:ing|ivity)?|resistive transition|zero resistance|onset|Meissner|susceptibilit(?:y|ies))\b",
    re.I,
)

_BAD_NON_TC_RE = re.compile(
    r"\b(?:debye|curie|n[ée]el|glass|melting|boiling|room temperature|ambient|"
    r"pseudogap|gap|activation|phonon|mode|binding|Fermi|anneal(?:ed|ing)?|"
    r"grown at|heated to|cooled to|prepared at|sintered at)\b",
    re.I,
)


def _valid_fallback_temp_value(val: float) -> bool:
    return bool(_valid_temp_value(val)) and val <= 180.0


def _material_is_specific(material, material_status: str) -> bool:
    if material_status != "done":
        return False
    if not isinstance(material, list) or len(material) != 1:
        return False
    m = material[0]
    return isinstance(m, str) and bool(m.strip()) and m not in VALID_FAMILY_MATERIALS


def _specific_material_positions(work: str, material):
    out = []
    plain_work = _html_to_plain(work)
    if not isinstance(material, list):
        return out
    for mat in material:
        if not mat:
            continue
        plain_mat = _html_to_plain(mat)
        if not plain_mat:
            continue
        try:
            for mm in re.finditer(re.escape(plain_mat), plain_work, flags=re.I):
                out.append(mm.start())
        except Exception:
            pass
    return out


def _has_strong_tc_cue(text: str) -> bool:
    return bool(_STRONG_TC_CUE_RE.search(text or ""))


def _has_soft_sc_cue(text: str) -> bool:
    return bool(_SOFT_SC_CUE_RE.search(text or ""))


def _context_score(ctx: str) -> float:
    score = 0.0
    if _has_strong_tc_cue(ctx):
        score += 8.0
    if _has_soft_sc_cue(ctx):
        score += 4.0
    if re.search(r"\b(?:observed|found|measured|determined|estimated|reaches|shows|exhibits)\b", ctx, re.I):
        score += 2.5
    if _BAD_NON_TC_RE.search(ctx):
        score -= 7.0
    return score


def _ultralow_allowed(val: float, ctx: str, material_status: str) -> bool:
    strong = _has_strong_tc_cue(ctx)
    if val < 0.5:
        return False
    if val < 1.5:
        return strong and not _BAD_NON_TC_RE.search(ctx)
    if val < 2.0 and material_status != "done":
        return strong and not _BAD_NON_TC_RE.search(ctx)
    return True


def _hard_reject_by_status(val: float, ctx: str, material_status: str, has_specific_material: bool) -> bool:
    strong = _has_strong_tc_cue(ctx)
    soft = _has_soft_sc_cue(ctx)
    bad = bool(_BAD_NON_TC_RE.search(ctx))

    if material_status != "done":
        if not strong:
            return True
        if val < 1.5:
            return True
        if val > 80.0 and not strong:
            return True
        if bad and not strong:
            return True
        return False

    if val < 0.5:
        return True
    if 0.5 <= val < 1.5 and not strong:
        return True
    if val > 140.0 and not strong and not has_specific_material:
        return True
    if bad and not (strong or soft):
        return True
    return False


def _extract_direct_tc_candidates_base(
        work: str,
        material_status: str,
        has_specific_material: bool,
):
    candidates = []
    patterns = list(_DIRECT_TC_PATTERNS)
    patterns.extend(_DIRECT_PATTERNS_LOCAL)

    seen = set()
    for pat in patterns:
        for m in pat.finditer(work):
            span_key = (m.start(), m.end(), m.group(1))
            if span_key in seen:
                continue
            seen.add(span_key)
            try:
                val = float(m.group(1))
            except Exception:
                continue
            if not _valid_fallback_temp_value(val):
                continue
            ctx = work[max(0, m.start() - 140): min(len(work), m.end() + 140)]
            if _range_context(work, m.start(), m.end(), ctx):
                continue
            if _hard_reject_by_status(val, ctx, material_status, has_specific_material):
                continue
            if not _ultralow_allowed(val, ctx, material_status):
                continue
            score = 100.0 + _context_score(ctx)
            if has_specific_material:
                score += 2.0
            candidates.append((score, val, m.start()))

    # Локальный fallback, Tc-маркер рядом с которым идет температура.
    clauses = re.split(r'(?<=[\.\;\:\!\?])\s+|\n+', work)
    offset = 0
    for clause in clauses:
        idx = work.find(clause, offset)
        if idx >= 0:
            offset = idx + len(clause)
        else:
            idx = 0
        if not clause or not _has_strong_tc_cue(clause):
            continue
        if _is_bad_context(clause):
            continue
        cue = _TC_CUE_RE.search(clause)
        if not cue:
            continue
        tail = clause[cue.end(): cue.end() + 80]
        m2 = _TEMP_NUMBER_K_RE.search(tail)
        if not m2:
            continue
        try:
            val = float(m2.group(1))
        except Exception:
            continue
        if not _valid_fallback_temp_value(val):
            continue
        global_start = idx + cue.end() + m2.start()
        global_end = idx + cue.end() + m2.end()
        ctx = work[max(0, global_start - 140): min(len(work), global_end + 140)]
        if _range_context(work, global_start, global_end, ctx):
            continue
        if _hard_reject_by_status(val, ctx, material_status, has_specific_material):
            continue
        if not _ultralow_allowed(val, ctx, material_status):
            continue
        score = 95.0 + _context_score(ctx)
        if has_specific_material:
            score += 2.0
        candidates.append((score, val, global_start))

    candidates.sort(key=lambda x: (-x[0], x[2]))
    return candidates


def _extract_general_candidates_base(
    work: str,
    material,
    material_status: str,
):
    has_specific_material = _material_is_specific(material, material_status)
    material_positions = _specific_material_positions(work, material) if has_specific_material else []
    out = []
    for m in _TEMP_NUMBER_K_RE.finditer(work):
        try:
            val = float(m.group(1))
        except Exception:
            continue
        if not _valid_fallback_temp_value(val):
            continue
        start_i, end_i = m.span()
        ctx = work[max(0, start_i - 160): min(len(work), end_i + 160)]
        if _range_context(work, start_i, end_i, ctx):
            continue
        if _is_bad_context(ctx):
            continue
        if _hard_reject_by_status(val, ctx, material_status, has_specific_material):
            continue
        if not _ultralow_allowed(val, ctx, material_status):
            continue

        score = _context_score(ctx)
        strong = _has_strong_tc_cue(ctx)
        soft = _has_soft_sc_cue(ctx)

        if material_status != "done":
            # строгий fallback
            if not strong:
                continue
            score += 5.0
            if val > 80.0:
                score -= 4.0
        else:
            # Если материал найден точно, допускаем более мягкий вариант
            if strong:
                score += 6.0
            elif soft:
                score += 2.0
            if material_positions:
                dist = min(abs(start_i - mp) for mp in material_positions)
                if dist <= 80:
                    score += 4.0
                elif dist <= 180:
                    score += 2.0

            # Дополнительная защита от слишком малых температур
            if val < 1.5:
                score -= 2.5
            elif val < 2.0:
                score -= 1.0

        out.append((score, val, start_i))

    out.sort(key=lambda x: (-x[0], x[2]))
    return out


def _extract_tc_K_base(text: str, material=None, material_status: str = None):
    if not text:
        return None

    if material_status is None:
        ranked_materials = extract_materials(text, with_counts=False, main_only=False)
        material, material_status = detect_material_status(text, ranked_materials)

    work = _strip_reference_tail_tc(text)
    has_specific_material = _material_is_specific(material, material_status)

    direct = _extract_direct_tc_candidates(work, material_status or "material_not_found", has_specific_material)
    if direct:
        return float(direct[0][1])

    general = _extract_general_candidates(work, material, material_status or "material_not_found")
    if not general:
        return None

    best_score, best_val, _ = general[0]

    if material_status != "done":
        if best_score < 8.0:
            return None
    else:
        if best_score < 1.5:
            return None

    return float(best_val)


# ------------------------ Фильтрация ложных Tc ------------------------

_FALSE_TC_CDW_PSEUDOGAP_RE_V13 = re.compile(
    r"\b(?:CDW|charge[-\s]?density\s+wave|density[-\s]?wave|pseudogap)\b",
    re.I,
)

_FALSE_TC_HC2_FIELD_RE_V13 = re.compile(
    r"\b(?:upper\s+critical\s+field|H\s*[_\-\{\(\[]?\s*c\s*2\s*[\}\)\]]?|Hc2|"
    r"magnetization\s+curves?|field\s+range|"
    r"extrapolat(?:e[sd]?|ing|ion(?:s)?)\s+(?:of\s+[^\.\n]{0,100}\s+)?(?:[^\.\n]{0,100}\s+)?to\s+zero)\b",
    re.I,
)

_FALSE_TC_PARAMETER_RE_V15 = re.compile(
    r"\b(?:"
    r"critical\s+temperature\s+parameter|"
    r"temperature\s+parameter|"
    r"Landau\s*[-–—]?\s*Ott|"
    r"mixed\s+state|"
    r"zero[-\s]+resistivity\s+(?:critical\s+)?temperature"
    r")\b",
    re.I,
)

_FALSE_TC_STAR_RE_V13 = re.compile(
    r"(?:"
    r"\bT\s*(?:\*|∗|⋆|⁎|﹡|\\ast)\s*c\b|"                   # T*c / T∗c
    r"\bT\s*(?:\^\s*(?:\*|∗)|<sup>\s*(?:\*|∗)\s*</sup>)|"  # T^*, T<sup>*</sup>
    r"\bT\s*[_\-\{\(\[]?\s*c\s*[\}\)\]]?\s*(?:\^\s*(?:\*|∗)|(?:\*|∗)|<sup>\s*(?:\*|∗)\s*</sup>)|"  # Tc*, T_c^*
    r"\bT\s*[_\-\{\(\[]?\s*onset\s*[\}\)\]]?"   # T_onset / Tonset
    r")",
    re.I,
)

_EXPLICIT_SC_TC_NEAR_VALUE_RE_V13 = re.compile(
    r"(?:"
    r"\bT\s*[_\-\{\(\[]?\s*c\s*[\}\)\]]?\s*(?:=|≈|~|:)?\s*\d+(?:\.\d+)?\s*K\b|"
    r"\bTc\s*(?:=|≈|~|:)?\s*\d+(?:\.\d+)?\s*K\b|"
    r"\bsuperconduct(?:ing|ivity)?\s+transition(?:\s+temperature)?[^\.\n]{0,50}\d+(?:\.\d+)?\s*K\b|"
    r"\bzero\s+resist(?:ance|ivity)\s+transition\s+temperature[^\.\n]{0,50}\d+(?:\.\d+)?\s*K\b"
    r")",
    re.I,
)


def _false_tc_context_window_v13(work: str, pos: int, radius: int = 260) -> str:
    if not work:
        return ""
    pos = max(0, min(len(work), int(pos or 0)))
    return work[max(0, pos - radius): min(len(work), pos + radius)]


def _false_tc_near_value_window_v13(work: str, pos: int, radius: int = 80) -> str:
    if not work:
        return ""
    pos = max(0, min(len(work), int(pos or 0)))
    return work[max(0, pos - radius): min(len(work), pos + radius)]


def _is_explicit_sc_tc_near_value_v13(work: str, pos: int) -> bool:
    near = _false_tc_near_value_window_v13(work, pos, radius=70)
    return bool(_EXPLICIT_SC_TC_NEAR_VALUE_RE_V13.search(near))


def _is_false_tc_context_v13(work: str, pos: int, value: float | None = None) -> bool:
    ctx = _false_tc_context_window_v13(work, pos)
    near = _false_tc_near_value_window_v13(work, pos, radius=90)
    if not ctx:
        return False

    if _FALSE_TC_STAR_RE_V13.search(ctx):
        return True

    if _FALSE_TC_PARAMETER_RE_V15.search(ctx):
        return True

    if _FALSE_TC_HC2_FIELD_RE_V13.search(ctx):
        return True

    if _FALSE_TC_CDW_PSEUDOGAP_RE_V13.search(near):
        if _is_explicit_sc_tc_near_value_v13(work, pos):
            return False
        try:
            if value is None or float(value) >= 20.0:
                return True
        except Exception:
            return True

    return False


def _filter_false_tc_candidates_v13(work: str, candidates):
    filtered = []
    for cand in candidates or []:
        try:
            _score, value, pos = cand
        except Exception:
            filtered.append(cand)
            continue
        if _is_false_tc_context_v13(work, pos, value):
            continue
        filtered.append(cand)
    return filtered


# ------------------------ Ограничение верхней границы Tc  ------------------------

_TC_MAX_K_NORMAL_PRESSURE_V14 = 160.0


def _filter_tc_upper_bound_candidates_v14(candidates):
    filtered = []
    for cand in candidates or []:
        try:
            _score, value, _pos = cand
            value_f = float(value)
        except Exception:
            filtered.append(cand)
            continue
        if value_f > _TC_MAX_K_NORMAL_PRESSURE_V14:
            continue
        filtered.append(cand)
    return filtered


def _extract_direct_tc_candidates(
    work: str,
    material_status: str,
    has_specific_material: bool,
):
    """
    Возвращает финальный список прямых-кандидатов Tc
    """

    candidates = _extract_direct_tc_candidates_base(
        work,
        material_status,
        has_specific_material,
    )
    candidates = _filter_false_tc_candidates_v13(work, candidates)
    candidates = _filter_tc_upper_bound_candidates_v14(candidates)

    return candidates


def _extract_general_candidates(work: str, material, material_status: str):
    """
    Возвращает финальный список общих-кандидатов Tc
    """

    candidates = _extract_general_candidates_base(
        work,
        material,
        material_status,
    )
    candidates = _filter_false_tc_candidates_v13(work, candidates)
    candidates = _filter_tc_upper_bound_candidates_v14(candidates)

    return candidates


# ------------------------ Финальная проверка ------------------------

_FALSE_TC_DOC_LANDAU_RE_V15 = re.compile(
    r"\bLandau\s*[-–—]?\s*Ott\b",
    re.I,
)

_FALSE_TC_DOC_FIELD_TOPIC_RE_V15 = re.compile(
    r"\b(?:upper\s+critical\s+field|H\s*[_\-\{\(\[]?\s*c\s*2\s*[\}\)\]]?|Hc2)\b",
    re.I,
)

_FALSE_TC_DOC_TSTAR_RE_V15 = re.compile(
    r"(?:"
    r"\bT\s*(?:\*|∗|⋆|⁎|﹡|\\ast)\s*c\b|"
    r"\bT\s*(?:\^\s*(?:\*|∗)|<sup>\s*(?:\*|∗)\s*</sup>)\s*c?\b|"
    r"\bT\s*[_\-\{\(\[]?\s*c\s*[\}\)\]]?\s*(?:\^\s*(?:\*|∗)|(?:\*|∗)|<sup>\s*(?:\*|∗)\s*</sup>)"
    r")",
    re.I,
)

_FALSE_TC_DOC_PARAMETER_RE_V15 = re.compile(
    r"\b(?:critical\s+temperature\s+parameter|temperature\s+parameter|mixed\s+state|"
    r"zero[-\s]+resistivity\s+(?:critical\s+)?temperature|"
    r"extrapolat(?:e[sd]?|ing|ion(?:s)?)\b|vanish(?:es|ed|ing)?\s+at)\b",
    re.I,
)

_FALSE_TC_DOC_DISAMBIGUATION_RE_V15 = re.compile(
    r"\b(?:above\s+the\s+zero[-\s]+resistivity|not\s+(?:the\s+)?complete\s+suppression|"
    r"not\s+(?:an?\s+)?ordinary\s+Tc|does\s+not\s+correspond|does\s+not\s+coincide|"
    r"mixed\s+state\s+disappears?|disappearance\s+of\s+the\s+mixed\s+state)\b",
    re.I,
)

_EXPLICIT_ORDINARY_TC_VALUE_RE_V15 = re.compile(
    r"(?:"
    r"\bT\s*[_\-\{\(\[]?\s*c\s*[\}\)\]]?\s*(?:=|≈|~|:)?\s*(?P<v1>\d+(?:\.\d+)?)\s*K\b|"
    r"\bTc\s*(?:=|≈|~|:)?\s*(?P<v2>\d+(?:\.\d+)?)\s*K\b|"
    r"\bsuperconduct(?:ing|ivity)?\s+transition(?:\s+temperature)?[^\.\n]{0,80}(?P<v3>\d+(?:\.\d+)?)\s*K\b|"
    r"\btransition\s+temperature[^\.\n]{0,80}(?P<v4>\d+(?:\.\d+)?)\s*K\b|"
    r"\bzero\s+resist(?:ance|ivity)\s+transition\s+temperature[^\.\n]{0,80}(?P<v5>\d+(?:\.\d+)?)\s*K\b"
    r")",
    re.I,
)


def _false_tc_document_head_v15(work: str, chars: int = 9000) -> str:
    if not work:
        return ""
    try:
        work = _strip_reference_tail_tc(work)
    except Exception:
        pass
    return work[:chars]


def _is_false_tc_document_topic_v15(work: str) -> bool:
    head = _false_tc_document_head_v15(work)
    if not head:
        return False

    has_landau = bool(_FALSE_TC_DOC_LANDAU_RE_V15.search(head))
    has_field = bool(_FALSE_TC_DOC_FIELD_TOPIC_RE_V15.search(head))
    has_tstar = bool(_FALSE_TC_DOC_TSTAR_RE_V15.search(head))
    has_param = bool(_FALSE_TC_DOC_PARAMETER_RE_V15.search(head))
    has_disambig = bool(_FALSE_TC_DOC_DISAMBIGUATION_RE_V15.search(head))

    # относятся к T*c или параметрам Hc2 или mixed, а не к обычной Tc.
    if has_landau and (has_field or has_tstar or has_param or has_disambig):
        return True
    if has_field and (has_tstar or has_param or has_disambig):
        return True
    if has_tstar and (has_param or has_disambig):
        return True

    return False


def _is_value_explicit_ordinary_tc_v15(work: str, value: float) -> bool:
    if value is None:
        return False
    try:
        target = float(value)
    except Exception:
        return False

    for m in _EXPLICIT_ORDINARY_TC_VALUE_RE_V15.finditer(work or ""):
        raw = next((m.group(name) for name in ("v1", "v2", "v3", "v4", "v5") if m.group(name)), None)
        if raw is None:
            continue
        try:
            found = float(raw)
        except Exception:
            continue
        if abs(found - target) > 1e-6:
            continue

        local = work[max(0, m.start() - 80): min(len(work), m.end() + 80)]

        if _FALSE_TC_STAR_RE_V13.search(local):
            continue
        if _FALSE_TC_PARAMETER_RE_V15.search(local):
            continue
        if _FALSE_TC_HC2_FIELD_RE_V13.search(local):
            continue
        if _FALSE_TC_DOC_LANDAU_RE_V15.search(local):
            continue
        return True

    return False


def extract_tc_K(text: str, material=None, material_status: str = None):
    if not text:
        return None

    work = _strip_reference_tail_tc(text)
    result = _extract_tc_K_base(
        text,
        material=material,
        material_status=material_status,
    )

    if result is None:
        return None

    if _is_false_tc_document_topic_v15(work) and not _is_value_explicit_ordinary_tc_v15(work, result):
        return None

    return result
