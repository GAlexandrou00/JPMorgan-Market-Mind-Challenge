"""Small deterministic HTTP/Codex fixtures, using actual SDK and application code."""

import asyncio
import csv
import json
import re
import sys
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import httpx
import httpx2
import yaml
from conftest import fixture_commit, git_test
from marketmind_orchestrator.agents.common import AgentRole as Role
from marketmind_orchestrator.agents.outputs import (
    RoundTriageOutput,
    QuestionBrief,
    ImplementationHandoffOutput,
    AllocationOutput,
)
from marketmind_orchestrator.auth.credentials import MemoryCredentialStore
from marketmind_orchestrator.auth.oauth import OAuthService, SCOPES, ISSUER
from marketmind_orchestrator.config import Settings
from marketmind_orchestrator.runtime.application import Application
from marketmind_orchestrator.runtime.agents import AgentRuntime, UNSUPPORTED
from marketmind_orchestrator.runtime.store import LocalStore, session_id
from marketmind_orchestrator.forecast_repository.contexts import (
    FORECAST_COLUMNS,
    RESULT_COLUMNS,
)
from marketmind_orchestrator.ui.app import create_app

ROOT = Path(__file__).resolve().parents[2]


def expand_round(root, number, count, *, missing=None):
    """Synthetic human-authored inputs. Never clone the real forecasting tree."""
    config = {
        "rounds": {
            "total": 6,
            "questions_per_round": count,
            "starting_coins_per_round": count * 1000,
        },
        "staking": {
            "min_stake_per_trade": 250,
            "max_stake_per_trade": 2500,
            "stake_increment": 250,
            "unallocated_coins_lost": True,
        },
        "known_unknowns": [
            "Confidence scoring remains unknown; stakes do not depend on it."
        ],
    }
    (root / "config/competition.yaml").write_text(yaml.safe_dump(config))
    base = root / f"data/round_{number:02d}"
    if base.exists():
        import shutil

        shutil.rmtree(base)
    (base / "research").mkdir(parents=True)
    (base / "model_outputs").mkdir()
    (base / "monitoring").mkdir()
    ids = [f"Q{i:02d}" for i in range(1, count + 1)]
    questions = [
        {
            "question_id": q,
            "title": "Synthetic election category" if q == "Q10" else f"Synthetic {q}",
            "exact_target": f"Synthetic outcome {q}",
            "political_safeguard_required": q == "Q10",
        }
        for q in ids
    ]
    (base / "questions.yaml").write_text(
        yaml.safe_dump({"round": {"number": number}, "questions": questions})
    )
    with (base / "forecasts.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FORECAST_COLUMNS)
        writer.writeheader()
        for index, q in enumerate(ids, 1):
            answer = (
                "Participant-selected synthetic category"
                if q == "Q10"
                else str(index / 10)
            )
            writer.writerow(
                {
                    "question_id": q,
                    "forecast": "" if q == missing else answer,
                    "confidence": "50",
                    "status": "draft",
                }
            )
            (base / f"research/{q.lower()}_synthetic.qmd").write_text(
                f"# {q} synthetic\n\nParticipant decision: {answer}.\n\n## Update history\nInitial synthetic human decision.\n"
            )
    with (base / "results.csv").open("w", newline="") as f:
        csv.writer(f).writerow(RESULT_COLUMNS)
    (base / "revisions.jsonl").write_text("")
    (base / "monitoring/watchlist.yaml").write_text(
        yaml.safe_dump(
            {
                "round": number,
                "questions": {q: {"status": "needs_research"} for q in ids},
            }
        )
    )
    (base / "monitoring/catalysts.yaml").write_text(
        yaml.safe_dump({"round": number, "events": []})
    )
    (base / "monitoring/state.json").write_text('{"seen_information":[]}')
    (base / "monitoring/events.jsonl").write_text("")
    (base / "monitoring/runs.jsonl").write_text("")
    (base / "monitoring/digest.md").write_text(
        "Synthetic monitoring context; no collection performed."
    )
    (root / ".gitignore").write_text("__pycache__/\n*.pyc\n.pytest_cache/\n")
    (root / "src/marketmind").mkdir(parents=True, exist_ok=True)
    (root / "src/marketmind/__init__.py").write_text("SYNTHETIC_SOURCE = True\n")
    (root / "src/marketmind/__main__.py").write_text("""import sys
from pathlib import Path
assert sys.argv[1] in {'validate','summary'}
assert list(Path('data').glob('round_*/research/*.qmd'))
print('Synthetic repository validated from isolated source')
""")
    (root / "tests").mkdir(exist_ok=True)
    (root / "tests/test_synthetic.py").write_text("""from pathlib import Path
import marketmind
def test_source_and_research():
    assert marketmind.SYNTHETIC_SOURCE
    for path in Path('data').glob('round_*/research/*.qmd'):
        assert 'Participant decision:' in path.read_text()
        assert 'Update history' in path.read_text()
""")
    fixture_commit(root)
    return ids


def stream(text, *, terminal="completed", citation=None, web=False):
    annotations = (
        [
            dict(
                type="url_citation",
                start_index=0,
                end_index=len(text),
                url=citation,
                title="Synthetic source",
            )
        ]
        if citation
        else []
    )
    message = dict(
        id="msg_fixture",
        type="message",
        role="assistant",
        status="completed",
        content=[dict(type="output_text", text=text, annotations=annotations)],
    )
    output = []
    if web:
        output.append(
            dict(
                id="ws_fixture",
                type="web_search_call",
                status="completed",
                action={
                    "type": "search",
                    "query": "synthetic evidence",
                    "sources": [{"type": "url", "url": citation}],
                },
            )
        )
    output.append(message)
    response = dict(
        id="resp_fixture",
        object="response",
        created_at=1,
        status="completed",
        model="fixture-model",
        output=output,
        parallel_tool_calls=False,
        tool_choice="auto",
        tools=[],
        usage={"input_tokens": 12, "output_tokens": 4, "total_tokens": 16},
        error=None,
        incomplete_details=None,
    )
    events = [
        dict(
            type="response.created",
            response=response | {"status": "in_progress", "output": []},
        )
    ]
    for index, item in enumerate(output):
        events.append(
            dict(
                type="response.output_item.added",
                output_index=index,
                item=item
                if item["type"] != "message"
                else item | {"status": "in_progress", "content": []},
            )
        )
        if item["type"] == "message":
            events += [
                dict(
                    type="response.content_part.added",
                    item_id=item["id"],
                    output_index=index,
                    content_index=0,
                    part=dict(type="output_text", text="", annotations=[]),
                ),
                dict(
                    type="response.output_text.delta",
                    item_id=item["id"],
                    output_index=index,
                    content_index=0,
                    delta=text,
                ),
                dict(
                    type="response.output_text.done",
                    item_id=item["id"],
                    output_index=index,
                    content_index=0,
                    text=text,
                ),
                dict(
                    type="response.content_part.done",
                    item_id=item["id"],
                    output_index=index,
                    content_index=0,
                    part=item["content"][0],
                ),
            ]
        events.append(
            dict(type="response.output_item.done", output_index=index, item=item)
        )
    if terminal.startswith("raw_sse:"):
        events.append(
            {
                "type": "error",
                "error": {
                    "code": terminal.split(":", 1)[1],
                    "message": "private-provider-message",
                },
            }
        )
    elif terminal == "completed":
        events.append(dict(type="response.completed", response=response))
    elif terminal == "incomplete":
        events.append(
            dict(
                type="response.incomplete",
                response=response
                | {
                    "status": "incomplete",
                    "incomplete_details": {"reason": "max_output_tokens"},
                },
            )
        )
    elif terminal != "closed":
        events.append(
            dict(
                type="response.failed",
                response=response
                | {
                    "status": "failed",
                    "error": {"code": terminal, "message": "Synthetic failure"},
                },
            )
        )
    for index, event in enumerate(events):
        event["sequence_number"] = index
    return "".join(
        "event: " + e["type"] + "\ndata: " + json.dumps(e) + "\n\n" for e in events
    )


class Provider:
    def __init__(self):
        self.calls = []
        self.scripts = defaultdict(deque)
        self.auth_calls = []
        self.access = "E2E_ACCESS_SECRET_1"
        self.refresh = "E2E_REFRESH_SECRET_1"
        self.generation = 1
        self.refresh_error = None
        self.holds = {}
        self.stake = 1000
        self.extra_paths = ()
        self.handoff_ready = True
        self.model_error = None

    def script(self, role, target, outcome):
        self.scripts[(role, target)].append(outcome)

    async def handle(self, request):
        if request.url.host == "auth.openai.com":
            self.auth_calls.append(request)
            if request.url.path.endswith("openid-configuration"):
                return httpx2.Response(
                    200,
                    json=dict(
                        issuer=ISSUER,
                        authorization_endpoint=ISSUER + "/api/accounts/authorize",
                        token_endpoint=ISSUER + "/api/accounts/oauth/token",
                        jwks_uri=ISSUER + "/.well-known/jwks.json",
                    ),
                )
            form = parse_qs(request.content.decode())
            if form.get("grant_type") == ["refresh_token"]:
                assert form["refresh_token"] == [self.refresh]
                assert "scope" not in form
                if self.refresh_error:
                    if self.refresh_error == "network":
                        raise httpx2.ConnectError(
                            "Synthetic network outage", request=request
                        )
                    return httpx2.Response(
                        503 if self.refresh_error == "temporary_error" else 400,
                        json={"error": self.refresh_error},
                    )
            self.generation += 1
            self.access = f"E2E_ACCESS_SECRET_{self.generation}"
            self.refresh = f"E2E_REFRESH_SECRET_{self.generation}"
            return httpx2.Response(
                200,
                json=dict(
                    access_token=self.access,
                    refresh_token=self.refresh,
                    id_token="E2E_ID_SECRET",
                    token_type="Bearer",
                    expires_in=3600,
                    scope=SCOPES,
                ),
            )
        assert request.url.host == "api.openai.com"
        assert request.headers["authorization"] == "Bearer " + self.access
        if request.url.path == "/v1/models":
            if self.model_error == "network":
                raise httpx2.ConnectError("Synthetic catalog outage", request=request)
            return httpx2.Response(
                200, json={"models": [{"slug": "fixture-model", "visibility": "list"}]}
            )
        assert request.method == "POST" and request.url.path == "/v1/responses"
        body = json.loads(request.content)
        assert (
            body["store"] is False
            and body["stream"] is True
            and not UNSUPPORTED & body.keys()
        )
        assert isinstance(body["input"], list)
        context = json.loads(
            body["instructions"].rsplit("Current app context:\n", 1)[1]
        )
        name = body.get("text", {}).get("format", {}).get("schema", {}).get("title", "")
        role = (
            Role.ROUND_DIRECTOR
            if name == "RoundTriageOutput"
            else Role.IMPLEMENTATION_HANDOFF
            if name == "ImplementationHandoffOutput"
            else Role.ALLOCATION
            if name == "AllocationOutput" or "previous_proposal" in context
            else Role.QUESTION_RESEARCH
            if "tool_context" in context
            else Role.ROUND_DIRECTOR
        )
        target = context.get("tool_context", {}).get("question_id")
        number = context.get("tool_context", context.get("round_context"))[
            "round_number"
        ]
        self.calls.append(
            dict(role=role, target=target, number=number, body=body, context=context)
        )
        types = {t["type"] for t in body.get("tools", [])}
        assert ("web_search" in types) == (
            role in {Role.ROUND_DIRECTOR, Role.QUESTION_RESEARCH}
        )
        if (role, target) in self.holds:
            await self.holds[(role, target)].wait()
        outcome = (
            self.scripts[(role, target)].popleft()
            if self.scripts[(role, target)]
            else "completed"
        )
        if isinstance(outcome, tuple):
            status, data = outcome
            return httpx2.Response(
                status, json=data, headers={"x-request-id": "req_e2e"}
            )
        if outcome == "network":
            raise httpx2.ConnectError("Synthetic model network outage", request=request)
        structured = name in {
            "RoundTriageOutput",
            "ImplementationHandoffOutput",
            "AllocationOutput",
        }
        if name == "RoundTriageOutput":
            output = RoundTriageOutput(
                round_number=number,
                question_briefs=[
                    QuestionBrief(
                        question_id=q,
                        title=q,
                        exact_target_summary="Synthetic target",
                        provisional_methodology_class="HYBRID",
                        urgency="MEDIUM",
                        historical_data_feasibility="UNKNOWN",
                    )
                    for q in context["round_context"]["question_ids"]
                ],
            ).model_dump(mode="json")
        elif name == "ImplementationHandoffOutput":
            output = ImplementationHandoffOutput(
                round_number=number,
                question_id=target,
                forecasting_repo_head=context["tool_context"]["snapshot"]["head_sha"],
                readiness="READY" if self.handoff_ready else "NOT_READY",
                blockers=[] if self.handoff_ready else ["Missing synthetic evidence"],
                proposed_paths=self.extra_paths,
                implementation_spec="Preserve the participant decision and add independently validated synthetic implementation evidence."
                if self.handoff_ready
                else None,
            ).model_dump(mode="json")
        elif name == "AllocationOutput":
            output = AllocationOutput(
                round_number=number,
                forecasting_repo_head=context["round_context"]["snapshot"]["head_sha"],
                readiness="FINAL_ALLOCATION_READY",
                recommended_allocation=[
                    dict(
                        question_id=q,
                        proposed_stake=self.stake,
                        reasoning="Synthetic approved durable answer",
                    )
                    for q in context["round_context"]["question_ids"]
                ],
                qa_notes=[
                    "Confidence scoring is unknown; allocation does not depend on it."
                ],
            ).model_dump(mode="json")
        else:
            output = f"Synthetic evidence for {target or role}; chat cannot approve, commit, push or submit."
        text = (
            "{malformed"
            if outcome == "malformed"
            else json.dumps(output)
            if structured
            else output
        )
        citation = f"https://example.invalid/synthetic/{target or 'round'}"
        return httpx2.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=stream(
                text,
                terminal=outcome if outcome != "malformed" else "completed",
                citation=None if structured else citation,
                web=role in {Role.ROUND_DIRECTOR, Role.QUESTION_RESEARCH},
            ),
        )


