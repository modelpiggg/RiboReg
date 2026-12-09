import { useEffect, useRef, useState } from 'react';
import { apiFetch } from './api-client';
import type { PluginUIContext } from 'molstar/lib/mol-plugin-ui/context';
import type { SchemaItem } from 'molstar/lib/mol-model/structure/structure/element/schema';

type SampleOption = { sample_id: string; name: string };
type Props = { sampleId?: string; sequenceRevision?: number; samples?: SampleOption[]; onSampleChange?: (sampleId: string) => void; mappingTaskId?: string };
type Representation = 'cartoon' | 'ball-and-stick' | 'spacefill';
type ColorMode = 'rna-base' | 'element-symbol' | 'chain-id';
type Sequence = { sequence_version_id: string; version: number; normalized_sequence: string; created_at: string };
type Asset = { structure_asset_id: string; artifact_id: string; filename: string; format: 'pdb' | 'mmcif'; sha256: string; source_name: string | null; accession: string | null; claimed_accession?: string | null; source_verified?: boolean };
type MappingRow = { query_position_1based: number; polymer_position_1based: number; observed: boolean; monomer_id: string; base: string; non_standard: boolean; label_asym_id: string | null; auth_asym_id: string | null; label_seq_id: number | null; auth_seq_id: string | null; insertion_code: string | null };
type Candidate = { candidate_key: string; match_type: 'exact' | 'exact_fragment' | 'approximate'; requires_confirmation: boolean; auth_asym_id: string; label_asym_id: string | null; sequence_identity: number; query_coverage: number; target_coverage: number; alignment_length: number; mismatch_positions: Array<{ query_position_1based?: number; query_position_0based: number }>; gap_positions: unknown[]; mapping: MappingRow[]; unobserved_query_positions: number[] };
type MapResult = { status: string; candidates: Candidate[]; automatic_selection_candidate_key: string | null; chains: Array<{ auth_asym_id: string; label_asym_id: string | null; polymer_sequence: string; observed_residue_count: number; polymer_length: number }>; structure_source?: { name?: string; accession?: string; claimed_accession?: string; source_verified?: boolean; artifact_sha256?: string }; method?: string; parser?: string; aligner?: string };
type Task = { status: string; result?: MapResult | null; error_code?: string | null; mapping_selection?: { candidate_key: string; confirmed_by_user: boolean } };

const REPRESENTATION_LABEL: Record<Representation, string> = { cartoon: 'Cartoon', 'ball-and-stick': 'Ball & Stick', spacefill: 'Spacefill' };
const COLOR_LABEL: Record<ColorMode, string> = { 'rna-base': '按碱基', 'element-symbol': '按元素', 'chain-id': '按链' };

const RNA_BASE_COLORS: Record<string, number> = {
  A: 0xc982a6, RA: 0xc982a6, ADE: 0xc982a6, DA: 0xc982a6,
  U: 0xd98282, URA: 0xd98282, DU: 0xd98282, T: 0xd98282, DT: 0xd98282,
  G: 0x7899bc, GUA: 0x7899bc, DG: 0x7899bc,
  C: 0x9785c8, CYT: 0x9785c8, DC: 0x9785c8,
};

// Use Mol*'s built-in residue-name theme so the base palette is applied by its
// standard rendering path for both the initial preset and later representation changes.
const RNA_RESIDUE_THEME_PARAMS = {
  saturation: 0,
  lightness: 0,
  colors: {
    name: 'custom',
    params: {
      A: RNA_BASE_COLORS.A,
      RA: RNA_BASE_COLORS.RA,
      ADE: RNA_BASE_COLORS.ADE,
      G: RNA_BASE_COLORS.G,
      GUA: RNA_BASE_COLORS.GUA,
      C: RNA_BASE_COLORS.C,
      CYT: RNA_BASE_COLORS.CYT,
      U: RNA_BASE_COLORS.U,
      URA: RNA_BASE_COLORS.URA,
      T: RNA_BASE_COLORS.T,
      DA: RNA_BASE_COLORS.DA,
      DG: RNA_BASE_COLORS.DG,
      DC: RNA_BASE_COLORS.DC,
      DT: RNA_BASE_COLORS.DT,
      DU: RNA_BASE_COLORS.DU,
    },
  },
} as never;

function colorTheme(mode: ColorMode) {
  return mode === 'rna-base' ? 'residue-name' : mode;
}

async function applyStructureRepresentation(plugin: PluginUIContext, representation: Representation, colorMode: ColorMode) {
  const current = plugin.managers.structure.hierarchy.current.structures[0];
  if (!current) throw new Error('当前没有可显示的结构。');
  const color = colorTheme(colorMode);
  const manager = plugin.managers.structure.component;
  await manager.removeRepresentations(current.components);
  const refreshed = plugin.managers.structure.hierarchy.current.structures[0];
  if (!refreshed) throw new Error('结构状态已更新，请重试。');
  await manager.addRepresentation(refreshed.components, representation);
  const withRepresentations = plugin.managers.structure.hierarchy.current.structures[0];
  if (withRepresentations) {
    await manager.updateRepresentationsTheme(withRepresentations.components, {
      color: color as never,
      colorParams: colorMode === 'rna-base' ? RNA_RESIDUE_THEME_PARAMS : {} as never,
    });
  }
}

