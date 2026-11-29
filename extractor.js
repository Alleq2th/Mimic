// Reads an uploaded reference video in-browser: palette, orientation, pacing -> a style preset.
async function extractStyle(file){const v=document.createElement('video');v.muted=true;v.src=URL.createObjectURL(file);await new Promise(r=>v.onloadedmetadata=r);
const W=48,H=Math.max(8,Math.round(W*v.videoHeight/v.videoWidth)),c=document.createElement('canvas');c.width=W;c.height=H;const x=c.getContext('2d',{willReadFrequently:true}),N=Math.min(40,Math.max(6,Math.floor(v.duration*1.5))),px=[];let prev,cuts=0;
for(let i=0;i<N;i++){v.currentTime=Math.min(v.duration-.05,v.duration*i/N);await new Promise(r=>v.onseeked=r);x.drawImage(v,0,0,W,H);const d=x.getImageData(0,0,W,H).data;
if(prev){let s=0;for(let j=0;j<d.length;j+=4)s+=Math.abs(d[j]-prev[j])+Math.abs(d[j+1]-prev[j+1])+Math.abs(d[j+2]-prev[j+2]);if(s/(d.length/4)>90)cuts++}prev=d;for(let j=0;j<d.length;j+=12)px.push([d[j],d[j+1],d[j+2]])}
const lum=p=>.299*p[0]+.587*p[1]+.114*p[2],sat=p=>Math.max(...p)-Math.min(...p),avg=a=>[0,1,2].map(i=>a.reduce((s,p)=>s+p[i],0)/a.length),hx=a=>'#'+a.map(q=>Math.round(q).toString(16).padStart(2,'0')).join(''),
hue=p=>{const[r,g,b]=p,m=Math.max(r,g,b),n=Math.min(r,g,b),d=m-n;if(!d)return 0;return((m==r?((g-b)/d)%6:m==g?(b-r)/d+2:(r-g)/d+4)*60+360)%360};
const m=px.reduce((s,p)=>s+lum(p),0)/px.length,dark=m<128,sorted=[...px].sort((a,b)=>dark?lum(a)-lum(b):lum(b)-lum(a)),bg=avg(sorted.slice(0,Math.ceil(px.length*.4)));
const cand=px.filter(p=>lum(p)>90&&sat(p)>90).sort((a,b)=>sat(b)-sat(a));let ac=dark?[255,255,255]:[10,132,255],ac2=[255,77,94];
if(cand.length){ac=avg(cand.slice(0,Math.max(3,Math.floor(cand.length/10))));const h=hue(ac),o=cand.find(p=>{const d=Math.abs(hue(p)-h);return Math.min(d,360-d)>70});if(o)ac2=o}
const sceneSec=v.duration/(cuts+1);URL.revokeObjectURL(v.src);
return{bg:hx(bg),fg:dark?'#ffffff':'#111111',ac:hx(ac),ac2:hx(ac2),glow:dark?1:0,pw:Math.min(.42,Math.max(.28,sceneSec/10)),vertical:v.videoHeight>v.videoWidth}}
