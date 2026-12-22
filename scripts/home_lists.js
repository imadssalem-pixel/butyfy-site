// Makes dist/data/home-<region>.json from dist/data/catalog.json + offers-<region>.json by running the home page's own
// script (src/index.html), so the product order rules are written only once. Called by build_site.py.
const fs = require('fs'), vm = require('vm');
const html = fs.readFileSync('src/index.html', 'utf8');
const code = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
let homeFile;
const window = { BUTYFY_BUILD: (f) => { homeFile = f; } };
vm.runInNewContext(code, { window, Intl, URLSearchParams, console });
if (!homeFile) throw new Error('src/index.html did not hand over homeFile');
const read = (n) => JSON.parse(fs.readFileSync(`dist/data/${n}.json`, 'utf8'));
for (const rg of process.argv.slice(2)) {
  const out = JSON.stringify(homeFile(read('catalog'), read('offers-' + rg), rg));
  fs.writeFileSync(`dist/data/home-${rg}.json`, out);
  console.log(`Home file ${rg}: ${Math.round(out.length / 1024)} KB`);
}
