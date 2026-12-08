"""Mandatory numerical handlers using the forecasting repository's canonical code.

No model text becomes a calculated number, approval, or operational entry.
"""

from __future__ import annotations
from dataclasses import asdict
from decimal import Decimal
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
import tempfile

from .contracts import HandlerResult, digest, now


def json_value(value):
    if isinstance(value, dict):
        return {str(k): json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_value(v) for v in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (Decimal, float)):
        return str(value)
    return value


def _question(ctx):
    q = ctx.question
    if q is None:
        raise ValueError("Scientific handler requires configured question")
    return q


def _target_hash(q):
    from .contracts import semantic_target_hash

    return semantic_target_hash(q["target"])


def _recipe(q):
    model = q.get("model")
    if model:
        return {
            "type": "registered_recipe",
            "engine": model["engine"],
            "version": 1,
            "inputs": model["inputs"],
        }
    if q.get("law"):
        return q["law"]
    raise ValueError("PREDICTIVE_LAW_UNAVAILABLE")


def _publication_branch(q):
    from marketmind.forecasting.publication import compile_publication_branch

    return compile_publication_branch(
        q.get("void_probability"),
        q.get("void_parameter_basis"),
        _target_hash(q),
        q.get("publication_status_recipe"),
        fit_origin=q["target"]["information_cutoff"],
    )


def _fit(q):
    """Fit through the reviewed library; finite analyst laws remain judgmental."""
    from marketmind.forecasting.proposal import resolve_law
    from marketmind.forecasting.model_families import law_recipe, apply_reporting
    from marketmind.forecasting.model_registry import ModelCard, fit_card

    recipe = _recipe(q)
    model = q.get("model")
    if not model:
        law = resolve_law(recipe)
        if not q.get("parameter_basis"):
            raise ValueError("Judgmental law requires influential parameter basis")
        return {
            "law": recipe,
            "recipe": recipe,
            "parameters": {
                r["parameter_id"]: r["value_or_distribution_ref"]
                for r in q["parameter_basis"]
            },
            "parameter_basis": q["parameter_basis"],
            "diagnostics": {"judgmental": True},
            "evidence_class": "JUDGMENTAL",
            "fit_hash": digest(recipe),
        }
    engine = model["engine"]
    inputs = dict(model["inputs"])
    selection = None
    inner_origins = 0
    if q.get("evaluation_recipes") and q.get("evaluation_cases"):
        from marketmind.forecasting.model_validation import (
            ForecastCase,
            RecipeSetting,
            select_current,
        )

        cases = [ForecastCase(**r) for r in q["evaluation_cases"]]
        recipes = [RecipeSetting(**r) for r in q["evaluation_recipes"]]
        _, selection, _ = select_current(
            cases,
            recipes,
            current_origin=q["target"]["information_cutoff"],
            current_baseline=inputs.get("baseline", 0),
            current_features=inputs.get("current_features", ()),
            current_scale_feature=inputs.get("current_scale"),
            primary_loss=model.get(
                "primary_loss", "LOG_MASS" if engine in {"D", "E2"} else "LOG_DENSITY"
            ),
            reporting_quantum=inputs.get("reporting_quantum", 0),
            horizon=q.get("horizon", 1),
            exploratory=q.get("exploratory", False),
        )
        selected = next(r for r in recipes if r.model_id == selection.selected_recipe)
        selected_settings = dict(selection.metric_summaries["chosen_setting"])
        selected_settings.pop("conditional_scale", None)
        inputs.update(selected_settings)
        engine = selected.engine
        inner_origins = len(selection.common_inner_row_ids)
        if selected.window is not None:
            inputs["window"] = selected.window
    input_key = {
        "E": "responses",
        "L": "responses",
        "D": "observations",
        "E2": "counts",
        "P": "ohlc",
    }[engine]
    values = inputs.pop(input_key)
    row_ids = model.get("row_ids", [str(i) for i in range(len(values))])
    window = inputs.get("window")
    if window is not None:
        inputs.pop("window")
        if len(values) < window:
            raise ValueError("Selected current fit window unavailable")
        values = values[-window:]
        row_ids = row_ids[-window:]
        for feature in ("center_features", "scale_values"):
            if feature in inputs:
                inputs[feature] = inputs[feature][-window:]
    allowed_options = {
        "E": {
            "baseline",
            "reporting_quantum",
            "bandwidth_factor",
            "scale_values",
            "current_scale",
            "gamma",
            "support",
            "floor_scale",
        },
        "L": {
            "baseline",
            "reporting_quantum",
            "center_features",
            "current_features",
            "scale_values",
            "current_scale",
            "tau",
            "support",
            "transform",
            "reporting_values",
            "training_levels",
            "floor_scale",
        },
        "D": {"support", "alpha0", "prior"},
        "E2": {"bandwidth_factor", "upper"},
        "P": {
            "horizon",
            "current_close",
            "block_length",
            "gamma",
            "current_volatility",
            "block_volatilities",
            "functional",
            "seed",
            "sessions",
            "source_resolution",
            "target_resolution",
            "exact_sequence_cap",
            "max_draws",
            "training_scale",
        },
    }[engine]
    unregistered = set(inputs) - allowed_options
    if unregistered and (selection is None or engine == model["engine"]):
        raise ValueError(
            "Unregistered influential scientific parameters: "
            + ",".join(sorted(unregistered))
        )
    inputs = {k: v for k, v in inputs.items() if k in allowed_options}
    support = (
        tuple(inputs.pop("support", (None, None)))
        if engine in {"E", "L"}
        else (None, None)
    )
    baseline = inputs.pop("baseline", 0)
    recipe_inputs = {input_key: values, **inputs, "inner_origins": inner_origins}
    if engine in {"E", "L"}:
        recipe_inputs.update(baseline=baseline, support=support)
    recipe = {
        "type": "registered_recipe",
        "engine": engine,
        "version": 1,
        "inputs": recipe_inputs,
    }
    response_definition = {
        "F1": "ACTUAL_FIRST_MINUS_FROZEN_FORECAST",
        "F2": "SIGNED_EXACT_HORIZON_CHANGE",
        "F3": "EXACT_FINITE_CATEGORY",
        "F4": "DIRECT_REPORTED_COUNT",
        "F5": "EXACT_PATH_FUNCTIONAL",
        "F6": "LATER_FIRST_PUBLICATION_MINUS_EARLIER_STAGE",
        "F7": "SAME_PROVIDER_TARGET_SNAPSHOT_MINUS_ORIGIN",
        "F8": "EXACT_REPORTED_RATIO_OR_SHARE",
    }[model["family"]]
    card = ModelCard(
        model.get("model_id", "baseline_" + engine),
        model["family"],
        engine,
        _target_hash(q),
        model.get("frequency", "monthly"),
        "FROZEN_EXACT_ADAPTER",
        response_definition,
        reporting_quantum=str(inputs.pop("reporting_quantum", 0)),
        physical_support=support,
        setting=inputs,
        primary_loss=model.get(
            "primary_loss", "LOG_MASS" if engine in {"D", "E2"} else "LOG_DENSITY"
        ),
        evidence_class=model.get("evidence_class", "SPARSE_PROVISIONAL"),
    )
    metadata = dict(model.get("metadata", {}))
    metadata["target_hash"] = _target_hash(q)
    fit = fit_card(
        card,
        values,
        baseline=baseline,
        metadata=metadata,
        manifest_hash=digest(recipe_inputs),
        row_ids=row_ids,
        fit_origin=q["target"]["information_cutoff"],
        inner_origins=inner_origins,
    )
    excluded = set(fit.diagnostics.get("window_excluded_row_ids", ()))
    if excluded:
        admitted_indices = [i for i, rid in enumerate(row_ids) if rid not in excluded]
        recipe_inputs[input_key] = [values[i] for i in admitted_indices]
        for feature in (
            "center_features",
            "scale_values",
            "reporting_values",
            "training_levels",
        ):
            if feature in recipe_inputs:
                recipe_inputs[feature] = [
                    recipe_inputs[feature][i] for i in admitted_indices
                ]
    reported = apply_reporting(
        fit.law,
        q["target"].get("reporting_rule"),
        outcome_space=model.get(
            "outcome_space", "LATENT" if engine in {"E", "L", "P"} else "REPORTED"
        ),
    )
    payload = json_value(
        {
            "law": law_recipe(reported),
            "recipe": recipe,
            "parameters": fit.parameters,
            "parameter_basis": fit.parameter_basis,
            "diagnostics": fit.diagnostics,
            "evidence_class": fit.evidence_class,
            "fit_hash": fit.fit_hash,
            "card": asdict(card),
            "selection_receipt": None if selection is None else asdict(selection),
        }
    )
    if q.get("scenario_tree"):
        from marketmind.forecasting.model_families import (
            compile_scenario_tree,
            scenario_parameter_values,
        )
        from marketmind.forecasting.contracts import (
            ParameterBasis,
            validate_parameter_registry,
            canonical_bytes,
        )

        mixture, leaves = compile_scenario_tree(q["scenario_tree"])
        parameters = scenario_parameter_values(q["scenario_tree"])
        records = [ParameterBasis(**r) for r in q.get("scenario_parameter_basis", [])]
        validate_parameter_registry(parameters, records)
        for record in records:
            if canonical_bytes(record.value_or_distribution_ref) != canonical_bytes(
                parameters[record.parameter_id]
            ):
                raise ValueError(
                    "Scenario parameter basis does not match its influential value"
                )
        if q.get("scenario_outcome_space") not in {"LATENT", "REPORTED"}:
            raise ValueError(
                "Scenario outcome space must be explicit to prevent double reporting"
            )
        resolved = apply_reporting(
            mixture,
            q["target"].get("reporting_rule"),
            outcome_space=q["scenario_outcome_space"],
        )
        payload["law"] = json_value(law_recipe(resolved))
        payload["parameters"].update(json_value(parameters))
        payload["parameter_basis"].extend(json_value([asdict(r) for r in records]))
        payload["diagnostics"]["scenario_leaf_probabilities"] = json_value(leaves)
        payload["diagnostics"]["scenario_integration"] = (
            "LOCALLY_NORMALIZED_COMPLETE_BRANCHES_ONCE"
        )
        payload["fit_hash"] = digest(
            {
                "fit": payload["fit_hash"],
                "scenario_tree": q["scenario_tree"],
                "law": payload["law"],
            }
        )
    payload["parameter_basis"] = _current_parameter_basis(q, payload)
    return payload


