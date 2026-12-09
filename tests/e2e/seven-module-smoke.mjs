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
const analysisTaskPosts = [];
const summary = {
  passed: false,
  data_classification: 'synthetic functional fixtures; no experimental or clinical claims',
  modules: {},
  tasks: {},
  browser_errors: errors,
};
page.on('pageerror', (error) => errors.push(error.message));
page.on('request', (request) => {
  if (request.method() === 'POST' && new URL(request.url()).pathname === '/api/v1/tasks') {
    analysisTaskPosts.push(request.url());
  }
});

async function waitForTask(taskId, label) {
  const deadline = Date.now() + 120_000;
  let task;
  while (Date.now() < deadline) {
    const response = await context.request.get(`${baseUrl}/api/v1/tasks/${taskId}`);
    assert.equal(response.status(), 200, `${label}: owner can read task`);
    task = await response.json();
    if (task.status === 'Succeeded') break;
    if (['Failed', 'Cancelled', 'Partial'].includes(task.status)) {
      throw new Error(`${label} ended as ${task.status}: ${JSON.stringify({
        error_code: task.error_code ?? null,
        error_message: task.error_message ?? null,
      })}`);
    }
    await new Promise((resolve) => setTimeout(resolve, 350));
  }
  assert.equal(task?.status, 'Succeeded', `${label}: Worker completes task`);
  assert.ok(task.result, `${label}: result is persisted`);
  summary.tasks[label] = { task_id: taskId, status: task.status, result_persisted: true };
  return task;
}

async function submitAnalysis(kind, sequenceText, label) {
  const workspace = page.locator('#workspace');
  await workspace.getByLabel('分析方式', { exact: true }).selectOption(kind);
  await workspace.locator('#sequence-input').fill(sequenceText);
  const submitted = page.waitForResponse((response) =>
    response.url().includes('/api/v1/tasks') && response.request().method() === 'POST', { timeout: 30_000 });
  await workspace.getByRole('button', { name: '提交分析任务', exact: true }).click();
  const response = await submitted;
  assert.equal(response.status(), 202, `${label}: API accepts task`);
  const created = await response.json();
  assert.ok(created.task_id, `${label}: response includes task_id`);
  const task = await waitForTask(created.task_id, label);
  await workspace.locator('.result-content').waitFor({ state: 'visible', timeout: 30_000 });
  return { created, task, result: workspace.locator('.result-content') };
}

