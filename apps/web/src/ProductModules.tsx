import { useEffect, useMemo, useState } from 'react';
import { apiFetch } from './api-client';
import type { FormEvent } from 'react';

type Project = { project_id: string; name: string; description?: string | null; created_at?: string };
type Sample = { sample_id: string; project_id: string; name: string };
type Task = { task_id: string; kind: string; status: string; sample_id: string | null; sample_name: string | null; created_at: string; error_code?: string | null };
type Report = { report_id: string; task_id: string | null; filename: string; created_at: string; content?: string };

function isSyntheticDemo(project: Project) {
  return /合成演示|synthetic_demo_not_experimental/i.test(`${project.name} ${project.description ?? ''}`);
}

const demoProjectCopy = [
  { name: 'RNA 序列基础分析演示', description: '用于展示序列组成统计、长度信息与基础分析流程。' },
  { name: 'SNV 影响对照演示', description: '用于体验 WT / Mut 序列对照、结构变化与 Motif 分析流程。' },
  { name: 'RBP 实验证据检索演示', description: '用于查看公开 eCLIP 记录、证据详情与来源信息。' },
];

function isEmptyPlaceholder(project: Project) {
  return /^我的 RNA 项目$/i.test(project.name.trim()) && !project.description?.trim();
}

const taskKindLabels: Record<string, string> = {
  sequence_stats: 'RNA 序列统计', vienna_mfe: 'ViennaRNA 二级结构', pwm_scan: 'PWM Motif 扫描',
  snv_analysis: 'SNV 影响对照', structure_mapping: 'RNA—结构映射',
};
const taskStatusLabels: Record<string, string> = {
  Queued: '排队中', Running: '计算中', Retrying: '等待重试', Succeeded: '已完成',
  Partial: '部分完成', Failed: '失败', Cancelled: '已取消',
};

async function apiJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(url, init);
  const body = await response.json().catch(() => ({})) as { detail?: string };
  if (!response.ok) throw new Error(body.detail ?? `请求失败（${response.status}）`);
  return body as T;
}

