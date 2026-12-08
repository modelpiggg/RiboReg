import { useEffect, useState } from 'react';
import { apiFetch } from './api-client';
import './RbpEvidenceWorkspace.css';

type Sample = { sample_id: string; name: string };
type Evidence = {
  evidence_id: string; evidence_type: string;
  rbp: { name: string; gene_symbol: string | null; gene_id: string | null; uniprot_id: string | null; species: string };
  target_type: string; genome_assembly: string | null; chromosome: string | null; start: number | null; end: number | null;
  strand: string | null; coordinate_system: string | null; raw_score: string | null; score_type: string | null;
  experiment: { accession: string; assay: string; species: string; cell_type: string | null; replicates: Record<string, unknown> };
  dataset: { accession: string; source: string; name: string; license: string | null };
  source: { source_url: string; source_record_id: string; raw_fields: { fields: string[]; signal_value?: string | null; p_value?: string | null; q_value?: string | null; peak_offset?: string | null } };
};
type Page = { items: Evidence[]; page: number; page_size: number; total: number; pages: number };
type Dataset = { accession: string; name: string; source: string; state: string; records: number; source_url: string; assembly: string | null; downloaded_at?: string | null };

export function RbpEvidenceWorkspace({ samples }: { samples: Sample[] }) {
  const [query, setQuery] = useState('');
  const [species, setSpecies] = useState('');
  const [assay, setAssay] = useState('');
  const [cellType, setCellType] = useState('');
  const [dataset, setDataset] = useState('');
  const [page, setPage] = useState<Page | null>(null);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [selected, setSelected] = useState<Evidence | null>(null);
  const [linkedItems, setLinkedItems] = useState<Evidence[]>([]);
  const [selectedSample, setSelectedSample] = useState('');
  const [sampleSpecies, setSampleSpecies] = useState('');
  const [basis, setBasis] = useState<'gene_id' | 'transcript_id' | 'genomic_interval'>('gene_id');
  const [identifier, setIdentifier] = useState('');
  const [identifierSource, setIdentifierSource] = useState('');
  const [assembly, setAssembly] = useState('');
  const [chromosome, setChromosome] = useState('');
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');
  const [strand, setStrand] = useState('');
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading');
  const [message, setMessage] = useState('');

  async function load(nextPage = 1) {
    setState('loading'); setMessage(''); setPage(null); setSelected(null); setLinkedItems([]);
    const params = new URLSearchParams({ page: String(nextPage), page_size: '25' });
    if (query.trim()) params.set('query', query.trim());
    if (species) params.set('species', species);
    if (assay) params.set('assay', assay);
    if (cellType.trim()) params.set('cell_type', cellType.trim());
    if (dataset) params.set('dataset', dataset);
    try {
      const response = await apiFetch(`/api/v1/rbp/evidence?${params}`);
      if (!response.ok) throw new Error('实验证据查询失败，请检查本地 API。');
      const result = await response.json() as Page;
      setPage(result); setState('ready');
    } catch (error) { setState('error'); setMessage(error instanceof Error ? error.message : '读取失败。'); }
  }

  async function loadDatasets() {
    try { const response = await apiFetch('/api/v1/rbp/datasets'); if (response.ok) setDatasets(await response.json() as Dataset[]); }
    catch { /* The page-level query provides the visible API error. */ }
  }

  useEffect(() => { void load(); void loadDatasets(); }, []);

  async function associate() {
    if (!selectedSample || !identifierSource.trim()) { setMessage('请选择 RNA 样本，并填写标识来源。'); return; }
    if (!sampleSpecies) { setMessage('请选择 RNA 样本的物种。'); return; }
    const body: Record<string, unknown> = { species: sampleSpecies, basis, identifier_source: identifierSource.trim() };
    if (basis === 'gene_id') body.gene_id = identifier.trim();
    if (basis === 'transcript_id') body.transcript_id = identifier.trim();
    if (basis === 'genomic_interval') {
      body.assembly = assembly.trim(); body.chromosome = chromosome.trim(); body.start = Number(start); body.end = Number(end); body.strand = strand;
      if (!body.assembly || !body.chromosome || !start || !end || !strand) { setMessage('区域关联需要 assembly、染色体、方向、start 和 end。'); return; }
    } else if (!identifier.trim()) { setMessage('请填写用于关联的标识。'); return; }
    try {
      const response = await apiFetch(`/api/v1/rbp/samples/${selectedSample}/links`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      });
      const result = await response.json() as { warning?: string; detail?: string };
      if (!response.ok) throw new Error(result.detail ?? '样本关联失败。');
      setMessage(result.warning ?? '已记录显式样本标识关联。');
      const evidenceResponse = await apiFetch(`/api/v1/rbp/samples/${selectedSample}/evidence`);
      const linked = await evidenceResponse.json() as Page & { note?: string };
      setLinkedItems(linked.items ?? []);
      setMessage(`${result.warning ?? ''} ${linked.note ?? ''} 匹配到 ${linked.total ?? 0} 条记录。`);
    } catch (error) { setMessage(error instanceof Error ? error.message : '样本关联失败。'); }
  }

  return <section id="rbp-evidence" className="rbp-evidence-section scroll-spy-section">
    <div className="section-intro"><div><span className="eyebrow">PUBLIC EXPERIMENTAL EVIDENCE</span><h2>检索 RBP 实验记录。</h2></div><p>公开实验记录，附实验条件与来源信息。</p></div>
    <div className="rbp-source-note"><span>数据类型</span><p>这里列出实验 peak；PWM 命中是序列匹配结果，两者分开展示。</p></div>
    <div className="rbp-search-panel">
      <label>蛋白 / Gene Symbol / Gene ID<input value={query} onChange={e => setQuery(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') void load(); }} placeholder="例如 SRSF9" /></label>
      <label>物种<select value={species} onChange={e => setSpecies(e.target.value)}><option value="">全部物种</option><option>Homo sapiens</option><option>Mus musculus</option></select></label>
      <label>实验类型<select value={assay} onChange={e => setAssay(e.target.value)}><option value="">全部实验</option><option>eCLIP</option><option>CLIP-seq</option><option>iCLIP</option></select></label>
      <label>细胞类型<input value={cellType} onChange={e => setCellType(e.target.value)} placeholder="例如 K562" /></label>
      <label>数据集<select value={dataset} onChange={e => setDataset(e.target.value)}><option value="">全部数据集</option>{datasets.map(x => <option key={x.accession} value={x.accession}>{x.accession} · {x.name}</option>)}</select></label>
      <button className="button button-primary" onClick={() => void load()}>检索记录</button>
    </div>
    <div className="rbp-dataset-panel"><div><span className="eyebrow">数据集</span><h3>公开来源与导入状态</h3></div>{datasets.length ? datasets.map(item => <div className="rbp-dataset-row" key={item.accession}><strong>{item.accession}</strong><span>{item.name} · {item.source} · {item.assembly ?? '坐标未提供'} · {item.records.toLocaleString()} 条 · {item.state}{item.downloaded_at ? ` · 下载 ${new Date(item.downloaded_at).toLocaleString('zh-CN')}` : ''}</span><a href={item.source_url} target="_blank" rel="noreferrer">官方记录 ↗</a></div>) : <p>公开数据尚未配置。</p>}</div>
    {message && <p className="rbp-feedback" role="status">{message}</p>}
    <div className="rbp-results-layout">
      <div className="rbp-results" aria-live="polite">
        <div className="rbp-results-heading"><div><span className="eyebrow">实验结合证据</span><h3>{page?.total ?? 0} 条记录</h3></div>{page && <span>第 {page.page} / {Math.max(page.pages, 1)} 页</span>}</div>
        <div className="rbp-evidence-list">
          {state === 'loading' ? <p role="status">正在读取实验记录…</p> : state === 'error' ? <p role="alert">{message}</p> : page?.items.length ? page.items.map(item => <button className={`rbp-evidence-row ${selected?.evidence_id === item.evidence_id ? 'is-selected' : ''}`} key={item.evidence_id} onClick={() => { setSelected(item); setLinkedItems([]); }}>
            <span className="evidence-kind">实验 peak · {item.experiment.assay}</span><strong>{item.rbp.name} <small>{item.rbp.gene_symbol}</small></strong>
            <span>{item.experiment.species} · {item.experiment.cell_type ?? '细胞未提供'} · {item.dataset.accession}</span>
            <span>{item.genome_assembly && item.chromosome ? `${item.genome_assembly} · ${item.chromosome}:${item.start}–${item.end} (${item.coordinate_system})` : '无坐标'}</span>
            <span>原始评分：{item.raw_score ?? '未提供'} · {item.score_type ?? '类型未提供'}</span>
          </button>) : <div className="rbp-empty"><strong>没有找到匹配记录</strong><p>可以调整蛋白名称或筛选条件后再试。</p></div>}
        </div>
        {page && page.pages > 1 && <div className="rbp-pagination"><button className="text-button" disabled={page.page <= 1} onClick={() => void load(page.page - 1)}>上一页</button><button className="text-button" disabled={page.page >= page.pages} onClick={() => void load(page.page + 1)}>下一页</button></div>}
      </div>
      <aside className="rbp-detail-panel"><span className="eyebrow">来源与样本关联</span><h3>{selected ? selected.rbp.name : '选择一条实验证据'}</h3>{selected ? <>
        <dl><dt>实验</dt><dd>{selected.experiment.accession} · {selected.experiment.assay}</dd><dt>RBP 标识</dt><dd>Gene ID：{selected.rbp.gene_id ?? '来源未提供'}；UniProt：{selected.rbp.uniprot_id ?? '来源未提供'}</dd><dt>靶标形式</dt><dd>{selected.target_type}（数据未提供 Gene/Transcript ID）</dd><dt>实验背景</dt><dd>{selected.experiment.species} · {selected.experiment.cell_type ?? '未提供'}</dd><dt>数据集</dt><dd>{selected.dataset.accession} · {selected.dataset.name}</dd><dt>许可/引用</dt><dd>{selected.dataset.license ?? '来源未提供，请查阅官方政策'}</dd><dt>原始记录</dt><dd>{selected.source.source_record_id}</dd><dt>坐标</dt><dd>{selected.genome_assembly} {selected.chromosome}:{selected.start}–{selected.end} ({selected.coordinate_system})</dd><dt>原始 narrowPeak 10 列</dt><dd><code className="rbp-raw-fields">{selected.source.raw_fields.fields.join('\t')}</code></dd></dl>
        <a href={selected.source.source_url} target="_blank" rel="noreferrer">查看来源记录 ↗</a>
        <div className="rbp-association"><h4>关联已有样本</h4><p>填写 Gene ID、转录本 ID 或兼容的基因组坐标后，可按该标识检索。</p>
          <label>RNA 样本<select value={selectedSample} onChange={e => setSelectedSample(e.target.value)}><option value="">选择已有样本</option>{samples.map(sample => <option key={sample.sample_id} value={sample.sample_id}>{sample.name}</option>)}</select></label>
          <label>样本物种<select value={sampleSpecies} onChange={e => setSampleSpecies(e.target.value)}><option value="">请明确选择</option><option value="Homo sapiens">人（Homo sapiens）</option><option value="Mus musculus">小鼠（Mus musculus）</option></select></label>
          <label>关联依据<select value={basis} onChange={e => { setBasis(e.target.value as typeof basis); setIdentifier(''); }}><option value="gene_id">Gene ID</option><option value="transcript_id">Transcript ID（精确版本）</option><option value="genomic_interval">基因组区间</option></select></label>
          {basis !== 'genomic_interval' ? <label>{basis === 'gene_id' ? 'Gene ID' : 'Transcript ID'}<input value={identifier} onChange={e => setIdentifier(e.target.value)} /></label> : <><label>Genome assembly<input value={assembly} onChange={e => setAssembly(e.target.value)} placeholder="必须与来源一致" /></label><label>染色体<input value={chromosome} onChange={e => setChromosome(e.target.value)} /></label><label>方向<select value={strand} onChange={e => setStrand(e.target.value)}><option value="">请选择方向</option><option value="+">+ 正链</option><option value="-">− 负链</option></select></label><div className="rbp-coordinate-fields"><label>Start<input value={start} onChange={e => setStart(e.target.value)} inputMode="numeric" /></label><label>End<input value={end} onChange={e => setEnd(e.target.value)} inputMode="numeric" /></label></div><small>采用 BED 0-based、half-open 坐标；源记录方向缺失时仍显示“未提供”，不推断。</small></>}
          <label>标识来源<input value={identifierSource} onChange={e => setIdentifierSource(e.target.value)} placeholder="如注释版本、手工提供依据" /></label>
          <button className="button button-primary" onClick={() => void associate()}>记录关联并查询</button>
          {linkedItems.length > 0 && <div className="rbp-linked-results"><strong>按该样本标识检索到 {linkedItems.length} 条</strong>{linkedItems.map(item => <p key={item.evidence_id}>{item.rbp.gene_symbol} · {item.experiment.accession} · {item.chromosome}:{item.start}–{item.end}</p>)}</div>}
        </div>
      </> : <p>选择一条记录，查看实验背景、坐标和原始来源。</p>}</aside>
    </div>
  </section>;
}
