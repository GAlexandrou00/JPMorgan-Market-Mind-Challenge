'use strict';
const $ = id => document.getElementById(id),
    csrf = document.querySelector('meta[name="csrf-token"]').content;
let state = null,
    round = null,
    target = 'control',
    roundData = null,
    activeRun = null,
    source = null,
    confirmAction = null,
    renderedConversation = null;
const route = location.pathname.match(/^\/round\/(\d+)\/(control|allocation|Q\d{2})$/);
const id = () => crypto.randomUUID();
async function api(path, body) {
    const response = await fetch('/api' + path, {
        method: body === undefined ? 'GET' : 'POST',
        headers: body === undefined ? {} : {
            'Content-Type': 'application/json',
            'X-CSRF-Token': csrf
        },
        body: body === undefined ? undefined : JSON.stringify(body)
    });
    const value = await response.json();
    if (!response.ok) throw new Error(value.detail || 'Operation failed');
    return value;
}
// Keep the mounted subtitle and its loaded content during polling.
function updateSubtitle(key, text) {
    const subtitle = $('subtitle');
    if (subtitle.dataset.target !== key) {
        subtitle.dataset.target = key;
        subtitle.textContent = text ?? 'Loading question…';
    } else if (text !== undefined && subtitle.textContent !== text) subtitle.textContent = text;
}

function notify(text) {
    $('notification').textContent = text || '';
}

function button(label, action) {
    const b = document.createElement('button');
    b.textContent = label;
    b.onclick = () => perform(action);
    return b;
}
async function perform(action) {
    try {
        notify('');
        await action();
        await refresh();
    } catch (e) {
        notify(e.message);
    }
}

function appendImplementationScopeControl(container, scope, action) {
    if (scope?.requires_authorization) container.append(button('Allow additional files', action));
    if (scope?.error) container.append(document.createTextNode('Implementation needs attention: ' + scope.error));
}

function stableControls(container, next) {
    if (container.childNodes.length === next.childNodes.length && Array.from(container.childNodes).every((node, i) => node.isEqualNode(next.childNodes[i]))) {
        const current = container.querySelectorAll('button'),
            updates = next.querySelectorAll('button');
        current.forEach((b, i) => {
            b.onclick = updates[i].onclick;
        });
        return;
    }
    container.replaceChildren(...next.childNodes);
}

function words(value) {
    return (value || '').replaceAll('_', ' ').toLowerCase().replace(/^./, c => c.toUpperCase());
}

function stageLabel(data, selectedTarget) {
    if (data.completion) return 'Round closed · manual submission observed';
    const workflow = data.workflow.round_workflow;
    if (selectedTarget.startsWith('Q')) return words(data.workflow.questions.find(q => q.question_id === selectedTarget)?.state);
    if (workflow.state !== 'TRIAGE_IN_PROGRESS') return words(workflow.state);
    const run = data.runs.filter(r => r.role === 'RoundDirectorAgent' && !r.session_id).at(-1);
    const labels = {
        FAILED: 'Triage failed — Retry saved run',
        INTERRUPTED: 'Triage interrupted — Retry saved run',
        PAUSED_USAGE_LIMIT: 'Triage paused — usage limit; Retry when available',
        PAUSED_TEMPORARY: 'Triage paused — temporary failure; Retry later',
        PENDING: 'Triage reserved — Resume saved run',
        STALE_REJECTED: 'Triage requires inspection — saved attempt rejected'
    };
    return labels[run?.status] || (run?.status === 'RUNNING' ? 'Triage in progress' : 'Triage awaiting result — inspect saved runs');
}

function syncSelectedModel(model) {
    const select = $('model');
    if (!model) return;
    let option = Array.from(select.options).find(o => o.value === model);
    if (!option) {
        option = document.createElement('option');
        option.value = model;
        option.textContent = model + ' (saved; Refresh models to verify)';
        select.append(option);
    }
    select.value = model;
}

function visible(item) {
    if (typeof item.content === 'string') return item.content;
    return (item.content || []).map(c => c.text || '').join('\n');
}

