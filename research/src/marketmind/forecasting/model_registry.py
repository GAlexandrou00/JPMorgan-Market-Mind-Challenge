"""Eight target adapters, finite model-card search and reviewed plugin admission."""

from __future__ import annotations
from dataclasses import dataclass, field, replace
from typing import Any, Mapping
from .contracts import (
    content_hash,
    ParameterBasis,
    validate_parameter_registry,
    EvidenceClass,
)
from .model_families import (
    FitResult,
    fit_empirical,
    fit_count,
    fit_dirichlet,
    fit_location_scale,
    fit_path,
)

WINDOWS = {
    "monthly": (36, 60, 120),
    "quarterly": (20, 40, 80),
    "weekly": (52, 156, 260),
    "annual": (15, 30, "all"),
    "stage_paired": (15, 30, "all"),
    "daily": (252, 756, 1260),
}
FAMILIES = {
    "F1": ("release_error", ("E", "L")),
    "F2": ("level_change", ("E", "L")),
    "F3": ("categorical", ("D",)),
    "F4": ("document_count", ("E2", "D_TEMPLATE")),
    "F5": ("path_functional", ("E", "P")),
    "F6": ("paired_revision", ("E", "L")),
    "F7": ("snapshot_change", ("E", "L", "D")),
    "F8": ("ratio_share", ("E", "L", "D")),
}


@dataclass(frozen=True)
class ModelCard:
    model_id: str
    family: str
    engine: str
    target_hash: str
    frequency: str
    baseline_definition: str
    response_definition: str
    reporting_quantum: str = "0"
    physical_support: tuple[Any, Any] = (None, None)
    features: tuple[str, ...] = ()
    scale_feature: str | None = None
    setting: Mapping[str, Any] = field(default_factory=dict)
    primary_loss: str = "LOG_DENSITY"
    baseline: bool = True
    preregistration_hash: str | None = None
    evidence_class: str = "CURRENT_VINTAGE_PROXY"
    uncertainty_channels: tuple[str, ...] = ()
    version: str = "model_card_v1"

    def __post_init__(self):
        if self.evidence_class not in {v.value for v in EvidenceClass}:
            raise ValueError("Unknown scientific evidence class")
        if self.family not in FAMILIES or self.engine not in FAMILIES[self.family][1]:
            raise ValueError("Ineligible family/engine")
        if (
            self.frequency not in WINDOWS
            or len(self.features) > 2
            or not self.target_hash
            or not self.model_id
        ):
            raise ValueError("Invalid model card")
        if self.primary_loss not in {"LOG_MASS", "LOG_DENSITY", "CRPS", "RPS", "BRIER"}:
            raise ValueError("Proper primary loss required")
        if self.engine == "P" and self.primary_loss not in {"CRPS", "RPS"}:
            raise ValueError("P candidate set must preregister CRPS/RPS")
        if len(set(self.uncertainty_channels)) != len(self.uncertainty_channels):
            raise ValueError("Duplicate uncertainty channel")
        forbidden = {
            "answer",
            "stake",
            "confidence",
            "payout",
            "band",
            "bullseye",
            "partial",
            "payoff",
            "reward",
        }

        def check(value):
            if isinstance(value, Mapping):
                if any(
                    any(
                        key.lower() == term or key.lower().startswith(term + "_")
                        for term in forbidden
                    )
                    for key in value
                ):
                    raise ValueError("Payoff in scientific card")
                for v in value.values():
                    check(v)
            elif isinstance(value, (tuple, list)):
                for v in value:
                    check(v)

        check(self.setting)

    @property
    def card_hash(self):
        return content_hash(self)


def admissible_windows(frequency, n):
    if frequency not in WINDOWS:
        raise ValueError("Unknown target frequency")
    result = tuple(w for w in WINDOWS[frequency] if w == "all" or w <= n)
    return result if result else ("all",)


