"""Execute the actual UI helpers offline; no model requests or workflow writes."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def run_helpers(body):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for UI JavaScript regression")
    script = (ROOT / "ui/static/app.js").read_text()
    words = script.split("function words", 1)[1].split("function ", 1)[0]
    helpers = script.split("function stageLabel", 1)[1].split("function visible", 1)[0]
    subprocess.run(
        [
            node,
            "-e",
            'const assert=require("node:assert/strict");\n'
            + "function words"
            + words
            + "function stageLabel"
            + helpers
            + body,
        ],
        check=True,
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize(
    "status,label",
    [
        ("FAILED", "Triage failed — Retry saved run"),
        ("INTERRUPTED", "Triage interrupted — Retry saved run"),
        ("PAUSED_USAGE_LIMIT", "Triage paused — usage limit; Retry when available"),
        ("PAUSED_TEMPORARY", "Triage paused — temporary failure; Retry later"),
        ("PENDING", "Triage reserved — Resume saved run"),
        ("RUNNING", "Triage in progress"),
        ("STALE_REJECTED", "Triage requires inspection — saved attempt rejected"),
    ],
)
def test_triage_label_uses_attempt_state_without_changing_workflow(status, label):
    run_helpers(
        """
const data={workflow:{round_workflow:{state:'TRIAGE_IN_PROGRESS'},questions:[{question_id:'Q01',state:'RESEARCHING'}]},runs:[{role:'RoundDirectorAgent',session_id:null,status:STATUS},{role:'RoundDirectorAgent',session_id:'control',status:'RUNNING'}]};
const before=JSON.stringify(data);
assert.equal(stageLabel(data,'control'),LABEL);
assert.equal(stageLabel(data,'Q01'),'Researching');
assert.equal(JSON.stringify(data),before);
data.workflow.round_workflow.state='QUESTIONS_ACTIVE';
assert.equal(stageLabel(data,'control'),'Questions active');
""".replace("STATUS", json.dumps(status)).replace("LABEL", json.dumps(label))
    )


def test_saved_model_survives_reload_without_catalog_request():
    run_helpers("""
const select={options:[{value:'',textContent:'Connect to load available models'}],append(o){this.options.push(o);},value:''};
const $=id=>{assert.equal(id,'model');return select;};
const document={createElement:type=>{assert.equal(type,'option');return {};}};
syncSelectedModel('gpt-6-astra');
assert.equal(select.value,'gpt-6-astra');
assert.equal(select.options.length,2);
assert.match(select.options[1].textContent,/saved; Refresh models to verify/);
syncSelectedModel('gpt-6-astra');
assert.equal(select.options.length,2);
select.options[1].textContent='GPT-6-Astra';
syncSelectedModel('gpt-6-astra');
assert.equal(select.options[1].textContent,'GPT-6-Astra');
""")