function message(item, container = $('messages')) {
    if (!item.content) return;
    const d = document.createElement('div');
    d.className = 'message ' + item.role;
    const speaker = document.createElement('span');
    speaker.className = 'speaker';
    speaker.textContent = ({
        HUMAN_PARTICIPANT: 'Human participant',
        QUESTION_RESEARCH_AGENT: 'Sol question agent',
        DESKTOP_RESEARCH_AGENT: 'Codex research agent',
        ASTRA_SUPERVISOR: 'Astra supervisor',
        SUPERVISOR_AGENT: 'Supervisor',
        CODEX_HANDOFF_AGENT: 'Codex / handoff',
        ALLOCATION_AGENT: 'Allocation agent',
        ROUND_DIRECTOR_AGENT: 'Round director'
    })[item.actor] || (item.role === 'user' ? 'Human participant' : item.role === 'developer' ? 'MarketMind notice' : 'Research agent (legacy)');
    if (item.provenance) {
        d.dataset.instructionId = item.provenance.instruction_id || '';
        const audit = document.createElement('small');
        audit.className = 'provenance';
        audit.textContent = [item.provenance.model, item.provenance.effort ? 'Effort: ' + item.provenance.effort : '', item.provenance.run_id ? 'Run: ' + item.provenance.run_id : '', item.provenance.snapshot_hash ? 'Snapshot: ' + item.provenance.snapshot_hash.slice(0, 12) : ''].filter(Boolean).join(' · ');
        d.append(audit);
    }
    if (['ASTRA_SUPERVISOR', 'SUPERVISOR_AGENT'].includes(item.actor)) d.classList.add('supervisor-message');
    const body = document.createElement('div');
    body.className = 'message-body';
    if (window.MarketMindText) MarketMindText.render(body, visible(item));
    else body.textContent = visible(item);
    d.append(speaker, body);
    for (const c of item.content || []) {
        if (typeof c !== 'object') continue;
        for (const a of c.annotations || []) {
            if (a.type !== 'url_citation') continue;
            try {
                const u = new URL(a.url);
                if (u.protocol !== 'https:' && u.protocol !== 'http:') continue;
                const link = document.createElement('a');
                link.href = u.href;
                link.textContent = a.title || u.hostname;
                link.target = '_blank';
                link.rel = 'noopener noreferrer';
                d.append(link);
            } catch {}
        }
    }
    container.append(d);
}

