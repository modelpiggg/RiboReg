import { createRequire } from 'node:module';
import { resolve } from 'node:path';

const require = createRequire(resolve(process.cwd(), 'package.json'));
const { chromium } = require('playwright');

export function launchRiboRegChromium() {
  return chromium.launch({ channel: 'chromium', headless: true });
}