export function MolstarViewer({ sampleId, sequenceRevision = 0, samples = [], onSampleChange, mappingTaskId }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const viewerFrame = useRef<HTMLDivElement>(null);
  const pluginRef = useRef<PluginUIContext | null>(null);
  const chainComponentRef = useRef<string | null>(null);
  const mappingRef = useRef<MapResult | null>(null);
  const [message, setMessage] = useState('选择本地 PDB 或 mmCIF 文件以浏览真实结构。');
  const [busy, setBusy] = useState(false);
  const [ready, setReady] = useState(false);
  const [source, setSource] = useState('');
  const [chainIds, setChainIds] = useState<string[]>([]);
  const [selectedChain, setSelectedChain] = useState('');
  const [representation, setRepresentation] = useState<Representation>('cartoon');
  const [colorMode, setColorMode] = useState<ColorMode>('rna-base');
  const [selectedResidue, setSelectedResidue] = useState<{ chain: string; authSeq: string; labelSeq: number | null; insertion: string | null; compId: string; queryPosition: number | null } | null>(null);
  const [demoLoaded, setDemoLoaded] = useState(false);
  const [sequences, setSequences] = useState<Sequence[]>([]);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [sampleDataState, setSampleDataState] = useState<'no-sample' | 'loading' | 'ready' | 'error'>('no-sample');
  const [sampleDataError, setSampleDataError] = useState('');
  const [sequenceId, setSequenceId] = useState('');
  const [assetId, setAssetId] = useState('');
  const [loadedAssetId, setLoadedAssetId] = useState('');
  const loadingAssetId = useRef('');
  const [mapping, setMapping] = useState<MapResult | null>(null);
  const [taskId, setTaskId] = useState('');
  const [selectedCandidate, setSelectedCandidate] = useState('');
  const [selectedPositions, setSelectedPositions] = useState<number[]>([]);
  const [confirmed, setConfirmed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let instance: PluginUIContext | null = null;
    void (async () => {
      try {
        const [{ createPluginUI }, { renderReact18 }, { DefaultPluginUISpec }] = await Promise.all([
          import('molstar/lib/mol-plugin-ui'), import('molstar/lib/mol-plugin-ui/react18'), import('molstar/lib/mol-plugin-ui/spec'),
        ]);
        if (!host.current || cancelled) return;
        instance = await createPluginUI({ target: host.current, render: renderReact18, spec: DefaultPluginUISpec() });
        if (cancelled) { instance.dispose(); return; }
        pluginRef.current = instance;
        const { Color } = await import('molstar/lib/mol-util/color');
        instance.canvas3d?.setProps({ renderer: { backgroundColor: Color(0xfaf9fd), highlightColor: Color(0xe7a9b6), selectColor: Color(0x8979ca), ambientIntensity: 0.65 } });
        setReady(true);
        instance.behaviors.interaction.click.subscribe((event) => {
          const loci = event.current.loci as { kind?: string; structure?: unknown };
          if (loci?.kind !== 'element-loci') return;
          void import('molstar/lib/mol-model/structure').then(async ({ StructureElement, StructureProperties }) => {
            const location = StructureElement.Loci.getFirstLocation(loci as never);
            if (!location) return;
            const label = StructureProperties.chain.label_asym_id(location);
            const labelSeq = StructureProperties.residue.label_seq_id(location);
            const auth = StructureProperties.chain.auth_asym_id(location);
            const authSeq = StructureProperties.residue.auth_seq_id(location);
            const insertion = StructureProperties.residue.pdbx_PDB_ins_code(location)?.trim() || null;
            const row = mappingRef.current?.candidates.find((candidate) => candidate.mapping.some((m) =>
              (m.label_asym_id && m.label_asym_id === label && m.label_seq_id === labelSeq) ||
              (m.auth_asym_id === auth && m.auth_seq_id === String(authSeq) && (m.insertion_code || null) === insertion))
            )?.mapping.find((m) =>
              (m.label_asym_id && m.label_asym_id === label && m.label_seq_id === labelSeq) ||
              (m.auth_asym_id === auth && m.auth_seq_id === String(authSeq) && (m.insertion_code || null) === insertion));
            const compId = StructureProperties.residue.label_comp_id(location)?.trim().toUpperCase() ?? '未知';
            setSelectedResidue({ chain: auth || label || '?', authSeq: String(authSeq), labelSeq: labelSeq ?? null, insertion, compId, queryPosition: row?.query_position_1based ?? null });
            if (row) setSelectedPositions([row.query_position_1based]);
          }).catch(() => undefined);
        });
        setBusy(true);
        setMessage('正在加载内置 RNA 发卡示例…');
        try {
          const response = await fetch(`${import.meta.env.BASE_URL}demo/rna-hairpin-demo.pdb`);
          if (!response.ok) throw new Error('内置示例文件不可用。');
          await loadContent(await response.text(), 'Demo RNA Hairpin', 'pdb', true);
        } catch (error) {
          setMessage(`内置示例结构加载失败：${error instanceof Error ? error.message : '请尝试选择本地结构文件。'}`);
        } finally { setBusy(false); }
        if (import.meta.env.DEV && new URLSearchParams(window.location.search).has('e2e')) {
          const state = window as Window & { __riboregMolstarPick?: (schema: SchemaItem) => Promise<void> };
          state.__riboregMolstarPick = async (schema) => {
            const structure = pluginRef.current?.managers.structure.hierarchy.current.structures[0]?.cell.obj?.data;
            const plugin = pluginRef.current;
            if (!structure || !plugin) throw new Error('Mol* structure is not loaded.');
            const { StructureElement } = await import('molstar/lib/mol-model/structure');
            const loci = StructureElement.Loci.fromSchema(structure, schema);
            plugin.behaviors.interaction.click.next({ current: { loci }, button: 0, modifiers: { shift: false, alt: false, control: false, meta: false } } as never);
          };
        }
      } catch (error) { setMessage(`三维浏览器初始化失败：${error instanceof Error ? error.message : '未知错误'}`); }
    })();
    return () => {
      cancelled = true;
      pluginRef.current?.dispose();
      if (import.meta.env.DEV && new URLSearchParams(window.location.search).has('e2e')) {
        const state = window as Window & { __riboregDisposeCount?: number };
        state.__riboregDisposeCount = (state.__riboregDisposeCount ?? 0) + 1;
      }
      pluginRef.current = null; instance = null;
      if (import.meta.env.DEV && new URLSearchParams(window.location.search).has('e2e')) {
        delete (window as Window & { __riboregMolstarPick?: unknown }).__riboregMolstarPick;
      }
    };
  }, []);

  useEffect(() => {
    if (!sampleId) {
      setSequences([]); setAssets([]); setSequenceId(''); setAssetId('');
      setSampleDataError(''); setSampleDataState('no-sample');
      return;
    }
    let active = true;
    setSampleDataState('loading'); setSampleDataError('');
    const readList = async <T,>(path: string, label: string): Promise<T[]> => {
      const response = await apiFetch(path);
      if (!response.ok) throw new Error(`${label}读取失败（HTTP ${response.status}）。`);
      return await response.json() as T[];
    };
    void Promise.all([
      readList<Sequence>(`/api/v1/samples/${sampleId}/sequences`, 'RNA 序列'),
      readList<Asset>(`/api/v1/samples/${sampleId}/structures`, '结构文件'),
    ]).then(([seq, structures]) => {
      if (!active) return;
      setSequences(seq); setSequenceId((previous) => seq.some((item) => item.sequence_version_id === previous) ? previous : seq[0]?.sequence_version_id ?? '');
      setAssets(structures); setAssetId((previous) => structures.some((item) => item.structure_asset_id === previous) ? previous : structures[0]?.structure_asset_id ?? '');
      setSampleDataState('ready');
    }).catch((error) => {
      if (!active) return;
      setSequences([]); setAssets([]); setSequenceId(''); setAssetId('');
      setSampleDataError(error instanceof Error ? error.message : '已保存序列和结构列表读取失败。');
      setSampleDataState('error');
    });
    return () => { active = false; };
  }, [sampleId, sequenceRevision]);

  useEffect(() => {
    if (!ready || !sampleId || sampleDataState !== 'ready' || !assetId || assetId === loadedAssetId || loadingAssetId.current === assetId) return;
    loadingAssetId.current = assetId;
    void selectSavedAsset(assetId).finally(() => {
      if (loadingAssetId.current === assetId) loadingAssetId.current = '';
    });
  }, [ready, sampleId, sampleDataState, assetId, loadedAssetId, assets]);

  useEffect(() => {
    if (!mappingTaskId || !assets.length) return;
    let active = true;
    void apiFetch(`/api/v1/tasks/${mappingTaskId}`).then((response) => response.ok ? response.json() as Promise<Task & { result?: MapResult }> : Promise.reject(new Error('无法读取历史映射任务。')))
      .then(async (task) => {
        if (!active || !task.result) return;
        mappingRef.current = task.result; setMapping(task.result); setTaskId(mappingTaskId);
        setSelectedCandidate(task.mapping_selection?.candidate_key ?? task.result.automatic_selection_candidate_key ?? '');
        const source = task.result.structure_source?.name;
        if (source) setSource(source);
        const assetIdFromResult = (task.result as MapResult & { structure_asset_id?: string }).structure_asset_id;
        const asset = assets.find((item) => item.structure_asset_id === assetIdFromResult);
        if (asset && assetId !== asset.structure_asset_id) await selectSavedAsset(asset.structure_asset_id);
        if (active && task.mapping_selection?.candidate_key) {
          const candidate = task.result.candidates.find((item) => item.candidate_key === task.mapping_selection?.candidate_key);
          if (candidate) { setSelectedPositions(candidate.mapping.map((row) => row.query_position_1based)); await highlight(candidate.mapping); }
        }
      }).catch((error) => { if (active) setMessage(error instanceof Error ? error.message : '历史映射读取失败。'); });
    return () => { active = false; };
  }, [mappingTaskId, assets]);

  async function loadContent(content: string, filename: string, format: 'pdb' | 'mmcif', isDemo = false) {
    const plugin = pluginRef.current;
    if (!plugin) return;
    setMessage(`正在解析 ${filename}…`);
    await plugin.clear();
    const data = await plugin.builders.data.rawData({ data: content, label: filename });
    setMessage('结构文件已读取，正在生成三维表示…');
    const trajectory = await plugin.builders.structure.parseTrajectory(data, format);
    await plugin.builders.structure.hierarchy.applyPreset(trajectory, 'default');
    const initial = plugin.managers.structure.hierarchy.current.structures[0];
    if (initial?.components.length) {
      await plugin.managers.structure.component.updateRepresentationsTheme(initial.components, {
        color: 'residue-name' as never,
        colorParams: RNA_RESIDUE_THEME_PARAMS,
      });
    }
    if (isDemo) {
      // Mol* may apply the preset before the viewer has its final layout size.
      // Reset once after the local demo has been attached so it opens fully framed.
      await new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
      plugin.canvas3d?.requestCameraReset({ durationMs: 0 });
    }
    const current = plugin.managers.structure.hierarchy.current.structures[0];
    const structure = current?.cell.obj?.data;
    const ids = new Set<string>();
    if (structure) for (const unit of structure.units) {
      if (!('chainIndex' in unit) || unit.elements.length === 0) continue;
      const authAsymId = unit.model.atomicHierarchy.chains.auth_asym_id;
      // A structure unit can contain atoms from more than one chain after
      // symmetry/assembly expansion. Collect IDs from its actual atom indices
      // instead of assuming the first element represents the whole unit.
      for (let elementIndex = 0; elementIndex < unit.elements.length; elementIndex += 1) {
        const element = unit.elements[elementIndex];
        const chainIndex = unit.chainIndex[element];
        if (!Number.isInteger(chainIndex) || chainIndex < 0 || chainIndex >= authAsymId.rowCount) continue;
        const authId = authAsymId.value(chainIndex);
        if (authId) ids.add(authId);
      }
    }
    setChainIds([...ids].sort()); setSelectedChain(''); setRepresentation('cartoon'); setColorMode('rna-base'); chainComponentRef.current = null; setSelectedResidue(null);
    setDemoLoaded(isDemo);
    setMessage(isDemo
      ? '正在显示内置示意结构。选择本地 PDB/mmCIF 文件后会替换此预览。'
      : `已加载 ${filename}；来源信息未核验。`);
  }

  async function loadFile(file?: File) {
    if (!file || !pluginRef.current) return;
    const name = file.name.toLowerCase();
    const format = name.endsWith('.pdb') || name.endsWith('.ent') ? 'pdb' : name.endsWith('.cif') || name.endsWith('.mmcif') ? 'mmcif' : null;
    if (!format) { setMessage('文件格式不受支持，请选择 PDB、CIF 或 mmCIF 文件。'); return; }
    setBusy(true); setMessage('正在读取并解析结构文件…');
    let structureLoaded = false;
    try {
      const text = await file.text();
      if (!text.trim()) throw new Error('文件为空。');
      await loadContent(text, file.name, format);
      structureLoaded = true;
      setMapping(null); mappingRef.current = null; setSelectedCandidate(''); setSelectedPositions([]);
      if (sampleId) {
        const accession = source.match(/\b[0-9][A-Za-z0-9]{3}\b/)?.[0];
        const params = new URLSearchParams();
        if (source.trim()) params.set('source_name', source.trim());
        if (accession) params.set('accession', accession);
        const response = await apiFetch(`/api/v1/samples/${sampleId}/structures?${params}`, {
          method: 'POST', headers: { 'X-Filename': encodeURIComponent(file.name) }, body: await file.arrayBuffer(),
        });
        if (!response.ok) throw new Error((await response.json() as { detail?: string }).detail ?? '结构文件未能保存到本地项目。');
        const asset = await response.json() as Asset;
        setAssets((previous) => [asset, ...previous.filter((item) => item.structure_asset_id !== asset.structure_asset_id)]);
        setAssetId(asset.structure_asset_id);
        setLoadedAssetId(asset.structure_asset_id);
        window.dispatchEvent(new Event('riboreg:storage-updated'));
        setMessage(`已加载并保存 ${file.name}；来源信息未核验。SHA-256 ${asset.sha256.slice(0, 12)}…`);
      } else setMessage(`已加载 ${file.name}；创建项目样本后可保存并执行序列映射。`);
    } catch (error) {
      if (structureLoaded) {
        setAssetId('');
        setMessage(`结构已显示，但未能保存到当前工作区：${error instanceof Error ? error.message : '保存失败。'}`);
      } else {
        await pluginRef.current?.clear();
        setMessage(`结构加载失败：${error instanceof Error ? error.message : '文件格式或内容无效。'}`);
      }
    } finally { setBusy(false); }
  }

  async function selectSavedAsset(id: string) {
    setAssetId(id); setMapping(null); mappingRef.current = null;
    const asset = assets.find((item) => item.structure_asset_id === id);
    if (!asset) return;
    loadingAssetId.current = id;
    setBusy(true);
    try {
      const response = await apiFetch(`/api/v1/artifacts/${asset.artifact_id}`);
      if (!response.ok) throw new Error('无法读取已保存的结构文件。');
      await loadContent(await response.text(), asset.filename, asset.format);
      setSource(asset.source_name ?? '');
      setLoadedAssetId(asset.structure_asset_id);
    } catch (error) { setMessage(error instanceof Error ? error.message : '结构读取失败。'); }
    finally {
      if (loadingAssetId.current === id) loadingAssetId.current = '';
      setBusy(false);
    }
  }

  async function selectChain(chainId: string, style: Representation = representation) {
    const plugin = pluginRef.current;
    const current = plugin?.managers.structure.hierarchy.current.structures[0];
    if (!plugin || !current || !chainId) return;
    try {
      if (chainComponentRef.current) await plugin.runTask(plugin.state.data.updateTree(plugin.state.data.build().delete(chainComponentRef.current)));
      const { MolScriptBuilder: MS } = await import('molstar/lib/mol-script/language/builder');
      const expression = MS.struct.generator.atomGroups({ 'chain-test': MS.core.rel.eq([MS.struct.atomProperty.macromolecular.auth_asym_id(), chainId]) });
      const component = await plugin.builders.structure.tryCreateComponentFromExpression(current.cell, expression, `selected-chain-${chainId}`, { label: `Chain ${chainId}` });
      if (!component) throw new Error(`结构中没有链 ${chainId}。`);
      await plugin.builders.structure.representation.addRepresentation(component, { type: style });
      chainComponentRef.current = component.ref; setSelectedChain(chainId);
      setMessage(`已选择链 ${chainId}（${REPRESENTATION_LABEL[style]}表示）。`);
    } catch (error) { setMessage(`链选择失败：${error instanceof Error ? error.message : '无法选择该链。'}`); }
  }

  async function changeDisplay(style: Representation, colors = colorMode) {
    const plugin = pluginRef.current;
    if (!plugin) return;
    setBusy(true);
    try {
      await applyStructureRepresentation(plugin, style, colors);
      setRepresentation(style); setColorMode(colors); setSelectedChain(''); chainComponentRef.current = null;
      setMessage(`已切换为 ${REPRESENTATION_LABEL[style]}，颜色：${COLOR_LABEL[colors]}。`);
    } catch (error) {
      setMessage(`显示方式切换失败：${error instanceof Error ? error.message : '当前结构不支持该表示。'}`);
    } finally { setBusy(false); }
  }

  async function resetView() {
    pluginRef.current?.canvas3d?.requestCameraReset({ durationMs: 350 });
  }

  async function toggleFullscreen() {
    const frame = viewerFrame.current;
    if (!frame) return;
    try {
      if (document.fullscreenElement === frame) await document.exitFullscreen();
      else await frame.requestFullscreen();
    } catch { setMessage('当前浏览器无法进入全屏模式。'); }
  }

  async function submitMapping() {
    if (!sampleId || !sequenceId || !assetId) { setMessage('请先保存序列并选择同一样本中的结构文件。'); return; }
    setBusy(true); setMapping(null); mappingRef.current = null; setTaskId(''); setSelectedCandidate(''); setSelectedPositions([]); setConfirmed(false);
    try {
      const response = await apiFetch('/api/v1/structure-mapping-tasks', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': crypto.randomUUID() },
        body: JSON.stringify({ sequence_version_id: sequenceId, structure_asset_id: assetId }),
      });
      if (!response.ok) throw new Error((await response.json() as { detail?: string }).detail ?? '映射任务提交失败。');
      const { task_id } = await response.json() as { task_id: string };
      setTaskId(task_id); setMessage(`映射任务 ${task_id.slice(0, 8)} 已提交，等待本地 Worker。`);
      for (let i = 0; i < 240; i++) {
        await new Promise((resolve) => window.setTimeout(resolve, 750));
        const taskResponse = await apiFetch(`/api/v1/tasks/${task_id}`);
        if (!taskResponse.ok) throw new Error('无法读取映射任务状态。');
        const task = await taskResponse.json() as Task;
        if (task.status === 'Succeeded' && task.result) {
          mappingRef.current = task.result; setMapping(task.result);
          const auto = task.result.automatic_selection_candidate_key;
          if (auto) {
            setSelectedCandidate(auto); await persistSelection(task_id, auto, false);
            const candidate = task.result.candidates.find((item) => item.candidate_key === auto);
            if (candidate) { setSelectedPositions(candidate.mapping.map((row) => row.query_position_1based)); await highlight(candidate.mapping); }
          }
          setMessage(task.result.candidates.length ? `映射完成：发现 ${task.result.candidates.length} 个候选链或局部比对。` : '映射完成：结构中未发现达到报告阈值的 RNA 链匹配。');
          return;
        }
        if (['Failed', 'Cancelled'].includes(task.status)) throw new Error(`映射任务${task.status === 'Failed' ? '失败' : '已取消'}${task.error_code ? `（${task.error_code}）` : ''}。`);
      }
      throw new Error('映射任务仍在运行；可稍后从任务历史重新查看。');
    } catch (error) { setMessage(error instanceof Error ? error.message : '结构映射失败。'); }
    finally { setBusy(false); }
  }

  async function persistSelection(id: string, candidateKey: string, confirmApproximate: boolean) {
    const response = await apiFetch(`/api/v1/tasks/${id}/mapping-selection`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ candidate_key: candidateKey, confirm_selection: confirmApproximate }),
    });
    if (!response.ok) throw new Error((await response.json() as { detail?: string }).detail ?? '映射选择未保存。');
  }

  async function chooseCandidate(candidate: Candidate) {
    if (!taskId) return;
    const needsConfirmation = candidate.requires_confirmation;
    if (needsConfirmation && !confirmed) { setMessage('短序列、局部或近似匹配需要勾选人工确认后才能高亮。'); return; }
    try {
      await persistSelection(taskId, candidate.candidate_key, needsConfirmation);
      setSelectedCandidate(candidate.candidate_key); setSelectedPositions(candidate.mapping.map((row) => row.query_position_1based));
      await highlight(candidate.mapping);
      setMessage(`${candidate.auth_asym_id ? `链 ${candidate.auth_asym_id}` : '候选链'} 已确认；已映射位置中 ${candidate.mapping.filter((row) => !row.observed).length} 个残基缺少坐标。`);
    } catch (error) { setMessage(error instanceof Error ? error.message : '选择候选失败。'); }
  }

  async function highlight(rows: MappingRow[]) {
    const plugin = pluginRef.current;
    const structure = plugin?.managers.structure.hierarchy.current.structures[0]?.cell.obj?.data;
    if (!plugin || !structure) return;
    const { StructureElement } = await import('molstar/lib/mol-model/structure');
    const items: SchemaItem[] = [];
    for (const row of rows) {
      if (!row.observed) continue;
      if (row.label_asym_id && row.label_seq_id !== null) items.push({ label_asym_id: row.label_asym_id, label_seq_id: row.label_seq_id });
      else if (row.auth_asym_id && row.auth_seq_id) items.push({ auth_asym_id: row.auth_asym_id, auth_seq_id: Number(row.auth_seq_id), ...(row.insertion_code ? { pdbx_PDB_ins_code: row.insertion_code } : {}) });
    }
    plugin.managers.interactivity.lociSelects.deselectAll();
    if (items.length) {
      const schema = { items } as Parameters<typeof StructureElement.Loci.fromSchema>[1];
      const loci = StructureElement.Loci.fromSchema(structure, schema);
      plugin.managers.interactivity.lociSelects.select({ loci });
    }
  }

  function togglePosition(position: number, extend: boolean) {
    const next = extend ? selectedPositions.includes(position) ? selectedPositions.filter((item) => item !== position) : [...selectedPositions, position] : [position];
    setSelectedPositions(next);
    const candidate = mapping?.candidates.find((item) => item.candidate_key === selectedCandidate);
    const row = candidate?.mapping.find((item) => item.query_position_1based === position);
    if (row) setSelectedResidue({ chain: row.auth_asym_id ?? row.label_asym_id ?? '?', authSeq: row.auth_seq_id ?? '未编号', labelSeq: row.label_seq_id, insertion: row.insertion_code, compId: row.monomer_id, queryPosition: row.query_position_1based });
    if (candidate) void highlight(candidate.mapping.filter((item) => next.includes(item.query_position_1based)));
  }

  return <section className="viewer-card structure-workbench" aria-label="序列与三维结构映射">
    <div className="viewer-heading"><div><span className="eyebrow">RNA 结构浏览</span><h3>序列—结构映射</h3></div><label className="button button-soft upload-button">选择结构文件<input type="file" accept=".pdb,.ent,.cif,.mmcif" onChange={(event) => void loadFile(event.target.files?.[0])} /></label></div>
    <label className="source-field">来源备注（选填，未核验）<input value={source} onChange={(event) => setSource(event.target.value)} placeholder="例如：本地存档；填写的编号不会验证来源" /></label>
    {demoLoaded && <aside className="structure-demo-note" aria-label="内置演示结构说明">
      <div className="structure-demo-title"><span className="demo-badge">演示结构</span><strong>Demo RNA Hairpin</strong><small>内置示意坐标 · 14 nt RNA 发卡</small></div>
      <p>内置示例结构。选择本地 PDB/mmCIF 文件后即可查看自己的结构。</p>
    </aside>}
    <div className="mapping-controls">
      {samples.length > 0 && <label>RNA 样本<select aria-label="选择 RNA 样本" value={sampleId ?? ''} onChange={(event) => onSampleChange?.(event.target.value)}><option value="">选择已保存样本</option>{samples.map((item) => <option key={item.sample_id} value={item.sample_id}>{item.name}</option>)}</select></label>}
      <label>RNA 序列版本<select aria-label="选择 RNA 序列" value={sequenceId} disabled={!sampleId || sampleDataState !== 'ready'} onChange={(event) => setSequenceId(event.target.value)}><option value="">选择已保存序列</option>{sequences.map((item) => <option key={item.sequence_version_id} value={item.sequence_version_id}>版本 {item.version} · {item.normalized_sequence.slice(0, 24)}{item.normalized_sequence.length > 24 ? '…' : ''}（{item.normalized_sequence.length} nt）</option>)}</select></label>
      <label>结构文件<select aria-label="选择已保存结构" value={assetId} disabled={!sampleId || sampleDataState !== 'ready'} onChange={(event) => void selectSavedAsset(event.target.value)}><option value="">选择已保存结构</option>{assets.map((item) => <option key={item.structure_asset_id} value={item.structure_asset_id}>{item.filename} · {item.source_name ?? '来源未声明'} · SHA {item.sha256.slice(0, 8)}</option>)}</select></label>
      <button className="button button-primary" disabled={busy || sampleDataState !== 'ready' || !sequenceId || !assetId} onClick={() => void submitMapping()}>{busy ? '映射处理中…' : '提交序列映射'}</button>
    </div>
    <div className="structure-data-state" aria-live="polite">
      {!sampleId && <p>先在分析工作台选择一个样本，才能选择已保存的 RNA 序列并提交映射。</p>}
      {sampleId && sampleDataState === 'loading' && <p role="status">正在读取该样本的序列和结构文件…</p>}
      {sampleId && sampleDataState === 'error' && <p role="alert">{sampleDataError}请检查访客会话后重试。</p>}
      {sampleId && sampleDataState === 'ready' && sequences.length === 0 && <p>该样本还没有保存 RNA 序列；先在分析工作台保存序列。</p>}
      {sampleId && sampleDataState === 'ready' && assets.length === 0 && <p>该样本还没有保存结构文件；可在上方选择 PDB 或 mmCIF 文件上传。</p>}
    </div>
    <div className="structure-toolbar" aria-label="结构显示设置">
      <div className="structure-mode-group" role="group" aria-label="结构表示">
        {(['cartoon', 'ball-and-stick', 'spacefill'] as const).map((mode) => <button key={mode} type="button" aria-pressed={representation === mode} disabled={!chainIds.length || busy} onClick={() => void changeDisplay(mode)}>{REPRESENTATION_LABEL[mode]}</button>)}
      </div>
      <label className="viewer-select">颜色<select aria-label="颜色模式" value={colorMode} disabled={!chainIds.length || busy} onChange={(event) => void changeDisplay(representation, event.target.value as ColorMode)}><option value="rna-base">按碱基</option><option value="element-symbol">按元素</option><option value="chain-id">按链</option></select></label>
      {chainIds.length > 0 && <label className="viewer-select">结构链<select aria-label="选择结构链" value={selectedChain} onChange={(event) => void selectChain(event.target.value)}><option value="">全部链</option>{chainIds.map((id) => <option value={id} key={id}>链 {id}</option>)}</select></label>}
      <span className="toolbar-spacer" />
      <button className="viewer-icon-button" type="button" onClick={() => void resetView()} disabled={!chainIds.length} aria-label="重置视角" title="重置视角">重置视角</button>
      <button className="viewer-icon-button" type="button" onClick={() => void toggleFullscreen()} disabled={!chainIds.length} aria-label="全屏显示" title="全屏显示">全屏</button>
    </div>
    <div className="viewer-frame" ref={viewerFrame} onDoubleClick={() => void resetView()}>
      <div className="viewer-stage"><div className="molstar-host" ref={host} data-ready={ready} />{(!ready || message.includes('失败') || message.startsWith('选择')) && <div className="viewer-empty"><div className="orbit-mark"><i /><i /><i /></div><p>{message}</p></div>}{busy && <div className="viewer-overlay" role="status">{message}</div>}</div>
    </div>
    <div className="viewer-footer-row">
      <div className="color-legend" aria-label="颜色图例">
        {colorMode === 'rna-base' ? <><span><i className="legend-a" />A 腺嘌呤</span><span><i className="legend-u" />U 尿嘧啶</span><span><i className="legend-g" />G 鸟嘌呤</span><span><i className="legend-c" />C 胞嘧啶</span></> : colorMode === 'element-symbol' ? <><span><i className="legend-carbon" />C</span><span><i className="legend-oxygen" />O</span><span><i className="legend-nitrogen" />N</span><span><i className="legend-phosphorus" />P</span></> : <span>颜色按结构链区分</span>}
      </div>
      {selectedResidue && <aside className="residue-info" aria-live="polite" aria-label="所选残基信息"><strong>{selectedResidue.compId}</strong><span>链 {selectedResidue.chain} · auth {selectedResidue.authSeq}{selectedResidue.insertion ?? ''}{selectedResidue.labelSeq !== null ? ` · label ${selectedResidue.labelSeq}` : ''}</span>{selectedResidue.queryPosition !== null && <span>RNA 序列位置 {selectedResidue.queryPosition}</span>}</aside>}
    </div>
    {mapping && <div className="mapping-results" aria-label="序列比对候选"><div className="mapping-summary"><strong>{mapping.candidates.length ? `候选结果：${mapping.candidates.length}` : mapping.status === 'no_rna_chains' ? '结构中未识别到 RNA 聚合物链' : '未找到达到报告阈值的匹配'}</strong><span>算法计算 · {mapping.parser} · {mapping.aligner}</span><span>结构来源：{mapping.structure_source?.name ?? '未记录'}（来源未核验）{mapping.structure_source?.claimed_accession ? ` · 用户填写编号 ${mapping.structure_source.claimed_accession}` : ''} · SHA-256 {mapping.structure_source?.artifact_sha256?.slice(0, 12) ?? '—'}</span></div>
      {mapping.candidates.map((candidate, index) => <article className={`mapping-candidate ${selectedCandidate === candidate.candidate_key ? 'candidate-selected' : ''}`} key={candidate.candidate_key}>
        <div className="candidate-heading"><strong>候选 {index + 1} · auth 链 {candidate.auth_asym_id}{candidate.label_asym_id ? ` / label 链 ${candidate.label_asym_id}` : ''}</strong><span>{candidate.match_type === 'exact' ? candidate.requires_confirmation ? '短序列完全匹配 · 需确认' : '完全匹配' : candidate.match_type === 'exact_fragment' ? '精确片段 · 需确认' : '近似匹配 · 需确认'}</span></div>
        <div className="candidate-metrics"><span>一致性 {(candidate.sequence_identity * 100).toFixed(1)}%</span><span>查询覆盖 {(candidate.query_coverage * 100).toFixed(1)}%</span><span>结构覆盖 {(candidate.target_coverage * 100).toFixed(1)}%</span><span>比对长度 {candidate.alignment_length}</span></div>
        {!!candidate.mismatch_positions.length && <p>错配位置：{candidate.mismatch_positions.map((item) => item.query_position_1based ?? item.query_position_0based + 1).join('、')}</p>}
        {!!candidate.gap_positions.length && <p>插入/缺失区段：{candidate.gap_positions.length} 处</p>}
        {!!candidate.unobserved_query_positions.length && <p className="unobserved-note">缺失坐标（未观测）：{candidate.unobserved_query_positions.join('、')}</p>}
        <div className="mapping-sequence" aria-label="用户序列位置映射">{candidate.mapping.map((row) => <button type="button" className={`${row.observed ? '' : 'residue-unobserved'} ${selectedPositions.includes(row.query_position_1based) ? 'residue-selected' : ''}`} key={`${row.query_position_1based}-${row.polymer_position_1based}`} title={`序列 ${row.query_position_1based} → 聚合物 ${row.polymer_position_1based} → ${row.auth_asym_id ?? '?'}:${row.auth_seq_id ?? '未编号'}${row.insertion_code ?? ''} · ${row.observed ? '已观测' : '缺少坐标'}`} onClick={(event) => togglePosition(row.query_position_1based, event.shiftKey)}>{row.base}<small>{row.query_position_1based}</small></button>)}</div>
        {candidate.requires_confirmation && <label className="mapping-confirm"><input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} />我确认这是需要的短序列/局部/近似匹配，允许在三维结构中高亮</label>}
        <button className="text-button" onClick={() => void chooseCandidate(candidate)}>{selectedCandidate === candidate.candidate_key ? '已选择并高亮' : '选择此候选并定位残基'}</button>
      </article>)}
      <button className="text-button" onClick={() => { pluginRef.current?.managers.interactivity.lociSelects.deselectAll(); setSelectedCandidate(''); setSelectedPositions([]); setSelectedResidue(null); setMessage('已清除三维高亮。'); }}>清除高亮</button>
    </div>}
    <p className={`viewer-status ${busy ? 'status-loading' : ''}`} role="status">{message}</p>
    <p className="viewer-note">{demoLoaded ? '当前显示内置示例。选择你的结构文件后即可查看对应结构。' : '序列匹配是计算结果；没有坐标的残基不会在结构中高亮。'}</p>
  </section>;
}
