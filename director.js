// Prompt -> scene JSON. Set window.DIRECTOR_URL to an LLM backend later; local rules work offline.
async function direct(prompt,style){
if(window.DIRECTOR_URL){const r=await fetch(DIRECTOR_URL,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt,style})});return r.json()}
const ss=(prompt.match(/[^.!?\n]+[.!?]?/g)||[]).map(s=>s.trim()).filter(Boolean);
return{style,scenes:ss.map(s=>{const els=[],tk=s.split(/\s+/),seen=new Set();
tk.forEach((w,i)=>{if(els.length>=2)return;const cw=w.toLowerCase().replace(/[^a-z]/g,'');const h=KW.find(k=>k[0].test(cw)&&cw.length>2);if(h&&!seen.has(h[1])){seen.add(h[1]);els.push({t:'meta',k:h[1],w:i,label:cw.toUpperCase()})}});
const m=s.match(/(\$?)(\d[\d,.]*)\s?(%|million|billion|k)?/i);
if(m){const n=parseFloat(m[2].replace(/,/g,''));const wi=tk.findIndex(w=>w.includes(m[2]));if(m[3]=='%')els.push({t:'pie',v:n/100,label:n+'%',w:wi});else els.push({t:'counter',from:0,to:n,prefix:m[1],suffix:m[3]?' '+m[3]:'',label:'',w:wi})}
const kw=s.match(/\b(tax|taxes|debt|loss|banned|illegal|scam)\b/i);if(kw&&els.length<3)els.push({t:'stamp',text:kw[1].toUpperCase(),w:tk.findIndex(w=>w.toLowerCase().includes(kw[1].toLowerCase()))});
if(!els.length)els.push({t:'title',text:tk.slice(0,3).join(' ').toUpperCase()});
return{say:s,els}})}}
