import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { mkdir, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';

const require = createRequire(resolve(process.cwd(), 'package.json'));
const { chromium } = require('playwright');
const baseUrl = process.env.RIBOREG_WEB_URL ?? 'http://127.0.0.1:5173';
const artifactDir = process.env.RIBOREG_E2E_ARTIFACT_DIR ?? resolve(process.cwd(), '../../runtime-data/e2e');
const browser = await chromium.launch({ headless: true });
const context = await browser.newContext();
const page = await context.newPage();
const errors = [];
const summary = {
  passed: false,
  input_classification: 'synthetic functional test; not experimental data',
  browser_errors: errors,
};
page.on('pageerror', (error) => errors.push(error.message));

try {
  await page.goto(baseUrl, { waitUntil: 'domcontentloaded' });
  await page.locator('#sequence-input').waitFor({ state: 'visible', timeout: 30_000 });
  await page.locator('#sequence-input').fill('>synthetic_smoke_rna\nGGGAAACCC');
  await page.getByLabel('分析方式').selectOption('sequence_stats');

  const submitted = page.waitForResponse(
    (response) => response.url().includes('/api/v1/tasks') && response.request().method() === 'POST',
    { timeout: 30_000 },
  );
  await page.getByRole('button', { name: '提交分析任务' }).click();
  const response = await submitted;
  assert.equal(response.status(), 202, 'analysis task is accepted by the API');
  const created = await response.json();
  assert.ok(created.task_id, 'API response contains the real task_id');
  summary.task_id = created.task_id;

  const api = context.request;
  let task;
  const deadline = Date.now() + 90_000;
  while (Date.now() < deadline) {
    const result = await api.get(`${baseUrl}/api/v1/tasks/${created.task_id}`);
    assert.equal(result.status(), 200, 'owner can read the created task');
    task = await result.json();
    if (task.status === 'Succeeded') break;
    if (['Failed', 'Cancelled'].includes(task.status)) {
      throw new Error(`analysis task ended as ${task.status}: ${JSON.stringify(task.error ?? null)}`);
    }
    await new Promise((resolve) => setTimeout(resolve, 300));
  }
  assert.equal(task?.status, 'Succeeded', 'Worker completes the analysis');
  assert.ok(task.result, 'completed task has a persisted result');

  const result = page.locator('.result-content');
  await result.waitFor({ state: 'visible', timeout: 30_000 });
  const beforeRefresh = await result.innerText();
  assert.match(beforeRefresh, /9\s*nt/i);
  assert.match(beforeRefresh, /66\.7/);

  await page.reload({ waitUntil: 'domcontentloaded' });
  const historyItem = page.locator('.task-row .task-open').filter({ hasText: created.task_id.slice(0, 8) });
  await historyItem.waitFor({ state: 'visible', timeout: 30_000 });
  await historyItem.click();
  await result.waitFor({ state: 'visible', timeout: 30_000 });
  const afterRefresh = await result.innerText();
  assert.match(afterRefresh, /9\s*nt/i);
  assert.match(afterRefresh, /66\.7/);
  assert.equal(errors.length, 0, `browser runtime errors: ${errors.join('; ')}`);
  Object.assign(summary, {
    passed: true,
    status: task.status,
    result_persisted: Boolean(task.result),
    result_visible_before_refresh: true,
    result_reopened_after_refresh: true,
  });
  await mkdir(artifactDir, { recursive: true });
  await writeFile(resolve(artifactDir, 'rna-stats-results.json'), JSON.stringify(summary, null, 2));
  console.log(JSON.stringify(summary, null, 2));
} catch (error) {
  summary.error = error instanceof Error ? error.stack ?? error.message : String(error);
  summary.passed = false;
  await mkdir(artifactDir, { recursive: true });
  await page.screenshot({ path: resolve(artifactDir, 'rna-stats-failure.png'), fullPage: true }).catch(() => undefined);
  await writeFile(resolve(artifactDir, 'rna-stats-results.json'), JSON.stringify(summary, null, 2));
  console.error(JSON.stringify(summary, null, 2));
  process.exitCode = 1;
} finally {
  await context.close();
  await browser.close();
}
