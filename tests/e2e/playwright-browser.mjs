import { createRequire } from 'node:module';
import { resolve } from 'node:path';

const require = createRequire(resolve(process.cwd(), 'package.json'));
const { chromium } = require('playwright');

export function launchRiboRegChromium() {
  const args = process.env.RIBOREG_E2E_SWIFTSHADER === '1'
    ? [
        '--use-gl=angle',
        '--use-angle=swiftshader-webgl',
        '--enable-unsafe-swiftshader',
      ]
    : [];

  return chromium.launch({ channel: 'chromium', headless: true, args });
}
