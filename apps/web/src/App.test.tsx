import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import App, { parsePwmInput, validatePwmInputForAnalysis } from './App';

describe('RiboReg first-run UI', () => {
  it('renders the Chinese workspace and honest empty states without sample results', () => {
    const html = renderToStaticMarkup(<App />);
    expect(html).toContain('分析工作台');
    expect(html).toContain('RNA 序列');
    expect(html).toContain('SNV · WT / Mut 影响对照');
    expect(html).toContain('分析工作台');
    expect(html).toContain('结果会在这里展开');
    expect(html).toContain('home-helix-loading');
    expect(html).toContain('输入 RNA 序列，查看统计、结构预测、结构映射与公开实验记录。');
    expect(html).toContain('序列、结构与实验记录，放在一处查看。');
    expect(html).not.toContain('可拖动旋转 · 双螺旋示意');
    expect(html).toContain('滚动到这里时再加载 Mol*');
    expect(html).not.toContain('98.7%');
  });
});

describe('SNV PWM input contract', () => {
  it('accepts one probability matrix and a multi-motif list with independent widths', () => {
    expect(parsePwmInput('[{"A":1,"C":0,"G":0,"U":0}]')).toEqual({
      pwm: [{ A: 1, C: 0, G: 0, U: 0 }],
    });
    expect(parsePwmInput(JSON.stringify([
      { motif_id: 'm1', matrix: [{ A: 1, C: 0, G: 0, U: 0 }] },
      { motif_id: 'm2', name: 'second', matrix: [{ A: 0, C: 1, G: 0, U: 0 }, { A: 0.25, C: 0.25, G: 0.25, U: 0.25 }] },
    ]))?.pwms).toHaveLength(2);
  });

  it('rejects non-normalized columns and duplicate motif identifiers', () => {
    expect(() => parsePwmInput('[{"A":0.2,"C":0.2,"G":0.2,"U":0.2}]')).toThrow('概率和必须为 1');
    expect(() => parsePwmInput(JSON.stringify([
      { motif_id: 'same', matrix: [{ A: 1, C: 0, G: 0, U: 0 }] },
      { motif_id: 'same', matrix: [{ A: 1, C: 0, G: 0, U: 0 }] },
    ]))).toThrow('motif_id 必须唯一');
  });
});

describe('PWM scan input feedback contract', () => {
  it('requires and validates PWM for scans while keeping PWM optional for SNV', () => {
    const validPwm = '[{"A":1,"C":0,"G":0,"U":0}]';
    const scanRequiredError = 'PWM 扫描需要至少一个有效概率矩阵。';
    const jsonError = 'PWM 必须是有效的 JSON。';

    expect(validatePwmInputForAnalysis('pwm_scan', '')).toEqual({ error: scanRequiredError });
    expect(validatePwmInputForAnalysis('pwm_scan', '{invalid')).toEqual({ error: jsonError });
    expect(validatePwmInputForAnalysis('pwm_scan', validPwm)).toEqual({
      input: { pwm: [{ A: 1, C: 0, G: 0, U: 0 }] },
      error: '',
    });

    expect(validatePwmInputForAnalysis('snv_analysis', '')).toEqual({ error: '' });
    expect(validatePwmInputForAnalysis('snv_analysis', '{invalid')).toEqual({ error: jsonError });
    expect(validatePwmInputForAnalysis('snv_analysis', validPwm)).toEqual({
      input: { pwm: [{ A: 1, C: 0, G: 0, U: 0 }] },
      error: '',
    });
    expect(validatePwmInputForAnalysis('sequence_stats', '{invalid')).toEqual({ error: '' });
  });
});