def _current_parameter_basis(q, fit):
    """Revalidate/rebind analytical basis labels without pretending to refit a law."""
    from marketmind.forecasting.contracts import ParameterBasis, canonical_bytes
    from marketmind.models import decimal

    def normalize(value):
        if isinstance(value, dict):
            return {k: normalize(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [normalize(v) for v in value]
        if value is None or isinstance(value, bool):
            return value
        try:
            return decimal(value)
        except ValueError:
            return value

    records = {r["parameter_id"]: dict(r) for r in fit["parameter_basis"]}
    overrides = q.get("model", {}).get("metadata", {}).get("parameter_basis", {})
    for key, raw in overrides.items():
        record = ParameterBasis(**raw)
        if (
            key != record.parameter_id
            or key not in fit["parameters"]
            or key not in records
        ):
            raise ValueError(
                "Parameter basis override refers to an unregistered influential parameter"
            )
        if canonical_bytes(
            normalize(record.value_or_distribution_ref)
        ) != canonical_bytes(normalize(fit["parameters"][key])):
            raise ValueError(
                "Parameter basis cannot change a numerical value; revise scientific inputs and refit"
            )
        if record.scope_model_hash != records[key]["scope_model_hash"]:
            raise ValueError("Parameter basis override model scope mismatch")
        records[key] = json_value(asdict(record))
    scenario_ids = {key for key in fit["parameters"] if key.startswith("scenario.")}
    if scenario_ids:
        from marketmind.forecasting.contracts import validate_parameter_registry

        supplied = [ParameterBasis(**r) for r in q.get("scenario_parameter_basis", [])]
        validate_parameter_registry(scenario_ids, supplied)
        for record in supplied:
            key = record.parameter_id
            if canonical_bytes(
                normalize(record.value_or_distribution_ref)
            ) != canonical_bytes(normalize(fit["parameters"][key])):
                raise ValueError(
                    "Scenario parameter basis differs from the consumed scientific value"
                )
            records[key] = json_value(asdict(record))
    return list(records.values())


def _scientific_inputs(q):
    """Bind fit arrays to the eligible canonical dataset, not a parallel raw array."""
    from .contracts import instant
    from .views import SCIENTIFIC_FIELDS
    from copy import deepcopy

    clean = deepcopy(q)
    model = clean.get("model")
    rows = clean.get("dataset", {}).get("rows", clean.get("rows", []))
    scientific_rows = []
    if model:
        from marketmind.forecasting.contracts import ParameterBasis

        for key, raw in model.get("metadata", {}).get("parameter_basis", {}).items():
            record = ParameterBasis(**raw)
            if key != record.parameter_id:
                raise ValueError("Parameter basis identity mismatch")
        if model.get("evidence_class") == "REALTIME_EVALUATED":
            model["evidence_class"] = "SPARSE_PROVISIONAL"
    if model and rows:
        from marketmind.forecasting.datasets import transform_target_rows

        key = {
            "E": "responses",
            "L": "responses",
            "D": "observations",
            "E2": "counts",
            "P": "ohlc",
        }[model["engine"]]
        raw_ids = [r.get("row_id", str(i)) for i, r in enumerate(rows)]
        ids = model.get("row_ids", raw_ids)
        if (
            len(set(raw_ids)) != len(raw_ids)
            or len(set(ids)) != len(ids)
            or any(i not in raw_ids for i in ids)
        ):
            raise ValueError(
                "Model array row identities do not match scientific dataset"
            )
        cutoff = instant(q["target"]["information_cutoff"])
        admitted_rows = [
            r
            for r in rows
            if (not r.get("available_at") or instant(r["available_at"]) <= cutoff)
            and (
                not r.get("observed_at")
                or instant(r["observed_at"]) <= cutoff
                or r.get("kind") == "EXTERNAL_FORECAST"
            )
        ]
        transformed, transform_receipt = transform_target_rows(
            admitted_rows, q["target"], adapter=clean.get("dataset", {}).get("adapter")
        )
        rows = list(transformed)
        if "dataset" in clean:
            clean["dataset"]["rows"] = rows
        else:
            clean["rows"] = rows
        indexed = {r.get("row_id", str(i)): r for i, r in enumerate(rows)}
        if key not in model["inputs"] and model["engine"] != "P":
            ids = [i for i in ids if i in indexed]
            model["inputs"][key] = [indexed[i]["value"] for i in ids]
        else:
            if len(model["inputs"][key]) != len(ids):
                raise ValueError("Unaligned scientific model array")
            initial = [i for i, rid in enumerate(ids) if rid in indexed]
            for name in (
                key,
                "center_features",
                "scale_values",
                "block_volatilities",
                "training_levels",
                "reporting_values",
            ):
                if name in model["inputs"]:
                    if len(model["inputs"][name]) != len(ids):
                        raise ValueError("Unaligned scientific feature array")
                    model["inputs"][name] = [model["inputs"][name][i] for i in initial]
            ids = [ids[i] for i in initial]
        values = model["inputs"][key]
        if len(indexed) != len(rows) or len(ids) != len(values):
            raise ValueError(
                "Model array row identities do not match scientific dataset"
            )
        from marketmind.forecasting.contracts import canonical_bytes as scientific_bytes

        def numeric_projection(value):
            if isinstance(value, (list, tuple)):
                return [numeric_projection(v) for v in value]
            from marketmind.models import decimal

            return decimal(value)

        if any(
            scientific_bytes(numeric_projection(indexed[rid].get("value")))
            != scientific_bytes(numeric_projection(value))
            for rid, value in zip(ids, values)
        ):
            raise ValueError("Model values do not match declared scientific rows")
        cutoff = instant(q["target"]["information_cutoff"])
        indices = []
        for index, rid in enumerate(ids):
            row = indexed[rid]
            available = row.get("available_at")
            observed = row.get("observed_at")
            if available and instant(available) > cutoff:
                continue
            if (
                observed
                and instant(observed) > cutoff
                and row.get("kind") != "EXTERNAL_FORECAST"
            ):
                continue
            if any(
                not f.get("available_at")
                or instant(f["available_at"])
                > instant(row.get("origin", q["target"]["information_cutoff"]))
                for f in row.get("features", [])
            ):
                continue
            if row.get("unit"):
                from marketmind.forecasting.contracts import unit_conversion_factor

                if (
                    unit_conversion_factor(
                        row["unit"],
                        q["target"].get("physical_unit", q["target"].get("unit")),
                    )
                    != 1
                ):
                    raise ValueError(
                        "Model input row must carry already transformed target units"
                    )
            indices.append(index)
            scientific_rows.append(
                {
                    k: row.get(k)
                    for k in (
                        "row_id",
                        "value",
                        "available_at",
                        "availability_status",
                        "vintage_evidence",
                        "observed_at",
                        "features",
                        "source_match_status",
                        "transform_method",
                    )
                }
            )
        if not indices:
            raise ValueError("No eligible scientific training rows")
        for name in (key, "center_features", "scale_values", "block_volatilities"):
            if name in model["inputs"]:
                array = model["inputs"][name]
                if len(array) != len(values):
                    raise ValueError("Unaligned scientific feature array")
                model["inputs"][name] = [array[i] for i in indices]
        model["row_ids"] = [ids[i] for i in indices]
        if any(
            not r.get("available_at")
            or r.get("vintage_evidence") != "VERIFIED_ORIGINAL"
            or (r.get("source_match_status") or "").startswith("PROXY")
            for r in scientific_rows
        ):
            model["evidence_class"] = "CURRENT_VINTAGE_PROXY"
    # Acquisition/source locators remain receipt lineage; consumed numeric values,
    # availability and vintage gates determine the scientific computation key.
    from marketmind.forecasting.contracts import semantic_target_projection

    target = {"scientific_target_hash": _target_hash(q)}
    model_key = (
        None
        if not model
        else {
            "engine": model["engine"],
            "family": model["family"],
            "inputs": model["inputs"],
            "frequency": model.get("frequency"),
            "primary_loss": model.get("primary_loss"),
            "outcome_space": model.get("outcome_space"),
            "row_ids": model.get("row_ids"),
            "evidence_class": model.get("evidence_class"),
        }
    )
    current_cutoff = instant(q["target"]["information_cutoff"])
    selection_cases = [
        r
        for r in q.get("evaluation_cases", [])
        if instant(r["origin"]) < current_cutoff
        and instant(r["target_available_at"]) <= current_cutoff
    ]
    return clean, {
        "target": target,
        "model": model_key,
        "rows": scientific_rows,
        "law": q.get("law"),
        "publication_branch_inputs": {
            "void_probability": q.get("void_probability"),
            "parameter_basis": q.get("void_parameter_basis"),
            "status_recipe": q.get("publication_status_recipe"),
        },
        "scenario_tree": q.get("scenario_tree"),
        "scenario_outcome_space": q.get("scenario_outcome_space"),
        "scenario_parameter_basis": [
            {
                "parameter_id": r.get("parameter_id"),
                "value_or_distribution_ref": r.get("value_or_distribution_ref"),
                "basis": r.get("basis"),
            }
            for r in q.get("scenario_parameter_basis", [])
        ],
        "selection_cases": selection_cases,
        "selection_recipes": q.get("evaluation_recipes", []),
        "exploratory": q.get("exploratory", False),
        "horizon": q.get("horizon", 1),
        "parameters": [
            {
                "parameter_id": r.get("parameter_id"),
                "value_or_distribution_ref": r.get("value_or_distribution_ref"),
                "basis": r.get("basis"),
            }
            for r in q.get("parameter_basis", [])
        ],
    }


def _frozen(ctx):
    """Immutable numeric memo uses only consumed science, never payoff lineage."""
    q, scientific_input = _scientific_inputs(_question(ctx))
    model = q.get("model")
    if model:
        from marketmind.forecasting.model_registry import ModelCard, eligibility

        card = ModelCard(
            model.get("model_id", "baseline_" + model["engine"]),
            model["family"],
            model["engine"],
            _target_hash(q),
            model.get("frequency", "monthly"),
            "FROZEN_EXACT_ADAPTER",
            "ACTUAL_MINUS_BASELINE",
            primary_loss=model.get(
                "primary_loss", "CRPS" if model["engine"] == "P" else "LOG_DENSITY"
            ),
        )
        key = {
            "E": "responses",
            "L": "responses",
            "D": "observations",
            "E2": "counts",
            "P": "ohlc",
        }[model["engine"]]
        current_gate = eligibility(
            card,
            rows=model["inputs"][key],
            metadata=dict(model.get("metadata", {}), target_hash=_target_hash(q)),
        )
        if not current_gate["eligible"]:
            raise ValueError(
                "Current scientific gate failed: " + ",".join(current_gate["reasons"])
            )
        if model["engine"] == "P":
            raise ValueError("P_TAIL_LIMITED_CHALLENGER_NOT_CENTRAL")
    from marketmind.forecasting import (
        model_families,
        model_registry,
        model_validation,
        contracts,
        distributions,
        ensemble,
    )
    import numpy, scipy

    code_modules = (
        model_families,
        model_registry,
        model_validation,
        contracts,
        distributions,
        ensemble,
        sys.modules[__name__],
    )
    code_hashes = {
        module.__name__: hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
        for module in code_modules
    }
    conditional_fit_input = {
        k: v for k, v in scientific_input.items() if k != "publication_branch_inputs"
    }
    key = digest(
        {
            "scientific_input": conditional_fit_input,
            "code": code_hashes,
            "environment": {
                "python": sys.version,
                "numpy": numpy.__version__,
                "scipy": scipy.__version__,
            },
            "seed": 0,
        }
    )
    root = ctx.state_root / "scientific-cache"
    root.mkdir(exist_ok=True)
    path = root / (key + ".json")
    if path.is_symlink():
        raise ValueError("Scientific cache symlink")
    if path.exists():
        value = json.loads(path.read_text())
        if value["scientific_computation_key"] != key:
            raise ValueError("Cache mismatch")
        value["parameter_basis"] = _current_parameter_basis(q, value)
        return value | {
            "checked_at": ctx.accepted_at,
            "reuse": "REVALIDATED_NUMERICAL_REUSE",
        }
    fit = _fit(q)
    value = fit | {
        "scientific_computation_key": key,
        "computed_at": ctx.accepted_at,
        "checked_at": ctx.accepted_at,
        "reuse": "COMPUTED",
    }
    raw = json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()
    import os

    fd, temp = tempfile.mkstemp(prefix=".scientific-", dir=root)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.link(temp, path)
        except FileExistsError:
            if path.read_bytes() != raw:
                raise ValueError("Concurrent scientific cache differs")
    finally:
        os.unlink(temp)
    return value


def _calculation(ctx, fit=None):
    from marketmind.forecasting.proposal import calculate_proposal_question

    q = _question(ctx)
    fit = fit or _frozen(ctx)
    return calculate_proposal_question(
        q
        | {
            "law": fit["law"],
            "target_hash": _target_hash(q),
            "data_hash": digest(_scientific_inputs(q)[1]),
            "recipe_hash": digest(fit["recipe"]),
        }
    )


def h_handler(ctx):
    from marketmind.models import decimal

    q = _question(ctx)
    step = ctx.step_id
    if not q.get("model") and not q.get("law"):
        return HandlerResult(
            "INCOMPLETE",
            {"reason_code": "PREDICTIVE_LAW_UNAVAILABLE", "question_id": ctx.scope},
        )
    fit = _frozen(ctx)
    if step == "H01":
        from marketmind.forecasting.model_validation import (
            ForecastCase,
            point_baseline_evaluation,
        )

        inputs = fit.get("recipe", {}).get(
            "inputs", q.get("model", {}).get("inputs", {})
        )
        values = inputs.get(
            "responses", inputs.get("observations", inputs.get("counts", []))
        )
        numbers = (
            sorted(decimal(v) for v in values)
            if all(not isinstance(v, (dict, list, tuple)) for v in values)
            else []
        )
        cases = [ForecastCase(**r) for r in q.get("evaluation_cases", [])]
        out = {
            "response_summary": {
                "last_response": str(decimal(values[-1])) if numbers else None,
                "mean_response": str(sum(numbers) / len(numbers)) if numbers else None,
                "median_response": str(
                    (numbers[(len(numbers) - 1) // 2] + numbers[len(numbers) // 2]) / 2
                )
                if numbers
                else None,
                "n": len(numbers),
                "row_hash": digest(values),
                "response_definition": fit.get("card", {}).get("response_definition"),
            },
            "point_baselines": json_value(
                point_baseline_evaluation(
                    cases, cutoff=q["target"]["information_cutoff"]
                )
            ),
        }
    elif step == "H02":
        out = fit
    elif step == "H03":
        out = {
            "eligibility": fit["diagnostics"].get("eligibility", {}),
            "support": q["target"].get("physical_support"),
            "sample_count": fit["diagnostics"].get(
                "usable_n", fit["diagnostics"].get("n")
            ),
            "evidence_class": fit["evidence_class"],
        }
    elif step == "H04":
        out = {
            "admitted_card": fit.get("card"),
            "plugin_requests": q.get("plugin_requests", []),
            "baseline_retained": True,
        }
    elif step == "H05":
        ctx.parent("D06")
        out = {
            "baseline": fit.get("card"),
            "challengers": q.get("challengers", []),
            "maximum_challengers": 3,
            "protocol_hash": digest([fit.get("card"), q.get("challengers", [])]),
        }
        if len(out["challengers"]) > 3:
            raise ValueError("Challenger search exceeds preregistered budget")
    else:
        out = {
            "fit": fit,
            "selection": ctx.parent("K02"),
            "route_status": "FROZEN_PREDECLARED_ROUTE",
        }
    return HandlerResult(
        "CONDITIONAL", out, fit["evidence_class"], "VERIFIED_NUMERICAL"
    )


def i_handler(ctx):
    q = _question(ctx)
    fit = _frozen(ctx)
    engine = q.get("model", {}).get("engine")
    step = ctx.step_id
    if step == "I03" and engine not in {"D", "E2"}:
        return HandlerResult(
            "NOT_APPLICABLE", {"reason_code": "NOT_FINITE_OR_COUNT_TARGET"}
        )
    if step == "I04" and engine != "P":
        return HandlerResult(
            "NOT_APPLICABLE", {"reason_code": "NO_PATH_MODEL_ADMITTED"}
        )
    if step == "I05":
        tree = q.get("scenario_tree")
        if tree is None:
            return HandlerResult(
                "NOT_APPLICABLE", {"reason_code": "NO_CONDITIONAL_SCENARIO_TREE"}
            )

        def check(node):
            if not node.get("children"):
                return
            weights = [Decimal(str(child["probability"])) for child in node["children"]]
            if min(weights) < 0 or sum(weights) != 1:
                raise ValueError(
                    "Conditional branch probabilities must sum locally to one"
                )
            for child in node["children"]:
                check(child)

        check(tree)
        out = {"scenario_tree_hash": digest(tree), "local_sums_verified": True}
    else:
        out = (
            fit
            if step != "I06"
            else {
                "fit_hash": fit["fit_hash"],
                "diagnostics": fit["diagnostics"],
                "fallback_required": False,
            }
        )
    return HandlerResult(
        "CONDITIONAL", out, fit["evidence_class"], "VERIFIED_NUMERICAL"
    )


def j_handler(ctx):
    from marketmind.forecasting.law_store import LawStore
    from marketmind.forecasting.proposal import resolve_law

    fit = _frozen(ctx)
    q = _question(ctx)
    step = ctx.step_id
    law = resolve_law(fit["law"])
    if step == "J01":
        from marketmind.forecasting.contracts import (
            ParameterBasis,
            validate_parameter_registry,
        )

        records = [
            ParameterBasis(
                **{
                    k: (
                        tuple(v)
                        if k in {"data_manifest_and_rows", "alternatives_refs"}
                        else v
                    )
                    for k, v in r.items()
                }
            )
            for r in fit["parameter_basis"]
        ]
        validate_parameter_registry(
            fit["parameters"], records, q.get("uncertainty_channels", ())
        )
        out = {
            "parameter_basis": fit["parameter_basis"],
            "integrated_channels": q.get("uncertainty_channels", []),
            "integrated_once": True,
            "law": fit["law"],
            "publication_branch": _publication_branch(q),
            "publication_integration_stage": "DECISION_EVENT_MAPPING_ONCE",
        }
    elif step == "J02":
        tree = q.get("scenario_tree")
        out = {
            "law": fit["law"],
            "mixture_status": "LOCALLY_NORMALIZED_COMPLETE_BRANCHES_ONCE"
            if tree
            else "ALREADY_INTEGRATED_ENGINE_LAW",
            "leaf_probabilities": fit["diagnostics"].get(
                "scenario_leaf_probabilities", []
            ),
        }
    elif step == "J03":
        out = {
            "law": fit["law"],
            "selection": ctx.parent("K02"),
            "no_posthoc_weights": True,
        }
    elif step == "J04":
        alternatives = q.get("alternatives", [])
        for alt in alternatives:
            resolve_law(alt["law"])
        out = {
            "central_law": fit["law"],
            "alternatives": alternatives,
            "structural_frequencies_assigned": False,
        }
    elif step == "J05":
        store = LawStore((ctx.state_root / "laws").absolute())
        ref = store.put(fit["law"])
        out = {
            "law_ref": ref,
            "law_view": store.view(ref),
            "reporting_rule": q["target"].get("reporting_rule"),
            "tails_retained": True,
        }
    else:
        from marketmind.forecasting.publication import predictive_package_hash

        publication = _publication_branch(q)
        out = {
            "law": fit["law"],
            "publication_branch": publication,
            "law_hash": predictive_package_hash(fit["law"], publication),
            "conditional_outcome_law_hash": digest(fit["law"]),
            "fit_hash": fit["fit_hash"],
            "scientific_computation_key": fit["scientific_computation_key"],
            "computed_at": fit["computed_at"],
            "checked_at": ctx.accepted_at,
            "evidence_class": fit["evidence_class"],
            "diagnostics": fit["diagnostics"],
        }
    return HandlerResult(
        "CONDITIONAL", out, fit["evidence_class"], "VERIFIED_NUMERICAL"
    )


def _validation(ctx):
    from marketmind.forecasting.model_validation import (
        ForecastCase,
        RecipeSetting,
        nested_evaluate,
        validation_summaries,
    )
    from .contracts import instant

    q = _question(ctx)
    cutoff = instant(q["target"]["information_cutoff"])
    cases = [
        ForecastCase(**r)
        for r in q.get("evaluation_cases", [])
        if instant(r["origin"]) < cutoff and instant(r["target_available_at"]) <= cutoff
    ]
    if not cases:
        return {
            "status": "NO_ELIGIBLE_OUTER_FOLDS",
            "reason": "No eligible dated evaluation corpus supplied",
            "outer": [],
            "predictive_skill_claimed": False,
            "diagnostics": {"n": 0, "calibration": None, "paired_baseline": None},
        }
    settings = [
        RecipeSetting(**r)
        for r in q.get(
            "evaluation_recipes",
            [
                {
                    "model_id": "baseline",
                    "engine": q["model"]["engine"],
                    "settings": {},
                    "baseline": True,
                }
            ],
        )
    ]
    manifest = {
        "cases": q.get("evaluation_cases", []),
        "recipes": q.get("evaluation_recipes", []),
        "model": q.get("model"),
        "horizon": q.get("horizon", 1),
        "exploratory": q.get("exploratory", False),
        "cutoff": q["target"]["information_cutoff"],
        "code": hashlib.sha256(
            Path(sys.modules[nested_evaluate.__module__].__file__).read_bytes()
        ).hexdigest(),
    }
    root = ctx.state_root / "validation-cache"
    root.mkdir(exist_ok=True)
    path = root / (digest(manifest) + ".json")
    if path.is_symlink():
        raise ValueError("Validation cache symlink")
    if path.exists():
        return json.loads(path.read_text())
    result = nested_evaluate(
        cases,
        settings,
        primary_loss=q.get("model", {}).get("primary_loss", "LOG_DENSITY"),
        reporting_quantum=q.get("model", {})
        .get("inputs", {})
        .get("reporting_quantum", 0),
        horizon=q.get("horizon", 1),
        exploratory=q.get("exploratory", False),
    )
    result["diagnostics"] = validation_summaries(
        result, cases, horizon=q.get("horizon", 1)
    )
    result = json_value(result)
    with path.open("x") as f:
        json.dump(result, f, sort_keys=True)
    return result


def k_handler(ctx):
    q = _question(ctx)
    step = ctx.step_id
    if step == "K01":
        out = {
            "case_ids": [r["case_id"] for r in q.get("evaluation_cases", [])],
            "origin_policy": "AVAILABLE_BEFORE_ORIGIN",
            "horizon": q.get("horizon", 1),
        }
    elif step == "K02":
        out = _validation(ctx)
    elif step == "K03":
        out = {
            "evaluation": _validation(ctx),
            "primary_loss": q.get("model", {}).get("primary_loss", "LOG_DENSITY"),
            "zero_mass_repaired": False,
        }
    elif step == "K04":
        evaluation = _validation(ctx)
        out = {
            "calibration": evaluation["diagnostics"]["calibration"],
            "evaluation_status": evaluation["status"],
            "evidence_class": evaluation.get("evidence_class", "SPARSE_PROVISIONAL"),
            "calibration_claimed": False,
            "required_group_blocks": 20,
        }
    elif step == "K05":
        evaluation = _validation(ctx)
        out = {
            "paired_baseline": evaluation["diagnostics"]["paired_baseline"],
            "common_samples_required": True,
            "evidence_class": evaluation.get("evidence_class", "SPARSE_PROVISIONAL"),
            "comparison_status": evaluation["status"],
        }
    else:
        fit = _frozen(ctx)
        review = getattr(ctx, "host_output", None)
        required = {
            "target",
            "sources",
            "vintages",
            "parameters",
            "support",
            "selection",
            "uncertainty",
        }
        if not review or review.get("status") not in {
            "ANALYSIS_COMPLETE",
            "CONDITIONAL",
        }:
            return HandlerResult(
                "INCOMPLETE",
                {
                    "reason_code": "INDEPENDENT_REVIEW_UNAVAILABLE",
                    "law": fit["law"],
                    "evidence_class": fit["evidence_class"],
                },
            )
        independence = review.get("independence", {})
        if (
            not independence.get("fresh_session_ref")
            or not independence.get("producer_session_excluded")
            or not required <= set(review.get("reviewed_dimensions", []))
        ):
            raise ValueError(
                "Independent scientific review dimensions/context unavailable"
            )
        if any(f.get("severity") == "BLOCKING" for f in review.get("findings", [])):
            return HandlerResult(
                "INCOMPLETE",
                {
                    "reason_code": "SCIENTIFIC_REPAIR_REQUIRED",
                    "findings": review["findings"],
                },
            )
        evaluation = _validation(ctx)
        _, scientific = _scientific_inputs(q)
        originals = bool(scientific["rows"]) and all(
            r.get("available_at") and r.get("vintage_evidence") == "VERIFIED_ORIGINAL"
            for r in scientific["rows"]
        )
        package_evidence = fit["evidence_class"]
        if (
            originals
            and fit.get("selection_receipt")
            and evaluation.get("outer_count", 0) > 0
            and evaluation.get("evidence_class") == "REALTIME_EVALUATED"
        ):
            package_evidence = "REALTIME_EVALUATED"
        from marketmind.forecasting.publication import predictive_package_hash

        publication = _publication_branch(q)
        out = {
            "law": fit["law"],
            "publication_branch": publication,
            "law_hash": predictive_package_hash(fit["law"], publication),
            "conditional_outcome_law_hash": digest(fit["law"]),
            "fit": fit,
            "review": review,
            "scientific_freeze_hash": digest([fit["law"], publication, review]),
            "evidence_class": package_evidence,
            "selection": evaluation,
            "review_status": "INDEPENDENT_ANALYTICAL_REVIEW",
        }
    evidence = out.get(
        "evidence_class",
        out.get("evaluation", {}).get("evidence_class", "SPARSE_PROVISIONAL"),
    )
    return HandlerResult("CONDITIONAL", out, evidence, "VERIFIED_NUMERICAL")


def l_handler(ctx):
    row = _calculation(ctx)
    q = _question(ctx)
    step = ctx.step_id
    if step == "L01":
        out = {"searched_domain": row["searched_domain"], "law_hash": row["law_hash"]}
    elif step == "L02":
        out = {
            "candidates": [
                {"answer": r["answer"], "probabilities": r["probabilities"]}
                for r in row["candidate_rows"]
            ]
        }
    elif step == "L03":
        out = {"candidate_rows": row["candidate_rows"], "law_hash": row["law_hash"]}
    elif step == "L04":
        variants = []
        for alternative in q.get("alternatives", []):
            from marketmind.forecasting.proposal import calculate_proposal_question

            other = calculate_proposal_question(
                q
                | {
                    "law": alternative["law"],
                    "target_hash": _target_hash(q),
                    "data_hash": digest(alternative["law"]),
                }
            )
            fixed = next(
                r for r in other["candidate_rows"] if r["answer"] == row["answer"]
            )
            variants.append(
                {
                    "scenario_id": alternative["scenario_id"],
                    "fixed_answer": row["answer"],
                    "best_answer": other["answer"],
                    "fixed_expected_net": fixed["expected_net"],
                    "best_expected_net": other["expected_net"],
                }
            )
        out = {
            "review_materiality": row["review_materiality"],
            "measured_coins": row["next_answer_improvement_at_maximum_stake"],
            "alternatives": variants,
        }
    elif step == "L05":
        out = {
            "answer": row["answer"],
            "law_hash": row["law_hash"],
            "analysis_hash": row["analysis_hash"],
            "fixed_for_allocation": True,
        }
    else:
        out = row
    return HandlerResult("CONDITIONAL", out, "SPARSE_PROVISIONAL", "VERIFIED_NUMERICAL")


def _rows(ctx, step="P04"):
    rows = []
    for qid in ctx.request["question_ids"]:
        row = ctx.parent(step, qid)
        if step == "P04" and "calculation" in row:
            row = row["calculation"]
        rows.append(row)
    return rows


def _allocation_input(ctx, rows):
    from marketmind.forecasting.proposal import calculate_proposal_question

    question_ids = ctx.request["question_ids"]
    by_id = {r["question_id"]: r for r in rows}
    questions_by_id = {q["question_id"]: q for q in ctx.request["questions"]}
    if (
        len(by_id) != len(rows)
        or set(by_id) != set(question_ids)
        or set(questions_by_id) != set(question_ids)
    ):
        raise ValueError("Full configured calculation/status vector required")
    mechanics = ctx.request.get("mechanics", {})
    policy = dict(ctx.request.get("policy", {}))
    questions = []
    missing = []
    for qid in question_ids:
        q = questions_by_id[qid]
        row = by_id[qid]
        p = q.get("payoff", {})
        usable = (
            row.get("answer") is not None
            and row.get("probabilities")
            and row.get("expected_gross") is not None
            and row.get("expected_net") is not None
            and p.get("payout_semantics") == mechanics.get("payout_semantics")
        )
        if not usable:
            if (
                q.get("optional", not mechanics.get("required_participation", False))
                is False
                or Decimal(str(q.get("fixed_stake") or "0")) > 0
                or Decimal(str(mechanics.get("commitments", {}).get(qid, "0"))) > 0
            ):
                raise ValueError(
                    "Unavailable required/committed question prevents restricted allocation: "
                    + qid
                )
            missing.append(qid)
            continue
        rewards = {
            e: p[e + "_payout_at_reference_stake"]
            for e in ("bullseye", "partial", "miss")
        }
        rewards["partial_only"] = rewards.pop("partial")
        void = Decimal(row["probabilities"].get("void", "0"))
        if void and q.get("void_gross_return") is None:
            raise ValueError("Unknown void accounting cannot enter portfolio")
        rewards["void"] = str(
            Decimal(str(q.get("void_gross_return", "0")))
            * Decimal(p["reference_stake"])
        )
        questions.append(
            {
                "question_id": qid,
                "probabilities": row["probabilities"],
                "displayed_payouts": rewards,
                "reference_stake": p["reference_stake"],
                "minimum_stake": q.get("minimum_stake", "250"),
                "maximum_stake": q.get("maximum_stake", "2500"),
                "optional": q.get(
                    "optional", not mechanics.get("required_participation", False)
                ),
                "fixed_stake": q.get("fixed_stake"),
                "current_stake": q.get("current_stake", "0"),
                "answer_ref": row.get("analysis_hash"),
                "law_hash": row.get("law_hash"),
                "probability_denominator": row.get(
                    "probability_denominator", "UNCONDITIONAL"
                ),
            }
        )
    data = {
        "schema_version": 2,
        "bankroll": mechanics["bankroll"],
        "planning_coin_quantum": mechanics.get("stake_quantum", "1"),
        "mechanics": {
            k: mechanics[k]
            for k in (
                "status",
                "evidence",
                "scaling",
                "payout_semantics",
                "cash_retained",
            )
        },
        "policy": {
            k: v
            for k, v in policy.items()
            if k not in {"include_frontier", "include_sensitivities"}
        },
        "questions": questions,
        "allow_conditional_planning": True,
        "full_deployment": mechanics.get("full_deployment", False),
        "commitments": mechanics.get("commitments", {}),
        "configured_question_ids": question_ids,
        "missing_questions": missing,
        "opportunity_scope": "RESTRICTED_USABLE_QUESTIONS"
        if missing
        else "ALL_CONFIGURED_QUESTIONS",
        "include_frontier": policy.get("include_frontier", True),
        "include_sensitivities": policy.get("include_sensitivities", True),
    }
    if not questions:
        raise ValueError("No usable laws in named opportunity set")
    alternatives = []
    for qid in question_ids:
        if qid in missing:
            continue
        q = questions_by_id[qid]
        row = by_id[qid]
        for alternative in q.get("alternatives", []):
            fixed = calculate_proposal_question(
                q
                | {
                    "law": alternative["law"],
                    "answers": [row["answer"]],
                    "target_hash": _target_hash(q),
                    "data_hash": digest(alternative["law"]),
                }
            )
            alt_questions = [dict(r) for r in questions]
            pos = next(
                i for i, r in enumerate(alt_questions) if r["question_id"] == qid
            )
            alt_questions[pos]["probabilities"] = fixed["probabilities"]
            alt_questions[pos]["law_hash"] = fixed["law_hash"]
            alternatives.append(
                {
                    "scenario_id": qid + ":" + alternative["scenario_id"],
                    "scope": "ONE_QUESTION_AT_A_TIME",
                    "evidence_basis": alternative["evidence_basis"],
                    "questions": alt_questions,
                }
            )
    data["alternatives"] = alternatives
    return data


def m_handler(ctx):
    from marketmind.return_first import compile_shadow_input, joint_scenarios

    step = ctx.step_id
    if step == "M01":
        plans = [ctx.parent("D04", q) for q in ctx.request["question_ids"]]
        return HandlerResult(
            "CONDITIONAL",
            {
                "driver_plans": plans,
                "links_estimated": False,
                "assumption": "INDEPENDENCE_UNLESS_ELIGIBLE_JOINT_EVIDENCE",
            },
        )
    if step == "M02":
        dependence = ctx.request.get("dependence")
        if dependence:
            from marketmind.forecasting.joint import (
                fit_gaussian_copula,
                factor_correlation,
                validate_correlation,
            )

            admitted = {
                "series",
                "input_hash",
                "genuine_continuous_pits",
                "mode",
                "loadings",
                "correlation",
                "df",
                "evidence_basis",
                "max_validation_draws",
            }
            if set(dependence) - admitted:
                raise ValueError("Invalid dependence request contract")
            mode = dependence.get("mode", "FITTED_GAUSSIAN")
            if mode == "FITTED_GAUSSIAN":
                if not dependence.get("series"):
                    raise ValueError(
                        "Fitted physical dependence needs aligned error vectors"
                    )
                if set(dependence["series"]) - set(ctx.request["question_ids"]):
                    raise ValueError(
                        "Dependence corpus contains an unconfigured question"
                    )
                ref = digest(dependence["series"])
                if dependence.get("input_hash", ref) != ref:
                    raise ValueError("Dependence corpus hash mismatch")
                fit = fit_gaussian_copula(
                    dependence["series"],
                    cutoff=ctx.request["cutoff"],
                    input_hash=ref,
                    genuine_continuous_pits=dependence.get(
                        "genuine_continuous_pits", False
                    ),
                )
                out = {
                    "fit": asdict(fit),
                    "corpus_hash": ref,
                    "correlation": fit.correlation,
                    "modeled_ids": fit.question_ids,
                    "basis": "ELIGIBLE_FITTED_GAUSSIAN",
                    "copula_kind": "gaussian",
                    "df": None,
                    "central_assumption": "PHYSICAL_COPULA"
                    if ctx.request.get("policy", {}).get("dependence_mode")
                    == "physical_copula"
                    else "INDEPENDENCE_ASSUMPTION",
                    "use": "ADMITTED_PHYSICAL_COPULA"
                    if ctx.request.get("policy", {}).get("dependence_mode")
                    == "physical_copula"
                    else "RETAINED_FITTED_DIAGNOSTIC_CHALLENGER",
                    "sampled_portfolio_risk": "REQUIRES_INDEPENDENT_SELECTED_PORTFOLIO_VALIDATION",
                }
                return HandlerResult(
                    "CONDITIONAL",
                    json_value(out),
                    fit.evidence_class,
                    "VERIFIED_NUMERICAL",
                )
            if mode not in {"FACTOR_STRESS", "STUDENT_T_STRESS"} or not dependence.get(
                "evidence_basis"
            ):
                raise ValueError(
                    "Predeclared physical stress needs its own parameter/sign evidence basis"
                )
            ids = sorted(ctx.request["question_ids"])
            loadings = dependence.get("loadings", {})
            if set(loadings) != set(ids):
                raise ValueError(
                    "Factor loadings must cover the declared physical vector"
                )
            if any(
                abs(Decimal(str(loadings[q])))
                not in {Decimal(0), Decimal(".25"), Decimal(".5"), Decimal(".75")}
                for q in ids
            ):
                raise ValueError("Factor loading outside predeclared D4 stress grid")
            matrix = factor_correlation([float(loadings[q]) for q in ids])
            if mode == "STUDENT_T_STRESS" and dependence.get("df") not in {4, 8}:
                raise ValueError("Predeclared t copula df must be4or8")
            ref = digest(
                {
                    k: dependence[k]
                    for k in ("mode", "loadings", "df", "evidence_basis")
                    if k in dependence
                }
            )
            return HandlerResult(
                "CONDITIONAL",
                json_value(
                    {
                        "correlation": matrix.tolist(),
                        "modeled_ids": ids,
                        "corpus_hash": ref,
                        "basis": "PREDECLARED_T_COPULA_STRESS"
                        if mode == "STUDENT_T_STRESS"
                        else "PREDECLARED_FACTOR_STRESS",
                        "copula_kind": "student_t"
                        if mode == "STUDENT_T_STRESS"
                        else "gaussian",
                        "df": dependence.get("df")
                        if mode == "STUDENT_T_STRESS"
                        else None,
                        "parameter_basis": "JUDGMENT_SENSITIVITY_ONLY",
                        "evidence_basis": dependence["evidence_basis"],
                        "structural_frequency": None,
                    }
                ),
                "JUDGMENTAL",
                "VERIFIED_NUMERICAL",
            )
        return HandlerResult(
            "NOT_APPLICABLE",
            {
                "reason_code": "NO_MATCHED_ERROR_VECTOR_CORPUS",
                "central_assumption": "INDEPENDENCE_ASSUMPTION",
                "retained_stress": "PAYOFF_TIER_COMMON_RANK",
                "fitted_correlations": None,
            },
        )
    if step == "M03":
        frozen = [ctx.parent("K06", q) for q in ctx.request["question_ids"]]
        mode = ctx.request.get("policy", {}).get(
            "dependence_mode", "independence_assumption"
        )
        payoff_stress = mode == "comonotonic_stress"
        out = {
            "marginal_law_hashes": [f.get("law_hash") for f in frozen],
            "coupling": "PAYOFF_TIER_COMMON_RANK_STRESS"
            if payoff_stress
            else "INDEPENDENCE_ASSUMPTION",
            "physical_generator": None
            if payoff_stress
            else "INDEPENDENT_UNIFORMS_INVERSE_CDF",
            "payoff_stress_is_physical_estimate": False,
            "shared_parameters": "NONE_DECLARED",
            "marginals_preserved_in_population": True,
        }
        if mode == "physical_copula":
            import numpy as np

            fit = ctx.parent("M02")
            if not fit.get("correlation"):
                raise ValueError("Admitted physical copula evidence unavailable")
            ids = list(ctx.request["question_ids"])
            matrix = np.eye(len(ids))
            modeled = fit["modeled_ids"]
            for i, left in enumerate(modeled):
                for j, right in enumerate(modeled):
                    matrix[ids.index(left), ids.index(right)] = float(
                        fit["correlation"][i][j]
                    )
            out.update(
                coupling="PHYSICAL_COPULA",
                physical_generator="PCG64_CORRELATED_UNIFORMS_FULL_INVERSE_CDF",
                correlation=matrix.tolist(),
                modeled_ids=ids,
                basis=fit["basis"],
                copula_kind=fit["copula_kind"],
                df=fit["df"],
                copula_input_hash=fit["corpus_hash"],
                independent_omitted_connections=[q for q in ids if q not in modeled],
                laws={qid: f.get("law") for qid, f in zip(ids, frozen)},
            )
        return HandlerResult("CONDITIONAL", json_value(out))
    # L06 probabilities are computed from the full frozen marginal law, never typed tiers.
    if step == "M04":
        rows = _rows(ctx, "L06")
        data = _allocation_input(ctx, rows)
        q, constraints, policy = compile_shadow_input(data)
        mode = data.get("policy", {}).get("dependence_mode", "independence_assumption")
        physical = ctx.parent("M03")
        if physical.get("marginal_law_hashes") != [r.get("law_hash") for r in rows]:
            raise ValueError("Joint law and decision marginal versions disagree")
        if mode == "physical_copula":
            from marketmind.forecasting.joint import sampled_physical_joint

            ids = [op.question_id for op in q]
            full_ids = physical["modeled_ids"]
            by_id = {r["question_id"]: r for r in rows}
            questions = {r["question_id"]: r for r in ctx.request["questions"]}
            matrix = [
                [
                    physical["correlation"][full_ids.index(a)][full_ids.index(b)]
                    for b in ids
                ]
                for a in ids
            ]
            from marketmind.forecasting.law_store import content_hash

            marginals = [
                {
                    "question_id": qid,
                    "outcome_law": physical["laws"][qid],
                    "outcome_law_hash": content_hash(physical["laws"][qid]),
                    "law_package_hash": by_id[qid]["law_hash"],
                    "publication_branch": by_id[qid]["publication_branch"],
                    "probability_denominator": by_id[qid]["probability_denominator"],
                    "answer": by_id[qid]["answer"],
                    "payoff": questions[qid]["payoff"],
                    "analysis_hash": by_id[qid]["analysis_hash"],
                    "void_probability": by_id[qid]["probabilities"].get("void", "0"),
                    "void_gross_return": questions[qid].get("void_gross_return", "0"),
                }
                for qid in ids
            ]
            scientific_key = digest(
                {
                    "physical": physical["copula_input_hash"],
                    "laws": [
                        (m["question_id"], m["outcome_law_hash"]) for m in marginals
                    ],
                }
            )
            recipe = {
                "schema_version": 1,
                "kind": "PHYSICAL_COPULA_V1",
                "question_ids": ids,
                "correlation": matrix,
                "marginals": marginals,
                "input_hash": scientific_key,
                "basis": physical["basis"],
                "seed": int(scientific_key[:16], 16),
                "start_draws": 65536,
                "max_validation_draws": ctx.request.get("dependence", {}).get(
                    "max_validation_draws", 1048576
                ),
                "selection_delta": 0.0001,
                "validation_delta": 0.0001,
                "copula_kind": physical["copula_kind"],
                "df": physical["df"],
            }
            sample = sampled_physical_joint(recipe, q)
            result = {
                "mode": mode,
                "state_count": len(sample[0]),
                "question_ids": ids,
                "joint_recipe": recipe,
                "sampling_receipt": sample[2],
                "joint_input_hash": digest(data),
                "full_laws_retained": True,
                "numerical_precision": "INDEPENDENT_SELECTED_PORTFOLIO_VALIDATION_REQUIRED",
            }
        else:
            if mode not in {"independence_assumption", "comonotonic_stress"}:
                raise ValueError(
                    "Central joint adapter unavailable for unregistered mode; no silent independence fallback"
                )
            probability, gross = joint_scenarios(q, mode)
            result = {
                "mode": mode,
                "state_count": len(probability),
                "question_ids": [x.question_id for x in q],
                "probability_mass": str(float(probability.sum())),
                "array_bytes": probability.nbytes + gross.nbytes,
                "question_law_vector": [
                    {
                        k: r.get(k)
                        for k in (
                            "question_id",
                            "law_hash",
                            "analysis_hash",
                            "payoff_hash",
                        )
                    }
                    for r in rows
                ],
                "joint_input_hash": digest(data),
                "positive_atoms_retained": True,
            }
    elif step == "M05":
        result = {
            "central": ctx.parent("M04"),
            "stress_ids": ["PAYOFF_TIER_COMMON_RANK"],
            "stress_is_physical_estimate": False,
            "stress_frequencies": None,
        }
    else:
        package = ctx.parent("M05")
        sampled = package.get("central", {}).get("mode") == "physical_copula"
        result = {
            "joint_package": package,
            "method": "IID_PHYSICAL_COPULA" if sampled else "EXACT_ENUMERATION",
            "monte_carlo_error": "REGISTERED_DKW_AND_INDEPENDENT_D8_VALIDATION"
            if sampled
            else None,
            "all_positive_states_retained": not sampled,
            "complete_underlying_laws_retained": True,
            "fixed_answers": True,
        }
    return HandlerResult(
        "CONDITIONAL", result, "SPARSE_PROVISIONAL", "VERIFIED_NUMERICAL"
    )


def n_handler(ctx):
    from marketmind.forecasting.proposal import validate_calculation_vector
    from marketmind.return_first import (
        compile_shadow_input,
        solve_mean,
        propose_allocation,
        shadow_metrics,
        joint_scenarios,
        validate_fixed_plan,
    )

    step = ctx.step_id
    if step == "N01":
        mechanics = ctx.request.get("mechanics", {})
        if type(mechanics.get("cash_retained")) is not bool:
            raise ValueError("Unknown unspent accounting")
        return HandlerResult(
            "CONDITIONAL",
            {
                "mechanics": mechanics,
                "fixed_answers": True,
                "policy_adoption": "P0_SHADOW_ONLY",
            },
        )
    if step == "N02":
        rows = _rows(ctx, "L06")
        data = _allocation_input(ctx, rows)
        compile_shadow_input(data)
        return HandlerResult(
            "CONDITIONAL",
            {
                "opportunity_scope": data["opportunity_scope"],
                "missing_questions": data["missing_questions"],
                "legal_question_ids": [q["question_id"] for q in data["questions"]],
                "question_statuses": [
                    {
                        "question_id": r["question_id"],
                        "status": r.get("status", "INCOMPLETE"),
                    }
                    for r in rows
                ],
            },
        )
    if step == "N03":
        rows = _rows(ctx)
        vector = validate_calculation_vector(rows)
        data = _allocation_input(ctx, rows)
        joint_package = ctx.parent("M06").get("joint_package", {}).get("central", {})
        if joint_package.get("joint_input_hash") != digest(data):
            raise ValueError(
                "Current reproduced question vector differs from validated joint input"
            )
        if joint_package.get("joint_recipe") is not None:
            data["sampled_joint_recipe"] = joint_package["joint_recipe"]
        opportunities, constraints, policy = compile_shadow_input(data)
        mean = solve_mean(opportunities, constraints)
        return HandlerResult(
            "CONDITIONAL",
            json_value(
                {
                    "question_vector": vector,
                    "allocation_input": data,
                    "maximum_mean": mean,
                }
            ),
            calculation_status="VERIFIED_NUMERICAL",
        )
    if step == "N04":
        from .compute import TrustedComputePort
        import marketmind

        p = ctx.parent("N03")
        data = dict(p["allocation_input"])
        # The canonical solver cooperatively stops before the registered child's
        # hard180s ceiling, leaving time to serialize its bound/incumbent receipt.
        data["compute_budget_seconds"] = 170
        output = Path(tempfile.mkdtemp(prefix="allocation-", dir=ctx.state_root))
        roots = [Path(__file__).parents[2], Path(marketmind.__file__).parents[1]]
        port = TrustedComputePort(sys.executable, roots, ctx.state_root)
        receipt = port.run(
            "allocation_proposal", data, output, cancel_requested=ctx.cancellation_check
        )
        if receipt["status"] != "VERIFIED_NUMERICAL":
            return HandlerResult(
                "INCOMPLETE",
                {
                    "reason_code": "ALLOCATION_COMPUTE_" + receipt["status"],
                    "question_vector": p["question_vector"],
                    "allocation_input": data,
                    "compute_receipt": receipt,
                },
                calculation_status="FAILED",
            )
        allocation = receipt.pop("result")
        return HandlerResult(
            "CONDITIONAL",
            json_value(
                {
                    "question_vector": p["question_vector"],
                    "allocation_input": data,
                    "allocation": allocation,
                    "compute_receipt": receipt,
                }
            ),
            calculation_status=allocation["selected"]["status"]
            if allocation["selected"]["status"]
            in {"VERIFIED_NUMERICAL", "NUMERICAL_PRECISION_UNRESOLVED"}
            else "APPROXIMATE_WITH_BOUND",
        )
    if step == "N05":
        p = ctx.parent("N04")
        if not p.get("allocation"):
            return HandlerResult(
                "INCOMPLETE",
                p | {"reason_code": "ALLOCATION_COMPUTE_REQUIRED"},
                calculation_status="NOT_RUN",
            )
        return HandlerResult(
            "CONDITIONAL",
            p
            | {
                "challenge": {
                    "model_alternatives": p["allocation"]["model_alternatives"],
                    "common_rank": p["allocation"]["common_rank_payoff_stress"],
                    "freehand_stakes_allowed": False,
                }
            },
            calculation_status=p["allocation"]["selected"]["status"],
        )
    p = ctx.parent("N05")
    if not p.get("allocation"):
        return HandlerResult(
            "INCOMPLETE",
            {
                "reason_code": "ALLOCATION_COMPUTE_REQUIRED",
                "question_vector": p.get("question_vector"),
                "stakes": {},
                "created_at": ctx.accepted_at,
            },
            calculation_status="NOT_RUN",
        )
    allocation = p["allocation"]
    vector = p["question_vector"]
    if digest(vector["questions"]) != vector["vector_hash"]:
        raise ValueError("Corrupt question calculation vector at N06")
    vector_questions = {r["question_id"]: r for r in vector["questions"]}
    for question in p["allocation_input"]["questions"]:
        bound = vector_questions.get(question["question_id"], {})
        if bound.get("law_hash") != question.get("law_hash") or bound.get(
            "analysis_hash"
        ) != question.get("answer_ref"):
            raise ValueError("Mixed-version portfolio calculation vector at N06")
    opportunities, constraints, policy = compile_shadow_input(p["allocation_input"])
    actual = validate_fixed_plan(opportunities, constraints, allocation["stakes"])
    if actual["expected_net"] != Decimal(str(allocation["selected_expected_net"])):
        raise ValueError("Portfolio stakes and mean calculation disagree")
    out = {
        "question_vector_hash": p["question_vector"]["vector_hash"],
        "stakes": allocation["stakes"],
        "created_at": ctx.accepted_at,
        "allocation": allocation,
        "calculation_status": allocation["selected"]["status"]
        if allocation["selected"]["status"]
        in {"VERIFIED_NUMERICAL", "NUMERICAL_PRECISION_UNRESOLVED"}
        else "APPROXIMATE_WITH_BOUND",
        "opportunity_scope": allocation["opportunity_scope"],
        "entry_status": "PROPOSED_NOT_ENTERED",
    }
    out["allocation_hash"] = digest(out)
    return HandlerResult(
        "CONDITIONAL",
        out,
        calculation_status=allocation["selected"]["status"]
        if allocation["selected"]["status"]
        in {"VERIFIED_NUMERICAL", "NUMERICAL_PRECISION_UNRESOLVED"}
        else "APPROXIMATE_WITH_BOUND",
    )


def reproduce_question(payload):
    """Child entry: execute the original fit recipe anew, then exact canonical scoring."""
    from marketmind.forecasting.proposal import calculate_proposal_question

    q = payload["question"]
    # Reapply the scientific availability/value projection from the original
    # frozen source rows. The child must not refit the excluded raw array.
    admitted, _ = _scientific_inputs(q)
    fit = _fit(admitted)
    if digest(fit["law"]) != payload["expected_law_hash"]:
        raise ValueError("Source rerun full law differs")
    row = calculate_proposal_question(
        q
        | {
            "law": fit["law"],
            "target_hash": _target_hash(q),
            "data_hash": digest(_scientific_inputs(q)[1]),
            "recipe_hash": digest(fit["recipe"]),
        }
    )
    if row["calculation_hash"] != payload["expected_calculation_hash"]:
        raise ValueError("Source rerun candidate calculations differ")
    return {
        "law_hash": digest(fit["law"]),
        "calculation": row,
        "recipe_hash": digest(fit["recipe"]),
        "reproduced_from_original_recipe": True,
        "expected_outputs_copied": False,
    }


def p_handler(ctx):
    from marketmind.forecasting.proposal import (
        validate_calculation_vector,
        assemble_packet,
    )

    step = ctx.step_id
    if step == "P01":
        fit = _frozen(ctx)
        row = ctx.parent("L06")
        return HandlerResult(
            "CONDITIONAL",
            {
                "question": ctx.question,
                "expected_law_hash": digest(fit["law"]),
                "expected_calculation_hash": row["calculation_hash"],
                "computed_at": fit["computed_at"],
                "authority": "RESEARCH_COMPUTE_ONLY",
                "official_write_mode": "NO_OFFICIAL_FORECAST_WRITE",
                "code_hash": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "environment": sys.version,
            },
            calculation_status="VERIFIED_NUMERICAL",
        )
    if step == "P02":
        from .compute import TrustedComputePort

        payload = ctx.parent("P01")
        roots = [Path(__file__).parents[2]]
        import marketmind

        roots.append(Path(marketmind.__file__).parents[1])
        output = Path(tempfile.mkdtemp(prefix="reproduction-", dir=ctx.state_root))
        port = TrustedComputePort(sys.executable, roots, ctx.state_root)
        receipt = port.run(
            "question_reproduction",
            {
                k: payload[k]
                for k in ("question", "expected_law_hash", "expected_calculation_hash")
            },
            output,
            cancel_requested=ctx.cancellation_check,
        )
        if receipt["status"] != "VERIFIED_NUMERICAL":
            return HandlerResult(
                "INCOMPLETE", {"reason_code": "COMPUTE_UNAVAILABLE", "receipt": receipt}
            )
        return HandlerResult(
            "ACCEPTED",
            {
                "reproduction": receipt,
                "calculation": receipt["result"]["calculation"],
                "original_computed_at": payload["computed_at"],
                "checked_at": receipt["completed_at"],
            },
            calculation_status="VERIFIED_NUMERICAL",
        )
    if step == "P04":
        reproduced = ctx.parent("P02")
        row = ctx.parent("L06")
        if reproduced.get("calculation", {}).get("calculation_hash") != row.get(
            "calculation_hash"
        ):
            return HandlerResult(
                "INCOMPLETE",
                {
                    "question_id": ctx.scope,
                    "status": "INCOMPLETE",
                    "answer": None,
                    "stake": None,
                    "stake_status": "PENDING_PORTFOLIO",
                    "reason_code": "SOURCE_REPRODUCTION_REQUIRED",
                },
            )
        validate_calculation_vector([row])
        return HandlerResult("ACCEPTED", row, calculation_status="VERIFIED_NUMERICAL")
    rows = _rows(ctx)
    allocation = ctx.parent("N06")
    coverages = [ctx.parent("P05", q) for q in ctx.request["question_ids"]]
    if not allocation.get("allocation_hash"):
        allocation = None
    coverage = {
        "complete": bool(allocation)
        and all(c.get("complete", False) for c in coverages),
        "scan_started_at": min(c["scan_started_at"] for c in coverages),
        "allocation_hash": allocation["allocation_hash"] if allocation else None,
        "questions": coverages,
    }
    packet = assemble_packet(rows, allocation, coverage, accepted_at=ctx.accepted_at)
    for claim in ctx.request.get("summary_claims", []):
        from marketmind.forecasting.proposal import validate_summary_claim

        validate_summary_claim(claim["claim"], claim["rows"])
    readiness = packet.get("readiness", "INCOMPLETE")
    return HandlerResult(
        "INCOMPLETE"
        if readiness.startswith("INCOMPLETE")
        or readiness in {"STALE", "PROVISIONAL_STALE"}
        else "CONDITIONAL",
        packet,
        calculation_status=allocation.get("calculation_status", "NOT_RUN")
        if allocation
        else "NOT_RUN",
    )


def numerical_handlers():
    result = {
        f"{stage}{i:02}": fn
        for stage, fn in (
            ("H", h_handler),
            ("I", i_handler),
            ("J", j_handler),
            ("K", k_handler),
            ("L", l_handler),
            ("M", m_handler),
            ("N", n_handler),
        )
        for i in range(1, 7)
    }
    result.update({s: p_handler for s in ("P01", "P02", "P04", "P06")})
    return result
