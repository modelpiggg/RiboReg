import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(resolve(process.cwd(), 'package.json'));
const { chromium } = require('playwright');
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

const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({ acceptDownloads: true });
const page = await context.newPage();
const errors = [];
const summary = {
  passed: false,
  data_classification: 'synthetic functional fixtures; no experimental or clinical claims',
  modules: {},
  tasks: {},
  browser_errors: errors,
};
page.on('pageerror', (error) => errors.push(error.message));

async function waitForTask(taskId, label) {
  const deadline = Date.now() + 120_000;
  let task;
  while (Date.now() < deadline) {
    const response = await context.request.get(`${baseUrl}/api/v1/tasks/${taskId}`);
    assert.equal(response.status(), 200, `${label}: owner can read task`);
    task = await response.json();
    if (task.status === 'Succeeded') break;
    if (['Failed', 'Cancelled', 'Partial'].includes(task.status)) {
      throw new Error(`${label} ended as ${task.status}: ${JSON.stringify(task.error ?? null)}`);
    }
    await new Promise((resolve) => setTimeout(resolve, 350));
  }
  assert.equal(task?.status, 'Succeeded', `${label}: Worker completes task`);
  assert.ok(task.result, `${label}: result is persisted`);
  summary.tasks[label] = { task_id: taskId, status: task.status, result_persisted: true };
  return task;
}

async function submitAnalysis(kind, sequenceText, label) {
  await page.getByLabel('分析方式').selectOption(kind);
  await page.locator('#sequence-input').fill(sequenceText);
  const submitted = page.waitForResponse((response) =>
    response.url().includes('/api/v1/tasks') && response.request().method() === 'POST', { timeout: 30_000 });
  await page.getByRole('button', { name: '提交分析任务' }).click();
  const response = await submitted;
  assert.equal(response.status(), 202, `${label}: API accepts task`);
  const created = await response.json();
  assert.ok(created.task_id, `${label}: response includes task_id`);
  const task = await waitForTask(created.task_id, label);
  await page.locator('.result-content').waitFor({ state: 'visible', timeout: 30_000 });
  return { created, task, result: page.locator('.result-content') };
}

