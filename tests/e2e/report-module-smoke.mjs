import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { mkdir, writeFile } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { launchRiboRegChromium } from './playwright-browser.mjs';

const scriptDir = dirname(fileURLToPath(import.meta.url));
const artifactDir = resolve(process.env.RIBOREG_E2E_ARTIFACT_DIR ?? scriptDir, 'report-module');
const baseUrl = process.env.RIBOREG_WEB_URL ?? 'http://127.0.0.1:5173';
const summary = { passed: false, data_classification: 'synthetic functional test input', steps: {} };
const browser = await launchRiboRegChromium();
const context = await browser.newContext({ acceptDownloads: true });
const page = await context.newPage();
const pageErrors = [];
page.on('pageerror', (error) => pageErrors.push(error.message));

async function completedTask(taskId) {
  const deadline = Date.now() + 120_000;
  while (Date.now() < deadline) {
    const response = await context.request.get(`${baseUrl}/api/v1/tasks/${taskId}`);
    assert.equal(response.status(), 200, 'owner can retrieve submitted task');
    const task = await response.json();
    if (task.status === 'Succeeded' || task.status === 'Partial') return task;
    assert.ok(!['Failed', 'Cancelled'].includes(task.status), `task ended as ${task.status}: ${task.error_message ?? 'no error detail'}`);
    await new Promise((resolvePromise) => setTimeout(resolvePromise, 350));
  }
  assert.fail(`task ${taskId} did not complete before the deadline`);
}