function preview(title, version, content, action) {
    $('review-title').textContent = title;
    $('review-version').textContent = version;
    $('review-content').textContent = content;
    confirmAction = action;
    $('review-dialog').showModal();
}
$('close-review').onclick = () => $('review-dialog').close();
$('confirm-review').onclick = () => perform(async () => {
    await confirmAction();
    $('review-dialog').close();
});
let refreshing = false;
async function refresh() {
    if (refreshing) return;
    refreshing = true;
    try {
        await refreshState();
    } finally {
        refreshing = false;
    }
}
async function refreshState() {
    state = await api('/state');
    syncSelectedModel(state.model);
    $('repo-status').textContent = state.repository.branch + ' · ' + (state.repository.is_clean ? 'Clean' : 'Changes awaiting review') + (state.repository.behind_count ? ' · Behind remote' : '');
    $('repo-head').textContent = state.repository.head_sha + '\nUpstream: ' + (state.repository.upstream_ref || 'Unavailable') + '\nAhead: ' + (state.repository.ahead_count ?? 'Unknown') + ' · Behind: ' + (state.repository.behind_count ?? 'Unknown');
    $('connection').textContent = state.account?.connected ? (state.account.email || 'Signed in') : 'Not connected';
    $('connect').textContent = state.account?.connected ? 'Enable ChatGPT plan usage' : 'Continue with ChatGPT';
    $('connect').hidden = !!state.account?.scopes?.includes('chatgpt.tokens.use.direct') && state.account.connected;
    $('signout').hidden = !state.account?.connected;
    $('usage').hidden = state.usage.state === 'AVAILABLE';
    $('usage').textContent = state.usage.state === 'PAUSED_USAGE_LIMIT' ? 'Usage limit reached. Your work is saved. Review ChatGPT Settings → Usage to see which limit applies and when it resets. Use Retry on the saved run.' : 'ChatGPT plan availability is temporarily unavailable. Your work is saved. Retry later.';
    const options = state.available_rounds;
    if (!$('round').options.length) {
        for (const n of options) {
            const o = document.createElement('option');
            o.value = n;
            o.textContent = 'Round ' + n;
            $('round').append(o);
        }
        round = route && state.rounds.includes(Number(route[1])) ? Number(route[1]) : state.rounds.at(-1) || options[0];
        if (route && round === Number(route[1])) target = route[2];
        if (round) $('round').value = round;
    }
    $('initialize').hidden = state.rounds.includes(Number(round));
    if (!round || !state.rounds.includes(Number(round))) {
        $('tabs').replaceChildren();
        $('start').disabled = true;
        return;
    }
    roundData = await api('/round/' + round);
    $('start').disabled = roundData.workflow.round_workflow.state !== 'CREATED';
    $('stage').textContent = stageLabel(roundData, target);
    $('readiness').textContent = roundData.completion ? 'Historical app workflow below; the manually completed round is recorded separately.' : roundData.plan.ready_question_count + ' of ' + roundData.plan.required_question_count + ' questions ready for allocation.';
    const tabs = document.createElement('div');
    for (const t of ['control', ...roundData.workflow.round_workflow.required_question_ids, 'allocation']) {
        const b = button(t === 'control' ? 'Control' : t === 'allocation' ? 'Allocation' : t, async () => {
            target = t;
            await renderTab();
        });
        if (t === target) b.classList.add('active');
        if (t.startsWith('Q')) {
            const s = document.createElement('small');
            s.textContent = words(roundData.workflow.questions.find(q => q.question_id === t)?.state);
            b.append(s);
        }
        tabs.append(b);
    }
    stableControls($('tabs'), tabs);
    $('blockers').textContent = JSON.stringify({
        allocation_status: roundData.workflow.round_workflow.state,
        readiness: roundData.plan.readiness,
        repository_blocks: state.blocks
    }, null, 2);
    $('questions').replaceChildren();
    for (const q of roundData.workflow.questions) {
        const tr = document.createElement('tr');
        const activity = roundData.runs.filter(r => r.target === q.question_id).at(-1);
        for (const text of [q.question_id, words(q.state), words(activity?.status) || 'No run', words((roundData.implementations || []).filter(j => j.question_id === q.question_id).at(-1)?.status) || 'No job', roundData.plan.readiness.per_question.find(r => r.question_id === q.question_id)?.ready ? 'Yes' : 'No']) {
            const td = document.createElement('td');
            td.textContent = text;
            tr.append(td);
        }
        $('questions').append(tr);
    }
    $('run-list').replaceChildren();
    if (state.review_lock && state.review_lock.phase !== 'AWAITING_REVIEW') $('run-list').append(button('Inspect interrupted implementation', () => api('/implementation/recover', {
        confirmed: true
    })));
    for (const r of roundData.runs.slice(-15).reverse()) {
        const row = document.createElement('div');
        row.append(document.createTextNode((r.target || r.role) + ' · ' + words(r.status) + ' · ' + (r.model || 'Legacy/default') + ' · Effort: ' + (r.effort || 'runtime default')));
        if (['PAUSED_USAGE_LIMIT', 'PAUSED_TEMPORARY', 'INTERRUPTED', 'FAILED'].includes(r.status)) {
            row.append(button('Retry', async () => {
                await api('/run/' + r.id + '/retry', {});
                watch(r.id);
            }));
            row.append(button('Dismiss unanswered attempt', () => api('/run/' + r.id + '/dismiss', {})));
        }
        if (r.status === 'PENDING') row.append(button('Resume reserved run', () => api('/run/' + r.id + '/retry', {})));
        if (r.status === 'RUNNING' && r.session_id) row.append(button('View stream', async () => {
            target = r.target;
            await renderTab();
            watch(r.id);
        }));
        $('run-list').append(row);
    }
    for (const job of roundData.implementations || []) {
        const row = document.createElement('div');
        row.textContent = job.question_id + ' · Codex · ' + words(job.status) + (job.failure_code ? ' · ' + job.failure_code : '');
        if (job.failure_message) {
            const detail = document.createElement('span');
            detail.textContent = job.failure_message;
            row.append(detail);
        }
        const details = document.createElement('details');
        const summary = document.createElement('summary');
        summary.textContent = 'Implementation history and validation';
        const pre = document.createElement('pre');
        pre.textContent = JSON.stringify({
            history: job.history,
            changed_paths: job.actual_changed_paths,
            validation: job.validation_summary,
            failure: job.failure_code
        }, null, 2);
        details.append(summary, pre);
        row.append(details);
        $('run-list').append(row);
    }
    if (roundData.triage) {
        $('triage-body').textContent = 'Triage version: ' + roundData.triage + '\n\n' + JSON.stringify(roundData.triage_output, null, 2);
    }
    await renderTab();
}
async function renderTab() {
    history.replaceState(null, '', '/round/' + round + '/' + target);
    const renderTarget = target,
        renderRound = round;
    const currentRun = roundData.runs.filter(r => r.session_id && r.target === target && ['PENDING', 'RUNNING'].includes(r.status)).at(-1);
    const conversationKey = round + ':' + target;
    if (renderedConversation !== conversationKey) {
        $('messages').style.visibility = 'hidden';
        $('messages').setAttribute('aria-busy', 'true');
    }
    if (renderedConversation !== conversationKey || activeRun !== (currentRun?.id || null)) {
        if (source) source.close();
        source = null;
        $('partial').hidden = true;
    }
    renderedConversation = conversationKey;
    activeRun = currentRun?.id || null;
    if (currentRun && currentRun.status === 'RUNNING' && !source) watch(currentRun.id);
    $('cancel').hidden = !activeRun;
    $('title').textContent = target === 'control' ? 'Control' : target === 'allocation' ? 'Allocation' : target;
    $('stage').textContent = stageLabel(roundData, target);
    updateSubtitle(conversationKey, target === 'control' ? 'Research, implementation review and allocation in one local workspace.' : target === 'allocation' ? 'Review approved question state and the round allocation proposal.' : undefined);
    $('control').hidden = target !== 'control';
    $('question').hidden = !target.startsWith('Q');
    $('allocation').hidden = target !== 'allocation';
    $('conversation').hidden = target === 'control';
    document.querySelectorAll('#tabs button').forEach(b => b.classList.toggle('active', b.textContent.startsWith(target === 'control' ? 'Control' : target === 'allocation' ? 'Allocation' : target)));
    if (target === 'control') return;
    $('send').disabled = !!activeRun;
    const data = await api('/round/' + round + '/' + target + '/history');
    if (target !== renderTarget || round !== renderRound) return;
    $('messages').style.visibility = 'visible';
    $('messages').removeAttribute('aria-busy');
    const historyKey = conversationKey + JSON.stringify(data.items);
    if ($('messages').dataset.historyKey !== historyKey) {
        $('messages').replaceChildren();
        for (const item of data.items) message(item);
        $('messages').dataset.historyKey = historyKey;
    }
    $('human-controls').replaceChildren();
    $('allocation-controls').replaceChildren();
    if (target.startsWith('Q')) {
        const q = roundData.workflow.questions.find(q => q.question_id === target);
        if (!q) {
            $('send').disabled = true;
            updateSubtitle(conversationKey, 'Start triage before opening question research.');
            return;
        }
        $('send').disabled = !!activeRun;
        const initial = roundData.runs.find(r => r.action_id === 'chat:initial-research:' + round + ':' + target);
        if (!initial && !data.items.length && ['NOT_STARTED', 'RESEARCHING'].includes(q.state)) {
            $('human-controls').append(button('Start Deep Research', async () => {
                const number = round,
                    qid = target;
                const run = await api('/round/' + number + '/' + qid + '/research/start', {});
                if (['PENDING', 'RUNNING'].includes(run.status)) watch(run.id);
            }));
        } else if (initial) {
            $('human-controls').append(document.createTextNode('Initial deep research: ' + words(initial.status) + '. Continue discussion or inspect the saved run in Control.'));
        }
        $('stage').textContent = roundData.completion ? 'Round closed · manual submission observed' : words(q.state);
        const c = data.context.tool_context;
        updateSubtitle(conversationKey, c.definition.data.title || c.definition.data.question_text || 'Question research');
        $('context').textContent = JSON.stringify({
            triage_brief: data.context.question_brief,
            question: c.definition.data,
            research: c.research.data,
            forecast: c.forecast.data,
            monitoring: c.monitoring,
            repository_head: c.snapshot.head_sha
        }, null, 2);
        if (['RESEARCHING', 'AWAITING_RESEARCH_APPROVAL'].includes(q.state)) $('human-controls').append(button('Review / Approve Research', async () => {
            const p = await api('/round/' + round + '/' + target + '/research/review', {});
            preview('Approve research for ' + target, p.version, p.snapshot.items.map(i => visible(i)).join('\n\n'), () => api('/round/' + round + '/' + target + '/research/approve', {
                confirmed: true,
                version: p.version,
                revision: p.revision,
                event_id: id()
            }));
        }));
        if (q.state === 'READY_FOR_IMPLEMENTATION') {
            $('human-controls').append(button('Retry implementation', async () => {
                const number = round,
                    qid = target;
                const result = await api('/round/' + number + '/' + qid + '/implementation/retry', {});
                notify(result.status);
            }));
            appendImplementationScopeControl($('human-controls'), roundData.implementation_scopes?.[target], async () => {
                const number = round,
                    qid = target;
                const p = await api('/round/' + number + '/' + qid + '/scope');
                preview('Allow additional files for ' + qid, p.head, 'The AI also wants to change:\n' + p.additional_paths.join('\n') + '\n\nAllow these changes as part of the approved research implementation?', () => api('/round/' + number + '/' + qid + '/scope', {
                    ...p,
                    confirmed: true
                }));
            });
            if (state.review_lock) $('human-controls').append(document.createTextNode('Waiting for repository review lock.'));
        }
        const lock = state.review_lock;
        $('implementation').hidden = !(lock && lock.question_id === target);
        if (lock && lock.question_id === target) {
            $('implementation-summary').textContent = words(lock.phase);
            $('implementation-evidence').textContent = JSON.stringify({
                version: lock.result?.implementation_version,
                changed_paths: lock.result?.actual_changed_paths,
                validation: lock.result?.validation_summary,
                summary: lock.result?.codex_report?.summary
            }, null, 2);
            if (q.state === 'AWAITING_IMPLEMENTATION_REVIEW' && lock.phase === 'AWAITING_REVIEW') {
                for (const [decision, label] of [
                        ['approve', 'Approve Implementation'],
                        ['revision', 'Request Implementation Revision'],
                        ['reopen', 'Reopen Research']
                    ]) $('human-controls').append(button(label, async () => {
                    const reason = decision === 'approve' ? '' : prompt('Reason for ' + label);
                    if (decision !== 'approve' && !reason) return;
                    preview(label, q.current_implementation_version, $('implementation-evidence').textContent, () => api('/round/' + round + '/' + target + '/implementation/' + decision, {
                        confirmed: true,
                        version: q.current_implementation_version,
                        revision: q.revision,
                        reason,
                        event_id: id(),
                        push: false
                    }));
                }));
                $('human-controls').append(button('Approve & Push', async () => preview('Approve implementation and push to origin', q.current_implementation_version, $('implementation-evidence').textContent, () => api('/round/' + round + '/' + target + '/implementation/approve', {
                    confirmed: true,
                    version: q.current_implementation_version,
                    revision: q.revision,
                    event_id: id(),
                    push: true
                }))));
            }
        }
        if (q.state !== 'RESEARCHING' && q.state !== 'NOT_STARTED' && q.state !== 'AWAITING_IMPLEMENTATION_REVIEW') $('human-controls').append(button('Reopen Research', async () => {
            const reason = prompt('Reason to reopen research');
            if (!reason) return;
            await api('/round/' + round + '/' + target + '/research/reopen', {
                revision: q.revision,
                reason,
                event_id: id()
            });
        }));
    } else {
        const p = roundData.allocation;
        $('allocation-lock').hidden = !!p;
        $('conversation').hidden = false;
        $('proposal').replaceChildren();
        if (p) {
            const h = document.createElement('h2');
            h.textContent = words(p.snapshot.output.readiness);
            const pre = document.createElement('pre');
            pre.textContent = JSON.stringify(p.snapshot.output, null, 2);
            $('proposal').append(h, pre);
            const rw = roundData.workflow.round_workflow;
            if (rw.state === 'AWAITING_ALLOCATION_APPROVAL') $('allocation-controls').append(button('Review / Approve Allocation', async () => preview('Approve allocation', p.version, pre.textContent, () => api('/round/' + round + '/allocation/approve', {
                confirmed: true,
                version: p.version,
                revision: rw.revision,
                event_id: id()
            }))));
            $('allocation-controls').append(button('Generate Revised Allocation', async () => {
                const reason = prompt('What should the revised allocation address?');
                if (reason) await api('/round/' + round + '/allocation/revise', {
                    confirmed: true,
                    revision: rw.revision,
                    reason,
                    event_id: id()
                });
            }));
            if (rw.state === 'ALLOCATION_APPROVED') $('allocation-controls').append(button('Export submission sheet', async () => {
                $('sheet').textContent = JSON.stringify(await api('/round/' + round + '/submission-sheet'), null, 2);
            }));
        }
    }
}

