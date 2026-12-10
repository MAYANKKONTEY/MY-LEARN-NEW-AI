// Usage: node render.js <outDir> <startFrame> <endFrame> [times...]
// Renders frames by calling window.renderAt(t) and screenshotting (JPEG).
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [outDir, a, b, ...times] = process.argv.slice(2);
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => console.log('pageerror:', e.message));
  await page.goto('file://' + path.join(__dirname, 'stage', 'index.html') + (process.env.PR ? '?pr=' + process.env.PR : ''));
  await page.waitForFunction(() => window.READY === true, null, { timeout: 180000 });
  const fps = await page.evaluate(() => window.TL.fps);
  const list = times.length ? times.map(Number).map(t => [t, 'test_' + t.toFixed(2)])
                            : Array.from({ length: Number(b) - Number(a) }, (_, k) => [(Number(a) + k) / fps, String(Number(a) + k).padStart(5, '0')]);
  const t0 = Date.now();
  const fs = require('fs');
  for (const [t, name] of list) {
    if (!times.length && fs.existsSync(path.join(outDir, name + '.jpg'))) continue;
    await page.evaluate(t => window.renderAt(t), t);
    await page.screenshot({ path: path.join(outDir, name + '.jpg'), type: 'jpeg', quality: 92 });
  }
  console.log(`rendered ${list.length} frames in ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  await browser.close();
})();
