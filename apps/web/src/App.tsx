import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { apiFetch, getVisitorSession } from './api-client';
import { RbpEvidenceWorkspace } from './RbpEvidenceWorkspace';
import { AnalysisReportWorkspace, ProjectOverview } from './ProductModules';

const MolstarViewer = lazy(() => import('./MolstarViewer').then((module) => ({ default: module.MolstarViewer })));
const HomeRnaHairpin = lazy(() => import('./HomeHelix').then((module) => ({ default: module.HomeRnaHairpin })));
const NAV_SECTIONS = ['home', 'projects', 'workspace', 'structure', 'rbp-evidence', 'reports'] as const;

type AnalysisKind = 'sequence_stats' | 'vienna_mfe' | 'pwm_scan' | 'snv_analysis';
type TaskKind = AnalysisKind | 'structure_mapping';
type TaskStatus = 'Queued' | 'Running' | 'Retrying' | 'Succeeded' | 'Partial' | 'Failed' | 'Cancelled';
type PWMColumn = Record<'A' | 'C' | 'G' | 'U', number>;
type PWMHit = { start: number; end: number; score_bits: number };
type MotifDifference = {
  start: number;
  end: number;
  motif_id: string;
  strand: string;
  score_bits?: number;
  wt_score_bits?: number;
  mut_score_bits?: number;
  score_delta_bits?: number;
};
type MotifResult = {
  motif_id: string;
  name: string;
  source_metadata?: { type?: string; database?: string; database_version?: string; organism?: string; rbp?: string;
    tf_id?: string; motif_id?: string; assay_type?: string; study?: string; evidence_type?: string;
    matrix_type?: string; base_order?: string[]; sequence_length?: number; sha256?: string;
    imported_at?: string; url?: string; source_url?: string };
  wt_hits: PWMHit[];
  mut_hits: PWMHit[];
  differences: { retained: MotifDifference[]; score_changed: MotifDifference[]; lost: MotifDifference[]; gained: MotifDifference[] };
};
type PWMInput = { pwm?: PWMColumn[]; pwms?: Array<{ motif_id: string; name?: string; matrix: PWMColumn[] }> };
type Analysis = {
  sequence: string;
  length: number;
  counts: Record<string, number>;
  ambiguous_count: number;
  gc_percent_canonical: number | null;
  evidence_type: string;
  method: string;
  dot_bracket?: string;
  mfe_kcal_mol?: number;
  temperature_c?: number;
  version?: string;
  hits?: Array<{ start: number; end: number; score_bits: number }>;
  parameters?: Record<string, unknown>;
  kind?: string;
  snv?: { position: number; ref: string; alt: string; sequence_version_id: string | null };
  wt?: { sequence: string; mfe_kcal_mol: number; dot_bracket: string };
  mut?: { sequence: string; mfe_kcal_mol: number; dot_bracket: string };
  delta_mfe_kcal_mol?: number;
  structure_difference?: { gained_pairs: number[][]; lost_pairs: number[][]; changed_positions: number[] };
  motif_analysis?: {
    executed: boolean;
    reason?: string;
    evidence_type?: string;
    parameters?: { background?: Record<string, number>; threshold_bits?: number; strand_strategy?: string };
    motifs?: MotifResult[];
    differences?: { retained: MotifDifference[]; score_changed: MotifDifference[]; lost: MotifDifference[]; gained: MotifDifference[] };
  };
};
type Project = { project_id: string; name: string; description?: string | null };
type Sample = { sample_id: string; project_id: string; name: string };
type SavedSequence = { sequence_version_id: string; version: number; normalized_sequence: string; normalization: { header?: string } };
type ReferenceMotif = { motif_id: string; motif_name: string; tf_id: string; rbp_name: string; species: string;
  source_database: string; source_version: string; source_url: string; record_url: string; study: string;
  evidence_type: string; matrix_type: string; base_order: string[]; sequence_length: number; sha256: string; imported_at: string };
type AlgorithmProvenance = { name: string; version: string; tool_version: string | null; parameters: Record<string, unknown> };
type Provenance = { sequence_version_id: string | null; algorithm: AlgorithmProvenance | null; source: { name: string; license: string | null } | null };
type TaskRow = {
  task_id: string;
  kind: TaskKind;
  status: TaskStatus;
  attempts: number;
  created_at: string;
  sample_id: string | null;
  sample_name: string | null;
  error_code: string | null;
  error_message?: string | null;
  retry_of_task_id?: string | null;
};

const ANALYSIS_LABEL: Record<TaskKind, string> = {
  sequence_stats: 'RNA 序列统计',
  vienna_mfe: 'ViennaRNA 二级结构',
  pwm_scan: '用户 PWM 扫描',
  structure_mapping: 'RNA—结构映射',
  snv_analysis: 'SNV 影响对照',
};
const STATUS_LABEL: Record<TaskStatus, string> = {
  Queued: '排队中', Running: '计算中', Retrying: '等待重试', Succeeded: '已完成',
  Partial: '部分完成', Failed: '失败', Cancelled: '已取消',
};
const TERMINAL = new Set<TaskStatus>(['Succeeded', 'Partial', 'Failed', 'Cancelled']);

export function parsePwmInput(text: string): PWMInput | undefined {
  if (!text.trim()) return undefined;
  let parsed: unknown;
  try { parsed = JSON.parse(text); }
  catch { throw new Error('PWM 必须是有效的 JSON。'); }

  const validateMatrix = (value: unknown): PWMColumn[] => {
    if (!Array.isArray(value) || value.length === 0) throw new Error('矩阵必须是至少包含一列的数组。');
    return value.map((column, index) => {
      if (!column || typeof column !== 'object' || Array.isArray(column)) throw new Error(`第 ${index + 1} 列必须是 A/C/G/U 概率对象。`);
      const entries = Object.entries(column as Record<string, unknown>);
      if (entries.length !== 4 || !['A', 'C', 'G', 'U'].every((base) => typeof (column as Record<string, unknown>)[base] === 'number')) {
        throw new Error(`第 ${index + 1} 列必须恰好包含 A、C、G、U 四种碱基。`);
      }
      const values = entries.map(([, value]) => value as number);
      if (values.some((value) => !Number.isFinite(value) || value < 0 || value > 1)) {
        throw new Error(`第 ${index + 1} 列概率必须是 [0,1] 范围内的有限数值。`);
      }
      if (Math.abs(values.reduce((sum, value) => sum + value, 0) - 1) > 1e-6) {
        throw new Error(`第 ${index + 1} 列的 A/C/G/U 概率和必须为 1。`);
      }
      return column as PWMColumn;
    });
  };

  if (Array.isArray(parsed) && parsed.length > 0 && parsed.every((item) => item && typeof item === 'object' && !Array.isArray(item) && 'matrix' in item)) {
    const ids = new Set<string>();
    const pwms = parsed.map((item, index) => {
      const spec = item as Record<string, unknown>;
      if (typeof spec.motif_id !== 'string' || !spec.motif_id.trim()) throw new Error(`第 ${index + 1} 个 PWM 必须提供非空 motif_id。`);
      if (ids.has(spec.motif_id)) throw new Error('多 PWM 的 motif_id 必须唯一。');
      ids.add(spec.motif_id);
      if (spec.name !== undefined && (typeof spec.name !== 'string' || !spec.name.trim())) throw new Error(`第 ${index + 1} 个 PWM 的 name 必须是非空字符串。`);
      return { motif_id: spec.motif_id, ...(typeof spec.name === 'string' ? { name: spec.name } : {}), matrix: validateMatrix(spec.matrix) };
    });
    return { pwms };
  }
  return { pwm: validateMatrix(parsed) };
}

