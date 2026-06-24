const fs = require('fs');
const path = require('path');

function patchFile(filePath) {
  if (!fs.existsSync(filePath)) return;

  const original = fs.readFileSync(filePath, 'utf8');

  const patched = original
    .replaceAll('a?.valueOf()', '(a == null ? void 0 : a.valueOf())')
    .replaceAll('b?.valueOf()', '(b == null ? void 0 : b.valueOf())');

  if (patched === original) return;

  fs.writeFileSync(filePath, patched, 'utf8');
  process.stdout.write(`patched: ${filePath}\n`);
}

function main() {
  const distDir = path.join(__dirname, '..', 'node_modules', 'vue-router', 'dist');
  if (!fs.existsSync(distDir)) return;

  patchFile(path.join(distDir, 'vue-router.esm-browser.js'));
  patchFile(path.join(distDir, 'vue-router.cjs'));
  patchFile(path.join(distDir, 'vue-router.mjs'));

  for (const name of fs.readdirSync(distDir)) {
    if (name.startsWith('devtools-') && name.endsWith('.mjs')) {
      patchFile(path.join(distDir, name));
    }
  }
}

main();
