import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { launchRiboRegChromium } from './playwright-browser.mjs';
const baseUrl = process.env.RIBOREG_WEB_URL ?? 'http://127.0.0.1:5173';
const artifactDir = process.env.RIBOREG_E2E_ARTIFACT_DIR ?? resolve(process.cwd(), '../../runtime-data/e2e');
const demoCandidates = [
  resolve(process.cwd(), 'public/demo/rna-hairpin-demo.pdb'),
  resolve(process.cwd(), '../../apps/web/public/demo/rna-hairpin-demo.pdb'),
];
const demoPath = demoCandidates.find(existsSync);
assert.ok(demoPath, 'the repository synthetic demo PDB must be present');
const demoPdb = await readFile(demoPath, 'utf8');
assert.match(demoPdb, /ARTIFICIAL RNA HAIRPIN COORDINATES/i, 'the structure fixture is explicitly synthetic');
const pwmPath = resolve(process.cwd(), '../../examples/synthetic-pwm.json');
const pwmText = await readFile(pwmPath, 'utf8');
const pwm = JSON.parse(pwmText);
assert.match(pwm[0].motif_id, /^SYNTHETIC-/);

const browser = await launchRiboRegChromium();
const context = await browser.newContext({ acceptDownloads: true });
const page = await context.newPage();
const browserDiagnostics = {
  page_errors: [],
  console_errors: [],
  optional_external_console_errors: [],
  unhandled_rejections: [],
  same_origin_server_errors: [],
  same_origin_failed_requests: [],
  optional_external_service_failures: [],
  external_failed_requests: [],
  unexpected_console_errors: [],
  node_unhandled_rejections: [],
};
const taskListObservations = [];
const taskListObservationPromises = [];
const analysisTaskPosts = [];
const submissionRequestEvents = [];
const pageNavigationEvents = [];
const summary = {
  passed: false,
  data_classification: 'synthetic functional fixtures; no experimental or clinical claims',
  modules: {
    project_overview: { status: 'NOT RUN' },
    sequence_analysis: { status: 'NOT RUN' },
    structure_analysis: { status: 'NOT RUN' },
    rbp_exploration: { status: 'NOT RUN' },
    snv: { status: 'NOT RUN' },
    structure_viewer: {
      status: 'NOT RUN',
      demo_structure_loaded: false,
      representations_tested: [],
      color_modes_tested: [],
      chain_selection_tested: false,
      sequence_refreshed_without_page_reload: false,
      mapping_succeeded: false,
      residue_selection_tested: false,
      refresh_restored_saved_asset: false,
      unsupported_format_feedback: false,
    },
    reports: { status: 'NOT RUN' },
  },
  tasks: {},
  submission_diagnostics: {},
  task_failure_diagnostics: {},
  browser_errors: browserDiagnostics.page_errors,
  browser_diagnostics: browserDiagnostics,
};
const baseOrigin = new URL(baseUrl).origin;
function redactDiagnosticText(value) {
  return String(value)
    .replace(/((?:^|\n)\s*(?:-\s*)?(?:cookie|set-cookie|authorization|proxy-authorization|x-csrf-token|x-api-key)\s*:\s*)[^\r\n]*/gi, '$1[REDACTED]')
    .replace(/\briboreg_visitor=[^;\s,]+/gi, 'riboreg_visitor=[REDACTED]');
}
function serializeDiagnostic(value) {
  const sensitiveField = /^(?:cookie|set-cookie|authorization|proxy-authorization|x-csrf-token|x-api-key|csrf[_-]?token|access[_-]?token|refresh[_-]?token)$/i;
  return JSON.stringify(value, (key, item) => {
    if (typeof item !== 'string') return item;
    return sensitiveField.test(key) ? '[REDACTED]' : redactDiagnosticText(item);
  }, 2);
}
function isSameOrigin(url) {
  try { return new URL(url).origin === baseOrigin; } catch { return false; }
}

page.on('pageerror', (error) => browserDiagnostics.page_errors.push(error.message));
page.on('console', (message) => {
  if (message.type() === 'error') browserDiagnostics.console_errors.push({
    text: message.text(), location: message.location(), observed_at: Date.now(),
  });
});
page.on('response', (response) => {
  if (response.status() >= 500 && isSameOrigin(response.url())) {
    browserDiagnostics.same_origin_server_errors.push({ status: response.status(), url: response.url() });
  }
  if (response.url().endsWith('/api/v1/tasks') && response.request().method() === 'GET') {
    taskListObservationPromises.push(response.json().then((body) => {
      taskListObservations.push({
        status: response.status(),
        task_ids: Array.isArray(body) ? body.map(({ task_id, status, kind }) => ({ task_id, status, kind })) : 'non-list response',
      });
    }).catch((error) => taskListObservations.push({ status: response.status(), body_error: String(error) })));
  }
});
page.on('requestfailed', (request) => {
  const failure = { url: request.url(), error: request.failure()?.errorText ?? 'unknown', observed_at: Date.now() };
  if (isSameOrigin(request.url())) browserDiagnostics.same_origin_failed_requests.push(failure);
  else if (/^https:\/\/webchem\.ncbr\.muni\.cz\/molstar-state\/list(?:\?|$)/.test(request.url())) {
    browserDiagnostics.optional_external_service_failures.push(failure);
  } else browserDiagnostics.external_failed_requests.push(failure);
});
page.on('request', (request) => {
  if (!isSameOrigin(request.url())) return;
  const path = new URL(request.url()).pathname;
  if (request.method() === 'POST' && (path === '/api/v1/tasks' || /^\/api\/v1\/samples\/[^/]+\/sequences$/.test(path))) {
    const event = { method: request.method(), path, observed_at: Date.now() };
    submissionRequestEvents.push(event);
    if (path === '/api/v1/tasks') analysisTaskPosts.push(event);
  }
});
page.on('framenavigated', (frame) => {
  if (frame === page.mainFrame()) pageNavigationEvents.push({ url: frame.url(), observed_at: Date.now() });
});
process.on('unhandledRejection', (reason) => {
  browserDiagnostics.node_unhandled_rejections.push(reason instanceof Error ? reason.stack ?? reason.message : String(reason));
});
await page.exposeFunction('__riboregRecordUnhandledRejection', (reason) => {
  browserDiagnostics.unhandled_rejections.push(String(reason));
});
await page.addInitScript(() => {
  window.addEventListener('unhandledrejection', (event) => {
    const reason = event.reason;
    const message = reason instanceof Error ? reason.stack ?? reason.message : String(reason);
    void window.__riboregRecordUnhandledRejection(message);
  });
});