export function validatePwmInputForAnalysis(kind: AnalysisKind, text: string): { input?: PWMInput; error: string } {
  const hasText = Boolean(text.trim());
  if (kind === 'pwm_scan' && !hasText) {
    return { error: 'PWM 扫描需要至少一个有效概率矩阵。' };
  }
  if (kind !== 'pwm_scan' && kind !== 'snv_analysis') return { error: '' };
  if (kind === 'snv_analysis' && !hasText) return { error: '' };
  try {
    return { input: parsePwmInput(text), error: '' };
  } catch (cause) {
    return { error: cause instanceof Error ? cause.message : 'PWM 格式无效。' };
  }
}

function isAnalysisKind(value: unknown): value is AnalysisKind {
  return value === 'sequence_stats' || value === 'vienna_mfe' || value === 'pwm_scan' || value === 'snv_analysis';
}

export default function App() {
  const [sequence, setSequence] = useState('');
  const [result, setResult] = useState<Analysis | null>(null);
  const [state, setState] = useState<'idle' | 'loading' | 'error'>('idle');
  const [error, setError] = useState('');
  const [projectName, setProjectName] = useState('RNA 序列基础分析演示');
  const [sampleName, setSampleName] = useState('样本一');
  const [project, setProject] = useState<Project | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [sample, setSample] = useState<Sample | null>(null);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [sequenceRevision, setSequenceRevision] = useState(0);
  const [savedSequences, setSavedSequences] = useState<SavedSequence[]>([]);
  const [savedSequenceId, setSavedSequenceId] = useState('');
  const [snvPosition, setSnvPosition] = useState('');
  const [snvRef, setSnvRef] = useState('');
  const [snvAlt, setSnvAlt] = useState('');
  const [taskId, setTaskId] = useState('');
  const [taskStatus, setTaskStatus] = useState<TaskStatus | ''>('');
  const [pollConnectionError, setPollConnectionError] = useState('');
  const [pollRetryNonce, setPollRetryNonce] = useState(0);
  const [analysisKind, setAnalysisKind] = useState<AnalysisKind>('sequence_stats');
  const [activeKind, setActiveKind] = useState<AnalysisKind>('sequence_stats');
  const [activeSection, setActiveSection] = useState<(typeof NAV_SECTIONS)[number]>('home');
  const navigationTarget = useRef<(typeof NAV_SECTIONS)[number] | null>(null);
  const [pwmText, setPwmText] = useState('');
  const [temperatureC, setTemperatureC] = useState('37');
  const [thresholdBits, setThresholdBits] = useState('0');
  const [pwmBackground, setPwmBackground] = useState({ A: '0.25', C: '0.25', G: '0.25', U: '0.25' });
  const [referenceMotifs, setReferenceMotifs] = useState<ReferenceMotif[]>([]);
  const [referenceMotifId, setReferenceMotifId] = useState('');
  const [provenance, setProvenance] = useState<Provenance | null>(null);
  const [tasks, setTasks] = useState<TaskRow[]>([]);
  const [historyState, setHistoryState] = useState<'loading' | 'ready' | 'error'>('loading');
  const structureSection = useRef<HTMLElement>(null);
  const [loadViewer, setLoadViewer] = useState(false);
  const [mappingTaskId, setMappingTaskId] = useState('');
  const [visitorNotice, setVisitorNotice] = useState('');
  const [visitorExpiry, setVisitorExpiry] = useState('');
  const [visitorStorage, setVisitorStorage] = useState('');
  const [sequenceFileNotice, setSequenceFileNotice] = useState('');

  useEffect(() => {
    let active = true;
    const applySession = (session: Awaited<ReturnType<typeof getVisitorSession>>) => {
      setVisitorExpiry(new Date(session.expires_at).toLocaleDateString('zh-CN'));
      const mib = (bytes: number) => (bytes / (1024 * 1024)).toFixed(1);
      setVisitorStorage(`文件 ${mib(session.storage_used_bytes)} / ${mib(session.storage_limit_bytes)} MB · 单个不超过 ${mib(session.max_file_bytes)} MB`);
      if (session.recreated) setVisitorNotice('浏览器中的访客凭据已失效，已创建新的工作空间；旧设备或已清除的浏览器数据无法自动恢复。');
    };
    void getVisitorSession().then((session) => {
      if (!active) return;
      applySession(session);
    }).catch((cause) => { if (active) setVisitorNotice(cause instanceof Error ? cause.message : '访客工作空间初始化失败。'); });
    const refreshStorage = () => { void getVisitorSession(true).then(applySession).catch(() => undefined); };
    window.addEventListener('riboreg:storage-updated', refreshStorage);
    return () => { active = false; window.removeEventListener('riboreg:storage-updated', refreshStorage); };
  }, []);

  async function exportVisitorData() {
    try {
      const response = await apiFetch('/api/v1/visitor/export');
      if (!response.ok) throw new Error('个人数据导出失败，请稍后重试。');
      const blob = new Blob([JSON.stringify(await response.json(), null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a'); link.href = url; link.download = 'riboreg-workspace-export.json'; link.click();
      URL.revokeObjectURL(url);
    } catch (cause) { setVisitorNotice(cause instanceof Error ? cause.message : '个人数据导出失败。'); }
  }

  useEffect(() => {
    let frame = 0;
    const updateActiveSection = () => {
      frame = 0;
      const sections = NAV_SECTIONS.map((id) => document.getElementById(id)).filter((section): section is HTMLElement => section instanceof HTMLElement);
      if (!sections.length) return;
      const focusLine = document.querySelector('.topbar')!.getBoundingClientRect().height + Math.min(150, window.innerHeight * 0.2);
      const atBottom = window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 3;
      if (navigationTarget.current) {
        const target = document.getElementById(navigationTarget.current);
        const targetBounds = target?.getBoundingClientRect();
        if (targetBounds && ((targetBounds.top <= focusLine && targetBounds.bottom > focusLine) || (atBottom && navigationTarget.current === 'reports'))) {
          const targetId = navigationTarget.current;
          navigationTarget.current = null;
          setActiveSection(targetId);
          return;
        }
        setActiveSection(navigationTarget.current);
        return;
      }
      if (atBottom) {
        setActiveSection(NAV_SECTIONS[NAV_SECTIONS.length - 1]);
        return;
      }
      const current = sections.find((section) => {
        const rect = section.getBoundingClientRect();
        return rect.top <= focusLine && rect.bottom > focusLine;
      });
      if (current) setActiveSection(current.id as (typeof NAV_SECTIONS)[number]);
      else if (window.scrollY < sections[0].offsetTop) setActiveSection(NAV_SECTIONS[0]);
    };
    const scheduleUpdate = () => {
      if (!frame) frame = window.requestAnimationFrame(updateActiveSection);
    };
    scheduleUpdate();
    window.addEventListener('scroll', scheduleUpdate, { passive: true });
    window.addEventListener('resize', scheduleUpdate);
    return () => {
      window.removeEventListener('scroll', scheduleUpdate);
      window.removeEventListener('resize', scheduleUpdate);
      if (frame) window.cancelAnimationFrame(frame);
    };
  }, []);

  useEffect(() => {
    const nav = document.querySelector<HTMLElement>('.topbar nav');
    const activeLink = nav?.querySelector<HTMLElement>('.nav-active');
    if (!nav || !activeLink) return;
    const linkLeft = activeLink.offsetLeft;
    const linkRight = linkLeft + activeLink.offsetWidth;
    if (linkLeft < nav.scrollLeft) nav.scrollTo({ left: linkLeft, behavior: 'smooth' });
    else if (linkRight > nav.scrollLeft + nav.clientWidth) nav.scrollTo({ left: linkRight - nav.clientWidth, behavior: 'smooth' });
  }, [activeSection]);

  const activateNavigationTarget = (section: (typeof NAV_SECTIONS)[number]) => {
    navigationTarget.current = section;
    setActiveSection(section);
  };

  useEffect(() => {
    const element = structureSection.current;
    if (!element || !('IntersectionObserver' in window)) { setLoadViewer(true); return; }
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        setLoadViewer(true);
        observer.disconnect();
      }
    }, { rootMargin: '180px 0px' });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    let active = true;
    apiFetch('/api/v1/reference-motifs')
      .then((response) => response.ok ? response.json() : Promise.reject(new Error('参考 Motif 列表读取失败。')))
      .then((items: ReferenceMotif[]) => { if (active) setReferenceMotifs(items); })
      .catch(() => { if (active) setReferenceMotifs([]); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    apiFetch('/api/v1/projects')
      .then((response) => response.ok ? response.json() : Promise.reject(new Error('项目读取失败。')))
      .then((items: Project[]) => { if (active) { setProjects(items); if (items.length) setProject(items[0]); } })
      .catch(() => undefined);
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!project) return;
    let active = true;
    apiFetch(`/api/v1/projects/${project.project_id}/samples`)
      .then((response) => response.ok ? response.json() : Promise.reject(new Error('样本读取失败。')))
      .then((items: Sample[]) => { if (active) { setSamples(items); if (items.length) setSample((current) => current && items.some((item) => item.sample_id === current.sample_id) ? current : items[0]); } })
      .catch(() => undefined);
    return () => { active = false; };
  }, [project]);

  useEffect(() => {
    if (!sample || analysisKind !== 'snv_analysis') return;
    let active = true;
    apiFetch(`/api/v1/samples/${sample.sample_id}/sequences`)
      .then((response) => response.ok ? response.json() : Promise.reject(new Error('已保存序列读取失败。')))
      .then((items: SavedSequence[]) => {
        if (!active) return;
        setSavedSequences(items);
        setSavedSequenceId((current) => items.some((item) => item.sequence_version_id === current) ? current : '');
      })
      .catch(() => { if (active) setSavedSequences([]); });
    return () => { active = false; };
  }, [sample, analysisKind]);

  useEffect(() => {
    if (!taskId) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    let consecutiveErrors = 0;
    const maxTransientRetries = 4;
    const retryDelay = (attempt: number) => Math.min(1000 * 2 ** (attempt - 1), 8000);
    const poll = async () => {
      try {
        const response = await apiFetch(`/api/v1/tasks/${taskId}`);
        if (!response.ok) {
          if (response.status >= 500 && consecutiveErrors < maxTransientRetries) {
            consecutiveErrors += 1;
            if (active) {
              setPollConnectionError(`连接暂时不稳定，正在重试（${consecutiveErrors}/${maxTransientRetries}）…`);
              timer = setTimeout(poll, retryDelay(consecutiveErrors));
            }
            return;
          }
          if (active) {
            setPollConnectionError(response.status === 401 || response.status === 403
              ? '访客会话已失效或无权读取该任务，请刷新页面后重试。'
              : `暂时无法读取任务状态（HTTP ${response.status}）。`);
            setState('error');
          }
          return;
        }
        const task = await response.json() as {
          status: TaskStatus; kind?: unknown; error_code?: string | null; error_message?: string | null;
          result?: Analysis | null; provenance?: Provenance | null;
        };
        if (!active) return;
        consecutiveErrors = 0;
        setPollConnectionError('');
        setTaskStatus(task.status);
        if (isAnalysisKind(task.kind)) setActiveKind(task.kind);
        if (task.provenance) setProvenance(task.provenance);
        if (task.result) { setResult(task.result); setState('idle'); return; }
        if (TERMINAL.has(task.status)) {
          if (task.status === 'Failed' || task.status === 'Cancelled') {
            setError(task.status === 'Failed'
              ? `任务失败${task.error_code ? `（${task.error_code}）` : ''}${task.error_message ? `：${task.error_message}` : '。'}`
              : '任务已取消。');
            setState('error');
          } else if (task.status === 'Succeeded') {
            setError('任务已完成，但服务未返回结果记录。'); setState('error');
          } else {
            setError('任务已结束，但没有可展示的部分结果。'); setState('error');
          }
          return;
        }
        timer = setTimeout(poll, 900);
      } catch (cause) {
        if (!active) return;
        consecutiveErrors += 1;
        if (consecutiveErrors <= maxTransientRetries) {
          setPollConnectionError(`连接暂时不稳定，正在重试（${consecutiveErrors}/${maxTransientRetries}）…`);
          timer = setTimeout(poll, retryDelay(consecutiveErrors));
          return;
        }
        setPollConnectionError(cause instanceof Error
          ? `暂时无法连接任务状态服务：${cause.message}`
          : '暂时无法连接任务状态服务。');
        setState('error');
      }
    };
    void poll();
    return () => { active = false; clearTimeout(timer); };
  }, [taskId, pollRetryNonce]);

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const response = await apiFetch('/api/v1/tasks');
        if (!response.ok) throw new Error('任务历史暂不可用。');
        const items = await response.json() as TaskRow[];
        if (active) { setTasks(items); setHistoryState('ready'); }
      } catch {
        if (active) setHistoryState('error');
      }
    };
    void refresh();
    const timer = window.setInterval(() => void refresh(), 3000);
    return () => { active = false; window.clearInterval(timer); };
  }, []);

  function clearCurrentAnalysis() {
    setTaskId(''); setTaskStatus(''); setResult(null); setProvenance(null);
    setError(''); setPollConnectionError(''); setState('idle');
  }

  function updateSequence(value: string) {
    setSequence(value);
    clearCurrentAnalysis();
  }

  function readPwmInput(): PWMInput | undefined {
    const validation = validatePwmInputForAnalysis(analysisKind, pwmText);
    if (validation.error) throw new Error(validation.error);
    return validation.input;
  }

  async function openTask(id: string) {
    clearCurrentAnalysis();
    try {
      const response = await apiFetch(`/api/v1/tasks/${id}`);
      if (!response.ok) throw new Error('无法打开该历史任务。');
      const task = await response.json() as {
        status: TaskStatus; kind?: unknown; error_code?: string | null; error_message?: string | null;
        result?: Analysis | null; provenance?: Provenance | null;
      };
      setTaskId(id); setTaskStatus(task.status); setProvenance(task.provenance ?? null);
      if (task.kind === 'structure_mapping') {
        setMappingTaskId(id);
        document.querySelector('#structure')?.scrollIntoView({ behavior: 'smooth' });
        return;
      }
      if (isAnalysisKind(task.kind)) setActiveKind(task.kind);
      if (task.result) { setResult(task.result); setState('idle'); }
      else if (task.status === 'Failed' || task.status === 'Cancelled') {
        setError(task.status === 'Failed'
          ? `任务失败${task.error_code ? `（${task.error_code}）` : ''}${task.error_message ? `：${task.error_message}` : '。'}`
          : '任务已取消。');
        setState('error');
      } else if (task.status === 'Succeeded') {
        setError('任务已完成，但服务未返回结果记录。'); setState('error');
      } else if (task.status === 'Partial') {
        setError('任务已结束，但没有可展示的部分结果。'); setState('error');
      } else setState('loading');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '无法打开该历史任务。'); setState('error');
    }
  }

  async function cancelTask(id: string) {
    const response = await apiFetch(`/api/v1/tasks/${id}/cancel`, { method: 'POST' });
    if (!response.ok) { setError('取消请求未被接受。'); return; }
    const task = await response.json() as { status: TaskStatus };
    if (id === taskId) setTaskStatus(task.status);
  }

  async function retryTask(id: string) {
    const response = await apiFetch(`/api/v1/tasks/${id}/retry`, { method: 'POST' });
    if (!response.ok) { setError('重试请求未被接受。'); return; }
    const task = await response.json() as { task_id: string; status: TaskStatus };
    clearCurrentAnalysis(); setTaskId(task.task_id); setTaskStatus(task.status);
    setActiveKind(analysisKind); setState('loading');
  }

  async function saveAndQueue() {
    clearCurrentAnalysis(); setState('loading'); setTaskStatus('Queued'); setActiveKind(analysisKind);
    try {
      const pwmInput = readPwmInput();
      if (analysisKind === 'snv_analysis') {
        if (!sample || !savedSequenceId) throw new Error('请先选择样本中的一条已保存 RNA 序列版本。');
        const position = Number(snvPosition);
        if (!Number.isInteger(position) || position < 1) throw new Error('突变位置必须是 1-based 正整数。');
        if (position > sequence.length) throw new Error(`位置超过序列长度 ${sequence.length} nt。`);
        if (!/^[ACGU]+$/i.test(sequence)) throw new Error('所选序列包含 ViennaRNA 不接受的模糊碱基或 DNA T。');
        if (!/^[ACGU]$/i.test(snvRef) || !/^[ACGU]$/i.test(snvAlt)) throw new Error('REF 和 ALT 必须是 A、C、G 或 U；T 不会自动转换。');
        if (snvRef.toUpperCase() === snvAlt.toUpperCase()) throw new Error('REF 与 ALT 相同，不构成替换。');
        if (sequence[position - 1] !== snvRef.toUpperCase()) throw new Error(`REF 与序列不匹配：位置 ${position} 实际为 ${sequence[position - 1]}。`);
        const temperature = Number(temperatureC);
        const threshold = Number(thresholdBits);
        if (!temperatureC.trim() || !Number.isFinite(temperature)) throw new Error('预测温度必须是有限数值。');
        if (!thresholdBits.trim() || !Number.isFinite(threshold)) throw new Error('PWM 阈值必须是有限数值。');
        const hasMotifInput = Boolean(referenceMotifId || pwmText.trim());
        const background = Object.fromEntries(Object.entries(pwmBackground).map(([base, value]) => [base, Number(value)])) as Record<'A' | 'C' | 'G' | 'U', number>;
        if (hasMotifInput && (Object.values(background).some((value) => !Number.isFinite(value) || value <= 0)
          || Math.abs(Object.values(background).reduce((sum, value) => sum + value, 0) - 1) > 1e-8)) {
          throw new Error('Motif 背景频率必须为正的有限数值，且 A/C/G/U 总和为 1。');
        }
        const queued = await apiFetch('/api/v1/tasks', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'Idempotency-Key': crypto.randomUUID() },
          body: JSON.stringify({ kind: analysisKind, sequence_version_id: savedSequenceId,
            snv_position: position, snv_ref: snvRef.toUpperCase(), snv_alt: snvAlt.toUpperCase(),
            ...(referenceMotifId ? { reference_motif_id: referenceMotifId } : {}),
            parameters: { temperature_c: temperature, threshold_bits: threshold, ...(hasMotifInput ? { background } : {}) },
            ...pwmInput }),
        });
        const body = await queued.json() as { task_id?: string; status?: TaskStatus; detail?: string };
        if (!queued.ok) throw new Error(body.detail ?? 'SNV 任务提交失败。');
        setTaskId(body.task_id ?? ''); setTaskStatus(body.status ?? 'Queued');
        return;
      }
      let currentProject = project;
      if (!currentProject) {
        const response = await apiFetch('/api/v1/projects', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: projectName }),
        });
        if (!response.ok) throw new Error('创建项目失败。请确认 API 已启动。');
        currentProject = await response.json() as Project;
        setProject(currentProject); setProjects((items) => [...items, currentProject!]);
      }
      let currentSample = sample;
      if (!currentSample || currentSample.project_id !== currentProject.project_id) {
        const response = await apiFetch(`/api/v1/projects/${currentProject.project_id}/samples`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: sampleName }),
        });
        if (!response.ok) throw new Error('创建样本失败。');
        currentSample = await response.json() as Sample; setSample(currentSample); setSamples((items) => [...items, currentSample!]);
      }
      const saved = await apiFetch(`/api/v1/samples/${currentSample.sample_id}/sequences`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ fasta: sequence }),
      });
      if (!saved.ok) {
        const body = await saved.json() as { detail?: string };
        throw new Error(body.detail ?? '保存序列失败。');
      }
      const records = await saved.json() as Array<{ sequence_version_id: string }>;
      if (!records.length) throw new Error('FASTA 中没有可提交的序列记录。');
      setSequenceRevision((revision) => revision + 1);
      const queued = await apiFetch('/api/v1/tasks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Idempotency-Key': crypto.randomUUID() },
        body: JSON.stringify({ kind: analysisKind, sequence_version_id: records[0].sequence_version_id,
          ...(pwmInput ?? {}) }),
      });
      if (!queued.ok) {
        const body = await queued.json() as { detail?: string };
        throw new Error(body.detail ?? '提交任务失败。');
      }
      const task = await queued.json() as { task_id: string; status: TaskStatus };
      setTaskId(task.task_id); setTaskStatus(task.status);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '保存或提交任务失败。'); setState('error');
    }
  }

  async function analyzeImmediately() {
    clearCurrentAnalysis(); setState('loading'); setActiveKind(analysisKind);
    try {
      const pwmInput = readPwmInput();
      const response = await apiFetch('/api/v1/analysis/sequence', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sequence, kind: analysisKind, ...pwmInput }),
      });
      const body = await response.json() as Analysis & { detail?: string };
      if (!response.ok) throw new Error(body.detail ?? '分析请求失败。');
      setResult(body); setState('idle');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '无法连接分析服务。'); setState('error');
    }
  }

  const busy = state === 'loading';
  const { input: pwmInput, error: pwmValidationError } = validatePwmInputForAnalysis(analysisKind, pwmText);
  const temperatureValue = Number(temperatureC);
  const thresholdValue = Number(thresholdBits);
  const numericParametersValid = Boolean(temperatureC.trim() && Number.isFinite(temperatureValue) && thresholdBits.trim() && Number.isFinite(thresholdValue));
  const hasMotifInput = Boolean(referenceMotifId || pwmText.trim());
  const backgroundNumbers = Object.values(pwmBackground).map(Number);
  const backgroundValid = backgroundNumbers.every((value) => Number.isFinite(value) && value > 0)
    && Math.abs(backgroundNumbers.reduce((sum, value) => sum + value, 0) - 1) <= 1e-8;
  const sequenceNucleotideCount = sequence.split(/\r?\n/).filter((line) => !line.trimStart().startsWith('>')).join('').replace(/\s/g, '').length;
  const snvValidationMessage = analysisKind !== 'snv_analysis' ? '' : !savedSequenceId ? '请先选择一条已保存的 RNA 序列版本。'
    : !/^\d+$/.test(snvPosition) || Number(snvPosition) < 1 ? '请输入大于等于 1 的整数位置。'
      : Number(snvPosition) > sequence.length ? `位置超出序列长度（${sequence.length} nt）。`
        : !/^[ACGU]+$/i.test(sequence) ? '所选序列含模糊碱基或 DNA T，ViennaRNA 不支持，已禁止提交。'
          : !/^[ACGU]$/i.test(snvRef) || !/^[ACGU]$/i.test(snvAlt) ? 'REF/ALT 仅接受 A、C、G、U。'
            : sequence[Number(snvPosition) - 1] !== snvRef.toUpperCase() ? `REF 不匹配：该位置实际为 ${sequence[Number(snvPosition) - 1]}。`
              : snvRef.toUpperCase() === snvAlt.toUpperCase() ? 'REF 与 ALT 相同，不构成替换。'
                : '输入有效，可以提交。';
  const snvInputValid = snvValidationMessage.startsWith('输入有效') && numericParametersValid
    && !pwmValidationError && (!hasMotifInput || backgroundValid);
  const resultTitle = activeKind === 'vienna_mfe' ? '二级结构预测'
    : activeKind === 'pwm_scan' ? 'Motif 候选匹配'
      : activeKind === 'snv_analysis' ? 'SNV · WT / Mut 对照' : '序列概览';
  async function openProjectAnalysis(selectedProject: Project, selectedSample: Sample | null) {
    setProjects((current) => current.some((item) => item.project_id === selectedProject.project_id)
      ? current.map((item) => item.project_id === selectedProject.project_id ? selectedProject : item)
      : [...current, selectedProject]);
    setProject(selectedProject);
    try {
      const response = await apiFetch(`/api/v1/projects/${selectedProject.project_id}/samples`);
      if (!response.ok) throw new Error('项目样本读取失败。');
      const nextSamples = await response.json() as Sample[];
      setSamples(nextSamples);
      setSample(selectedSample ? nextSamples.find((item) => item.sample_id === selectedSample.sample_id) ?? null : nextSamples[0] ?? null);
      document.querySelector('#workspace')?.scrollIntoView({ behavior: 'smooth' });
    } catch {
      setSamples([]); setSample(null);
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#home" aria-label="RiboReg 首页"><span className="brand-symbol"><i /><i /><i /></span><span>Ribo<span>Reg</span><small>RNA RESEARCH STUDIO</small></span></a>
        <nav aria-label="主导航">
          <a className={activeSection === 'home' ? 'nav-active' : undefined} href="#home" onClick={() => activateNavigationTarget('home')}>首页</a>
          <a className={activeSection === 'projects' ? 'nav-active' : undefined} href="#projects" onClick={() => activateNavigationTarget('projects')}>项目概览</a>
          <a className={activeSection === 'workspace' ? 'nav-active' : undefined} href="#workspace" onClick={() => activateNavigationTarget('workspace')}>分析工作台</a>
          <a className={activeSection === 'structure' ? 'nav-active' : undefined} href="#structure" onClick={() => activateNavigationTarget('structure')}>结构浏览</a>
          <a className={activeSection === 'rbp-evidence' ? 'nav-active' : undefined} href="#rbp-evidence" onClick={() => activateNavigationTarget('rbp-evidence')}>RBP 实验证据</a>
          <a className={activeSection === 'reports' ? 'nav-active' : undefined} href="#reports" onClick={() => activateNavigationTarget('reports')}>分析报告</a>
        </nav>
        <div className="visitor-tools"><span title={visitorStorage}>访客空间 · 保留至 {visitorExpiry || '加载中'} · {visitorStorage || '正在读取文件额度'}</span><button type="button" className="visitor-export" onClick={() => void exportVisitorData()}><span className="export-label-wide">导出个人数据</span><span className="export-label-short">导出</span></button></div>
      </header>
      {visitorNotice && <div className="visitor-notice" role="status"><span>{visitorNotice}</span><button type="button" onClick={() => setVisitorNotice('')} aria-label="关闭提示">×</button></div>}

      <main>
        <section className="hero scroll-spy-section" id="home">
          <div className="hero-copy">
            <span className="eyebrow"><span className="eyebrow-dot" />RNA · 结构 · 证据</span>
            <h1>让 RNA 的<br /><em>结构与线索</em>彼此照亮。</h1>
            <p className="hero-platform-intro">输入 RNA 序列，查看统计、结构预测、结构映射与公开实验记录。</p>
            <a className="button button-primary" href="#workspace">开始一次分析 <span aria-hidden="true">↗</span></a>
            <p className="hero-footnote">序列、结构与实验记录，放在一处查看。</p>
          </div>
          <div className="hero-art">
            <Suspense fallback={<div className="home-helix-loading" aria-hidden="true" />}><HomeRnaHairpin /></Suspense>
          </div>
        </section>

        <ProjectOverview onOpenAnalysis={(selectedProject, selectedSample) => void openProjectAnalysis(selectedProject, selectedSample)} />

        <section className="workspace-section scroll-spy-section" id="workspace">
          <div className="section-intro"><div><span className="eyebrow">ANALYSIS WORKSPACE</span><h2>从一段序列，开始探索。</h2></div><p>可做序列统计、二级结构预测、PWM 扫描或单碱基对照。</p></div>
          <div className="analysis-grid">
            <section className="sequence-card">
              <div className="card-heading"><div><span className="step-number">01</span><div><span className="eyebrow">输入</span><h3>RNA 序列</h3></div></div><span className="input-format">FASTA / 纯序列</span></div>
              <label className="sr-only" htmlFor="sequence-input">RNA 序列输入</label>
              {analysisKind === 'snv_analysis' && <div className="snv-source-fields">
                <label>项目<select aria-label="选择项目" value={project?.project_id ?? ''} onChange={(event) => { const next = projects.find((item) => item.project_id === event.target.value) ?? null; if (next?.project_id === project?.project_id) return; setProject(next); setSample(null); setSamples([]); setSavedSequenceId(''); setSavedSequences([]); updateSequence(''); }}>
                  <option value="">选择项目</option>{projects.map((item) => <option key={item.project_id} value={item.project_id}>{item.name}</option>)}
                </select></label>
                <label>RNA 样本<select aria-label="选择 RNA 样本" value={sample?.sample_id ?? ''} onChange={(event) => { const next = samples.find((item) => item.sample_id === event.target.value) ?? null; if (next?.sample_id === sample?.sample_id) return; setSample(next); setSavedSequenceId(''); setSavedSequences([]); updateSequence(''); }}>
                  <option value="">选择样本</option>{samples.map((item) => <option key={item.sample_id} value={item.sample_id}>{item.name}</option>)}
                </select></label>
                <label>已保存序列版本<select aria-label="选择已保存序列版本" value={savedSequenceId} onChange={(event) => { const item = savedSequences.find((entry) => entry.sequence_version_id === event.target.value); setSavedSequenceId(event.target.value); updateSequence(item?.normalized_sequence ?? ''); }}>
                  <option value="">选择一个序列版本</option>{savedSequences.map((item) => <option key={item.sequence_version_id} value={item.sequence_version_id}>v{item.version} · {item.normalization?.header || 'FASTA 记录'} · {item.normalized_sequence.length} nt</option>)}
                </select></label>
                {sample && savedSequences.length === 0 && <small>这个样本还没有序列，请先保存一条 FASTA 记录。</small>}
              </div>}
              {analysisKind !== 'snv_analysis' && <label className="sequence-file-control">从 FASTA 文件载入<input type="file" accept=".fa,.fasta,.fna,.txt,text/plain" onChange={(event) => {
                const file = event.currentTarget.files?.[0]; event.currentTarget.value = '';
                if (!file) return;
                if (file.size > 1_000_000) { setSequenceFileNotice('FASTA 文件不能超过 1 MB。'); return; }
                void file.text().then((text) => { updateSequence(text); setSequenceFileNotice(`已载入 ${file.name}，保存或提交分析后会存入当前访客空间。`); })
                  .catch(() => setSequenceFileNotice('文件读取失败，请检查文件后重试。'));
              }} /></label>}
              {sequenceFileNotice && <small className="sequence-file-notice" role="status">{sequenceFileNotice}</small>}
              <textarea id="sequence-input" value={sequence} onChange={(event) => updateSequence(event.target.value)} placeholder={'>sample_name\n输入 A、C、G、U 序列…'} spellCheck={false} readOnly={analysisKind === 'snv_analysis'} aria-label={analysisKind === 'snv_analysis' ? '所选序列版本（只读）' : 'RNA 序列输入'} />
              <div className="input-hint"><span>{analysisKind === 'snv_analysis' ? 'SNV 仅接受 A、C、G、U' : '接受 IUPAC RNA 字符'}</span><span>DNA T 不会自动转为 U</span><span>{sequenceNucleotideCount.toLocaleString()} / 100,000 nt</span></div>
              {sequenceNucleotideCount > 100_000 && <p className="input-error" role="alert">序列超过当前分析上限 100,000 nt，请缩短后再提交。</p>}
              <label className="analysis-choice">分析方式<select aria-label="分析方式" value={analysisKind} onChange={(event) => { setAnalysisKind(event.target.value as AnalysisKind); clearCurrentAnalysis(); }}><option value="sequence_stats">序列组成分析</option><option value="vienna_mfe">ViennaRNA MFE 二级结构</option><option value="pwm_scan">用户 PWM Motif 扫描</option><option value="snv_analysis">SNV · WT / Mut 影响对照</option></select></label>
              {analysisKind === 'snv_analysis' && <>
                <div className="snv-fields"><label>位置（1-based）<input aria-label="SNV 位置" inputMode="numeric" value={snvPosition} onChange={(event) => { setSnvPosition(event.target.value); clearCurrentAnalysis(); }} placeholder="例如 25" /></label><label>REF<input aria-label="REF 碱基" maxLength={1} value={snvRef} onChange={(event) => { setSnvRef(event.target.value.toUpperCase()); clearCurrentAnalysis(); }} placeholder="A" /></label><label>ALT<input aria-label="ALT 碱基" maxLength={1} value={snvAlt} onChange={(event) => { setSnvAlt(event.target.value.toUpperCase()); clearCurrentAnalysis(); }} placeholder="G" /></label></div>
                <div className="snv-parameter-fields">
                  <label>预测温度（°C）<input aria-label="预测温度" inputMode="decimal" type="number" step="any" value={temperatureC} onChange={(event) => { setTemperatureC(event.target.value); clearCurrentAnalysis(); }} /></label>
                  <label>Motif 阈值（bits）<input aria-label="PWM 阈值" inputMode="decimal" type="number" step="any" value={thresholdBits} onChange={(event) => { setThresholdBits(event.target.value); clearCurrentAnalysis(); }} /></label>
                </div>
                <div className="reference-motif-fields">
                  <label>本地参考 Motif<select aria-label="参考 Motif" value={referenceMotifId} onChange={(event) => { setReferenceMotifId(event.target.value); clearCurrentAnalysis(); }}>
                    <option value="">不使用参考 Motif</option>{referenceMotifs.map((motif) => <option key={motif.motif_id} value={motif.motif_id}>{motif.rbp_name} · {motif.motif_id} · {motif.source_database}</option>)}
                  </select></label>
                  {!referenceMotifs.length && <small>公共参考矩阵尚未由管理员配置；你仍可输入自己的 PWM。</small>}
                  {referenceMotifs.length > 0 && <small>参考矩阵已校验并保存在本地数据库；它是序列基序数据，不是 ENCODE 实验 peak。</small>}
                </div>
                <div className="pwm-background-fields" aria-label="PWM 背景频率">
                  <span>扫描背景频率（A/C/G/U，总和为 1）</span>
                  {(['A', 'C', 'G', 'U'] as const).map((base) => <label key={base}>{base}<input aria-label={`背景频率 ${base}`} type="number" inputMode="decimal" step="any" value={pwmBackground[base]} onChange={(event) => { setPwmBackground((current) => ({ ...current, [base]: event.target.value })); clearCurrentAnalysis(); }} /></label>)}
                </div>
                {hasMotifInput && !backgroundValid && <p className="input-error" role="alert">背景频率必须为正的有限数值，且 A/C/G/U 总和为 1。</p>}
                <p className={`snv-validation ${snvInputValid ? 'is-valid' : 'is-invalid'}`} role="status">{snvValidationMessage}</p>
                {(!temperatureC.trim() || !Number.isFinite(temperatureValue)) && <p className="input-error" role="alert">预测温度必须是有限数值。</p>}
                {(!thresholdBits.trim() || !Number.isFinite(thresholdValue)) && <p className="input-error" role="alert">PWM 阈值必须是有限数值。</p>}
              </>}
              {(analysisKind === 'pwm_scan' || analysisKind === 'snv_analysis') && <label className="pwm-entry">{analysisKind === 'snv_analysis' ? '可选：PWM 概率矩阵 JSON' : 'PWM 概率矩阵 JSON'}<textarea aria-label="PWM JSON" value={pwmText} onChange={(event) => { setPwmText(event.target.value); clearCurrentAnalysis(); }} placeholder={'单 PWM：[{"A":0.97,"C":0.01,"G":0.01,"U":0.01}]\n多 PWM：[ {"motif_id":"test-a","matrix":[{"A":1,"C":0,"G":0,"U":0}]} ]'} spellCheck={false} /><small>单矩阵输入列数组；多矩阵输入包含唯一 motif_id 和 matrix 的对象数组。每列 A/C/G/U 概率和为 1。留空仅执行结构分析；PWM 匹配是算法结果，不是实验结合证据。</small></label>}
              {(analysisKind === 'pwm_scan' || analysisKind === 'snv_analysis') && pwmValidationError && <p className="input-error" role="alert">{pwmValidationError}</p>}
              <div className="workflow-fields">
                {analysisKind !== 'snv_analysis' && <>{!project && <label>项目名称<input value={projectName} onChange={(event) => setProjectName(event.target.value)} /></label>}<label>样本名称<input value={sampleName} onChange={(event) => setSampleName(event.target.value)} /></label></>}
              </div>
              <button className="button button-primary analyze-button" aria-label={analysisKind === 'snv_analysis' ? '提交 SNV 分析' : '提交分析任务'} onClick={() => void saveAndQueue()} disabled={!sequence.trim() || sequenceNucleotideCount > 100_000 || (analysisKind === 'pwm_scan' && (!pwmInput || Boolean(pwmValidationError))) || (analysisKind === 'snv_analysis' && (!snvInputValid || !sample || !savedSequenceId || (pwmText.trim() && !pwmInput))) || busy}>{busy && taskId ? <><span className="spinner" />{taskStatus ? STATUS_LABEL[taskStatus] : 'Worker 正在计算'}</> : <>{analysisKind === 'snv_analysis' ? '提交 SNV 持久化分析' : '保存序列并提交分析'} <span aria-hidden="true">→</span></>}</button>
              <p className="multi-fasta-note">{analysisKind === 'snv_analysis' ? '只分析当前选中的序列版本，每次提交一个碱基替换。' : '多条 FASTA 都会保存，本次任务分析第一条记录。即时分析不保存项目记录，且只接受一条序列。'}</p>
              {analysisKind !== 'snv_analysis' && <button className="text-button direct-analysis" onClick={() => void analyzeImmediately()} disabled={!sequence.trim() || sequenceNucleotideCount > 100_000 || (analysisKind === 'pwm_scan' && (!pwmInput || Boolean(pwmValidationError))) || busy}>仅即时分析，不保存项目记录</button>}
              {taskId && <p className="task-status"><span title={taskId}>任务 {taskId.slice(0, 8)}</span> · {taskStatus ? STATUS_LABEL[taskStatus] : '提交中'}</p>}
              <p className="privacy-note"><span>◌</span>序列保存在本机体验环境。</p>
            </section>
            <section className="result-card" aria-live="polite">
              <div className="card-heading"><div><span className="step-number step-blue">02</span><div><span className="eyebrow">计算结果</span><h3>{resultTitle}</h3></div></div>{result && <span className="result-tag">算法计算</span>}</div>
              {busy ? <div className="result-state"><span className="spinner spinner-large" /><p>{taskStatus ? STATUS_LABEL[taskStatus] : '分析请求处理中'}{taskStatus === 'Retrying' ? '，稍后将自动重试…' : '…'}</p>{pollConnectionError && <><p role="status">{pollConnectionError}</p><button className="text-button" onClick={() => { setPollConnectionError(''); setError(''); setState('loading'); setPollRetryNonce((value) => value + 1); }}>重新连接</button></>}</div>
                : state === 'error' ? <div className="result-state error-state"><span className="state-icon">!</span><strong>{taskStatus === 'Failed' ? '分析任务失败' : taskStatus === 'Cancelled' ? '分析任务已取消' : '暂时无法读取分析结果'}</strong><p>{pollConnectionError || error}</p>{taskId && taskStatus && !TERMINAL.has(taskStatus) && <button className="text-button" onClick={() => { setPollConnectionError(''); setError(''); setState('loading'); setPollRetryNonce((value) => value + 1); }}>重新连接任务</button>}{taskStatus === 'Failed' && taskId ? <button className="text-button" onClick={() => void retryTask(taskId)}>重新提交此任务</button> : !taskId && <button className="text-button" onClick={() => void analyzeImmediately()}>即时分析重试</button>}</div>
                  : result ? <div className="result-content">
                    <div className="metric-row"><div><span>序列长度</span><strong>{result.length}<small> nt</small></strong></div><div><span>GC 含量</span><strong>{typeof result.gc_percent_canonical === 'number' ? `${result.gc_percent_canonical.toFixed(1)}%` : '—'}</strong></div><div><span>模糊碱基</span><strong>{result.ambiguous_count}</strong></div></div>
                    {activeKind === 'sequence_stats' && result.counts && <div className="base-composition">{'ACGU'.split('').map((base) => <div key={base}><span>{base}</span><strong>{result.counts[base]}</strong><i style={{ height: `${Math.max(6, result.length ? result.counts[base] / result.length * 74 : 6)}px` }} /></div>)}</div>}
                    {activeKind === 'vienna_mfe' && <div className="calculation-detail"><strong>最小自由能结构 · dot-bracket</strong><code>{result.dot_bracket ?? '无结构结果'}</code><span>{result.mfe_kcal_mol ?? '—'} kcal/mol · {result.version ? `ViennaRNA ${result.version}` : 'ViennaRNA'}</span><span>温度 {result.temperature_c ?? 37} °C</span></div>}
                    {activeKind === 'pwm_scan' && <div className="calculation-detail"><strong>候选匹配：{result.hits?.length ?? 0}</strong>{result.hits?.length ? result.hits.slice(0, 20).map((hit, index) => <span key={index}>区间 [{hit.start}, {hit.end}) · {hit.score_bits.toFixed(2)} bits</span>) : <span>当前阈值下没有匹配。</span>}</div>}
                    {activeKind === 'snv_analysis' && result.wt && result.mut && <div className="snv-result">
                      <div className="snv-summary"><span>SNV · {result.snv?.position} {result.snv?.ref}→{result.snv?.alt}</span><strong>ΔMFE {result.delta_mfe_kcal_mol?.toFixed(2)} kcal/mol</strong><small>ΔMFE = Mut − WT，用于比较两条序列的预测值。</small></div>
                      <div className="snv-pair-grid">{([{label:'WT · 原始序列', data:result.wt},{label:'Mut · 突变序列', data:result.mut}] as const).map(({label,data}) => { const pos = result.snv?.position ?? 1; const left = data.sequence.length > 241 ? Math.max(0, pos - 121) : 0; const right = data.sequence.length > 241 ? Math.min(data.sequence.length, pos + 120) : data.sequence.length; return <section key={label}><h4>{label}</h4><div className="snv-sequence" aria-label={`${label}，显示位置 ${left + 1} 到 ${right}`}>
                        {left > 0 && <span className="sequence-ellipsis">…</span>}{data.sequence.slice(left, right).split('').map((base,offset) => { const index = left + offset; return <span key={index} className={index + 1 === pos ? 'variant-base' : ''} title={`位置 ${index + 1}`}>{base}</span>; })}{right < data.sequence.length && <span className="sequence-ellipsis">…</span>}
                      </div>{data.sequence.length > 241 && <small>为便于查看，仅展开变异附近片段；完整序列保存在任务结果中。</small>}<p>MFE：{data.mfe_kcal_mol.toFixed(2)} kcal/mol</p><code className="snv-dot-bracket">{data.dot_bracket}</code></section>; })}</div>
                      <div className="snv-differences"><div><strong>新增配对 · {result.structure_difference?.gained_pairs.length ?? 0}</strong><span>{result.structure_difference?.gained_pairs.map((pair) => `${pair[0]}–${pair[1]}`).join('、') || '无'}</span></div><div><strong>丢失配对 · {result.structure_difference?.lost_pairs.length ?? 0}</strong><span>{result.structure_difference?.lost_pairs.map((pair) => `${pair[0]}–${pair[1]}`).join('、') || '无'}</span></div><div><strong>配对状态变化位置</strong><span>{result.structure_difference?.changed_positions.join('、') || '无'}</span></div></div>
                      <div className="snv-motif">
                        <h4>Motif 差异 · PWM 算法匹配</h4>
                        {result.motif_analysis?.executed ? <>
                          <div className="motif-overall-summary" aria-label="Motif 总体差异汇总">
                            <span>保留 {result.motif_analysis.differences?.retained.length ?? 0}</span>
                            <span>评分变化 {result.motif_analysis.differences?.score_changed.length ?? 0}</span>
                            <span>丢失 {result.motif_analysis.differences?.lost.length ?? 0}</span>
                            <span>新增 {result.motif_analysis.differences?.gained.length ?? 0}</span>
                          </div>
                          <div className="motif-run-parameters">
                            <span>证据类型：{result.motif_analysis.evidence_type ?? 'algorithmic_result'}</span>
                            <span>方向：{result.motif_analysis.parameters?.strand_strategy ?? 'forward_only'}</span>
                            <span>坐标：0-based half-open</span><span>分数：bits</span>
                            <span>阈值：{result.motif_analysis.parameters?.threshold_bits ?? '—'} bits</span>
                            <span>背景：{result.motif_analysis.parameters?.background ? Object.entries(result.motif_analysis.parameters.background).map(([base, value]) => `${base} ${value}`).join(' · ') : '未返回'}</span>
                          </div>
                          {(result.motif_analysis.motifs ?? []).map((motif) => <section className="motif-detail" key={motif.motif_id}>
                            <header><div><strong>{motif.name}</strong><span>{motif.motif_id}</span></div><span>WT {motif.wt_hits.length} · Mut {motif.mut_hits.length}</span></header>
                            {motif.source_metadata && <div className="motif-source-metadata">
                              {motif.source_metadata.database && <span>数据库：{motif.source_metadata.database}</span>}
                              {motif.source_metadata.database_version && <span>版本：{motif.source_metadata.database_version}</span>}
                              {motif.source_metadata.organism && <span>物种：{motif.source_metadata.organism}</span>}
                              {motif.source_metadata.rbp && <span>RBP：{motif.source_metadata.rbp}</span>}
                              {motif.source_metadata.tf_id && <span>TF ID：{motif.source_metadata.tf_id}</span>}
                              {motif.source_metadata.motif_id && <span>Motif：{motif.source_metadata.motif_id}</span>}
                              {motif.source_metadata.assay_type && <span>实验类型：{motif.source_metadata.assay_type}</span>}
                              {motif.source_metadata.study && <span>文献：{motif.source_metadata.study}</span>}
                              {motif.source_metadata.evidence_type && <span>基序证据类型：{motif.source_metadata.evidence_type}</span>}
                              {motif.source_metadata.matrix_type && <span>矩阵类型：{motif.source_metadata.matrix_type}</span>}
                              {motif.source_metadata.base_order && <span>碱基顺序：{motif.source_metadata.base_order.join('/')}</span>}
                              {motif.source_metadata.sequence_length && <span>长度：{motif.source_metadata.sequence_length} nt</span>}
                              {motif.source_metadata.sha256 && <span>SHA-256：{motif.source_metadata.sha256}</span>}
                              {motif.source_metadata.imported_at && <span>本地导入时间：{motif.source_metadata.imported_at}</span>}
                              {motif.source_metadata.url && <a href={motif.source_metadata.url} target="_blank" rel="noreferrer">来源页面</a>}
                            </div>}
                            <div className="motif-hit-columns">
                              {([{ label: 'WT 命中', hits: motif.wt_hits }, { label: 'Mut 命中', hits: motif.mut_hits }] as const).map(({ label, hits }) => <div key={label}>
                                <h5>{label} · {hits.length}</h5>
                                {hits.length ? <ul>{hits.slice(0, 80).map((hit, index) => <li key={`${hit.start}-${hit.end}-${index}`}>[{hit.start}, {hit.end}) · {hit.score_bits.toFixed(3)} bits</li>)}</ul> : <small>当前阈值下无命中</small>}
                                {hits.length > 80 && <small>仅显示前 80 条；完整命中保存在任务结果中。</small>}
                              </div>)}
                            </div>
                            <div className="motif-difference-groups">
                              {([
                                ['retained', 'Retained'], ['lost', 'Lost'], ['gained', 'Gained'], ['score_changed', 'Score Changed'],
                              ] as const).map(([key, label]) => <div className={`motif-difference motif-${key}`} key={key}>
                                <strong>{label} · {motif.differences[key].length}</strong>
                                {motif.differences[key].length ? <ul>{motif.differences[key].slice(0, 40).map((hit, index) => <li key={`${hit.start}-${hit.end}-${index}`}>[{hit.start}, {hit.end}) · {typeof hit.score_bits === 'number' ? `${hit.score_bits.toFixed(3)} bits` : `WT ${hit.wt_score_bits?.toFixed(3) ?? '—'} → Mut ${hit.mut_score_bits?.toFixed(3) ?? '—'} bits`}{typeof hit.score_delta_bits === 'number' ? ` · Δ ${hit.score_delta_bits > 0 ? '+' : ''}${hit.score_delta_bits.toFixed(3)} bits` : ''}</li>)}</ul> : <small>无</small>}
                              </div>)}
                            </div>
                          </section>)}
                          <small>PWM 扫描为序列匹配；方向：正向。</small>
                        </> : <p>本次未执行 Motif 差异分析</p>}
                      </div>
                    </div>}
                    <div className="provenance"><span className="provenance-mark">↗</span><div><strong>计算方法与来源</strong><span>{result.method} · {result.evidence_type}</span>{provenance?.algorithm && <span>{provenance.algorithm.name} {provenance.algorithm.version}{provenance.algorithm.tool_version ? ` · ${provenance.algorithm.tool_version}` : ''}</span>}{result.parameters && <span>参数：{JSON.stringify(result.parameters)}</span>}{provenance?.source && <span>来源：{provenance.source.name}</span>}</div></div>
                  </div>
                  : <div className="result-state"><div className="empty-glyph"><span>A</span><span>U</span><span>G</span><span>C</span></div><strong>结果会在这里展开</strong><p>提交后可在这里查看结果。即时分析不会保存项目记录。</p></div>}
            </section>
          </div>
          <section className="task-history" aria-label="历史分析任务"><div className="task-history-heading"><span className="eyebrow">TASK HISTORY</span><h3>最近任务</h3></div><div className="task-history-content">{historyState === 'loading' ? <p role="status">正在读取本地任务记录…</p> : historyState === 'error' ? <p role="alert">任务历史读取失败，请检查 API 连接。</p> : tasks.length ? tasks.slice(0, 8).map((task) => <div className="task-row" key={task.task_id}><button className="task-open" onClick={() => void openTask(task.task_id)}><strong title={task.task_id}>{task.task_id.slice(0, 8)}</strong><span>{ANALYSIS_LABEL[task.kind] ?? task.kind} · {task.sample_name ?? '未关联样本'} · {STATUS_LABEL[task.status] ?? task.status} · 尝试 {task.attempts}{task.error_code ? ` · ${task.error_code}` : ''}{task.error_message ? `：${task.error_message}` : ''}{task.retry_of_task_id ? ` · 重试自 ${task.retry_of_task_id.slice(0, 8)}` : ''}</span><time>{new Date(task.created_at).toLocaleString('zh-CN')}</time></button>{['Queued', 'Running', 'Retrying'].includes(task.status) && <button className="text-button" onClick={() => void cancelTask(task.task_id)}>取消</button>}{task.status === 'Failed' && <button className="text-button" onClick={() => void retryTask(task.task_id)}>重试</button>}</div>) : <p>还没有本地分析任务；保存并提交后，任务会关联到项目和样本。</p>}</div></section>
        </section>

        <section className="structure-section scroll-spy-section" id="structure" ref={structureSection}>
          <div className="section-intro"><div><span className="eyebrow">MOLECULAR VIEWER</span><h2>查看 RNA 与三维结构的对应关系。</h2></div><p>选择已保存序列和结构文件，查看 RNA 链匹配结果；近似匹配需确认。</p></div>
          {loadViewer
            ? <Suspense fallback={<div className="viewer-card viewer-stage" role="status">正在加载三维结构浏览器…</div>}><MolstarViewer sampleId={sample?.sample_id} sequenceRevision={sequenceRevision} samples={samples} onSampleChange={(id) => setSample(samples.find((item) => item.sample_id === id) ?? null)} mappingTaskId={mappingTaskId} /></Suspense>
            : <div className="viewer-card viewer-deferred viewer-stage" role="status"><span className="orbit-mark"><i /><i /><i /></span><p>滚动到这里时再加载 Mol*，不影响前面的序列分析。</p></div>}
        </section>

        <RbpEvidenceWorkspace samples={samples} />

        <AnalysisReportWorkspace />

        <footer><a className="brand brand-footer" href="#home"><span className="brand-symbol"><i /><i /><i /></span><span>RiboReg<small>RNA RESEARCH STUDIO</small></span></a><span>RNA 序列、结构与实验数据分析。</span><a href="#home">回到顶部 ↑</a></footer>
      </main>
    </div>
  );
}
