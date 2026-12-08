import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { AnalysisReportWorkspace, markdownToPrintableHtml, ProjectOverview } from './ProductModules';

describe('Project overview and report workspaces', () => {
  it('renders project creation, linked sample overview, and the analysis entry point', () => {
    const html = renderToStaticMarkup(<ProjectOverview onOpenAnalysis={() => undefined} />);
    expect(html).toContain('项目概览');
    expect(html).toContain('创建项目');
    expect(html).toContain('项目列表');
    expect(html).toContain('项目详情将在加载后显示');
  });

  it('renders report preview, history, and export actions without fabricated records', () => {
    const html = renderToStaticMarkup(<AnalysisReportWorkspace />);
    expect(html).toContain('报告预览');
    expect(html).toContain('选择一项已完成的分析，即可预览报告');
    expect(html).toContain('保存报告');
    expect(html).toContain('下载 Markdown');
    expect(html).toContain('导出打印版 HTML');
    expect(html).toContain('尚无保存的分析报告');
    expect(html).not.toContain('ENCODE 阳性');
  });

  it('renders printable report HTML with escaped content', () => {
    const html = markdownToPrintableHtml('# 标题\n\n## 参数\n- 温度：`37 °C`\n\n<script>alert(1)</script>', '验收报告');
    expect(html).toContain('<h2>参数</h2>');
    expect(html).toContain('<code>37 °C</code>');
    expect(html).toContain('&lt;script&gt;');
    expect(html).not.toContain('<script>alert');
    expect(html).toContain('@media print');
    expect(html).toContain('lang="zh-CN"');
  });

  it('keeps the report Markdown heading as the only visible main title', () => {
    const markdown = '# RiboReg 分析报告\n\n## 方法与参数\n- 温度：37 °C';
    const html = markdownToPrintableHtml(markdown, 'RiboReg 分析报告');
    expect((html.match(/<h1>/g) ?? [])).toHaveLength(1);
    expect((markdown.match(/^# RiboReg 分析报告$/gm) ?? [])).toHaveLength(1);
    expect(html).toContain('<title>RiboReg 分析报告</title>');
    expect(html).toContain('<h1>RiboReg 分析报告</h1>');
  });
});
