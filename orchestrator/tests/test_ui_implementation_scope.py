"""Run the actual scope-control renderer with synthetic dashboard nodes."""

import shutil
import subprocess
from pathlib import Path
import pytest


def test_only_additional_files_require_a_permission_control():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for UI regression")
    source = (Path(__file__).resolve().parents[1] / "ui/static/app.js").read_text()
    helper = (
        "function appendImplementationScopeControl"
        + source.split("function appendImplementationScopeControl", 1)[1].split(
            "function words", 1
        )[0]
    )
    subprocess.run(
        [
            node,
            "-e",
            """
const assert=require('node:assert/strict');
const button=(label,action)=>({label,action});
const document={createTextNode:text=>({text})};
"""
            + helper
            + """
const nodes=[];const container={append:n=>nodes.push(n)};const action=()=>{};
appendImplementationScopeControl(container,{requires_authorization:false,additional_paths:[]},action);
assert.equal(nodes.length,0);
appendImplementationScopeControl(container,{requires_authorization:true,additional_paths:['docs/methodology.md']},action);
assert.equal(nodes.length,1);assert.equal(nodes[0].label,'Allow additional files');assert.equal(nodes[0].action,action);
nodes.length=0;
appendImplementationScopeControl(container,{requires_authorization:false,additional_paths:['docs/methodology.md']},action);
assert.equal(nodes.length,0);
appendImplementationScopeControl(container,{error:'Review the saved setup'},action);
assert.equal(nodes.length,1);assert.match(nodes[0].text,/Review the saved setup/);
""",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
