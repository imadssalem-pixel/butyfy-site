const {chromium}=require('playwright');const fs=require('fs');
const T=JSON.parse(fs.readFileSync('/home/user/gen/tips.json'));
const esc=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;');
const skin='#F2C9A8',hair='#3B2A24';
function art(k,c){
 const head=`<ellipse cx="200" cy="215" rx="92" ry="112" fill="${skin}"/>`;
 const hairBack=`<path d="M95 210 C80 90 320 60 305 210 L318 330 C290 300 290 250 292 215 C270 150 130 150 108 215 C110 250 110 300 82 330 Z" fill="${hair}"/>`;
 const closedEyes=`<path d="M152 215 q18 12 36 0" stroke="#3B2A24" stroke-width="5" fill="none" stroke-linecap="round"/><path d="M212 215 q18 12 36 0" stroke="#3B2A24" stroke-width="5" fill="none" stroke-linecap="round"/>`;
 const smile=`<path d="M180 275 q20 16 40 0" stroke="#B5524F" stroke-width="5" fill="none" stroke-linecap="round"/>`;
 const band=`<path d="M112 150 C150 100 250 100 288 150" stroke="#fff" stroke-width="22" fill="none" stroke-linecap="round"/>`;
 const face=`${hairBack}${head}${band}`;
 if(k==='mask') return `${face}<path d="M125 170 C125 120 275 120 275 170 L272 270 C265 320 135 320 128 270 Z" fill="#fff" opacity=".93"/><ellipse cx="170" cy="215" rx="20" ry="9" fill="${skin}"/><ellipse cx="230" cy="215" rx="20" ry="9" fill="${skin}"/>${closedEyes}<ellipse cx="200" cy="282" rx="18" ry="8" fill="${skin}"/>${smile}<circle cx="320" cy="120" r="10" fill="#fff" opacity=".6"/><circle cx="80" cy="300" r="7" fill="#fff" opacity=".6"/>`;
 if(k==='face') return `${face}${closedEyes}<circle cx="160" cy="250" r="12" fill="#E9A69A" opacity=".6"/><circle cx="240" cy="250" r="12" fill="#E9A69A" opacity=".6"/>${smile}<path d="M300 300 l20 -60 l20 60 z" fill="#fff" opacity=".85"/><rect x="306" y="300" width="28" height="60" rx="6" fill="#fff"/>`;
 if(k==='hair') return `<path d="M90 200 C70 80 330 80 310 200 L340 400 C300 370 290 330 292 260 C270 160 130 160 108 260 C110 330 100 370 60 400 Z" fill="${hair}"/>${head.replace('cy="215"','cy="225"')}<path d="M110 200 C130 110 270 110 290 200 C260 160 140 160 110 200Z" fill="${hair}"/>${closedEyes.replace(/215/g,'232')}${smile.replace('275','288')}<path d="M70 380 q20 -40 0 -80 M330 380 q-20 -40 0 -80" stroke="#fff" stroke-width="4" fill="none" opacity=".6"/>`;
 if(k==='eye') return `<ellipse cx="200" cy="215" rx="150" ry="80" fill="#fff"/><circle cx="200" cy="215" r="52" fill="#6B4A3A"/><circle cx="200" cy="215" r="24" fill="#1F1B2E"/><circle cx="212" cy="203" r="9" fill="#fff"/>${[...Array(9)].map((_,i)=>{const a=Math.PI*(1.1+i*0.1);const x1=200+150*Math.cos(a)*0.98,y1=215+80*Math.sin(a)*0.98;return `<path d="M${x1} ${y1} q${(x1-200)*0.15} -40 ${(x1-200)*0.3} -55" stroke="#1F1B2E" stroke-width="7" fill="none" stroke-linecap="round"/>`}).join('')}`;
 if(k==='drop') return `<path d="M200 70 C200 70 110 200 110 260 a90 90 0 0 0 180 0 C290 200 200 70 200 70Z" fill="#fff" opacity=".95"/><path d="M160 250 a40 40 0 0 0 40 40" stroke="${c}" stroke-width="10" fill="none" stroke-linecap="round" opacity=".5"/>`;
 if(k==='sun') return `<circle cx="200" cy="215" r="80" fill="#FFE08A"/>${[...Array(12)].map((_,i)=>{const a=i*Math.PI/6;return `<line x1="${200+105*Math.cos(a)}" y1="${215+105*Math.sin(a)}" x2="${200+140*Math.cos(a)}" y2="${215+140*Math.sin(a)}" stroke="#FFE08A" stroke-width="12" stroke-linecap="round"/>`}).join('')}`;
 if(k==='perfume') return `<rect x="180" y="70" width="40" height="40" rx="6" fill="#fff"/><rect x="190" y="108" width="20" height="22" fill="#fff" opacity=".8"/><rect x="120" y="128" width="160" height="200" rx="34" fill="#fff" opacity=".95"/><rect x="145" y="200" width="110" height="50" rx="10" fill="${c}" opacity=".25"/><circle cx="300" cy="90" r="8" fill="#fff" opacity=".6"/><circle cx="325" cy="70" r="5" fill="#fff" opacity=".6"/><circle cx="320" cy="110" r="6" fill="#fff" opacity=".6"/>`;
}
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1000,height:1500}});
for(const x of T){const c=x.color;
await p.setContent(`<html><body style="margin:0;width:1000px;height:1500px;font-family:Inter,Helvetica,Arial,sans-serif;background:#FBF6F8;display:flex;flex-direction:column">
<div style="background:${c};height:560px;display:flex;align-items:center;justify-content:center;position:relative"><svg width="500" height="540" viewBox="0 0 400 430">${art(x.art,c)}</svg>
<div style="position:absolute;top:44px;left:60px;font-size:30px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:#fff;opacity:.9">${esc(x.tag)}</div></div>
<div style="padding:56px 70px 0;flex:1"><div style="font-size:70px;font-weight:800;line-height:1.08;color:#1F1B2E">${esc(x.title)}</div>
<ol style="margin:40px 0 0;padding:0;list-style:none;counter-reset:s">${x.steps.map((s,i)=>`<li style="display:flex;gap:24px;align-items:flex-start;margin-bottom:22px;font-size:36px;line-height:1.3;color:#333"><span style="flex:0 0 54px;height:54px;border-radius:50%;background:${c};color:#fff;font-weight:800;font-size:30px;display:flex;align-items:center;justify-content:center">${i+1}</span><span style="padding-top:6px">${esc(s)}</span></li>`).join('')}</ol></div>
<div style="height:150px;display:flex;align-items:center;justify-content:space-between;padding:0 70px;border-top:2px solid #eee">
<div style="font-size:64px;font-weight:800;color:#1F1B2E"><span style="color:#C42563">●</span> Butyfy</div>
<div style="font-size:34px;color:#555;font-weight:600">More tips at butyfy.com</div></div></body></html>`);
await p.screenshot({path:`/mnt/project-files/butyfy-site/pinterest/tips/${x.slug}.png`});}
await b.close();})();