async function waitForTask(taskId, label) {
  const deadline = Date.now() + 120_000;
  let task = null;
  let lastObservedStatus = null;
  const transientTimeouts = [];

  const diagnoseDirectApi = async () => {
    const apiTarget = process.env.RIBOREG_API_TARGET?.replace(/\/+$/, '');
    if (!apiTarget) return { configured: false, error: 'RIBOREG_API_TARGET is not configured.' };
    const url = `${apiTarget}/api/v1/tasks/${encodeURIComponent(taskId)}`;
    const startedAt = Date.now();
    try {
      const response = await context.request.get(url, { timeout: 3_000 });
      let body = null;
      let bodyError = null;
      if (response.status() === 200) {
        try { body = await response.json(); }
        catch (error) { bodyError = error instanceof Error ? error.message : String(error); }
      }
      return {
        configured: true,
        channel: 'direct_api',
        url,
        status_code: response.status(),
        elapsed_ms: Date.now() - startedAt,
        task_status: body?.status ?? null,
        result_persisted: Boolean(body?.result),
        error_code: body?.error_code ?? null,
        error_message: body?.error_message ?? null,
        body_error: bodyError,
      };
    } catch (error) {
      return {
        configured: true,
        channel: 'direct_api',
        url,
        elapsed_ms: Date.now() - startedAt,
        error_type: error instanceof Error ? error.name : typeof error,
        error: redactDiagnosticText(error instanceof Error ? error.message : String(error)),
      };
    }
  };

  try {
    while (true) {
      const remainingMs = deadline - Date.now();
      assert.ok(remainingMs > 0, `${label}: task polling reached its 120-second deadline; last status=${lastObservedStatus ?? 'unobserved'}`);
      const requestStartedAt = Date.now();
      let response;
      try {
        response = await context.request.get(`${baseUrl}/api/v1/tasks/${taskId}`, { timeout: Math.min(10_000, remainingMs) });
      } catch (error) {
        const elapsedMs = Date.now() - requestStartedAt;
        const isRequestTimeout = error instanceof Error && error.name === 'TimeoutError'
          && /Timeout \d+ms exceeded/.test(error.message);
        if (!isRequestTimeout) throw error;

        const failure = {
          task_id: taskId,
          error_type: error.name,
          error: redactDiagnosticText(error.message),
          duration_ms: elapsedMs,
          last_observed_task_status: lastObservedStatus,
          remaining_ms: Math.max(0, deadline - Date.now()),
          retry_number: transientTimeouts.length + 1,
        };
        transientTimeouts.push(failure);
        summary.task_request_timeout_retries ??= {};
        summary.task_request_timeout_retries[label] = transientTimeouts;
        console.warn(`Transient task GET timeout: ${JSON.stringify(failure)}`);
        if (transientTimeouts.length > 2) {
          throw new Error(`${label}: task GET timed out ${transientTimeouts.length} times; only two transient timeouts are tolerated.`);
        }
        continue;
      }

      assert.equal(response.status(), 200, `${label}: owner can read task`);
      task = await response.json();
      lastObservedStatus = task.status ?? null;
      if (task.status === 'Succeeded') break;
      if (['Failed', 'Cancelled', 'Partial'].includes(task.status)) {
        throw new Error(`${label} ended as ${task.status}: ${JSON.stringify({
          error_code: task.error_code ?? null,
          error_message: task.error_message ?? null,
        })}`);
      }
      await new Promise((resolve) => setTimeout(resolve, Math.min(350, Math.max(0, deadline - Date.now()))));
    }

    assert.ok(task, `${label}: task endpoint returned a task record`);
    assert.equal(task.status, 'Succeeded', `${label}: Worker completes task`);
    assert.ok(task.result, `${label}: result is persisted`);
    summary.tasks[label] = { task_id: taskId, status: task.status, result_persisted: true };
    if (transientTimeouts.length) {
      summary.task_request_timeout_retries ??= {};
      summary.task_request_timeout_retries[label] = transientTimeouts;
    }
    return task;
  } catch (error) {
    const directApi = await diagnoseDirectApi();
    summary.task_failure_diagnostics[label] = {
      task_id: taskId,
      last_observed_task_status: lastObservedStatus,
      transient_request_timeouts: transientTimeouts,
      web_proxy_url: `${baseUrl}/api/v1/tasks/${taskId}`,
      direct_api: directApi,
    };
    const message = error instanceof Error ? error.message : String(error);
    throw new Error(`${message}; task failure diagnostics=${JSON.stringify(summary.task_failure_diagnostics[label])}`);
  }
}