function watch(runId) {
    if (source) source.close();
    activeRun = runId;
    $('send').disabled = true;
    $('cancel').hidden = false;
    $('partial').hidden = false;
    $('partial').textContent = '';
    let partialText = '',
        pendingRender = false;
    const drawPartial = () => {
        if (pendingRender) return;
        pendingRender = true;
        setTimeout(() => {
            pendingRender = false;
            if (activeRun !== runId) return;
            if (window.MarketMindText) MarketMindText.render($('partial'), partialText);
            else $('partial').textContent = partialText;
        }, 100);
    };
    source = new EventSource('/api/run/' + runId + '/events');
    source.onmessage = e => {
        const event = JSON.parse(e.data);
        if (event.type === 'delta') {
            partialText += event.text;
            drawPartial();
        }
        if (event.type === 'incomplete') {
            partialText += '\nResponse incomplete: ' + event.text;
            drawPartial();
        }
        if (event.type === 'status') {
            source.close();
            source = null;
            activeRun = null;
            $('send').disabled = false;
            $('cancel').hidden = true;
            if (event.status === 'COMPLETED') $('partial').hidden = true;
            refresh().catch(e => notify(e.message));
        }
    };
    source.onerror = () => {
        if (source) {
            source.close();
            source = null;
        }
        notify('Connection interrupted. Research continues on the server; reconnecting from saved state.');
        refresh().catch(e => notify(e.message));
    };
}
$('composer').onsubmit = e => {
    e.preventDefault();
    perform(async () => {
        if (activeRun) return;
        const run = await api('/round/' + round + '/' + target + '/chat', {
            message: $('message').value,
            event_id: id()
        });
        $('message').value = '';
        watch(run.id);
    });
};
$('cancel').onclick = () => perform(() => api('/run/' + activeRun + '/cancel', {}));
$('round').onchange = () => {
    round = Number($('round').value);
    target = 'control';
    perform(refresh);
};
$('initialize').onclick = () => perform(() => api('/round/' + round + '/initialize', {}));
$('start').onclick = () => perform(() => api('/round/' + round + '/start', {}));
$('connect').onclick = () => perform(async () => {
    const value = await api('/auth/start', {
        enable_plan: !!state.account?.connected
    });
    location.assign(value.url);
});
$('signout').onclick = () => perform(() => api('/auth/sign-out', {}));
$('refresh-models').onclick = () => perform(loadRoleModels);
$('model').onchange = () => perform(() => saveRoleModel('research'));
$('supervisor-model').onchange = () => perform(() => saveRoleModel('supervisor'));
$('research-effort').onchange = () => perform(() => saveRoleModel('research'));
$('supervisor-effort').onchange = () => perform(() => saveRoleModel('supervisor'));
refresh().catch(e => notify(e.message));
setInterval(() => {
    if (!document.hidden && !$('review-dialog').open) refresh().catch(e => notify(e.message));
}, 5000);


