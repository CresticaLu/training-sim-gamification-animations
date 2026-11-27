const { chromium } = require('playwright-core');
const fs = require('fs');
const [svgPath, outDir, fps, bg] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 723, height: 416 }, deviceScaleFactor: 2 });
  const svg = fs.readFileSync(svgPath, 'utf8');
  await p.setContent(`<body style="margin:0;background:${bg}">${svg}</body>`);
  const n = Math.round(4 * Number(fps));
  for (let i = 0; i < n; i++) {
    const t = (i / Number(fps)) * 1000;
    await p.evaluate((t) => {
      document.getAnimations().forEach((a) => { a.pause(); a.currentTime = t; });
      const s = document.querySelector('svg'); s.pauseAnimations(); s.setCurrentTime(t / 1000);
    }, t);
    await p.screenshot({ omitBackground: true, path: `${outDir}/f${String(i).padStart(3, '0')}.png` });
  }
  await b.close();
})();
