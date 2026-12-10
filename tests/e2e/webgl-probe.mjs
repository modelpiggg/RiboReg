import { writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { launchRiboRegChromium } from './playwright-browser.mjs';

const outputDirectory = process.env.RIBOREG_E2E_ARTIFACT_DIR || process.cwd();
const outputPath = resolve(outputDirectory, 'webgl-probe-results.json');
const result = {
  passed: false,
  browser_channel: 'chromium',
  headless: true,
  swiftshader_enabled: process.env.RIBOREG_E2E_SWIFTSHADER === '1',
  chromium_version: null,
  rendering_context: null,
  error: null,
};
let browser;

try {
  browser = await launchRiboRegChromium();
  result.chromium_version = browser.version();
  const page = await browser.newPage();
  result.rendering_context = await page.evaluate(() => {
    const canvas = document.createElement('canvas');
    const context = canvas.getContext('webgl2') || canvas.getContext('webgl');
    if (!context) {
      return { created: false, type: null, vendor: null, renderer: null, error: 'Neither WebGL2 nor WebGL context could be created.' };
    }

    const debugInfo = context.getExtension('WEBGL_debug_renderer_info');
    return {
      created: true,
      type: context instanceof WebGL2RenderingContext ? 'webgl2' : 'webgl',
      vendor: debugInfo ? context.getParameter(debugInfo.UNMASKED_VENDOR_WEBGL) : context.getParameter(context.VENDOR),
      renderer: debugInfo ? context.getParameter(debugInfo.UNMASKED_RENDERER_WEBGL) : context.getParameter(context.RENDERER),
      version: context.getParameter(context.VERSION),
      shading_language_version: context.getParameter(context.SHADING_LANGUAGE_VERSION),
      error: null,
    };
  });
  if (!result.rendering_context.created) {
    throw new Error(result.rendering_context.error);
  }
  result.passed = true;
} catch (error) {
  result.error = { message: error?.message || String(error), stack: error?.stack || null };
} finally {
  if (browser) await browser.close();
  writeFileSync(outputPath, `${JSON.stringify(result, null, 2)}\n`, 'utf8');
}

console.log(JSON.stringify(result, null, 2));
if (!result.passed) process.exitCode = 1;