export function ProjectOverview({ onOpenAnalysis }: { onOpenAnalysis: (project: Project, sample: Sample | null) => void }) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedId, setSelectedId] = useState('');
  const [samples, setSamples] = useState<Sample[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [sampleName, setSampleName] = useState('');
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading');
  const [error, setError] = useState('');
  const selected = projects.find((project) => project.project_id === selectedId) ?? null;
  const placeholderProjects = projects.filter(isEmptyPlaceholder);
  const showDemoProjectCopy = placeholderProjects.length >= 3;
  const displayProject = (project: Project) => {
    if (isSyntheticDemo(project) && /人工验收/.test(project.name)) {
      return { ...project, name: '合成数据体验示例', description: '使用示例序列体验分析操作。', demoCopy: true };
    }
    const index = placeholderProjects.findIndex((item) => item.project_id === project.project_id);
    if (showDemoProjectCopy && index >= 0 && index < demoProjectCopy.length) {
      return { ...project, ...demoProjectCopy[index], demoCopy: true };
    }
    return { ...project, demoCopy: false };
  };

  async function loadProjects(preferId?: string) {
    setState('loading');
    try {
      const next = await apiJson<Project[]>('/api/v1/projects');
      setProjects(next);
      setSelectedId(preferId && next.some((item) => item.project_id === preferId) ? preferId : selectedId && next.some((item) => item.project_id === selectedId) ? selectedId : next[0]?.project_id ?? '');
      setState('ready');
      setError('');
      return next;
    } catch (cause) {
      setState('error'); setError(cause instanceof Error ? cause.message : '项目读取失败。');
      return [];
    }
  }

  useEffect(() => { void loadProjects(); }, []);
  useEffect(() => {
    if (!selected) { setSamples([]); setTasks([]); return; }
    let active = true;
    Promise.all([
      apiJson<Sample[]>(`/api/v1/projects/${selected.project_id}/samples`),
      apiJson<Task[]>(`/api/v1/tasks?project_id=${encodeURIComponent(selected.project_id)}`),
    ]).then(([nextSamples, nextTasks]) => {
      if (active) { setSamples(nextSamples); setTasks(nextTasks.slice(0, 8)); }
    }).catch((cause: unknown) => {
      if (active) setError(cause instanceof Error ? cause.message : '项目关联数据读取失败。');
    });
    return () => { active = false; };
  }, [selectedId]);

  async function createProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      const created = await apiJson<Project>('/api/v1/projects', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: name.trim(), description: description.trim() || null }),
      });
      setName(''); setDescription(''); await loadProjects(created.project_id);
    } catch (cause) { setError(cause instanceof Error ? cause.message : '项目创建失败。'); }
  }

  async function createSample(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !sampleName.trim()) return;
    try {
      const created = await apiJson<Sample>(`/api/v1/projects/${selected.project_id}/samples`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: sampleName.trim() }),
      });
      setSamples((items) => [...items, created]); setSampleName(''); setError('');
    } catch (cause) { setError(cause instanceof Error ? cause.message : '样本创建失败。'); }
  }

  return <section className="product-section scroll-spy-section" id="projects" aria-labelledby="projects-title">
    <div className="section-intro"><div><span className="eyebrow">PROJECT OVERVIEW</span><h2 id="projects-title">项目概览</h2></div><p>查看项目、样本和最近任务，也可以直接进入分析。</p></div>
    <div className="product-grid">
      <section className="product-card project-list-card"><div className="product-heading"><div><span className="eyebrow">本地项目</span><h3>项目列表</h3></div><span>{projects.length} 个</span></div>
        {state === 'loading' && <p role="status">正在读取项目…</p>}
        {state === 'error' && <p role="alert">项目读取失败：{error}</p>}
        {state === 'ready' && projects.length === 0 && <p className="product-empty">还没有项目。创建项目后即可保存 RNA 样本和分析记录。</p>}
        <div className="project-options">{projects.map((item) => { const display = displayProject(item); const demo = isSyntheticDemo(item) || display.demoCopy; return <button key={item.project_id} className={item.project_id === selectedId ? 'project-option selected' : 'project-option'} onClick={() => setSelectedId(item.project_id)}><span className="project-option-heading"><strong>{display.name}</strong>{demo && <span className="demo-badge">{display.demoCopy ? '体验示例' : '合成演示'}</span>}</span><small>{display.demoCopy ? display.description : demo ? '使用示例数据体验分析操作。' : item.description || '用于整理样本与分析记录。'}</small></button>; })}</div>
        <form className="project-create-form" onSubmit={(event) => void createProject(event)}><h4>创建项目</h4><label>项目名称<input required maxLength={200} value={name} onChange={(event) => setName(event.target.value)} placeholder="例如：RNA 调控探索" /></label><label>项目说明（可选）<textarea maxLength={4000} value={description} onChange={(event) => setDescription(event.target.value)} rows={2} /></label><button className="button button-primary" disabled={!name.trim()}>创建项目</button></form>
      </section>
      <section className="product-card project-detail-card" aria-live="polite">
        {selected ? (() => { const display = displayProject(selected); const demo = isSyntheticDemo(selected) || display.demoCopy; return <><div className="product-heading"><div><span className="eyebrow">PROJECT DETAIL</span><h3>{display.name}</h3></div><span>{demo && <span className="demo-badge">{display.demoCopy ? '体验示例' : '合成演示'}</span>} {samples.length} 个样本</span></div>
          {demo && <p className="demo-project-note">{display.demoCopy ? display.description : '使用示例数据体验分析操作。'}</p>}
          <p className="project-description">{demo ? '' : selected.description || '用于整理样本与分析记录。'}{selected.created_at ? ` · 创建于 ${new Date(selected.created_at).toLocaleDateString('zh-CN')}` : ''}</p>
          <div className="project-subsection"><h4>关联样本</h4>{samples.length ? <ul className="sample-list">{samples.map((sample) => <li key={sample.sample_id}><span><strong>{sample.name}</strong><small title={sample.sample_id}>{sample.sample_id.slice(0, 8)}</small></span><button className="button button-soft" onClick={() => onOpenAnalysis(selected, sample)}>进入分析 <span aria-hidden="true">↗</span></button></li>)}</ul> : <p className="product-empty">暂无样本。创建样本后可保存 RNA 序列并开始分析。</p>}
            <form className="sample-create-form" onSubmit={(event) => void createSample(event)}><label>新建 RNA 样本<input value={sampleName} maxLength={200} onChange={(event) => setSampleName(event.target.value)} placeholder="例如：K562 RNA" required /></label><button className="button button-soft" disabled={!sampleName.trim()}>添加样本</button></form>
          </div>
          <div className="project-subsection project-tasks-section"><h4>最近分析任务</h4>{tasks.length ? <div className="project-task-scroll" role="region" aria-label="最近分析任务列表" tabIndex={0}><ul className="project-task-list">{tasks.map((task) => <li key={task.task_id}><span><strong>{taskKindLabels[task.kind] ?? task.kind}</strong><small>{task.sample_name || '未关联样本'} · {new Date(task.created_at).toLocaleString('zh-CN')}</small></span><span className={`task-pill task-${task.status.toLowerCase()}`}>{taskStatusLabels[task.status] ?? task.status}</span></li>)}</ul></div> : <p className="product-empty">该项目还没有分析任务。</p>}</div>
          <a className="button button-primary project-workflow-link" href="#workspace" onClick={() => onOpenAnalysis(selected, samples[0] ?? null)}>打开项目分析工作台 <span aria-hidden="true">↗</span></a>
        </>; })() : <div className="product-empty">{state === 'ready' ? '选择或创建一个项目以查看详情。' : '项目详情将在加载后显示。'}</div>}
      </section>
    </div>
    {error && state !== 'error' && <p className="product-inline-error" role="alert">{error}</p>}
  </section>;
}

