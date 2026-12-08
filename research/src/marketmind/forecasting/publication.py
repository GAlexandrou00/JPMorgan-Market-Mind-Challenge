"""Scientific publication/void branch, frozen independently of payoff mechanics."""

from dataclasses import asdict
from decimal import Decimal, localcontext
from .contracts import ParameterBasis, strict_from_mapping, canonical, content_hash
from ..models import decimal


def compile_publication_branch(
    void_probability=None,
    parameter_basis=None,
    scope_hash=None,
    status_recipe=None,
    fit_origin=None,
):
    """No unknown probability becomes zero. Conditional valid laws stay useful.

    A scalar judgment/prior is allowed with an explicit basis. Empirical estimates
    require the registered finite status recipe so numerical evidence is executed.
    """
    if void_probability is None and status_recipe is None:
        if parameter_basis is not None:
            raise ValueError("Unknown void mass cannot carry a fabricated scalar basis")
        result = {
            "kind": "publication_status_v1",
            "void_probability": None,
            "valid_resolution_probability": None,
            "basis": None,
            "status": "UNKNOWN_UNCONDITIONAL",
            "conditional_case": "GIVEN_VALID_RESOLUTION",
            "integration_location": "PUBLICATION_BRANCH",
            "predictive_calibration_claimed": False,
        }
    else:
        derived = None
        if status_recipe is not None:
            from .model_families import law_from_recipe, law_recipe

            if (
                not isinstance(status_recipe, dict)
                or status_recipe.get("type") != "registered_recipe"
                or status_recipe.get("engine") != "D"
            ):
                raise ValueError(
                    "Publication status estimation requires the registered D recipe"
                )
            law = law_from_recipe(status_recipe)
            if set(law.values) != {Decimal(0), Decimal(1)}:
                raise ValueError("Status support must be valid=0, void=1")
            derived = sum(
                (w for v, w in zip(law.values, law.weights) if v == 1), Decimal(0)
            )
            probability = (
                derived if void_probability is None else decimal(void_probability)
            )
            if probability != derived:
                raise ValueError("Void probability differs from executed status recipe")
            basis = {
                "parameter_id": "void_probability",
                "scope_model_hash": scope_hash,
                "value_or_distribution_ref": str(probability),
                "units": "probability",
                "role": "PUBLICATION_STATUS_PROBABILITY",
                "basis": "ESTIMATED",
                "estimator_or_prior_version": "D_v1_POSTERIOR_PREDICTIVE",
                "data_manifest_and_rows": [content_hash(status_recipe)],
                "fit_origin": fit_origin,
                "uncertainty_method_or_absence": "SINGLE_FUTURE_STATUS_POSTERIOR_PREDICTIVE_INTEGRATED_ONCE",
                "rationale": "Computed by the frozen finite publication-status recipe",
                "integration_location": "PUBLICATION_BRANCH",
            }
            basis = canonical(asdict(strict_from_mapping(ParameterBasis, basis)))
        else:
            probability = decimal(void_probability)
            if parameter_basis is None:
                raise ValueError(
                    "Explicit void probability requires influential ParameterBasis"
                )
            rec = strict_from_mapping(ParameterBasis, parameter_basis)
            if (
                rec.parameter_id != "void_probability"
                or rec.units != "probability"
                or rec.role != "PUBLICATION_STATUS_PROBABILITY"
            ):
                raise ValueError(
                    "Publication branch requires its own registered probability parameter"
                )
            if scope_hash is not None and rec.scope_model_hash != scope_hash:
                raise ValueError(
                    "Publication basis scope differs from scientific target"
                )
            if decimal(rec.value_or_distribution_ref) != probability:
                raise ValueError(
                    "Publication basis scalar does not match its branch law"
                )
            if rec.basis == "ESTIMATED":
                raise ValueError(
                    "Data-estimated publication mass requires an executed status recipe"
                )
            if rec.basis == "SENSITIVITY_ONLY":
                raise ValueError(
                    "Sensitivity-only status mass cannot become the central law"
                )
            if rec.integration_location != "PUBLICATION_BRANCH":
                raise ValueError(
                    "Publication uncertainty integration location must be explicit"
                )
            basis = canonical(asdict(rec))
        if not 0 <= probability <= 1:
            raise ValueError("Invalid publication status probability")
        with localcontext() as ctx:
            ctx.prec = max(60, -probability.as_tuple().exponent + 20)
            valid = str(1 - probability)
        result = {
            "kind": "publication_status_v1",
            "void_probability": str(probability),
            "valid_resolution_probability": valid,
            "basis": basis,
            "status": "ESTIMATED_STATUS_RECIPE"
            if derived is not None
            else basis["basis"],
            "conditional_case": None,
            "integration_location": "PUBLICATION_BRANCH",
            "predictive_calibration_claimed": False,
        }
        if status_recipe is not None:
            result["status_recipe"] = status_recipe
    result["branch_hash"] = content_hash(result)
    return result


def predictive_package_hash(outcome_law, publication_branch):
    return content_hash(
        {"outcome_law": outcome_law, "publication_branch": publication_branch}
    )
