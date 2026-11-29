const STYLES={neon:{bg:'#05060a',fg:'#ffffff',ac:'#ffd23f',ac2:'#ff4d5e',glow:1},chalk:{bg:'#0a0a0a',fg:'#eeeeee',ac:'#ffffff',ac2:'#999999',glow:.4},clean:{bg:'#ececee',fg:'#111111',ac:'#0a84ff',ac2:'#ff3b30',glow:0},game:{bg:'#10122a',fg:'#ffffff',ac:'#37e6ff',ac2:'#ff3fa4',glow:1}};
const ease=x=>{x=Math.min(1,Math.max(0,x));return 1+2.70158*Math.pow(x-1,3)+1.70158*Math.pow(x-1,2)};
const lin=x=>Math.min(1,Math.max(0,x));
function plan(p){let T=0;p.scenes.forEach(s=>{const w=s.say.split(/\s+/);s.hl=w.map(x=>x[0]=='*');s.words=w.map(x=>x.replace(/\*/g,''));const pw=(STYLES[p.style]||{}).pw||.36;s.dur=Math.max(2.8,w.length*pw+.6);s.t0=T;T+=s.dur;s.els.forEach((e,i)=>{if(e.w!=null&&e.w>=0)e.at=.2+e.w*(s.dur-.6)/w.length;else if(e.at==null)e.at=.3+i*.8})});p.total=T;return p}
function fit(ctx,txt,size,max,wt='800'){ctx.font=`${wt} ${size}px Inter,Arial,sans-serif`;while(ctx.measureText(txt).width>max&&size>14){size-=2;ctx.font=`${wt} ${size}px Inter,Arial,sans-serif`}}
function draw(ctx,p,t){const S=STYLES[p.style]||STYLES.neon,W=540,H=960;
ctx.setTransform(1,0,0,1,0,0);ctx.shadowBlur=0;ctx.fillStyle=S.bg;ctx.fillRect(0,0,W,H);
ctx.strokeStyle=S.fg+'12';ctx.lineWidth=1;const off=(t*12)%40;for(let x=0;x<W;x+=40){ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,H);ctx.stroke()}for(let y=-40+off;y<H;y+=40){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(W,y);ctx.stroke()}
const s=p.scenes.find(s=>t>=s.t0&&t<s.t0+s.dur)||p.scenes[p.scenes.length-1],lt=Math.min(t-s.t0,s.dur),n=s.els.length,slot=Math.min(220,560/n);
ctx.textAlign='center';ctx.textBaseline='middle';
s.els.forEach((e,i)=>{const a=ease((lt-e.at)/.45);if(a<=0)return;const cx=W/2,cy=170+slot*(i+.5);
ctx.save();ctx.translate(cx,cy);ctx.scale(a,a);ctx.globalAlpha=lin(a);ctx.shadowColor=S.ac;ctx.shadowBlur=S.glow*18;
if(e.t=='title'){ctx.fillStyle=S.fg;fit(ctx,e.text,58,480);ctx.fillText(e.text,0,0)}
else if(e.t=='counter'){const v=e.from+(e.to-e.from)*lin((lt-e.at)/1.2);ctx.fillStyle=S.ac;fit(ctx,(e.prefix||'')+Math.round(v).toLocaleString()+(e.suffix||''),84,480);ctx.fillText((e.prefix||'')+Math.round(v).toLocaleString()+(e.suffix||''),0,0);if(e.label){ctx.fillStyle=S.fg;ctx.font='700 20px Inter,Arial';ctx.fillText(e.label.toUpperCase(),0,-70)}}
else if(e.t=='bar'){const w=400,v=e.v*lin((lt-e.at)/1);ctx.fillStyle=S.fg+'25';ctx.beginPath();ctx.roundRect(-w/2,-14,w,28,14);ctx.fill();ctx.fillStyle=S.ac;ctx.beginPath();ctx.roundRect(-w/2,-14,Math.max(28,w*v),28,14);ctx.fill();ctx.fillStyle=S.fg;ctx.font='700 22px Inter,Arial';ctx.fillText((e.label||'').toUpperCase()+'  '+Math.round(v*100)+'%',0,-42)}
else if(e.t=='pie'){const r=90,v=e.v*lin((lt-e.at)/1);ctx.fillStyle=S.ac2+'55';ctx.beginPath();ctx.arc(0,0,r,0,7);ctx.fill();ctx.fillStyle=S.ac;ctx.beginPath();ctx.moveTo(0,0);ctx.arc(0,0,r,-Math.PI/2,-Math.PI/2+v*Math.PI*2);ctx.fill();ctx.shadowBlur=0;ctx.fillStyle=S.fg;ctx.font='800 30px Inter,Arial';ctx.fillText(e.label||'',0,r+34)}
else if(e.t=='icon'){ctx.font='96px sans-serif';ctx.fillText(e.emoji||'⭐',0,0);if(e.label){ctx.fillStyle=S.fg;ctx.font='800 26px Inter,Arial';ctx.fillText(e.label.toUpperCase(),0,78)}}
else if(e.t=='meta'){const m=META[e.k],sc=Math.min(1.3,slot/200);if(m){ctx.save();ctx.scale(sc,sc);ctx.lineWidth=4;ctx.strokeStyle=S.ac;ctx.fillStyle=S.ac;ctx.lineJoin=ctx.lineCap='round';m.d(ctx,lin((lt-e.at)/1.1),S,lt);ctx.restore()}if(e.label){ctx.shadowBlur=0;ctx.fillStyle=S.fg;ctx.font='800 24px Inter,Arial';ctx.fillText(e.label,0,Math.min(125,slot/2-10))}}
else if(e.t=='stamp'){ctx.rotate(-.12);ctx.strokeStyle=S.ac2;ctx.fillStyle=S.ac2;ctx.lineWidth=6;fit(ctx,e.text,54,400,'900');const w=ctx.measureText(e.text).width+40;ctx.beginPath();ctx.roundRect(-w/2,-42,w,84,10);ctx.stroke();ctx.fillText(e.text,0,2)}
ctx.restore()});
ctx.shadowBlur=0;const k=Math.floor(Math.max(0,lt-.2)/((s.dur-.6)/s.words.length));const wi=Math.min(s.words.length-1,k);
ctx.fillStyle=s.hl[wi]?S.ac:S.fg;ctx.shadowColor='#000';ctx.shadowBlur=8;fit(ctx,s.words[wi],54,500);ctx.fillText(s.words[wi],W/2,850);
ctx.shadowBlur=0;ctx.fillStyle=S.ac;ctx.fillRect(0,H-6,W*t/p.total,6)}
function play(ctx,p,o={}){const t0=performance.now(),fired=new Set();if(!o.mute)Music.start();(function f(){const t=(performance.now()-t0)/1000;draw(ctx,p,t);
p.scenes.forEach((s,si)=>{if(t>=s.t0&&!fired.has('s'+si)){fired.add('s'+si);SFX.whoosh()}s.els.forEach((e,ei)=>{const k=si+'_'+ei;if(t>=s.t0+e.at&&!fired.has(k)){fired.add(k);const m={counter:'tick',stamp:'hit',bar:'pop',pie:'pop'};(SFX[e.sfx]||SFX[(e.t=='meta'&&META[e.k]&&META[e.k].sfx)||m[e.t]]||SFX.pop)()}})});
if(t<p.total)requestAnimationFrame(f);else{Music.stop();o.onEnd&&o.onEnd()}})()}