function escapeHtml(value: string) {
  return value.replace(/[&<>"']/g, (character) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[character] ?? character);
}

export function markdownToPrintableHtml(content: string, title: string) {
  const output: string[] = [];
  const code: string[] = [];
  const inline = (value: string) => escapeHtml(value).replace(/`([^`]+)`/g, '<code>$1</code>');
  let inCode = false;
  let inList = false;
  const closeList = () => { if (inList) { output.push('</ul>'); inList = false; } };
  for (const line of content.split(/\r?\n/)) {
    if (line.trimStart().startsWith('```')) {
      closeList();
      if (inCode) { output.push(`<pre><code>${escapeHtml(code.join('\n'))}</code></pre>`); code.length = 0; }
      inCode = !inCode;
      continue;
    }
    if (inCode) { code.push(line); continue; }
    const heading = /^(#{1,3})\s+(.*)$/.exec(line);
    const item = /^-\s+(.*)$/.exec(line);
    if (heading) {
      closeList(); const level = heading[1].length;
      output.push(`<h${level}>${inline(heading[2])}</h${level}>`);
    } else if (item) {
      if (!inList) { output.push('<ul>'); inList = true; }
      output.push(`<li>${inline(item[1])}</li>`);
    } else if (line.trim()) {
      closeList(); output.push(`<p>${inline(line)}</p>`);
    } else closeList();
  }
  if (inCode) output.push(`<pre><code>${escapeHtml(code.join('\n'))}</code></pre>`);
  closeList();
  return `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>${escapeHtml(title)}</title><style>body{max-width:900px;margin:48px auto;padding:0 28px;color:#302d42;background:#fffdfb;font:15px/1.85 system-ui,"Microsoft YaHei",sans-serif}h1{color:#6756a9;border-bottom:1px solid #e9e4f2;padding-bottom:12px}h2{margin-top:30px;color:#61568d;font-size:19px}h3{color:#6e6884;font-size:16px}p{margin:9px 0}li{padding:2px 0}code{padding:1px 4px;border-radius:4px;background:#f2eff9;color:#645c85;font:0.9em ui-monospace,Consolas,monospace}pre{white-space:pre-wrap;overflow-wrap:anywhere;padding:14px;border-radius:8px;background:#f7f6fb;color:#514b68;font:12px/1.7 ui-monospace,Consolas,monospace}@media print{body{margin:0;max-width:none;color:#111}h1,h2,h3{break-after:avoid}pre,ul{break-inside:avoid}pre{font-size:10pt}}</style><body><main>${output.join('\n')}</main></body></html>`;
}

