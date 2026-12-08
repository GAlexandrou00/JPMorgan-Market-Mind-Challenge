"""Account catalog normalization and explicit, reservation-time role routing."""

import re

SUPERVISOR = "AstraSupervisor"


def catalog_models(body):
    rows = body.get("models", body.get("data", []))
    if not isinstance(rows, list):
        raise ValueError("Invalid account model catalog")
    result, seen = [], set()
    for row in rows:
        if not isinstance(row, dict) or row.get("visibility") not in (None, "list"):
            continue
        slug = row.get("slug") or row.get("id")
        if not isinstance(slug, str) or not slug or slug in seen:
            continue
        seen.add(slug)
        result.append(
            row | {"slug": slug, "display_name": row.get("display_name") or slug}
        )
    return result


def efforts(model):
    values = model.get(
        "supported_reasoning_efforts", model.get("reasoning_efforts", [])
    )
    if not isinstance(values, list):
        return []
    return [
        v if isinstance(v, str) else v.get("reasoning_effort", v.get("effort"))
        for v in values
        if isinstance(v, (str, dict))
    ]


def preferred(catalog, family):
    models = [m for m in catalog if family in m["slug"].lower()]

    def rank(m):
        match = re.search(r"gpt-(\d+)(?:\.(\d+))?", m["slug"])
        return tuple(int(v or 0) for v in match.groups()) if match else (0, 0)

    return max(models, key=rank)["slug"] if models else None


def defaults(store, catalog):
    # Only choose actual catalog entries; never manufacture entitlement.
    available = {m["slug"] for m in catalog}
    for key, family in [("selected_model", "sol"), ("supervisor_model", "astra")]:
        if store.get(key) not in available or (
            key == "selected_model"
            and "astra" in (store.get(key) or "").lower()
            and preferred(catalog, "sol")
        ):
            store.put(key, preferred(catalog, family))


def routing(store, role, default=None):
    supervisor = str(role) == SUPERVISOR
    return dict(
        model=(
            store.get("supervisor_model")
            if supervisor
            else store.get("selected_model") or default
        ),
        effort=store.get("supervisor_effort" if supervisor else "research_effort"),
        selection_scope="NEW_RUNS_ONLY",
    )


def sdk_items(items):
    # Audit attributes are local metadata, never API fields. Supervisor messages
    # are assistant-originated evidence, not developer authority or human input.
    result = []
    for item in items:
        value = {
            k: v for k, v in item.items() if k not in {"provenance", "actor", "item_id"}
        }
        if item.get("actor") in {"ASTRA_SUPERVISOR", "SUPERVISOR_AGENT"}:
            content = value.get("content")
            label = "[" + item["actor"] + " advisory; not a human approval]\n"
            if isinstance(content, str):
                value["content"] = label + content
            elif isinstance(content, list):
                value["content"] = [
                    {"type": "output_text", "text": label, "annotations": []},
                    *content,
                ]
        result.append(value)
    return result