async function monitoringView() {
    if (!round || !roundData) return;
    let m;
    try {
        m = await api('/round/' + round + '/monitoring/status');
    } catch (e) {
        $('monitoring-summary').textContent = 'Monitoring configuration needs attention: ' + e.message;
        return;
    }
    $('monitoring-summary').textContent = 'Worker: ' + words(m.worker_state) + ' · Plan: ' + words(m.plan_state) + ' · Pending AI reviews: ' + m.pending_reviews + ' · Pending Git persistence: ' + m.pending_persistence + ' · ' + words(m.prelock.status) + (m.last_scan ? ' · Last scan: ' + m.last_scan : ' · No scan recorded') + (m.last_worker_activity ? ' · Last known activity: ' + m.last_worker_activity.at : '') + (m.last_remote_run ? ' · Last remote run: ' + m.last_remote_run + ' · Last remote plan state: ' + words(m.remote_plan_state) : '');
    const controls = $('monitoring-controls');
    controls.replaceChildren();
    controls.append(button('Preview / Enable Monitoring', async () => {
        const p = await api('/round/' + round + '/monitoring/preview');
        const lines = p.schedules.map(s => s.question_id + ' · ' + words(s.schedule_kind) + ' · ' + (s.requires_plan_inference ? 'PLAN-BACKED' : 'DETERMINISTIC') + ' · ' + s.next_due_at);
        preview('Enable configured monitoring', p.config_version, [...p.warnings, ...lines].join('\n'), () => api('/round/' + round + '/monitoring/enable', {
            confirmed: true,
            config_version: p.config_version
        }));
    }));
    controls.append(button('Pause Monitoring', () => api('/round/' + round + '/monitoring/pause', {
        confirmed: true
    })));
    controls.append(button('Reconcile Round Now', () => api('/round/' + round + '/monitoring/reconcile', {
        confirmed: true,
        event_id: id()
    })));
    if (m.local_pending_reviews) controls.append(button('Retry AI Monitoring', () => api('/round/' + round + '/monitoring/retry', {
        confirmed: true
    })));
    if (m.ownership === 'REMOTE') controls.append(button('Sync Monitoring', () => api('/round/' + round + '/monitoring/sync', {
        confirmed: true
    })));
    $('monitoring-questions').replaceChildren();
    for (const [q, v] of Object.entries(m.questions)) {
        const p = document.createElement('p');
        p.textContent = q + ' · ' + words(v.status) + (v.gaps?.length ? ' · ' + v.gaps.join('; ') : '');
        $('monitoring-questions').append(p);
    }
    $('monitoring-config').replaceChildren();
    for (const s of m.schedules) {
        const p = document.createElement('p');
        p.textContent = s.question_id + ' · ' + words(s.schedule_kind) + ' · ' + (s.requires_plan_inference ? 'PLAN-BACKED' : 'DETERMINISTIC') + ' · ' + (s.enabled ? 'Enabled' : 'Disabled') + ' · Next: ' + (s.next_due_at || 'No future occurrence');
        $('monitoring-config').append(p);
    }
    for (const [q, sources] of Object.entries(m.sources))
        for (const s of sources) {
            const p = document.createElement('p');
            p.textContent = q + ' · ' + s.source_id + ' · ' + s.source_type + ' · ' + (s.url || s.path);
            $('monitoring-config').append(p);
        }
    if (target.startsWith('Q')) {
        const v = m.questions[target];
        const box = $('question-monitoring-body');
        box.replaceChildren();
        if (v) {
            const p = document.createElement('p');
            p.textContent = words(v.status) + ' · Last checked: ' + (v.last_checked || 'Never') + ' · Pending reviews: ' + v.pending_reviews;
            box.append(p);
            for (const gap of v.gaps || []) {
                const p = document.createElement('p');
                p.textContent = gap;
                box.append(p);
            }
            const notice = m.notices[target];
            if (notice) {
                const p = document.createElement('p');
                p.textContent = 'Monitoring notice: ' + words(notice.status) + ' · ' + (notice.what_changed || notice.reason || '');
                box.append(p);
            }
            for (const c of v.catalysts) {
                const p = document.createElement('p');
                p.textContent = 'Catalyst: ' + c.event_name + ' · ' + c.scheduled_at + ' (' + c.timezone + ')';
                box.append(p);
            }
            for (const e of v.events) {
                const p = document.createElement('p');
                p.textContent = e.headline + ' · ' + e.discovered_at + ' · ' + e.source_name + ' · ' + e.summary + ' · ' + words(e.status);
                box.append(p);
            }
        }
        $('question-monitoring-controls').replaceChildren();
        $('question-monitoring-controls').append(button('Monitor Now', () => api('/round/' + round + '/monitoring/now', {
            confirmed: true,
            question_id: target,
            event_id: id()
        })));
    }
}