async function submitAnalysis(kind, sequenceText, label) {
  const workspace = page.locator('#workspace');
  const analysisSelect = workspace.getByLabel('分析方式', { exact: true });
  await analysisSelect.selectOption(kind);
  await workspace.locator('#sequence-input').fill(sequenceText);
  const submitButton = workspace.getByRole('button', { name: '提交分析任务', exact: true });
  const requestBaseline = submissionRequestEvents.length;
  const navigationBaseline = pageNavigationEvents.length;
  const failedRequestBaseline = browserDiagnostics.same_origin_failed_requests.length;
  const pageErrorBaseline = browserDiagnostics.page_errors.length;
  const beforeClick = {
    analysis_kind: await analysisSelect.inputValue(),
    input_length: sequenceText.replace(/^>[^\n]*\n/, '').replace(/\s/g, '').length,
    submit_button_disabled: await submitButton.isDisabled(),
  };
  const saveResponse = page.waitForResponse((candidate) => {
    if (candidate.request().method() !== 'POST') return false;
    return /^\/api\/v1\/samples\/[^/]+\/sequences$/.test(new URL(candidate.url()).pathname);
  }, { timeout: 30_000 }).then((response) => ({ kind: 'sequence_saved', response }))
    .catch((error) => ({ kind: 'sequence_save_timeout', error: error instanceof Error ? error.message : String(error) }));
  const taskResponse = page.waitForResponse((candidate) =>
    new URL(candidate.url()).pathname === '/api/v1/tasks' && candidate.request().method() === 'POST', { timeout: 30_000 })
    .then((response) => ({ kind: 'task_response', response }))
    .catch((error) => ({ kind: 'task_response_timeout', error: error instanceof Error ? error.message : String(error) }));
  const errorState = workspace.locator('.result-card .error-state');
  const productError = errorState.waitFor({ state: 'visible', timeout: 30_000 })
    .then(async () => ({ kind: 'product_error', text: await errorState.innerText() }))
    .catch(() => null);

  const readFailureSnapshot = async (phase) => {
    const errorVisible = await errorState.isVisible().catch(() => false);
    const resultCardText = await workspace.locator('.result-card').innerText().catch(() => '<result card unavailable>');
    const snapshot = {
      phase,
      before_click: beforeClick,
      after_click: {
        analysis_kind: await analysisSelect.inputValue().catch(() => '<select unavailable>'),
        input_length: await workspace.locator('#sequence-input').inputValue().then((value) => value.replace(/\s/g, '').length).catch(() => null),
        submit_button_disabled: await submitButton.isDisabled().catch(() => true),
      },
      page_url: page.url(),
      error_state_visible: errorVisible,
      error_state_text: errorVisible ? await errorState.innerText().catch(() => '<error text unavailable>') : null,
      result_card_text: resultCardText,
      task_post_observed: submissionRequestEvents.slice(requestBaseline).some((event) => event.path === '/api/v1/tasks'),
      requests: submissionRequestEvents.slice(requestBaseline),
      navigations: pageNavigationEvents.slice(navigationBaseline),
      page_errors: browserDiagnostics.page_errors.slice(pageErrorBaseline),
      failed_requests: browserDiagnostics.same_origin_failed_requests.slice(failedRequestBaseline),
    };
    summary.submission_diagnostics[label] = snapshot;
    await mkdir(artifactDir, { recursive: true });
    snapshot.failure_screenshot = `analysis-submit-${label.replace(/[^a-z0-9_-]/gi, '-')}-failure.png`;
    await page.screenshot({ path: resolve(artifactDir, snapshot.failure_screenshot), fullPage: true }).catch(() => undefined);
    return snapshot;
  };

  await submitButton.click();
  const saveOutcome = await Promise.race([saveResponse, productError]);
  if (saveOutcome?.kind === 'product_error') {
    const snapshot = await readFailureSnapshot('sequence_save_error_state');
    throw new Error(`${label}: product displayed an error before task submission: ${saveOutcome.text}; diagnostics=${JSON.stringify(snapshot)}`);
  }
  if (saveOutcome?.kind !== 'sequence_saved') {
    const snapshot = await readFailureSnapshot('sequence_save_response_missing');
    throw new Error(`${label}: sequence save response was not observed: ${saveOutcome?.error ?? 'product error state was not available'}; diagnostics=${JSON.stringify(snapshot)}`);
  }
  const savedResponse = saveOutcome.response;
  let savedRecords;
  try { savedRecords = await savedResponse.json(); }
  catch (error) {
    const snapshot = await readFailureSnapshot('sequence_save_json_parse');
    snapshot.sequence_save = { status: savedResponse.status(), parse_error: error instanceof Error ? error.message : String(error) };
    summary.submission_diagnostics[label] = snapshot;
    throw new Error(`${label}: sequence save response JSON could not be parsed; diagnostics=${JSON.stringify(snapshot)}`);
  }
  const savedRecordSummary = {
    status: savedResponse.status(),
    top_level_type: Array.isArray(savedRecords) ? 'array' : typeof savedRecords,
    record_count: Array.isArray(savedRecords) ? savedRecords.length : null,
    first_record_keys: Array.isArray(savedRecords) && savedRecords[0] && typeof savedRecords[0] === 'object'
      ? Object.keys(savedRecords[0]).sort() : [],
    sequence_version_id: Array.isArray(savedRecords) ? savedRecords[0]?.sequence_version_id ?? null : null,
  };
  summary.submission_diagnostics[label] = { before_click: beforeClick, sequence_save: savedRecordSummary };
  assert.equal(savedResponse.status(), 201, `${label}: sequence save returns Created; ${JSON.stringify(savedRecordSummary)}`);
  assert.ok(Array.isArray(savedRecords) && savedRecords.length > 0, `${label}: sequence save response contains records; ${JSON.stringify(savedRecordSummary)}`);
  assert.ok(savedRecordSummary.sequence_version_id, `${label}: sequence save response contains a sequence_version_id; ${JSON.stringify(savedRecordSummary)}`);

  const taskOutcome = await Promise.race([taskResponse, productError]);
  if (taskOutcome?.kind === 'product_error') {
    const snapshot = await readFailureSnapshot('task_submit_error_state');
    snapshot.sequence_save = savedRecordSummary;
    throw new Error(`${label}: product displayed an error before a task response: ${taskOutcome.text}; diagnostics=${JSON.stringify(snapshot)}`);
  }
  if (taskOutcome?.kind !== 'task_response') {
    const snapshot = await readFailureSnapshot('task_submit_response_timeout');
    snapshot.sequence_save = savedRecordSummary;
    throw new Error(`${label}: task POST response was not observed: ${taskOutcome?.error ?? 'product error state was not available'}; diagnostics=${JSON.stringify(snapshot)}`);
  }
  const response = taskOutcome.response;
  summary.submission_diagnostics[label] = {
    ...summary.submission_diagnostics[label],
    task_post_observed: submissionRequestEvents.slice(requestBaseline).some((event) => event.path === '/api/v1/tasks'),
    task_response_status: response.status(),
  };
  assert.equal(response.status(), 202, `${label}: API accepts task`);
  const created = await response.json();
  assert.ok(created.task_id, `${label}: response includes task_id`);
  const task = await waitForTask(created.task_id, label);
  await workspace.locator('.result-content').waitFor({ state: 'visible', timeout: 30_000 });
  return { created, task, result: workspace.locator('.result-content') };
}