try {
  await page.goto(`${baseUrl}/?e2e`, { waitUntil: 'domcontentloaded' });
  await page.locator('#sequence-input').waitFor({ state: 'visible', timeout: 30_000 });

  // Project overview: create a real project and sample through the product UI.
  await page.locator('#projects').scrollIntoViewIfNeeded();
  await page.getByLabel('项目名称').fill('七模块合成验收项目');
  const projectResponse = page.waitForResponse((response) =>
    response.url().endsWith('/api/v1/projects') && response.request().method() === 'POST');
  await page.getByRole('button', { name: '创建项目', exact: true }).click();
  const projectHttp = await projectResponse;
  assert.equal(projectHttp.status(), 201, 'project creation returns Created');
  const project = await projectHttp.json();
  await page.getByLabel('新建 RNA 样本').fill('合成 RNA 样本');
  const sampleResponse = page.waitForResponse((response) =>
    response.url().includes(`/api/v1/projects/${project.project_id}/samples`) && response.request().method() === 'POST');
  await page.getByRole('button', { name: '添加样本' }).click();
  const sampleHttp = await sampleResponse;
  assert.equal(sampleHttp.status(), 201, 'sample creation returns Created');
  const sample = await sampleHttp.json();
  await page.getByRole('button', { name: /进入分析/ }).click();
  await page.locator('#workspace').scrollIntoViewIfNeeded();
  summary.modules.project_overview = { status: 'PARTIAL', project_id: project.project_id, sample_id: sample.sample_id,
    create_list_detail_sample_and_recent_tasks: 'tested', edit_delete: 'not implemented; not asserted' };

  // Sequence statistics and MFE are persisted, worker-backed analyses.
  const stats = await submitAnalysis('sequence_stats', '>synthetic_smoke_rna\nGGGAAACCC', 'sequence_stats');
  const statsText = await stats.result.innerText();
  assert.match(statsText, /9\s*nt/i);
  assert.match(statsText, /66\.7/);
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.locator('#sequence-input').waitFor({ state: 'visible', timeout: 30_000 });
  const reopenedStats = page.locator('.task-row .task-open').filter({ hasText: stats.created.task_id.slice(0, 8) });
  await reopenedStats.waitFor({ state: 'visible', timeout: 30_000 });
  await reopenedStats.click();
  await page.locator('.result-content').waitFor({ state: 'visible', timeout: 30_000 });
  assert.match(await page.locator('.result-content').innerText(), /66\.7/);
  summary.modules.sequence_analysis = { status: 'PASS', length_nt: 9, gc_percent: 66.7 };
  summary.modules.sequence_analysis.history_reopened = true;

  const mfe = await submitAnalysis('vienna_mfe', '>synthetic_mfe_rna\nGGGAAACCC', 'vienna_mfe');
  const mfeText = await mfe.result.innerText();
  assert.match(mfeText, /dot-bracket/);
  assert.match(mfeText, /ViennaRNA/);
  assert.match(mfeText, /\(\.\.\.\)/);
  summary.modules.structure_analysis = { status: 'PASS', result_fields: ['dot-bracket', 'MFE', 'ViennaRNA version'] };

  // RBP motif scanning uses the repository-labeled synthetic PWM, not experiment evidence.
  await page.getByLabel('分析方式').selectOption('pwm_scan');
  await page.locator('#sequence-input').fill('ACG');
  await page.getByLabel('PWM JSON').fill('{invalid');
  await page.getByText('PWM 必须是有效的 JSON。').waitFor({ state: 'visible' });
  await page.getByLabel('PWM JSON').fill(pwmText);
  const motif = await submitAnalysis('pwm_scan', 'ACG', 'synthetic_pwm_hit');
  const motifText = await motif.result.innerText();
  assert.match(motifText, /候选匹配：1/);
  assert.match(motifText, /\[0, 3\)/);
  const noHit = await submitAnalysis('pwm_scan', 'UUU', 'synthetic_pwm_no_hit');
  assert.match(await noHit.result.innerText(), /候选匹配：0/);
  summary.modules.rbp_exploration = { status: 'PARTIAL', synthetic_pwm_scan: 'PASS',
    pwm_source: 'examples/synthetic-pwm.json', hit_and_no_hit: true, invalid_input_feedback: true,
    experimental_evidence_query: 'fresh database returned 0 imported records', real_ENCODE_import: 'not tested',
    experimental_evidence: false };

  // SNV requires a saved sequence and rejects a mismatched reference base before submission.
  await page.getByLabel('分析方式').selectOption('snv_analysis');
  const sequenceListResponse = await context.request.get(`${baseUrl}/api/v1/samples/${sample.sample_id}/sequences`);
  assert.equal(sequenceListResponse.status(), 200);
  const savedSequences = await sequenceListResponse.json();
  const savedAcg = savedSequences.find((item) => item.normalized_sequence === 'ACG');
  assert.ok(savedAcg, 'ACG sequence version was saved by the PWM task');
  const sequenceSelect = page.getByLabel('已保存序列版本');
  await page.waitForFunction((id) => [...document.querySelectorAll('select[aria-label="已保存序列版本"] option')]
    .some((option) => option.value === id), savedAcg.sequence_version_id);
  await sequenceSelect.selectOption(savedAcg.sequence_version_id);
  await page.getByLabel('SNV 位置').fill('2');
  await page.getByLabel('REF 碱基').fill('A');
  await page.getByLabel('ALT 碱基').fill('U');
  await page.getByRole('status').filter({ hasText: 'REF 不匹配' }).waitFor({ state: 'visible' });
  await page.getByLabel('REF 碱基').fill('C');
  await page.getByLabel('PWM JSON').fill(pwmText);
  const snvSubmitted = page.waitForResponse((response) =>
    response.url().endsWith('/api/v1/tasks') && response.request().method() === 'POST');
  await page.getByRole('button', { name: '提交 SNV 分析' }).click();
  const snvResponse = await snvSubmitted;
  assert.equal(snvResponse.status(), 202);
  const snvCreated = await snvResponse.json();
  const snvTask = await waitForTask(snvCreated.task_id, 'synthetic_snv');
  const snvResult = page.locator('.snv-result');
  await snvResult.waitFor({ state: 'visible', timeout: 30_000 });
  assert.match(await snvResult.innerText(), /Lost · 1/);
  assert.equal(snvTask.result.snv.ref, 'C');
  assert.equal(snvTask.result.snv.alt, 'U');
  summary.modules.snv = { status: 'PASS', input: 'synthetic ACG C2U', motif_classification: 'Lost',
    human_variant_or_clinical_claim: false };

  // Public evidence browser is exercised honestly against the fresh DB's empty dataset state.
  await page.locator('#rbp-evidence').scrollIntoViewIfNeeded();
  await page.getByLabel('蛋白 / Gene Symbol / Gene ID').fill('SRSF9');
  const evidenceResponse = page.waitForResponse((response) => response.url().includes('/api/v1/rbp/evidence?'));
  await page.getByRole('button', { name: '检索记录' }).click();
  const evidenceHttp = await evidenceResponse;
  assert.equal(evidenceHttp.status(), 200);
  const evidencePage = await evidenceHttp.json();
  assert.equal(evidencePage.total, 0, 'fresh CI DB has no imported ENCODE dataset');
  await page.getByText('没有找到匹配记录').waitFor({ state: 'visible' });
  summary.modules.rbp_exploration.experimental_evidence_query = { query: 'SRSF9', total: 0,
    reason: 'No real ENCODE source file is bundled/imported into a new database.' };

  // The viewer and mapping are tested only with the explicitly artificial repository PDB.
  await page.locator('#structure').scrollIntoViewIfNeeded();
  await page.locator('.structure-demo-note').waitFor({ state: 'visible', timeout: 120_000 });
  const molstarHost = page.locator('.molstar-host[data-ready="true"]');
  await molstarHost.waitFor({ state: 'visible', timeout: 120_000 });
  await page.locator('.viewer-status').filter({ hasText: '正在显示内置示意结构' }).waitFor({ state: 'visible', timeout: 120_000 });
  const canvas = page.locator('.molstar-host canvas').first();
  await canvas.waitFor({ state: 'visible', timeout: 30_000 });
  const canvasBox = await canvas.boundingBox();
  assert.ok(canvasBox && canvasBox.width > 100 && canvasBox.height > 100, 'Mol* renders a non-empty canvas');
  for (const mode of ['Ball & Stick', 'Spacefill', 'Cartoon']) {
    const modeButton = page.getByRole('group', { name: '结构表示' }).getByRole('button', { name: mode });
    await modeButton.click();
    await page.getByText(new RegExp(`已切换为 ${mode}`)).waitFor({ state: 'visible' });
  }
  const colorSelect = page.getByLabel('颜色模式');
  const legend = page.getByLabel('颜色图例');
  for (const [color, label, expectedLegend] of [
    ['element-symbol', '按元素', /C.*O.*N.*P/s],
    ['chain-id', '按链', /颜色按结构链区分/],
    ['rna-base', '按碱基', /A 腺嘌呤.*U 尿嘧啶.*G 鸟嘌呤.*C 胞嘧啶/s],
  ]) {
    await colorSelect.selectOption(color);
    await page.locator('.viewer-status').filter({ hasText: `颜色：${label}` }).waitFor({ state: 'visible' });
    assert.match(await legend.innerText(), expectedLegend, `${color} legend matches selected palette`);
  }
  const chainSelect = page.getByLabel('选择结构链');
  await chainSelect.waitFor({ state: 'visible' });
  const chainValues = await chainSelect.locator('option').evaluateAll((options) => options.map((option) => option.value).filter(Boolean));
  assert.ok(chainValues.length > 0, 'demo PDB exposes a chain selector');
  await chainSelect.selectOption(chainValues[0]);
  await page.locator('.viewer-status').filter({ hasText: `已选择链 ${chainValues[0]}` }).waitFor({ state: 'visible' });
  await page.getByLabel('重置视角').click();

  const hairpinSequence = 'GCGCGAAAACGCGC';
  const hairpinStats = await submitAnalysis('sequence_stats', `>synthetic_hairpin_demo\n${hairpinSequence}`, 'synthetic_hairpin_sequence');
  assert.match(await hairpinStats.result.innerText(), /14\s*nt/i);
  const versionsHttp = await context.request.get(`${baseUrl}/api/v1/samples/${sample.sample_id}/sequences`);
  const versions = await versionsHttp.json();
  const hairpinVersion = versions.find((item) => item.normalized_sequence === hairpinSequence);
  assert.ok(hairpinVersion, 'synthetic hairpin sequence is persisted for mapping');

  const uploadInput = page.locator('.upload-button input[type="file"]');
  await uploadInput.setInputFiles(demoPath);
  await page.getByText(/已加载并保存 rna-hairpin-demo\.pdb/i).waitFor({ state: 'visible', timeout: 30_000 });
  await page.getByLabel('选择 RNA 序列').selectOption(hairpinVersion.sequence_version_id);
  const mappingSubmit = page.waitForResponse((response) =>
    response.url().endsWith('/api/v1/structure-mapping-tasks') && response.request().method() === 'POST');
  await page.getByRole('button', { name: '提交序列映射' }).click();
  const mappingResponse = await mappingSubmit;
  assert.equal(mappingResponse.status(), 202);
  const mappingCreated = await mappingResponse.json();
  const mappingTask = await waitForTask(mappingCreated.task_id, 'synthetic_structure_mapping');
  assert.ok(mappingTask.result.candidates?.length, 'synthetic sequence maps to the artificial demo chain');
  await page.getByLabel('序列比对候选').waitFor({ state: 'visible', timeout: 30_000 });
  const confirm = page.getByLabel('我确认这是需要的短序列/局部/近似匹配，允许在三维结构中高亮');
  if (await confirm.count()) {
    await confirm.check();
    await page.getByRole('button', { name: '选择此候选并定位残基' }).click();
    await page.getByText(/已确认；已映射位置中/).waitFor({ state: 'visible' });
  } else {
    await page.getByRole('button', { name: '已选择并高亮' }).waitFor({ state: 'visible' });
  }
  await page.getByLabel('用户序列位置映射').getByRole('button').first().click();
  await page.getByLabel('所选残基信息').waitFor({ state: 'visible' });
  summary.modules.structure_viewer = { status: 'DEMO ONLY', molstar_canvas: true, representations: ['Cartoon', 'Ball & Stick', 'Spacefill'],
    color_modes: ['base', 'element', 'chain'], synthetic_mapping: true,
    selection_mode: confirm.count() ? 'user confirmed' : 'unique full exact match auto-selected', real_pdb_mapping: 'not tested' };

  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.locator('#structure').scrollIntoViewIfNeeded();
  await page.locator('.molstar-host[data-ready="true"]').waitFor({ state: 'visible', timeout: 120_000 });
  await page.locator('.viewer-status').filter({ hasText: /已加载并保存 rna-hairpin-demo\.pdb|已加载 rna-hairpin-demo\.pdb/ })
    .waitFor({ state: 'visible', timeout: 120_000 });
  const unsupported = page.locator('.upload-button input[type="file"]');
  await unsupported.setInputFiles({ name: 'unsupported.txt', mimeType: 'text/plain', buffer: Buffer.from('not a structure') });
  await page.locator('.viewer-status').filter({ hasText: '文件格式不受支持' }).waitFor({ state: 'visible' });
  summary.modules.structure_viewer.refresh_restored_saved_asset = true;
  summary.modules.structure_viewer.unsupported_format_feedback = true;

  // Reports are generated from a persisted, completed sequence-statistics task.
  await page.locator('#reports').scrollIntoViewIfNeeded();
  await page.getByRole('button', { name: /刷新列表/ }).click();
  const reportSelector = page.getByLabel('已完成分析任务');
  await page.waitForFunction(() => [...document.querySelectorAll('select')]
    .some((select) => select.getAttribute('aria-label') === null && [...select.options].length > 1));
  await reportSelector.selectOption(stats.created.task_id);
  const previewFrame = page.frameLocator('iframe[title="分析报告排版预览"]');
  await previewFrame.locator('h1').waitFor({ state: 'visible', timeout: 30_000 });
  const previewText = await previewFrame.locator('body').innerText();
  assert.match(previewText, /GGGAAACCC/);
  assert.match(previewText, /9/);

  const reportPost = page.waitForResponse((response) =>
    response.url().endsWith('/api/v1/reports') && response.request().method() === 'POST');
  await page.getByRole('button', { name: '保存报告' }).click();
  const savedReportResponse = await reportPost;
  assert.ok([200, 201].includes(savedReportResponse.status()));
  const savedReport = await savedReportResponse.json();
  assert.ok(savedReport.report_id);
  await page.locator('.report-history li button').first().waitFor({ state: 'visible', timeout: 30_000 });

  const mdDownload = page.waitForEvent('download');
  await page.getByRole('button', { name: '下载 Markdown' }).click();
  const md = await mdDownload;
  const mdPath = resolve(artifactDir, md.suggestedFilename());
  await mkdir(artifactDir, { recursive: true });
  await md.saveAs(mdPath);
  const markdown = await readFile(mdPath, 'utf8');
  assert.match(markdown, /RiboReg 分析报告/);
  assert.match(markdown, /GGGAAACCC/);

  const htmlDownload = page.waitForEvent('download');
  await page.getByRole('button', { name: '导出打印版 HTML' }).click();
  const htmlFile = await htmlDownload;
  const htmlPath = resolve(artifactDir, htmlFile.suggestedFilename());
  await htmlFile.saveAs(htmlPath);
  const printableHtml = await readFile(htmlPath, 'utf8');
  assert.match(printableHtml, /<!doctype html>/i);
  assert.match(printableHtml, /GGGAAACCC/);

  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.locator('#reports').scrollIntoViewIfNeeded();
  await page.locator('.report-history li button').first().waitFor({ state: 'visible', timeout: 30_000 });
  const historyOpen = page.waitForResponse((response) =>
    response.url().includes(`/api/v1/reports/${savedReport.report_id}`) && response.request().method() === 'GET');
  await page.locator('.report-history li button').first().click();
  const reopened = await historyOpen;
  assert.equal(reopened.status(), 200);
  await previewFrame.locator('h1').waitFor({ state: 'visible', timeout: 30_000 });
  const reopenedText = await previewFrame.locator('body').innerText();
  assert.equal(reopenedText, previewText, 'saved report reopens with the same rendered contents');
  summary.modules.reports = { status: 'PASS', single_task: true, preview: true, saved_and_reopened: true,
    markdown_download: true, html_export: true, multi_module_report: 'not implemented' };

  // Project overview is refreshed from the API after browser-backed task creation.
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.locator('#projects').scrollIntoViewIfNeeded();
  await page.getByText('最近分析任务', { exact: true }).waitFor({ state: 'visible' });
  await page.getByText('RNA 序列统计', { exact: false }).first().waitFor({ state: 'visible' });
  summary.modules.project_overview.tasks_refreshed = true;

  assert.equal(errors.length, 0, `browser runtime errors: ${errors.join('; ')}`);
  summary.passed = true;
  await mkdir(artifactDir, { recursive: true });
  await writeFile(resolve(artifactDir, 'seven-module-results.json'), JSON.stringify(summary, null, 2));
  console.log(JSON.stringify(summary, null, 2));
} catch (error) {
  summary.error = error instanceof Error ? error.stack ?? error.message : String(error);
  summary.passed = false;
  await mkdir(artifactDir, { recursive: true });
  await page.screenshot({ path: resolve(artifactDir, 'seven-module-failure.png'), fullPage: true }).catch(() => undefined);
  await writeFile(resolve(artifactDir, 'seven-module-results.json'), JSON.stringify(summary, null, 2));
  console.error(JSON.stringify(summary, null, 2));
  process.exitCode = 1;
} finally {
  await context.close();
  await browser.close();
}