const originalRenderTab = renderTab;
renderTab = async function() {
    await originalRenderTab();
    await monitoringView();
};

let roleCatalog = [],
    catalogAccount = null,
    supervisorClickPending = false;

function catalogEfforts(m) {
    const v = m?.supported_reasoning_efforts || m?.reasoning_efforts || [];
    return Array.isArray(v) ? v.map(x => typeof x === 'string' ? x : x.reasoning_effort || x.effort).filter(Boolean) : [];
}

function fillEfforts(role) {
    const model = $(role === 'research' ? 'model' : 'supervisor-model').value;
    const select = $(role + '-effort');
    const selected = state[role + '_effort'];
    select.replaceChildren();
    const option = document.createElement('option');
    option.value = '';
    option.textContent = 'Runtime default';
    select.append(option);
    for (const effort of catalogEfforts(roleCatalog.find(m => m.slug === model))) {
        const o = document.createElement('option');
        o.value = effort;
        o.textContent = effort;
        select.append(o);
    }
    select.value = selected || '';
    select.disabled = select.options.length === 1;
    select.title = select.disabled ? 'The live account catalog does not expose configurable effort values.' : '';
}
async function loadRoleModels() {
    const value = await api('/models');
    roleCatalog = value.models;
    state.model = value.selected_model;
    state.supervisor_model = value.supervisor_model;
    for (const [role, key] of [
            ['research', 'model'],
            ['supervisor', 'supervisor-model']
        ]) {
        const select = $(key);
        select.replaceChildren();
        const placeholder = document.createElement('option');
        placeholder.value = '';
        placeholder.textContent = 'Choose an account model';
        select.append(placeholder);
        for (const m of roleCatalog) {
            const o = document.createElement('option');
            o.value = m.slug;
            o.textContent = m.display_name || m.slug;
            select.append(o);
        }
        select.value = role === 'research' ? state.model || '' : state.supervisor_model || '';
        fillEfforts(role);
    }
    catalogAccount = state.account?.email || 'connected';
}
async function saveRoleModel(role) {
    const model = $(role === 'research' ? 'model' : 'supervisor-model').value;
    const requestedEffort = $(role + '-effort').value || null;
    const effort = catalogEfforts(roleCatalog.find(m => m.slug === model)).includes(requestedEffort) ? requestedEffort : null;
    await api('/model', {
        role,
        model,
        effort
    });
    state[role === 'research' ? 'model' : 'supervisor_model'] = model;
    state[role + '_effort'] = effort;
    fillEfforts(role);
}
async function supervisorView() {
    if (!roundData || !$('supervisor-summary')) return;
    const d = roundData.supervisor;
    if (!d) return;
    const managed = !!roundData.cycle && !roundData.completion && ['RESEARCHING', 'RETRYING', 'PAUSED_USAGE_LIMIT', 'PAUSED_TEMPORARY'].includes(roundData.cycle.phase) && !roundData.cycle.implementation_authorization;
    const r = d.latest;
    const s = $('supervisor-summary');
    s.textContent = r ? 'Review #' + r.sequence + ' · ' + r.model + ' · Effort: ' + (r.effort || 'runtime default') + ' · ' + r.created_at + ' · Run ' + r.id + ' · Snapshot ' + r.snapshot_hash.slice(0, 12) + ' · ' + (r.stale ? 'STALE — re-review current state' : words(r.status)) + ' · ' + d.ready_count + '/' + d.required_count + ' research-ready' : 'No supervisor review yet';
    const controls = document.createElement('div');
    const pending = r && ['PENDING', 'RUNNING'].includes(r.status);
    const blocked = managed || supervisorClickPending || pending || !state.account?.connected || !state.supervisor_model || state.usage.state !== 'AVAILABLE';
    const review = button(r ? 'Re-review with selected supervisor' : 'Run Supervisor Review', async () => {
        if (supervisorClickPending) return;
        supervisorClickPending = true;
        try {
            await api('/round/' + round + '/supervisor/review', {
                event_id: id()
            });
        } finally {
            supervisorClickPending = false;
        }
    });
    review.disabled = blocked;
    review.title = managed ? 'The orchestrator is running reviews and follow-ups automatically' : !state.account?.connected ? 'Connect ChatGPT plan usage before starting a supervisor review' : pending ? 'Supervisor review is already running' : !state.supervisor_model ? 'Refresh models and choose an account-available supervisor model' : state.usage.state !== 'AVAILABLE' ? 'Plan usage paused; retry the saved run later' : '';
    controls.append(review);
    if (r) {
        const follow = button('Run supervisor follow-ups', async () => {
            if (supervisorClickPending) return;
            supervisorClickPending = true;
            try {
                await api('/round/' + round + '/supervisor/follow-ups', {
                    run_id: r.id
                });
            } finally {
                supervisorClickPending = false;
            }
        });
        follow.disabled = blocked || r.status !== 'COMPLETED' || r.stale || !d.questions.some(q => q.status === 'MORE_RESEARCH' && !q.execution && !q.follow_up_block_reason);
        follow.title = r.stale ? 'Snapshot is stale; re-review current state' : 'Queues the exact supervisor instructions as Sol research turns; never approves';
        controls.append(follow);
        const skipped = managed ? [] : d.questions.filter(q => q.follow_up_block_reason && !q.execution);
        if (skipped.length) {
            const note = document.createElement('p');
            note.textContent = 'Follow-ups will skip ' + skipped.map(q => q.question_id).join(', ') + ' until you explicitly reopen their research and re-review. Eligible questions can run now.';
            controls.append(note);
        }
    }
    stableControls($('supervisor-actions'), controls);
    $('supervisor-ready').hidden = !d.all_ready;
    $('supervisor-ready').textContent = 'All ' + d.required_count + ' research cases are ready. Detailed review is optional; use the phase controls to proceed.';
    const list = $('supervisor-questions');
    const key = JSON.stringify(d.questions);
    if (list.dataset.key !== key) {
        list.dataset.key = key;
        list.replaceChildren();
        for (const q of d.questions) {
            const row = document.createElement('div');
            const b = button(q.question_id + ' · ' + (q.applicable ? words(q.status) : 'SUPERVISOR INCOMPLETE / STALE') + (q.execution ? ' · Sol ' + words(q.execution.status) : ''), async () => {
                target = q.question_id;
                await renderTab();
                const message = [...document.querySelectorAll('#messages .message')].find(m => m.dataset.instructionId === q.instruction_id);
                message?.scrollIntoView({
                    block: 'center',
                    behavior: 'smooth'
                });
            });
            row.append(b);
            const text = document.createElement('p');
            text.textContent = q.rationale;
            row.append(text);
            if (q.follow_up_block_reason && !managed) {
                const blockedNote = document.createElement('p');
                blockedNote.textContent = 'Follow-up held: ' + q.follow_up_block_reason;
                row.append(blockedNote);
            }
            list.append(row);
        }
    }
    const history = $('supervisor-history');
    if (history.dataset.key !== JSON.stringify(d.history)) {
        history.dataset.key = JSON.stringify(d.history);
        history.replaceChildren();
        for (const run of d.history) {
            history.append(button(run.created_at + ' · ' + run.id + ' · ' + words(run.status), async () => {
                const audit = await api('/run/' + run.id + '/audit');
                $('supervisor-audit').textContent = JSON.stringify(audit, null, 2);
            }));
        }
    }
    if (state.account?.connected && catalogAccount !== (state.account.email || 'connected')) {
        catalogAccount = state.account.email || 'connected';
        try {
            await loadRoleModels();
        } catch (e) {
            notify('Live model catalog unavailable: ' + e.message);
        }
    }
}
const supervisorBaseRender = renderTab;
renderTab = async function() {
    await supervisorBaseRender();
    await supervisorView();
};