try {
  await page.goto(`${baseUrl}/?e2e`, { waitUntil: 'domcontentloaded' });
  await page.locator('#workspace #sequence-input').waitFor({ state: 'visible', timeout: 30_000 });

  // Project overview: create a real project and sample through the product UI.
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
  summary.modules.project_overview = { status: 'PARTIAL', project_id: project.project_id, sample_id: sample.sample_id,
    create_list_detail_sample_and_recent_tasks: 'tested', edit_delete: 'not implemented; not asserted' };

  // Sequence statistics and MFE are persisted, worker-backed analyses.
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
  summary.modules.sequence_analysis = { status: 'PASS', length_nt: 9, gc_percent: 66.7 };
  summary.modules.sequence_analysis.history_reopened = true;

  const mfe = await submitAnalysis('vienna_mfe', '>synthetic_mfe_rna\nGGGAAACCC', 'vienna_mfe');
  const mfeText = await mfe.result.innerText();
  assert.match(mfeText, /dot-bracket/);
  assert.match(mfeText, /ViennaRNA/);
  assert.match(mfeText, /\(\.\.\.\)/);
  summary.modules.structure_analysis = { status: 'PASS', result_fields: ['dot-bracket', 'MFE', 'ViennaRNA version'] };

  // RBP motif scanning uses the repository-labeled synthetic PWM, not experiment evidence.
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
  summary.modules.rbp_exploration = { status: 'PARTIAL', synthetic_pwm_scan: 'PASS',
    pwm_source: 'examples/synthetic-pwm.json', hit_and_no_hit: true, invalid_input_feedback: true,
    experimental_evidence_query: 'fresh database returned 0 imported records', real_ENCODE_import: 'not tested',
    experimental_evidence: false };

  // SNV requires a saved sequence and rejects a mismatched reference base before submission.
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
  summary.modules.snv = { status: 'PASS', input: 'synthetic ACG C2U', motif_classification: 'Lost',
    human_variant_or_clinical_claim: false };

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
  for (const mode of ['Ball & Stick', 'Spacefill', 'Cartoon']) {
    const modeButton = structureSection.getByRole('group', { name: '结构表示' }).getByRole('button', { name: mode, exact: true });
    await modeButton.click();
    await structureSection.locator('.viewer-status').filter({ hasText: `已切换为 ${mode}` }).waitFor({ state: 'visible' });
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
  }
  const chainSelect = structureSection.getByLabel('选择结构链', { exact: true });
  await chainSelect.waitFor({ state: 'visible' });
  const chainValues = await chainSelect.locator('option').evaluateAll((options) => options.map((option) => option.value).filter(Boolean));
  assert.ok(chainValues.length > 0, 'demo PDB exposes a chain selector');
  await chainSelect.selectOption(chainValues[0]);
  await structureSection.locator('.viewer-status').filter({ hasText: `已选择链 ${chainValues[0]}` }).waitFor({ state: 'visible' });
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
  summary.modules.structure_viewer = { status: 'DEMO ONLY', molstar_canvas: true, representations: ['Cartoon', 'Ball & Stick', 'Spacefill'],
    color_modes: ['base', 'element', 'chain'], synthetic_mapping: true,
    selection_mode: confirmationRequired ? 'user confirmed' : 'unique full exact match auto-selected', real_pdb_mapping: 'not tested' };

  await page.reload({ waitUntil: 'domcontentloaded' });
  await structureSection.scrollIntoViewIfNeeded();
  await structureSection.locator('.molstar-host[data-ready="true"]').waitFor({ state: 'visible', timeout: 120_000 });
  await structureSection.locator('.viewer-status').filter({ hasText: /已加载并保存 rna-hairpin-demo\.pdb|已加载 rna-hairpin-demo\.pdb/ })
    .waitFor({ state: 'visible', timeout: 120_000 });
  const unsupported = structureSection.locator('.upload-button input[type="file"]');
  await unsupported.setInputFiles({ name: 'unsupported.txt', mimeType: 'text/plain', buffer: Buffer.from('not a structure') });
  await structureSection.locator('.viewer-status').filter({ hasText: '文件格式不受支持' }).waitFor({ state: 'visible' });
  summary.modules.structure_viewer.refresh_restored_saved_asset = true;
  summary.modules.structure_viewer.unsupported_format_feedback = true;

  // Reports are generated from a persisted, completed sequence-statistics task.
  const reportsSection = page.locator('#reports');
  await reportsSection.scrollIntoViewIfNeeded();
  await reportsSection.getByRole('button', { name: /刷新列表/, exact: false }).click();
  const reportSelector = reportsSection.getByLabel('已完成分析任务', { exact: true });
  await page.waitForFunction((taskId) => [...document.querySelectorAll('#reports .report-controls select option')]
    .some((option) => option.value === taskId), stats.created.task_id, { timeout: 30_000 });
  await reportSelector.selectOption(stats.created.task_id);
  const previewFrame = page.frameLocator('iframe[title="分析报告排版预览"]');
  await previewFrame.locator('h1').waitFor({ state: 'visible', timeout: 30_000 });
  const previewText = await previewFrame.locator('body').innerText();
  assert.match(previewText, /GGGAAACCC/);
  assert.match(previewText, /9/);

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
  assert.match(markdown, /GGGAAACCC/);

  const htmlDownload = page.waitForEvent('download');
  await reportsSection.getByRole('button', { name: '导出打印版 HTML', exact: true }).click();
  const htmlFile = await htmlDownload;
  const htmlPath = resolve(artifactDir, htmlFile.suggestedFilename());
  await htmlFile.saveAs(htmlPath);
  const printableHtml = await readFile(htmlPath, 'utf8');
  assert.match(printableHtml, /<!doctype html>/i);
  assert.match(printableHtml, /GGGAAACCC/);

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
  summary.modules.reports = { status: 'PASS', single_task: true, preview: true, saved_and_reopened: true,
    markdown_download: true, html_export: true, multi_module_report: 'not implemented' };

  // Project overview is refreshed from the API after browser-backed task creation.
  await page.reload({ waitUntil: 'domcontentloaded' });
  await projectsSection.scrollIntoViewIfNeeded();
  const projectTaskList = projectsSection.locator('.project-task-list');
  await projectTaskList.waitFor({ state: 'visible', timeout: 30_000 });
  const projectTaskText = await projectTaskList.innerText();
  assert.match(projectTaskText, /RNA 序列统计/);
  assert.match(projectTaskText, /合成 RNA 样本/);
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
