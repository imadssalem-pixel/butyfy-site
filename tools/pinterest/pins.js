const {chromium}=require('playwright');const fs=require('fs');
const pins=JSON.parse(fs.readFileSync('/home/user/gen/pins.json'));
const esc=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1000,height:1500}});
const pal=['#C42563','#1F1B2E','#7A2E8E','#0F6E5C'];
for(const [i,x] of pins.entries()){const c=pal[i%pal.length];
await p.setContent(`<html><body style="margin:0;width:1000px;height:1500px;font-family:Inter,Helvetica,Arial,sans-serif;background:#FBF6F8;display:flex;flex-direction:column">
<div style="flex:1;background:${c};color:#fff;padding:110px 80px 0;display:flex;flex-direction:column">
<div style="font-size:34px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;opacity:.85">${esc(x.tag)}</div>
<div style="font-size:96px;font-weight:800;line-height:1.05;margin-top:40px">${esc(x.title)}</div>
<div style="font-size:44px;line-height:1.3;margin-top:44px;opacity:.92">${esc(x.sub)}</div>
<div style="margin-top:auto;margin-bottom:90px;font-size:40px;font-weight:700;background:#fff;color:${c};align-self:flex-start;padding:22px 40px;border-radius:999px">Compare prices across stores →</div></div>
<div style="height:260px;display:flex;align-items:center;justify-content:space-between;padding:0 80px">
<div style="font-size:84px;font-weight:800;color:#1F1B2E"><span style="color:#C42563">●</span> Butyfy</div>
<div style="font-size:40px;color:#555;font-weight:600">butyfy.com</div></div></body></html>`);
await p.screenshot({path:`/mnt/project-files/butyfy-site/pinterest/${String(i+1).padStart(2,'0')}-${x.slug}.png`});}
await b.close();})();