try {
  assert.deepEqual(Object.keys(summary.modules).sort(), [
    'project_overview', 'rbp_exploration', 'reports', 'sequence_analysis',
    'snv', 'structure_analysis', 'structure_viewer',
  ].sort(), 'module result schema is initialized before the workflow starts');
  for (const [name, result] of Object.entries(summary.modules)) {
    assert.equal(typeof result.status, 'string', `${name}: module result has an explicit status`);
  }

  await page.goto(`${baseUrl}/?e2e`, { waitUntil: 'domcontentloaded' });
  await page.locator('#workspace #sequence-input').waitFor({ state: 'visible', timeout: 30_000 });

  // Project overview: create a real project and sample through the product UI.
  summary.modules.project_overview.status = 'IN PROGRESS';
  const projectsSection = page.locator('#projects');
  await projectsSection.scrollIntoViewIfNeeded();
  const projectCreateForm = projectsSection.locator('.project-create-form');
  await projectCreateForm.getByLabel('项目名称', { exact: true }).fill('七模块合成验收项目');
  const projectResponse = page.waitForResponse((response) =>
    response.url().endsWith('/api/v1/projects') && response.request().method() === 'POST');
  await projectCreateForm.getByRole('button', { name: '创建项目', exact: true }).click();
  const projectHttp = await projectResponse;
  assert.equal(projectHttp.status(), 201, 'project creation returns Created');
  const project = await projectHttp.json();
  const projectDetail = projectsSection.locator('.project-detail-card');
  const sampleCreateForm = projectDetail.locator('.sample-create-form');
  await sampleCreateForm.getByLabel('新建 RNA 样本', { exact: true }).fill('合成 RNA 样本');
  const sampleResponse = page.waitForResponse((response) =>
    response.url().includes(`/api/v1/projects/${project.project_id}/samples`) && response.request().method() === 'POST');
  await sampleCreateForm.getByRole('button', { name: '添加样本', exact: true }).click();
  const sampleHttp = await sampleResponse;
  assert.equal(sampleHttp.status(), 201, 'sample creation returns Created');
  const sample = await sampleHttp.json();
  await projectDetail.locator('.sample-list').getByRole('button', { name: '进入分析', exact: true }).click();
  await page.locator('#workspace').scrollIntoViewIfNeeded();
  Object.assign(summary.modules.project_overview, { status: 'PARTIAL', project_id: project.project_id, sample_id: sample.sample_id,
    create_list_detail_sample_and_recent_tasks: 'tested', edit_delete: 'not implemented; not asserted' });

  // Sequence statistics and MFE are persisted, worker-backed analyses.
  summary.modules.sequence_analysis.status = 'IN PROGRESS';
  const stats = await submitAnalysis('sequence_stats', '>synthetic_smoke_rna\nGGGAAACCC', 'sequence_stats');
  const statsText = await stats.result.innerText();
  assert.match(statsText, /9\s*nt/i);
  assert.match(statsText, /66\.7/);
  await page.reload({ waitUntil: 'domcontentloaded' });
  const workspace = page.locator('#workspace');
  await workspace.locator('#sequence-input').waitFor({ state: 'visible', timeout: 30_000 });
  const reopenedStats = workspace.locator('.task-row .task-open').filter({ hasText: stats.created.task_id.slice(0, 8) });
  await reopenedStats.waitFor({ state: 'visible', timeout: 30_000 });
  await reopenedStats.click();
  await workspace.locator('.result-content').waitFor({ state: 'visible', timeout: 30_000 });
  assert.match(await workspace.locator('.result-content').innerText(), /66\.7/);
  Object.assign(summary.modules.sequence_analysis, { status: 'PASS', length_nt: 9, gc_percent: 66.7 });
  summary.modules.sequence_analysis.history_reopened = true;

  summary.modules.structure_analysis.status = 'IN PROGRESS';
  const mfe = await submitAnalysis('vienna_mfe', '>synthetic_mfe_rna\nGGGAAACCC', 'vienna_mfe');
  const mfeText = await mfe.result.innerText();
  assert.match(mfeText, /dot-bracket/);
  assert.match(mfeText, /ViennaRNA/);
  assert.match(mfeText, /\(\.\.\.\)/);
  Object.assign(summary.modules.structure_analysis, { status: 'PASS', result_fields: ['dot-bracket', 'MFE', 'ViennaRNA version'] });

  // RBP motif scanning uses the repository-labeled synthetic PWM, not experiment evidence.
  summary.modules.rbp_exploration.status = 'IN PROGRESS';
  await workspace.getByLabel('分析方式', { exact: true }).selectOption('pwm_scan');
  await workspace.locator('#sequence-input').fill('ACG');
  const pwmError = workspace.locator('.pwm-entry + p[role="alert"]');
  const submitPwm = workspace.getByRole('button', { name: '提交分析任务', exact: true });
  const postsBeforeInvalidPwm = analysisTaskPosts.length;
  await workspace.getByLabel('PWM JSON', { exact: true }).fill('{invalid');
  await pwmError.filter({ hasText: 'PWM 必须是有效的 JSON。' }).waitFor({ state: 'visible' });
  assert.equal(await submitPwm.isDisabled(), true, 'invalid PWM disables task submission');
  assert.equal(analysisTaskPosts.length, postsBeforeInvalidPwm, 'invalid PWM has not sent an analysis request');
  await workspace.getByLabel('PWM JSON', { exact: true }).fill(pwmText);
  await pwmError.waitFor({ state: 'hidden' });
  assert.equal(await pwmError.count(), 0, 'valid PWM clears the inline error');
  assert.equal(await submitPwm.isDisabled(), false, 'valid PWM enables task submission');
  const motif = await submitAnalysis('pwm_scan', 'ACG', 'synthetic_pwm_hit');
  const motifText = await motif.result.innerText();
  assert.match(motifText, /候选匹配：1/);
  assert.match(motifText, /\[0, 3\)/);
  const noHit = await submitAnalysis('pwm_scan', 'UUU', 'synthetic_pwm_no_hit');
  assert.match(await noHit.result.innerText(), /候选匹配：0/);
  Object.assign(summary.modules.rbp_exploration, { status: 'PARTIAL', synthetic_pwm_scan: 'PASS',
    pwm_source: 'examples/synthetic-pwm.json', hit_and_no_hit: true, invalid_input_feedback: true,
    experimental_evidence_query: 'fresh database returned 0 imported records', real_ENCODE_import: 'not tested',
    experimental_evidence: false });

  // SNV requires a saved sequence and rejects a mismatched reference base before submission.
  summary.modules.snv.status = 'IN PROGRESS';
  await workspace.getByLabel('分析方式', { exact: true }).selectOption('snv_analysis');
  const snvPwmInput = workspace.getByLabel('PWM JSON', { exact: true });
  await snvPwmInput.fill('');
  await pwmError.waitFor({ state: 'hidden' });
  assert.equal(await pwmError.count(), 0, 'empty PWM remains optional in SNV mode');
  const sequenceListResponse = await context.request.get(`${baseUrl}/api/v1/samples/${sample.sample_id}/sequences`);
  assert.equal(sequenceListResponse.status(), 200);
  const savedSequences = await sequenceListResponse.json();
  const savedAcg = savedSequences.find((item) => item.normalized_sequence === 'ACG');
  assert.ok(savedAcg, 'ACG sequence version was saved by the PWM task');
  const sequenceSelect = workspace.getByLabel('选择已保存序列版本', { exact: true });
  await page.waitForFunction((id) => [...document.querySelectorAll('select[aria-label="选择已保存序列版本"] option')]
    .some((option) => option.value === id), savedAcg.sequence_version_id);
  await sequenceSelect.selectOption(savedAcg.sequence_version_id);
  await workspace.getByLabel('SNV 位置', { exact: true }).fill('2');
  await workspace.getByLabel('REF 碱基', { exact: true }).fill('A');
  await workspace.getByLabel('ALT 碱基', { exact: true }).fill('U');
  await workspace.locator('.snv-validation').filter({ hasText: 'REF 不匹配' }).waitFor({ state: 'visible' });
  await workspace.getByLabel('REF 碱基', { exact: true }).fill('C');
  await snvPwmInput.fill(pwmText);
  const snvSubmitted = page.waitForResponse((response) =>
    response.url().endsWith('/api/v1/tasks') && response.request().method() === 'POST');
  await workspace.getByRole('button', { name: '提交 SNV 分析', exact: true }).click();
  const snvResponse = await snvSubmitted;
  assert.equal(snvResponse.status(), 202);
  const snvCreated = await snvResponse.json();
  const snvTask = await waitForTask(snvCreated.task_id, 'synthetic_snv');
  const snvResult = workspace.locator('.snv-result');
  await snvResult.waitFor({ state: 'visible', timeout: 30_000 });
  assert.match(await snvResult.innerText(), /Lost · 1/);
  assert.equal(snvTask.result.snv.ref, 'C');
  assert.equal(snvTask.result.snv.alt, 'U');
  Object.assign(summary.modules.snv, { status: 'PASS', input: 'synthetic ACG C2U', motif_classification: 'Lost',
    human_variant_or_clinical_claim: false });

  // Public evidence browser is exercised honestly against the fresh DB's empty dataset state.
  const evidenceSection = page.locator('#rbp-evidence');
  await evidenceSection.scrollIntoViewIfNeeded();
  await evidenceSection.getByLabel('蛋白 / Gene Symbol / Gene ID', { exact: true }).fill('SRSF9');
  const evidenceResponse = page.waitForResponse((response) => response.url().includes('/api/v1/rbp/evidence?'));
  await evidenceSection.getByRole('button', { name: '检索记录', exact: true }).click();
  const evidenceHttp = await evidenceResponse;
  assert.equal(evidenceHttp.status(), 200);
  const evidencePage = await evidenceHttp.json();
  assert.equal(evidencePage.total, 0, 'fresh CI DB has no imported ENCODE dataset');
  await evidenceSection.getByText('没有找到匹配记录', { exact: true }).waitFor({ state: 'visible' });
  summary.modules.rbp_exploration.experimental_evidence_query = { query: 'SRSF9', total: 0,
    reason: 'No real ENCODE source file is bundled/imported into a new database.' };

  // The viewer and mapping are tested only with the explicitly artificial repository PDB.
  summary.modules.structure_viewer.status = 'IN PROGRESS';
  const structureSection = page.locator('section#structure.structure-section.scroll-spy-section');
  assert.equal(await structureSection.count(), 1, 'structure selector uniquely identifies the page section');
  await structureSection.scrollIntoViewIfNeeded();
  await structureSection.locator('.structure-demo-note').waitFor({ state: 'visible', timeout: 120_000 });
  const molstarHost = structureSection.locator('.molstar-host[data-ready="true"]');
  await molstarHost.waitFor({ state: 'visible', timeout: 120_000 });
  await structureSection.locator('.viewer-status').filter({ hasText: '正在显示内置示意结构' }).waitFor({ state: 'visible', timeout: 120_000 });
  const canvas = molstarHost.locator('canvas');
  assert.equal(await canvas.count(), 1, 'Mol* host renders one interactive canvas');
  await canvas.waitFor({ state: 'visible', timeout: 30_000 });
  const canvasBox = await canvas.boundingBox();
  assert.ok(canvasBox && canvasBox.width > 100 && canvasBox.height > 100, 'Mol* renders a non-empty canvas');
  summary.modules.structure_viewer.demo_structure_loaded = true;
  for (const mode of ['Ball & Stick', 'Spacefill', 'Cartoon']) {
    const modeButton = structureSection.getByRole('group', { name: '结构表示' }).getByRole('button', { name: mode, exact: true });
    const startedAt = Date.now();
    // Do not make Playwright's click helper wait for a navigation while Mol*
    // rebuilds a representation. Under Windows SwiftShader the render work can
    // keep the page busy; dispatch the real DOM click and assert the resulting
    // selected/idle UI state below instead.
    await modeButton.dispatchEvent('click');
    try {
      // Mol* rebuilds the active representation. On Windows CI's SwiftShader
      // software renderer this can take longer than a normal DOM interaction.
      // Wait for the actual selected state and the user-visible completion
      // message, rather than treating a fixed 30-second delay as a product bug.
      await page.waitForFunction(({ sectionSelector, mode }) => {
        const section = document.querySelector(sectionSelector);
        const group = section?.querySelector('[role="group"][aria-label="结构表示"]');
        const button = [...(group?.querySelectorAll('button') ?? [])]
          .find((candidate) => candidate.textContent?.trim() === mode);
        const status = section?.querySelector('.viewer-status');
        return button?.getAttribute('aria-pressed') === 'true'
          && button.disabled === false
          && (status?.textContent ?? '').includes(`已切换为 ${mode}`);
      }, { sectionSelector: 'section#structure.structure-section.scroll-spy-section', mode }, { timeout: 120_000 });
    } catch (error) {
      const state = await structureSection.evaluate((section) => ({
        status: section.querySelector('.viewer-status')?.textContent?.trim() ?? null,
        buttons: [...section.querySelectorAll('[role="group"][aria-label="结构表示"] button')].map((button) => ({
          label: button.textContent?.trim() ?? '',
          pressed: button.getAttribute('aria-pressed'),
          disabled: button.disabled,
        })),
      })).catch(() => null);
      throw new Error(`Mol* representation ${mode} did not reach its selected, idle state within 120 seconds; state=${JSON.stringify(state)}; cause=${error instanceof Error ? error.message : String(error)}`);
    }
    summary.modules.structure_viewer.representations_tested.push({
      mode,
      duration_ms: Date.now() - startedAt,
    });
  }
  const colorSelect = structureSection.getByLabel('颜色模式', { exact: true });
  const legend = structureSection.getByLabel('颜色图例', { exact: true });
  for (const [color, label, expectedLegend] of [
    ['element-symbol', '按元素', /C.*O.*N.*P/s],
    ['chain-id', '按链', /颜色按结构链区分/],
    ['rna-base', '按碱基', /A 腺嘌呤.*U 尿嘧啶.*G 鸟嘌呤.*C 胞嘧啶/s],
  ]) {
    await colorSelect.selectOption(color);
    await structureSection.locator('.viewer-status').filter({ hasText: `颜色：${label}` }).waitFor({ state: 'visible' });
    assert.match(await legend.innerText(), expectedLegend, `${color} legend matches selected palette`);
    summary.modules.structure_viewer.color_modes_tested.push(color);
  }
  const chainSelect = structureSection.getByLabel('选择结构链', { exact: true });
  await chainSelect.waitFor({ state: 'visible' });
  const chainValues = await chainSelect.locator('option').evaluateAll((options) => options.map((option) => option.value).filter(Boolean));
  assert.ok(chainValues.length > 0, 'demo PDB exposes a chain selector');
  await chainSelect.selectOption(chainValues[0]);
  await structureSection.locator('.viewer-status').filter({ hasText: `已选择链 ${chainValues[0]}` }).waitFor({ state: 'visible' });
  summary.modules.structure_viewer.chain_selection_tested = true;
  await structureSection.getByLabel('重置视角', { exact: true }).click();

  const hairpinSequence = 'GCGCGAAAACGCGC';
  const mappingSequenceSelect = structureSection.getByLabel('选择 RNA 序列', { exact: true });
  await mappingSequenceSelect.waitFor({ state: 'visible', timeout: 30_000 });
  assert.equal(await mappingSequenceSelect.isEnabled(), true, 'viewer has loaded the selected sample sequence list');
  const existingSequenceOptions = await mappingSequenceSelect.locator('option').evaluateAll((options) =>
    options.map((option) => option.value).filter(Boolean));
  assert.ok(existingSequenceOptions.length > 0, 'viewer has existing sequence options before the new sequence is saved');
  assert.equal(await structureSection.getByLabel('选择 RNA 样本', { exact: true }).inputValue(), sample.sample_id,
    'viewer remains on the same sample while a sequence is saved');
  const hairpinStats = await submitAnalysis('sequence_stats', `>synthetic_hairpin_demo\n${hairpinSequence}`, 'synthetic_hairpin_sequence');
  assert.match(await hairpinStats.result.innerText(), /14\s*nt/i);
  const versionsHttp = await context.request.get(`${baseUrl}/api/v1/samples/${sample.sample_id}/sequences`);
  const versions = await versionsHttp.json();
  const hairpinVersion = versions.find((item) => item.normalized_sequence === hairpinSequence);
  assert.ok(hairpinVersion, 'synthetic hairpin sequence is persisted for mapping');

  const uploadInput = structureSection.locator('.upload-button input[type="file"]');
  await uploadInput.setInputFiles(demoPath);
  await structureSection.locator('.viewer-status').filter({ hasText: /已加载并保存 rna-hairpin-demo\.pdb/i })
    .waitFor({ state: 'visible', timeout: 30_000 });
  await page.waitForFunction((sequenceVersionId) => {
    const selector = document.querySelector('section#structure.structure-section.scroll-spy-section select[aria-label="选择 RNA 序列"]');
    return selector && Array.from(selector.options).some((option) => option.value === sequenceVersionId);
  }, hairpinVersion.sequence_version_id, { timeout: 30_000 });
  assert.equal(await mappingSequenceSelect.locator('option').evaluateAll((options, sequenceVersionId) =>
    options.filter((option) => option.value === sequenceVersionId).length, hairpinVersion.sequence_version_id),
  1, 'newly saved sequence appears exactly once without reloading the page');
  await mappingSequenceSelect.selectOption(hairpinVersion.sequence_version_id);
  summary.modules.structure_viewer.sequence_refreshed_without_page_reload = true;
  const mappingSubmit = page.waitForResponse((response) =>
    response.url().endsWith('/api/v1/structure-mapping-tasks') && response.request().method() === 'POST');
  await structureSection.getByRole('button', { name: '提交序列映射', exact: true }).click();
  const mappingResponse = await mappingSubmit;
  assert.equal(mappingResponse.status(), 202);
  const mappingCreated = await mappingResponse.json();
  const mappingTask = await waitForTask(mappingCreated.task_id, 'synthetic_structure_mapping');
  assert.ok(mappingTask.result.candidates?.length, 'synthetic sequence maps to the artificial demo chain');
  summary.modules.structure_viewer.mapping_succeeded = true;
  await structureSection.getByLabel('序列比对候选', { exact: true }).waitFor({ state: 'visible', timeout: 30_000 });
  const mappingCandidates = structureSection.locator('.mapping-candidate');
  assert.equal(await mappingCandidates.count(), 1, 'synthetic demo sequence resolves to one mapping candidate');
  const mappingCandidate = mappingCandidates;
  const confirm = mappingCandidate.getByLabel('我确认这是需要的短序列/局部/近似匹配，允许在三维结构中高亮', { exact: true });
  const confirmationCount = await confirm.count();
  assert.ok(confirmationCount <= 1, 'mapping confirmation control is unique for the selected candidate');
  const confirmationRequired = confirmationCount === 1;
  if (confirmationRequired) {
    await confirm.check();
    await mappingCandidate.getByRole('button', { name: '选择此候选并定位残基', exact: true }).click();
    await structureSection.locator('.viewer-status').filter({ hasText: /已确认；已映射位置中/ })
      .waitFor({ state: 'visible' });
  } else {
    await mappingCandidate.getByRole('button', { name: '已选择并高亮', exact: true }).waitFor({ state: 'visible' });
  }
  const firstMappedPosition = mappingCandidate.locator('.mapping-sequence button[title^="序列 1 →"]');
  assert.equal(await firstMappedPosition.count(), 1, 'mapping exposes one button for query position 1');
  await firstMappedPosition.click();
  await structureSection.getByLabel('所选残基信息', { exact: true }).waitFor({ state: 'visible' });
  summary.modules.structure_viewer.residue_selection_tested = true;
  Object.assign(summary.modules.structure_viewer, { status: 'DEMO ONLY', molstar_canvas: true, representations: ['Cartoon', 'Ball & Stick', 'Spacefill'],
    color_modes: ['base', 'element', 'chain'], synthetic_mapping: true,
    selection_mode: confirmationRequired ? 'user confirmed' : 'unique full exact match auto-selected', real_pdb_mapping: 'not tested' });

  await page.reload({ waitUntil: 'domcontentloaded' });
  const restoredProjectSamples = await context.request.get(`${baseUrl}/api/v1/projects/${project.project_id}/samples`);
  assert.equal(restoredProjectSamples.status(), 200, 'project samples remain available after page reload');
  const restoredSamples = await restoredProjectSamples.json();
  assert.ok(restoredSamples.some((item) => item.sample_id === sample.sample_id), 'the mapped sample is still associated with the project');
  // A reload resets ProjectOverview's in-memory selection. Re-select the
  // project created by this test before opening its exact sample; otherwise
  // the first project in the list may belong to an earlier test/demo workspace.
  const restoredProjectOption = projectsSection.locator('.project-options .project-option')
    .filter({ hasText: project.name });
  await restoredProjectOption.waitFor({ state: 'visible', timeout: 30_000 });
  assert.equal(await restoredProjectOption.count(), 1, 'the created project is uniquely selectable after reload');
  await restoredProjectOption.click();
  const restoredSampleRow = projectsSection.locator('.project-detail-card .sample-list li')
    .filter({ hasText: sample.sample_id.slice(0, 8) });
  await restoredSampleRow.waitFor({ state: 'visible', timeout: 30_000 });
  assert.equal(await restoredSampleRow.count(), 1, 'the exact created sample is listed under the selected project');
  const restoredSampleButton = restoredSampleRow.getByRole('button', { name: '进入分析', exact: true });
  await restoredSampleButton.click();
  // MolstarViewer is intentionally lazy-loaded only when its section enters
  // the viewport. Enter the structure section before asserting its controls.
  await structureSection.scrollIntoViewIfNeeded();
  await structureSection.getByLabel('选择 RNA 样本', { exact: true }).waitFor({ state: 'visible', timeout: 120_000 });
  await page.waitForFunction((sampleId) => {
    const selector = document.querySelector('section#structure.structure-section.scroll-spy-section select[aria-label="选择 RNA 样本"]');
    return selector && selector.value === sampleId;
  }, sample.sample_id, { timeout: 30_000 });
  await structureSection.locator('.molstar-host[data-ready="true"]').waitFor({ state: 'visible', timeout: 120_000 });
  await structureSection.locator('.viewer-status').filter({ hasText: /已加载并保存 rna-hairpin-demo\.pdb|已加载 rna-hairpin-demo\.pdb/ })
    .waitFor({ state: 'visible', timeout: 120_000 });
  const unsupported = structureSection.locator('.upload-button input[type="file"]');
  await unsupported.setInputFiles({ name: 'unsupported.txt', mimeType: 'text/plain', buffer: Buffer.from('not a structure') });
  await structureSection.locator('.viewer-status').filter({ hasText: '文件格式不受支持' }).waitFor({ state: 'visible' });
  summary.modules.structure_viewer.refresh_restored_saved_asset = true;
  summary.modules.structure_viewer.unsupported_format_feedback = true;

  // Reports are generated from a persisted, completed sequence-statistics task.
  summary.modules.reports.status = 'IN PROGRESS';
  const reportsSection = page.locator('#reports');
  await reportsSection.scrollIntoViewIfNeeded();
  const reportRefreshButton = reportsSection.getByRole('button', { name: /刷新列表/, exact: false });
  const observedReportRefreshRequests = [];
  const observeReportRefreshRequest = (request) => {
    if (request.method() !== 'GET') return;
    const path = new URL(request.url()).pathname;
    if (path === '/api/v1/tasks' || path === '/api/v1/reports') {
      observedReportRefreshRequests.push({ request, observed_at: Date.now(), path });
    }
  };
  page.on('request', observeReportRefreshRequest);
  const reportListResponsePromise = page.waitForResponse((response) =>
    new URL(response.url()).pathname === '/api/v1/reports' && response.request().method() === 'GET');
  const reportRequestBaseline = observedReportRefreshRequests.length;
  await reportRefreshButton.click();
  const reportListResponse = await reportListResponsePromise;
  const reportListObservation = observedReportRefreshRequests.find((item) => item.request === reportListResponse.request());
  assert.ok(reportListObservation, 'report list response belongs to an observed refresh request');
  assert.equal(reportListResponse.status(), 200, 'report refresh list request returned HTTP 200');
  const reportTaskRequest = observedReportRefreshRequests
    .slice(reportRequestBaseline)
    .filter((item) => item.path === '/api/v1/tasks')
    .map((item) => ({ ...item, delta_ms: Math.abs(item.observed_at - reportListObservation.observed_at) }))
    .filter((item) => item.delta_ms < 2_000)
    .sort((left, right) => left.delta_ms - right.delta_ms)[0];
  page.off('request', observeReportRefreshRequest);
  assert.ok(reportTaskRequest, 'report refresh task-list request is paired with the report-list request');
  const pairedRequestDeltaMs = reportTaskRequest.delta_ms;
  summary.report_refresh_request_pair_delta_ms = pairedRequestDeltaMs;
  const reportTaskListResponse = await reportTaskRequest.request.response();
  assert.ok(reportTaskListResponse, 'report refresh task-list request received a response');
  assert.equal(reportTaskListResponse.status(), 200, 'report builder task refresh succeeds');
  const reportTasks = await reportTaskListResponse.json();
  assert.ok(Array.isArray(reportTasks), 'report task endpoint returns a task list');
  const reportTask = reportTasks.find((task) => task.task_id === stats.created.task_id);
  assert.ok(reportTask, `the saved statistics task is visible to this workspace in the report task list; received ${JSON.stringify(reportTasks.map(({ task_id, status, kind }) => ({ task_id, status, kind })))}`);
  assert.ok(['Succeeded', 'Partial'].includes(reportTask.status), `report task is complete, received ${reportTask.status}`);
  const reportSelector = reportsSection.locator('.report-controls label select');
  let optionWaitError = null;
  try {
    await reportSelector.locator(`option[value="${stats.created.task_id}"]`).waitFor({ state: 'attached', timeout: 10_000 });
  } catch (error) {
    optionWaitError = error instanceof Error ? error.message : String(error);
  }
  const reportSelectorSnapshot = await reportSelector.evaluate((select) => ({
    tagName: select.tagName,
    disabled: select.disabled,
    value: select.value,
    options: [...select.options].map((option) => ({ value: option.value, text: option.textContent })),
  }));
  await mkdir(artifactDir, { recursive: true });
  await page.screenshot({ path: resolve(artifactDir, 'report-selector-diagnostic.png'), fullPage: true });
  summary.report_selector_diagnostic = {
    task_id: stats.created.task_id,
    api_task: { status: reportTask.status, kind: reportTask.kind },
    paired_refresh_requests_delta_ms: pairedRequestDeltaMs,
    refresh_request_url: reportTaskListResponse.url(),
    refresh_response_status: reportTaskListResponse.status(),
    selector: reportSelectorSnapshot,
    target_option_present: reportSelectorSnapshot.options.some((option) => option.value === stats.created.task_id),
    option_wait_error: optionWaitError,
    screenshot: 'report-selector-diagnostic.png',
  };
  assert.equal(await reportSelector.count(), 1, 'the completed-task selector is unique within the report builder');
  assert.ok(reportSelectorSnapshot.options.some((option) => option.value === stats.created.task_id),
    `report selector contains the requested completed task after its refresh response: ${JSON.stringify(summary.report_selector_diagnostic)}`);
  await reportSelector.selectOption({ value: stats.created.task_id });
  const previewFrame = page.frameLocator('iframe[title="分析报告排版预览"]');
  await previewFrame.locator('h1').waitFor({ state: 'visible', timeout: 30_000 });
  const previewText = await previewFrame.locator('body').innerText();
  assert.match(previewText, /输入序列长度：9 nt/);
  assert.match(previewText, /"gc_percent_canonical"\s*:\s*66\.6/);
  assert.doesNotMatch(previewText, /GGGAAACCC/, 'report preview omits the complete sequence');

  const reportPost = page.waitForResponse((response) =>
    response.url().endsWith('/api/v1/reports') && response.request().method() === 'POST');
  await reportsSection.getByRole('button', { name: '保存报告', exact: true }).click();
  const savedReportResponse = await reportPost;
  assert.ok([200, 201].includes(savedReportResponse.status()));
  const savedReport = await savedReportResponse.json();
  assert.ok(savedReport.report_id);
  assert.ok(savedReport.filename, 'saved report response includes its persisted filename');
  const reportHistoryButton = reportsSection.locator('.report-history li button').filter({ hasText: savedReport.filename });
  await reportHistoryButton.waitFor({ state: 'visible', timeout: 30_000 });

  const mdDownload = page.waitForEvent('download');
  await reportsSection.getByRole('button', { name: '下载 Markdown', exact: true }).click();
  const md = await mdDownload;
  const mdPath = resolve(artifactDir, md.suggestedFilename());
  await mkdir(artifactDir, { recursive: true });
  await md.saveAs(mdPath);
  const markdown = await readFile(mdPath, 'utf8');
  assert.match(markdown, /RiboReg 分析报告/);
  assert.match(markdown, /输入序列长度：9 nt/);
  assert.match(markdown, /"gc_percent_canonical"\s*:\s*66\.6/);
  assert.doesNotMatch(markdown, /GGGAAACCC/, 'Markdown export omits the complete sequence');

  const htmlDownload = page.waitForEvent('download');
  await reportsSection.getByRole('button', { name: '导出打印版 HTML', exact: true }).click();
  const htmlFile = await htmlDownload;
  const htmlPath = resolve(artifactDir, htmlFile.suggestedFilename());
  await htmlFile.saveAs(htmlPath);
  const printableHtml = await readFile(htmlPath, 'utf8');
  assert.match(printableHtml, /<!doctype html>/i);
  assert.match(printableHtml, /输入序列长度：9 nt/);
  assert.match(printableHtml, /66\.666/);
  assert.doesNotMatch(printableHtml, /GGGAAACCC/, 'HTML export omits the complete sequence');

  await page.reload({ waitUntil: 'domcontentloaded' });
  await reportsSection.scrollIntoViewIfNeeded();
  const reopenedReportButton = reportsSection.locator('.report-history li button').filter({ hasText: savedReport.filename });
  await reopenedReportButton.waitFor({ state: 'visible', timeout: 30_000 });
  const historyOpen = page.waitForResponse((response) =>
    response.url().includes(`/api/v1/reports/${savedReport.report_id}`) && response.request().method() === 'GET');
  await reopenedReportButton.click();
  const reopened = await historyOpen;
  assert.equal(reopened.status(), 200);
  await previewFrame.locator('h1').waitFor({ state: 'visible', timeout: 30_000 });
  const reopenedText = await previewFrame.locator('body').innerText();
  assert.equal(reopenedText, previewText, 'saved report reopens with the same rendered contents');
  Object.assign(summary.modules.reports, { status: 'PASS', single_task: true, preview: true, saved_and_reopened: true,
    markdown_download: true, html_export: true, multi_module_report: 'not implemented' });

  // Project overview is refreshed from the API after browser-backed task creation.
  await page.reload({ waitUntil: 'domcontentloaded' });
  await projectsSection.scrollIntoViewIfNeeded();
  const projectTaskList = projectsSection.locator('.project-task-list');
  await projectTaskList.waitFor({ state: 'visible', timeout: 30_000 });
  const projectTaskText = await projectTaskList.innerText();
  assert.match(projectTaskText, /RNA 序列统计/);
  assert.match(projectTaskText, /合成 RNA 样本/);
  summary.modules.project_overview.tasks_refreshed = true;

  const optionalMolstarFailures = browserDiagnostics.optional_external_service_failures.filter((failure) =>
    /^https:\/\/webchem\.ncbr\.muni\.cz\/molstar-state\/list(?:\?|$)/.test(failure.url)
      && /ERR_CONNECTION_CLOSED|ERR_TIMED_OUT|ERR_NAME_NOT_RESOLVED/.test(failure.error));
  const pairedOptionalFailures = new Set();
  browserDiagnostics.unexpected_console_errors = browserDiagnostics.console_errors.filter((entry) => {
    const explicitOptionalUrl = /webchem\.ncbr\.muni\.cz\/molstar-state\/list/.test(entry.location?.url ?? '');
    const molstarDownloadMessage = entry.text === 'Failed to download data. Possible reasons: Resource is not available, or CORS is not allowed on the server.';
    const relatedFailure = optionalMolstarFailures
      .map((failure, index) => ({ failure, index, delta_ms: Math.abs(entry.observed_at - failure.observed_at) }))
      .filter(({ index, delta_ms }) => !pairedOptionalFailures.has(index) && delta_ms <= 5_000)
      .sort((left, right) => left.delta_ms - right.delta_ms)[0];
    if (explicitOptionalUrl && optionalMolstarFailures.length > 0) {
      browserDiagnostics.optional_external_console_errors.push(entry);
      return false;
    }
    if (molstarDownloadMessage && relatedFailure) {
      pairedOptionalFailures.add(relatedFailure.index);
      browserDiagnostics.optional_external_console_errors.push({ ...entry, related_url: relatedFailure.failure.url });
      return false;
    }
    return true;
  });
  // A full-page reload can legitimately abort an in-flight same-origin
  // polling request. Keep this visible as a separate diagnostic, but do not
  // classify a browser-cancelled request as an application/network failure
  // when it coincides with an explicitly observed main-frame navigation.
  const expectedNavigationAborts = browserDiagnostics.same_origin_failed_requests.filter((failure) =>
    failure.error === 'net::ERR_ABORTED'
      && pageNavigationEvents.some((navigation) => Math.abs(navigation.observed_at - failure.observed_at) <= 1_500));
  browserDiagnostics.expected_navigation_aborts = expectedNavigationAborts;
  browserDiagnostics.same_origin_failed_requests = browserDiagnostics.same_origin_failed_requests
    .filter((failure) => !expectedNavigationAborts.includes(failure));
  summary.page_navigation_events = pageNavigationEvents;
  for (const kind of ['page_errors', 'unexpected_console_errors', 'unhandled_rejections', 'same_origin_server_errors',
    'same_origin_failed_requests', 'external_failed_requests', 'node_unhandled_rejections']) {
    const failures = browserDiagnostics[kind];
    assert.equal(failures.length, 0, `${kind}: ${JSON.stringify(failures)}`);
  }
  summary.passed = true;
  await Promise.allSettled(taskListObservationPromises);
  summary.task_list_observations = taskListObservations;
  await mkdir(artifactDir, { recursive: true });
  await writeFile(resolve(artifactDir, 'seven-module-results.json'), serializeDiagnostic(summary));
  console.log(serializeDiagnostic(summary));
} catch (error) {
  summary.error = redactDiagnosticText(error instanceof Error ? error.stack ?? error.message : String(error));
  summary.passed = false;
  await Promise.allSettled(taskListObservationPromises);
  summary.task_list_observations = taskListObservations;
  await mkdir(artifactDir, { recursive: true });
  await page.screenshot({ path: resolve(artifactDir, 'seven-module-failure.png'), fullPage: true }).catch(() => undefined);
  await writeFile(resolve(artifactDir, 'seven-module-results.json'), serializeDiagnostic(summary));
  console.error(serializeDiagnostic(summary));
  process.exitCode = 1;
} finally {
  await context.close();
  await browser.close();
}