try {
  const initialVisitorResponsePromise = page.waitForResponse((response) =>
    new URL(response.url()).pathname === '/api/v1/visitor/session' && response.request().method() === 'GET');
  await page.goto(`${baseUrl}/?e2e-report`, { waitUntil: 'domcontentloaded' });
  const initialVisitorResponse = await initialVisitorResponsePromise;
  assert.equal(initialVisitorResponse.status(), 200, 'page initializes its visitor session');
  const visitor = await initialVisitorResponse.json();
  const reports = page.locator('#reports');
  await reports.getByText('报告预览', { exact: true }).waitFor({ state: 'visible' });
  await reports.scrollIntoViewIfNeeded();

  // Create a real persisted analysis task through the API after the report
  // workspace has loaded its initial empty list. The report interactions below
  // remain browser-driven, including the explicit refresh action.
  const writeHeaders = { 'Content-Type': 'application/json', 'X-CSRF-Token': visitor.csrf_token };
  const projectResponse = await context.request.post(`${baseUrl}/api/v1/projects`, {
    headers: writeHeaders,
    data: { name: '报告模块独立验收', description: '合成序列统计报告测试' },
  });
  assert.equal(projectResponse.status(), 201);
  const project = await projectResponse.json();
  const sampleResponse = await context.request.post(`${baseUrl}/api/v1/projects/${project.project_id}/samples`, {
    headers: writeHeaders,
    data: { name: '报告测试样本' },
  });
  assert.equal(sampleResponse.status(), 201);
  const sample = await sampleResponse.json();
  const sequenceResponse = await context.request.post(`${baseUrl}/api/v1/samples/${sample.sample_id}/sequences`, {
    headers: writeHeaders,
    data: { fasta: '>report_module_synthetic\nGGGAAACCC' },
  });
  assert.equal(sequenceResponse.status(), 201);
  const versions = await sequenceResponse.json();
  assert.equal(versions.length, 1);
  const taskResponse = await context.request.post(`${baseUrl}/api/v1/tasks`, {
    headers: { ...writeHeaders, 'Idempotency-Key': randomUUID() },
    data: { kind: 'sequence_stats', sequence_version_id: versions[0].sequence_version_id },
  });
  assert.equal(taskResponse.status(), 202, 'sequence statistics task was accepted');
  const submitted = await taskResponse.json();
  assert.ok(submitted.task_id);
  summary.steps.task_id = submitted.task_id;
  summary.steps.test_input = 'synthetic FASTA GGGAAACCC';
  const task = await completedTask(submitted.task_id);
  assert.ok(task.result, 'successful task has a persisted result');
  summary.steps.task_status = task.status;
  summary.steps.result_persisted = true;

  const selector = reports.locator('.report-controls label select');
  assert.equal(await selector.count(), 1, 'report workspace has one analysis-task selector');
  const initialOptions = await selector.evaluate((select) => [...select.options].map(({ value, text }) => ({ value, text })));
  summary.steps.initial_option_count = initialOptions.length;

  const observedRefreshRequests = [];
  const observeRefreshRequest = (request) => {
    if (request.method() !== 'GET') return;
    const path = new URL(request.url()).pathname;
    if (path === '/api/v1/tasks' || path === '/api/v1/reports') {
      observedRefreshRequests.push({ request, observed_at: Date.now(), path });
    }
  };
  page.on('request', observeRefreshRequest);
  const requestBaseline = observedRefreshRequests.length;
  const reportsRefreshResponsePromise = page.waitForResponse((response) =>
    new URL(response.url()).pathname === '/api/v1/reports' && response.request().method() === 'GET');
  const refresh = reports.getByRole('button', { name: /刷新列表/, exact: false });
  await refresh.click();
  const reportsRefreshResponse = await reportsRefreshResponsePromise;
  const reportsRefreshObservation = observedRefreshRequests.find((item) => item.request === reportsRefreshResponse.request());
  assert.ok(reportsRefreshObservation, 'captured report-list request was observed after refresh began');
  assert.equal(reportsRefreshResponse.status(), 200, 'report refresh report-list request returned HTTP 200');
  const pairedTaskRequest = observedRefreshRequests
    .slice(requestBaseline)
    .filter((item) => item.path === '/api/v1/tasks')
    .map((item) => ({ ...item, delta_ms: Math.abs(item.observed_at - reportsRefreshObservation.observed_at) }))
    .filter((item) => item.delta_ms < 2_000)
    .sort((left, right) => left.delta_ms - right.delta_ms)[0];
  page.off('request', observeRefreshRequest);
  assert.ok(pairedTaskRequest, 'report refresh issues a task-list request paired with its report-list request');
  summary.steps.refresh_request_pair_delta_ms = pairedTaskRequest.delta_ms;
  const refreshResponse = await pairedTaskRequest.request.response();
  assert.ok(refreshResponse, 'report refresh GET request received a response');
  assert.equal(refreshResponse.status(), 200, 'report task-list refresh returned HTTP 200');
  const returnedTasks = await refreshResponse.json();
  assert.ok(Array.isArray(returnedTasks), 'report refresh returned a task array');
  const returnedTarget = returnedTasks.find((item) => item.task_id === submitted.task_id);
  assert.ok(returnedTarget, `report refresh response includes target task ${submitted.task_id}`);
  assert.ok(['Succeeded', 'Partial'].includes(returnedTarget.status), `report refresh task status is eligible: ${returnedTarget.status}`);
  summary.steps.refresh_response = { task_id: returnedTarget.task_id, status: returnedTarget.status, kind: returnedTarget.kind };

  let optionWaitError = null;
  try {
    await selector.locator(`option[value="${submitted.task_id}"]`).waitFor({ state: 'attached', timeout: 8_000 });
  } catch (error) {
    optionWaitError = error instanceof Error ? error.message : String(error);
  }
  const selectorState = await selector.evaluate((select) => ({
    disabled: select.disabled,
    value: select.value,
    options: [...select.options].map(({ value, text }) => ({ value, text })),
  }));
  summary.steps.selector_after_refresh = { ...selectorState, target_option_present: selectorState.options.some((option) => option.value === submitted.task_id), option_wait_error: optionWaitError };
  await mkdir(artifactDir, { recursive: true });
  await page.screenshot({ path: resolve(artifactDir, 'report-selector-after-refresh.png'), fullPage: true });
  assert.ok(selectorState.options.some((option) => option.value === submitted.task_id),
    `completed task is represented by a select option: ${JSON.stringify(selectorState)}`);
  await selector.selectOption({ value: submitted.task_id });
  const preview = page.frameLocator('iframe[title="分析报告排版预览"]');
  await preview.locator('h1').waitFor({ state: 'visible', timeout: 15_000 });
  const previewText = await preview.locator('body').innerText();
  assert.match(previewText, /输入序列长度：9 nt/);
  assert.match(previewText, /"gc_percent_canonical"\s*:\s*66\.6/);
  assert.match(previewText, /"length"\s*:\s*9/);
  assert.doesNotMatch(previewText, /GGGAAACCC/, 'report does not copy the complete private sequence');
  summary.steps.preview_contains_calculation = true;

  const pageSession = await page.evaluate(async () => {
    const response = await fetch('/api/v1/visitor/session', { credentials: 'same-origin' });
    if (!response.ok) throw new Error(`browser visitor session check failed: HTTP ${response.status}`);
    const session = await response.json();
    return { workspace_id: session.workspace_id, csrf_token: session.csrf_token };
  });
  summary.steps.browser_and_setup_workspace_match = pageSession.workspace_id === visitor.workspace_id;
  summary.steps.browser_and_setup_csrf_match = pageSession.csrf_token === visitor.csrf_token;
  const saveResponsePromise = page.waitForResponse((response) =>
    response.url().endsWith('/api/v1/reports') && response.request().method() === 'POST');
  await reports.getByRole('button', { name: '保存报告', exact: true }).click();
  const saveResponse = await saveResponsePromise;
  const saveHeaders = await saveResponse.request().allHeaders();
  summary.steps.report_save_request = {
    has_csrf_header: Boolean(saveHeaders['x-csrf-token']),
    csrf_matches_setup_session: saveHeaders['x-csrf-token'] === visitor.csrf_token,
    origin: saveHeaders.origin ?? null,
  };
  const saved = await saveResponse.json();
  summary.steps.report_save_response = { status: saveResponse.status(), body: saved };
  assert.ok([200, 201].includes(saveResponse.status()), `report save succeeded: ${JSON.stringify(saved)}`);
  assert.ok(saved.report_id);
  const historyButton = reports.locator('.report-history li button').filter({ hasText: saved.filename });
  await historyButton.waitFor({ state: 'visible', timeout: 10_000 });
  summary.steps.report_saved = saved.report_id;

  await page.reload({ waitUntil: 'domcontentloaded' });
  const reopenedReports = page.locator('#reports');
  await reopenedReports.scrollIntoViewIfNeeded();
  const reopenedButton = reopenedReports.locator('.report-history li button').filter({ hasText: saved.filename });
  await reopenedButton.waitFor({ state: 'visible', timeout: 10_000 });
  const reportGetPromise = page.waitForResponse((response) =>
    response.url().includes(`/api/v1/reports/${saved.report_id}`) && response.request().method() === 'GET');
  await reopenedButton.click();
  const reopenedResponse = await reportGetPromise;
  assert.equal(reopenedResponse.status(), 200, 'saved report reopens after page reload');
  const reopenedPreview = page.frameLocator('iframe[title="分析报告排版预览"]');
  await reopenedPreview.locator('h1').waitFor({ state: 'visible' });
  assert.equal(await reopenedPreview.locator('body').innerText(), previewText, 'reopened report matches the original preview');
  summary.steps.reopened_after_reload = true;

  assert.deepEqual(pageErrors, [], 'browser has no JavaScript runtime errors');
  summary.passed = true;
  await mkdir(artifactDir, { recursive: true });
  await page.screenshot({ path: resolve(artifactDir, 'report-reopened.png'), fullPage: true });
  await writeFile(resolve(artifactDir, 'report-module-results.json'), JSON.stringify(summary, null, 2));
  console.log(JSON.stringify(summary, null, 2));
} catch (error) {
  summary.error = error instanceof Error ? error.stack ?? error.message : String(error);
  summary.passed = false;
  await mkdir(artifactDir, { recursive: true });
  await page.screenshot({ path: resolve(artifactDir, 'report-module-failure.png'), fullPage: true }).catch(() => undefined);
  await writeFile(resolve(artifactDir, 'report-module-results.json'), JSON.stringify(summary, null, 2));
  console.error(JSON.stringify(summary, null, 2));
  process.exitCode = 1;
} finally {
  await context.close();
  await browser.close();
}