function cycleView() {
    if (!roundData || !$('cycle-actions')) return;
    const c = roundData.cycle;
    const completed = roundData.completion;
    completionView(completed);
    $('cycle-summary').textContent = c ? words(c.phase) + ' · ' + c.reason + ' · Reviews: ' + c.review_count : 'Start once. Research and supervisor follow-ups continue on the server, including after refresh.';
    const controls = document.createElement('div');
    const start = button('1. Orchestrator: research all 10', () => api('/round/' + round + '/orchestrator/start', {
        event_id: id()
    }));
    start.disabled = !!completed || !!c && ['RESEARCHING', 'RETRYING', 'PAUSED_USAGE_LIMIT', 'PAUSED_TEMPORARY', 'READY_FOR_IMPLEMENTATION_REVIEW', 'IMPLEMENTING', 'ALLOCATION_CHALLENGE', 'READY_FOR_FINAL_REVIEW', 'READY_TO_SUBMIT'].includes(c.phase);
    controls.append(start);
    const implement = button('2. Implement all 10', () => api('/round/' + round + '/orchestrator/implement', {
        package_version: c.package_version,
        event_id: id(),
        confirmed: true
    }));
    implement.title = 'Clicking approves every exact research case in the report and authorizes automatic implementation, validation, supervisor review and local commits.';
    implement.disabled = !!completed || !c || c.phase !== 'READY_FOR_IMPLEMENTATION_REVIEW';
    controls.append(implement);
    const packet = button('3. Approve final package', async () => {
        const result = await api('/round/' + round + '/orchestrator/finalize', {
            preview_version: c.submission_preview,
            event_id: id(),
            confirmed: true
        });
        $('cycle-package').textContent = JSON.stringify(result, null, 2);
    });
    packet.disabled = !!completed || !c || c.phase !== 'READY_FOR_FINAL_REVIEW';
    controls.append(packet);
    stableControls($('cycle-actions'), controls);
    const reportRound = round;
    api('/round/' + reportRound + '/control/history').then(data => {
        if (round !== reportRound) return;
        const items = data.items.filter(item => item.provenance?.phase_report);
        const container = $('phase-reports');
        const key = JSON.stringify(items);
        if (container && container.dataset.key !== key) {
            container.dataset.key = key;
            container.replaceChildren();
            for (const item of items) message(item, container);
        }
    }).catch(e => notify(e.message));
    if (c?.package_version || c?.submission_preview || c?.final_package) {
        const packageRound = round;
        api('/round/' + packageRound + '/orchestrator/package').then(p => {
            if (round !== packageRound) return;
            const text = JSON.stringify(p.snapshot, null, 2);
            if ($('cycle-package').textContent !== text) $('cycle-package').textContent = text;
        }).catch(e => notify(e.message));
    }
}
const cycleBaseRender = renderTab;
renderTab = async function() {
    await cycleBaseRender();
    cycleView();
    const automated = !!roundData?.cycle && !roundData?.completion && !['ATTENTION_REQUIRED', 'DEADLINE_REACHED', 'READY_TO_SUBMIT'].includes(roundData.cycle.phase);
    $('human-controls').hidden = automated;
    $('allocation-controls').hidden = automated;
};

function completionView(value) {
    const panel = $('completion');
    if (!panel) return;
    panel.hidden = !value;
    if (!value) return;
    const key = value.version;
    if (panel.dataset.version === key) return;
    panel.dataset.version = key;
    $('completion-summary').textContent = 'Round closed · 10/10 manual entries observed saved · 10,000 coins allocated. Historical app workflow and approvals are preserved separately. Exact submission and official lock times are unverified.';
    const rows = $('completion-entries');
    rows.replaceChildren();
    for (const row of value.entries) {
        rows.append(button(row.question_id + ' · ' + row.answer + ' · ' + row.stake + ' coins · confidence ' + row.confidence + '/100', async () => {
            target = row.question_id;
            await renderTab();
        }));
    }
    $('completion-audit').textContent = JSON.stringify(value, null, 2);
}