def validate_candidate_set(cards):
    cards = tuple(cards)
    if (
        not cards
        or len(cards) > 4
        or len({c.model_id for c in cards}) != len(cards)
        or not any(c.baseline for c in cards)
    ):
        raise ValueError("Baseline plus at most three unique challengers required")
    if (
        len({c.target_hash for c in cards}) != 1
        or len({c.primary_loss for c in cards}) != 1
    ):
        raise ValueError("All candidates need same target and predeclared primary loss")
    return content_hash(cards)


def eligibility(card, *, rows, metadata):
    """Scientific source/horizon/measurement guards; no rewards are accepted."""
    reasons = []
    n = len(rows)
    if metadata.get("target_hash") != card.target_hash:
        reasons.append("TARGET_MISMATCH")
    if not metadata.get("exact_definition", False):
        reasons.append("TARGET_DEFINITION_UNRESOLVED")
    required = {
        "F1": ("matched_forecaster", "matched_horizon", "matched_vintage"),
        "F2": ("same_perimeter", "matched_horizon"),
        "F3": ("same_categories", "same_denominator"),
        "F4": ("exact_text_scope", "parser_verified"),
        "F5": ("matched_horizon", "matched_resolution", "matched_calendar"),
        "F6": ("paired_first_publications", "same_stages", "same_season"),
        "F7": ("same_provider", "same_clock", "matched_horizon", "snapshot_history"),
        "F8": ("same_universe", "same_reporting_stage", "same_definition"),
    }[card.family]
    for key in required:
        if not metadata.get(key, False):
            reasons.append(key.upper() + "_UNVERIFIED")
    if card.engine == "L" and n < max(30, 10 * (1 + len(card.features))):
        reasons.append("L_TRAINING_INELIGIBLE")
    if card.engine == "L" and card.scale_feature and n < 60:
        reasons.append("L_SCALE_MIXTURE_INELIGIBLE")
    if card.engine == "P" and not metadata.get("full_support_path_plugin", False):
        reasons.append("TAIL_LIMITED_CONDITIONAL_ONLY")
    hard = [r for r in reasons if r != "TAIL_LIMITED_CONDITIONAL_ONLY"]
    return {
        "eligible": not hard,
        "central_eligible": not reasons,
        "reasons": reasons,
        "evidence_class": card.evidence_class,
        "raw_n": n,
        "prior_sensitive": n < 8,
    }