function downloadReport(content: string, filename: string, html: boolean) {
  const data = html
    ? markdownToPrintableHtml(content, filename.replace(/\.html$/i, ''))
    : content;
  const blob = new Blob([data], { type: html ? 'text/html;charset=utf-8' : 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = filename; anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function AnalysisReportWorkspace() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [reports, setReports] = useState<Report[]>([]);
  const [selectedTaskId, setSelectedTaskId] = useState('');
  const [content, setContent] = useState('');
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);
  const availableTasks = useMemo(() => tasks.filter((task) => task.status === 'Succeeded' || task.status === 'Partial'), [tasks]);

  async function refresh() {
    setState('loading');
    try {
      const [taskItems, reportItems] = await Promise.all([apiJson<Task[]>('/api/v1/tasks'), apiJson<Report[]>('/api/v1/reports')]);
      setTasks(taskItems); setReports(reportItems); setState('ready'); setError('');
    } catch (cause) { setState('error'); setError(cause instanceof Error ? cause.message : '报告数据读取失败。'); }
  }
  useEffect(() => { void refresh(); }, []);

  async function preview(taskId: string) {
    setSelectedTaskId(taskId); setContent(''); setError('');
    if (!taskId) return;
    try {
      const result = await apiJson<{ content: string }>(`/api/v1/reports/preview?task_id=${encodeURIComponent(taskId)}`);
      setContent(result.content);
    } catch (cause) { setError(cause instanceof Error ? cause.message : '报告预览失败。'); }
  }

  async function save() {
    if (!selectedTaskId) return;
    setSaving(true); setError('');
    try {
      const report = await apiJson<Report>('/api/v1/reports', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ task_id: selectedTaskId }) });
      setContent(report.content ?? content); await refresh();
    } catch (cause) { setError(cause instanceof Error ? cause.message : '报告保存失败。'); }
    finally { setSaving(false); }
  }

  async function openReport(reportId: string) {
    setError('');
    try {
      const report = await apiJson<Report>(`/api/v1/reports/${reportId}`);
      setSelectedTaskId(report.task_id ?? ''); setContent(report.content ?? '');
    } catch (cause) { setError(cause instanceof Error ? cause.message : '历史报告打开失败。'); }
  }

  return <section className="product-section report-section scroll-spy-section" id="reports" aria-labelledby="reports-title">
    <div className="section-intro"><div><span className="eyebrow">ANALYSIS REPORTS</span><h2 id="reports-title">分析报告</h2></div><div className="report-intro-actions"><p>按已完成任务生成报告，查看方法、参数、来源和结果。</p><button className="text-button" onClick={() => void refresh()}>刷新列表 ↻</button></div></div>
    <div className="report-workspace">
      <section className="product-card report-controls"><div className="product-heading"><div><span className="eyebrow">REPORT BUILDER</span><h3>选择报告对象</h3></div></div>
        <label>已完成分析任务<select value={selectedTaskId} onChange={(event) => void preview(event.target.value)}><option value="">选择一个有结果的任务</option>{availableTasks.map((task) => <option key={task.task_id} value={task.task_id}>{taskKindLabels[task.kind] ?? task.kind} · {task.sample_name || '未关联样本'} · {taskStatusLabels[task.status]} · {task.task_id.slice(0, 8)}</option>)}</select></label>
        {state === 'loading' && <p role="status">正在读取任务与报告…</p>}{state === 'error' && <p role="alert">{error}</p>}
        {state === 'ready' && availableTasks.length === 0 && <p className="product-empty">没有可生成报告的已完成任务。失败、运行中或无持久化结果的任务不会生成报告。</p>}
        <div className="report-actions"><button className="button button-primary" onClick={() => void save()} disabled={!content || saving}>{saving ? '正在保存…' : '保存报告'}</button><button className="button button-soft" onClick={() => downloadReport(content, 'RiboReg-analysis-report.md', false)} disabled={!content}>下载 Markdown</button><button className="button button-soft" onClick={() => downloadReport(content, 'RiboReg-analysis-report.html', true)} disabled={!content}>导出打印版 HTML</button></div>
        {error && state !== 'error' && <p className="product-inline-error" role="alert">{error}</p>}
        <div className="report-history"><h4>已保存报告</h4>{reports.length ? <ul>{reports.map((report) => <li key={report.report_id}><button onClick={() => void openReport(report.report_id)}><strong>{report.filename}</strong><small>{new Date(report.created_at).toLocaleString('zh-CN')} · SHA-256 {report.report_id.slice(0, 8)}</small></button></li>)}</ul> : <p className="product-empty">尚无保存的分析报告。</p>}</div>
      </section>
      <section className="product-card report-preview" aria-live="polite"><div className="product-heading"><div><span className="eyebrow">PREVIEW</span><h3>报告预览</h3></div>{content && <span className="task-pill task-succeeded">已生成</span>}</div>{content ? <iframe className="report-preview-frame" title="分析报告排版预览" sandbox="" srcDoc={markdownToPrintableHtml(content, 'RiboReg 分析报告')} /> : <div className="product-empty">选择一项已完成的分析，即可预览报告。</div>}</section>
    </div>
  </section>;
}