class Harness:
    def __init__(self, repo, directory, fake_codex):
        self.repo_root = repo
        self.directory = directory
        self.provider = Provider()
        self.credentials = MemoryCredentialStore()
        self.fake_codex = lambda **kwargs: fake_codex(
            auth_label="Logged in using ChatGPT", **kwargs
        )
        self.executable = self.fake_codex(scoped_writes=True)
        self.event = 0
        self.settings = Settings(
            forecasting_repo=repo,
            state_db=directory / "state/workflow.sqlite3",
            app_root=ROOT,
            agent_model="fixture-model",
            forecast_python=Path(sys.executable),
            codex_executable=str(self.executable),
        )
        self.app = None
        self.client = None

    def event_id(self):
        self.event += 1
        return f"human:e2e:{self.event}"

    async def open(self, *, signin=True):
        store = LocalStore(self.settings.state_db.parent / "app")
        oauth = OAuthService(
            store,
            credentials=self.credentials,
            http=httpx2.AsyncClient(
                transport=httpx2.MockTransport(self.provider.handle)
            ),
            identity_verifier=self.verify_identity,
        )
        self.app = Application(self.settings, store=store, oauth=oauth)
        self.app.runtime = AgentRuntime(
            oauth,
            self.app.repository,
            ROOT / "skills",
            model="fixture-model",
            transport=httpx2.MockTransport(self.provider.handle),
            gate=self.app.gate,
        )
        self.app.acquire()
        origin = f"http://127.0.0.1:{self.settings.app_port}"
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(
                app=create_app(self.app, manage_lifecycle=False),
                raise_app_exceptions=False,
            ),
            base_url=origin,
        )
        page = await self.client.get("/")
        self.headers = {
            "x-csrf-token": re.search(
                r'name="csrf-token" content="([^"]+)"', page.text
            )[1],
            "origin": origin,
        }
        if signin and not (oauth.account or {}).get("connected"):
            await self.signin()
        return self

    @staticmethod
    async def verify_identity(token, client_id, nonce):
        assert token == "E2E_ID_SECRET" and client_id == "oaiapp_e2e" and nonce
        return dict(sub="synthetic-subject", email="participant@example.invalid")

    async def signin(self):
        q = parse_qs(urlparse((await self.post("/auth/start", {}))["url"]).query)
        result = await self.client.get(
            "/auth/callback",
            params={
                "state": q["state"][0],
                "code": "synthetic-code",
                "client_id": "oaiapp_e2e",
            },
        )
        assert result.status_code == 303, result.text

    async def close(self):
        if self.client:
            await self.client.aclose()
            self.client = None
        if self.app:
            await self.app.close()
            self.app = None

    async def restart(self, *, signin=False):
        await self.close()
        await self.open(signin=signin)

    async def post(self, path, body, *, expected=200):
        result = await self.client.post("/api" + path, json=body, headers=self.headers)
        assert result.status_code == expected, (path, result.status_code, result.text)
        return result.json()

    async def get(self, path):
        result = await self.client.get("/api" + path)
        assert result.status_code == 200, (path, result.text)
        return result.json()

    async def settle(self):
        for _ in range(30):
            tasks = [t for t in self.app.tasks.values() if not t.done()]
            if not tasks:
                return
            await asyncio.gather(*tasks)
        raise AssertionError("Application dispatcher did not settle")

    async def activate(self, number=1):
        await self.post(f"/round/{number}/initialize", {})
        await self.post(f"/round/{number}/start", {})
        await self.settle()
        assert self.app.workflow.get_round(number).state.value == "QUESTIONS_ACTIVE", (
            [
                {k: r[k] for k in ("status", "failure_kind")}
                for r in self.app.store.runs(number)
            ],
            [
                (
                    c["role"],
                    c["body"]
                    .get("text", {})
                    .get("format", {})
                    .get("schema", {})
                    .get("title"),
                )
                for c in self.provider.calls
            ],
        )

    async def chat(self, qid, message=None, *, number=1, settle=True):
        run = await self.post(
            f"/round/{number}/{qid}/chat",
            {
                "message": message or f"Investigate synthetic {qid}",
                "event_id": self.event_id(),
            },
        )
        if settle:
            await self.settle()
        return self.app.store.run(run["id"])

    async def approve_research(self, qid, *, number=1, settle=True):
        preview = await self.post(f"/round/{number}/{qid}/research/review", {})
        await self.post(
            f"/round/{number}/{qid}/research/approve",
            {
                "confirmed": True,
                "version": preview["version"],
                "revision": preview["revision"],
                "event_id": self.event_id(),
            },
        )
        if settle:
            await self.settle()
        return preview

    async def approve_implementation(self, qid, *, number=1, push=False):
        question = self.app.workflow.get_question(number, qid)
        await self.post(
            f"/round/{number}/{qid}/implementation/approve",
            {
                "confirmed": True,
                "version": question.current_implementation_version,
                "revision": question.revision,
                "event_id": self.event_id(),
                "push": push,
            },
        )
        await self.settle()

    async def complete_questions(self, *, number=1, count=10):
        for index in range(1, count + 1):
            qid = f"Q{index:02d}"
            run = await self.chat(qid, number=number)
            assert run["status"] == "COMPLETED"
            await self.approve_research(qid, number=number)
            assert (
                self.app.workflow.get_question(number, qid).state.value
                == "AWAITING_IMPLEMENTATION_REVIEW"
            ), (
                qid,
                self.app.workflow.get_question(number, qid).state,
                [
                    (r.status, r.failure_code, r.failure_message)
                    for r in self.app.executor.jobs.records(number)
                ],
            )
            await self.approve_implementation(qid, number=number)

    async def approve_allocation(self, *, number=1):
        value = await self.get(f"/round/{number}")
        p = value["allocation"]
        assert p
        await self.post(
            f"/round/{number}/allocation/approve",
            {
                "confirmed": True,
                "version": p["version"],
                "revision": value["workflow"]["round_workflow"]["revision"],
                "event_id": self.event_id(),
            },
        )
        return p

    def run(self, scenario):
        async def execute():
            try:
                await self.open()
                return await scenario(self)
            finally:
                await self.close()

        return asyncio.run(execute())