def fit_card(
    card,
    rows,
    *,
    baseline=0,
    metadata,
    manifest_hash,
    row_ids,
    fit_origin,
    inner_origins=0,
    **inputs,
):
    """Admitted complete scientific fit plus an auditable basis for every parameter."""
    e = eligibility(card, rows=rows, metadata=metadata)
    if not e["eligible"]:
        raise ValueError(";".join(e["reasons"]))
    rows = tuple(rows)
    row_ids = tuple(row_ids)
    if len(row_ids) != len(rows):
        raise ValueError("Exact fit row identities required")
    raw_n = len(rows)
    excluded = []
    options = dict(card.setting)
    options.update(inputs)
    window = options.pop("window", None)
    if window is not None and window != "all" and window not in WINDOWS[card.frequency]:
        raise ValueError("Window is outside the preregistered frequency grid")
    if window is None and inner_origins < 12 and card.engine in {"E", "E2", "L"}:
        available = admissible_windows(card.frequency, len(rows))
        window = "all" if "all" in available else max(available)
    if window not in {None, "all"}:
        if type(window) is not int or window > len(rows):
            raise ValueError("Complete declared training window required")
        excluded = list(row_ids[:-window])
        rows = rows[-window:]
        row_ids = row_ids[-window:]
        for feature in (
            "center_features",
            "scale_values",
            "reporting_values",
            "training_levels",
        ):
            if feature in options:
                options[feature] = options[feature][-window:]
    if card.engine in {"E", "L"}:
        options.update(
            baseline=baseline,
            reporting_quantum=card.reporting_quantum,
            support=card.physical_support,
        )
    options["inner_origins"] = inner_origins
    function = {
        "E": fit_empirical,
        "E2": fit_count,
        "D": fit_dirichlet,
        "L": fit_location_scale,
        "P": fit_path,
    }.get(card.engine)
    if function is None:
        raise ValueError("Template mixture requires explicit branch laws")
    fit = function(rows, **options)
    defaults = {
        "bandwidth_factor",
        "gamma",
        "df",
        "s_floor",
        "transform",
        "functional",
        "horizon",
        "block_length",
        "recipe_version",
        "underlying_law",
        "weights",
        "support",
        "category_support",
        "support_conditioning",
        "kernel_rule",
        "upper",
        "reporting_approximation_limit",
        "volatility_floor",
        "volatility_window",
    }
    priors = {"alpha0", "prior", "tau", "a0", "b0", "V0", "gamma_prior", "gamma_grid"}
    records = []
    for key, value in fit.parameters.items():
        default = key in defaults or key == "window"
        supplied = key in {"baseline", "current_close"} or (
            key == "current_volatility"
            and fit.diagnostics.get("volatility_feature_mode")
            == "SUPPLIED_PRIOR_OBSERVABLE"
        )
        basis = (
            "JUDGMENT"
            if supplied
            else "PREDECLARED_PRIOR"
            if key in priors
            else "DESIGN_DEFAULT"
            if default
            else "ESTIMATED"
        )
        rationale = (
            "Current scientific anchor supplied in input; no historical estimator or calibrated value claimed"
            if supplied
            else "Versioned predeclared recipe convention/prior"
            if default or key in priors
            else "Computed by the named estimator from admitted eligible scientific rows"
        )
        override = metadata.get("parameter_basis", {}).get(key)
        if override:
            records.append(ParameterBasis(**override))
            continue
        records.append(
            ParameterBasis(
                key,
                card.card_hash,
                value,
                "model_units",
                "model_parameter",
                basis,
                tuple([manifest_hash, *row_ids]) if basis == "ESTIMATED" else (),
                card.engine + "_v1"
                if basis == "ESTIMATED"
                else "MODEL_LIBRARY_v3"
                if default or key in priors
                else None,
                fit_origin if basis == "ESTIMATED" else None,
                "INTEGRATED"
                if card.engine in {"D", "L"}
                else "REFERENCE_CLASS_SENSITIVITY",
                rationale,
                (),
                None,
            )
        )
    validate_parameter_registry(fit.parameters, records, card.uncertainty_channels)
    evidence = (
        card.evidence_class
        if card.evidence_class != "REALTIME_EVALUATED"
        else "SPARSE_PROVISIONAL"
    )
    return replace(
        fit,
        evidence_class=evidence,
        parameter_basis=tuple(__import__("dataclasses").asdict(r) for r in records),
        diagnostics={
            **fit.diagnostics,
            "raw_n": raw_n,
            "window_excluded_row_ids": excluded,
            "eligibility": e,
            "card_hash": card.card_hash,
            "manifest_hash": manifest_hash,
            "fit_is_not_evaluation": True,
        },
    )


@dataclass(frozen=True)
class PluginContract:
    plugin_id: str
    source_hash: str
    entry_point: str
    likelihood_or_algorithm: str
    priors: str
    eligibility: str
    baseline: str
    support_and_moment_proof: str
    uncertainty_law: str
    nested_evaluation_plan: str
    negative_cases: tuple[str, ...]
    implementation_scope: tuple[str, ...]
    independent_review_ref: str

    def __post_init__(self):
        if any(not v for v in self.__dict__.values()) or len(self.source_hash) != 64:
            raise ValueError("Complete reviewed scoped plugin contract required")
        if "/" in self.entry_point or ".." in self.entry_point:
            raise ValueError("Registered entry point identifier required")


def template_mixture(branch_fits, weights):
    """Known explicit regime mixture; no automatic novelty weight or source-count weight."""
    from .ensemble import combine

    if not weights or set(branch_fits) != set(weights):
        raise ValueError("Complete regime branch weights required")
    laws = [branch_fits[k].law for k in weights]
    if not all(hasattr(law, "values") for law in laws):
        raise ValueError(
            "Analytic template mixture requires registered analytic mixture"
        )
    # Canonical ensemble accepts (distribution, weight) pairs.
    return combine({k: branch_fits[k].law for k in weights}, weights).distribution
