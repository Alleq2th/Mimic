// MIMIC Visual Metaphor & Kinetic Graphics Engine (v2)
// Literal on-screen vector graphics paired with frame-accurate Web Audio sound effects.
const R=(c,x,y,w,h,r)=>{c.beginPath();c.roundRect(x,y,w,h,r)},
      E=(c,x,y,rx,ry)=>{c.beginPath();c.ellipse(x,y,rx,ry,0,0,Math.PI*2)},
      L=(c,p,z)=>{c.beginPath();p.forEach((q,i)=>i?c.lineTo(q[0],q[1]):c.moveTo(q[0],q[1]));if(z)c.closePath();c.stroke()},
      A=(c,a)=>{c.save();c.globalAlpha=a};

const lockD=o=>(c,p,S)=>{
  const s=o?p:1-p;
  c.lineWidth=7;c.strokeStyle=S.fg;
  c.beginPath();c.arc(0,-10-s*20,28,Math.PI,0);
  if(s<.5)c.lineTo(28,-10);
  c.moveTo(-28,-10-s*20);c.lineTo(-28,-10);c.stroke();
  R(c,-45,-10,90,75,12);c.fillStyle=S.ac;c.fill();c.stroke();
  c.fillStyle=S.bg;E(c,0,22,8,8);c.fill();c.fillRect(-4,24,8,20);
};

const chart=(pts,col)=>(c,p,S)=>{
  c.strokeStyle=S[col];c.fillStyle=S[col];c.lineWidth=7;c.lineCap='round';c.lineJoin='round';
  const n=(pts.length-1)*p,k=Math.floor(n);
  const q=pts.slice(0,k+1);
  if(k<pts.length-1){
    const f=n-k;
    q.push([pts[k][0]+(pts[k+1][0]-pts[k][0])*f,pts[k][1]+(pts[k+1][1]-pts[k][1])*f]);
  }
  L(c,q);
  const e=q[q.length-1];
  c.save();c.shadowColor=S[col];c.shadowBlur=20;E(c,e[0],e[1],10,10);c.fill();c.restore();
};

const META = {
  // Security & Systems
  door: {
    sfx: 'creak',
    d: (c, p, S) => {
      c.strokeStyle=S.fg;c.lineWidth=5;
      c.strokeRect(-50,-90,100,180);
      const o=Math.cos(p*1.3);
      // Light spill through opening
      A(c, 0.4*p);
      c.fillStyle=S.ac;
      c.beginPath();c.moveTo(-50,-90);c.lineTo(-50+100*o,-90+20*(1-o));c.lineTo(-50+100*o,90-20*(1-o));c.lineTo(-50,90);c.fill();
      c.restore();
      // Door panel
      A(c, 0.95);
      c.fillStyle=S.bg;c.strokeStyle=S.ac;c.lineWidth=4;
      c.beginPath();c.moveTo(-50,-90);c.lineTo(-50+100*o,-90+20*(1-o));c.lineTo(-50+100*o,90-20*(1-o));c.lineTo(-50,90);c.closePath();c.fill();c.stroke();
      // Doorknob
      E(c,-50+80*o,10,6,6);c.fillStyle=S.ac;c.fill();
      c.restore();
    }
  },
  lock: { sfx: 'click', d: lockD(0) },
  unlock: { sfx: 'click', d: lockD(1) },
  shield: {
    sfx: 'pop',
    d: (c, p, S) => {
      const P=[[-65,-80],[65,-80],[65,0],[0,95],[-65,0]];
      A(c, 0.25*p);c.fillStyle=S.ac;c.beginPath();P.forEach((q,i)=>i?c.lineTo(...q):c.moveTo(...q));c.fill();c.restore();
      c.lineWidth=6;c.strokeStyle=S.ac;L(c,P,1);
      // Animated Checkmark
      if(p>0.3){
        const cp=Math.min(1,(p-0.3)/0.7);
        c.lineWidth=8;c.strokeStyle=S.fg;c.lineCap='round';
        const a=[-28,5], b=[-6,30], d=[35,-22];
        const l=(u,v,k)=>[u[0]+(v[0]-u[0])*k,u[1]+(v[1]-u[1])*k];
        L(c, cp<0.5?[a,l(a,b,cp*2)]:[a,b,l(b,d,(cp-0.5)*2)]);
      }
    }
  },
  firewall: {
    sfx: 'hit',
    d: (c, p, S) => {
      c.strokeStyle=S.ac2;c.lineWidth=3;
      const h=140*p;
      c.strokeRect(-70,70-h,140,h);
      for(let y=0;y<h;y+=24){
        c.beginPath();c.moveTo(-70,70-y);c.lineTo(70,70-y);c.stroke();
        const offset=(y/24)%2*20;
        for(let x=-70+offset;x<70;x+=40){
          c.beginPath();c.moveTo(x,70-y);c.lineTo(x,Math.min(70,70-y+24));c.stroke();
        }
      }
      if(p>0.8){
        c.fillStyle=S.ac2;c.font='bold 22px Inter,sans-serif';c.textAlign='center';
        c.fillText('DEFENDED',0,10);
      }
    }
  },
  server: {
    sfx: 'pop',
    d: (c, p, S, t) => {
      for(let i=0;i<3;i++){
        R(c,-65,-85+i*60,130,50,8);c.strokeStyle=S.fg;c.lineWidth=4;c.stroke();
        // Blinking server LEDs
        for(let l=0;l<3;l++){
          A(c,0.3+0.7*Math.abs(Math.sin(t*5+i+l*2)));
          c.fillStyle=l==0?S.ac:S.ac2;E(c,42-l*14,-60+i*60,4,4);c.fill();c.restore();
        }
        // Drive slots
        c.fillStyle=S.fg;c.fillRect(-52,-63+i*60,60,6);
      }
    }
  },
  terminal: {
    sfx: 'type',
    d: (c, p, S, t) => {
      R(c,-75,-65,150,130,10);c.strokeStyle=S.ac;c.lineWidth=4;c.fillStyle=S.bg;c.fill();c.stroke();
      c.fillStyle=S.fg;c.font='16px monospace';c.textAlign='left';
      c.fillText('> sudo run', -60, -35);
      if(p>0.4) c.fillText('> breach: 0', -60, -10);
      if(p>0.7) c.fillText('> access: OK', -60, 15);
      // Blinking cursor
      if(Math.sin(t*8)>0){c.fillRect(40,2,8,16);}
    }
  },

  // Money, Finance & Growth
  coins: {
    sfx: 'coin',
    d: (c, p, S) => {
      const n=Math.ceil(p*10);
      for(let i=0;i<n;i++){
        const y=60-i*14;
        c.fillStyle=S.ac;E(c,0,y,55,16);c.fill();
        c.strokeStyle=S.bg;c.lineWidth=3;c.stroke();
        c.fillStyle=S.fg;E(c,0,y-2,44,11);c.stroke();
      }
    }
  },
  cash: {
    sfx: 'coin',
    d: (c, p, S) => {
      c.lineWidth=4;c.strokeStyle=S.ac;c.fillStyle=S.bg;
      for(let i=0;i<3;i++){
        c.save();c.rotate((i-1)*0.15*p);
        R(c,-60,-35,120,70,8);c.fill();c.stroke();
        E(c,0,0,18,18);c.stroke();
        c.fillStyle=S.ac;c.font='bold 22px Inter,sans-serif';c.textAlign='center';
        c.fillText('$',0,7);c.restore();
      }
    }
  },
  chartup: { sfx: 'whoosh', d: chart([[-75,60],[-35,25],[-10,40],[30,-20],[75,-65]], 'ac') },
  chartdown: { sfx: 'alarm', d: chart([[-75,-60],[-35,-20],[-10,-35],[25,30],[75,65]], 'ac2') },
  chain: {
    sfx: 'clank',
    d: (c, p, S) => {
      c.lineWidth=10;c.strokeStyle=S.fg;
      const g=Math.max(0,p-0.4)*55;
      for(let i=0;i<4;i++){
        const x=-80+i*52+(i>1?g:-g);
        E(c,x,0,28,16);c.stroke();
      }
      if(p>0.4){
        // Spark particles on snap
        c.fillStyle=S.ac2;
        for(let s=0;s<6;s++){
          E(c,Math.sin(s*2)*g*1.2,Math.cos(s*2)*g,4,4);c.fill();
        }
      }
    }
  },

  // Tech, Gadgets & Attention
  phone: {
    sfx: 'pop',
    d: (c, p, S) => {
      R(c,-45,-85,90,170,16);c.strokeStyle=S.fg;c.lineWidth=5;c.fillStyle=S.bg;c.fill();c.stroke();
      // Camera punch-hole
      E(c,0,-73,4,4);c.fillStyle=S.fg;c.fill();
      // Interface notification pill
      R(c,-35,-55+p*30,70,30,8);c.fillStyle=S.ac;c.fill();
      // Home indicator bar
      c.fillRect(-20,72,40,4);
    }
  },
  magnify: {
    sfx: 'pop',
    d: (c, p, S, t) => {
      c.translate(Math.sin(t*3)*15, Math.cos(t*2.5)*10);
      c.lineWidth=6;c.strokeStyle=S.ac;
      E(c,-12,-12,42,42);c.stroke();
      // Glass sheen
      A(c,0.3);c.fillStyle=S.ac;E(c,-12,-12,40,40);c.fill();c.restore();
      // Handle
      c.lineWidth=9;c.lineCap='round';
      L(c,[[18,18],[58,58]]);
    }
  },
  globe: {
    sfx: 'whoosh',
    d: (c, p, S, t) => {
      c.strokeStyle=S.ac;c.lineWidth=4;
      E(c,0,0,72,72);c.stroke();
      for(let k=0;k<3;k++){
        E(c,0,0,72*Math.abs(Math.cos(t*0.8+k*1.1)),72);c.stroke();
      }
      L(c,[[-72,0],[72,0]]);
      L(c,[[-60,-36],[60,-36]]);
      L(c,[[-60,36],[60,36]]);
    }
  },
  target: {
    sfx: 'hit',
    d: (c, p, S) => {
      c.lineWidth=4;c.strokeStyle=S.ac2;
      for(let r=75;r>=25;r-=25){E(c,0,0,r*p,r*p);c.stroke()}
      c.fillStyle=S.ac2;E(c,0,0,12*p,12*p);c.fill();
      // Crosshairs
      L(c,[[-85,0],[85,0]]);L(c,[[0,-85],[0,85]]);
    }
  },
  rocket: {
    sfx: 'whoosh',
    d: (c, p, S, t) => {
      c.save();c.translate(0,(1-p)*40);
      c.lineWidth=5;c.strokeStyle=S.fg;c.fillStyle=S.bg;
      // Rocket fuselage
      c.beginPath();c.moveTo(0,-75);c.quadraticCurveTo(35,-20,25,35);c.lineTo(-25,35);c.quadraticCurveTo(-35,-20,0,-75);c.closePath();c.fill();c.stroke();
      // Window
      E(c,0,-20,12,12);c.fillStyle=S.ac;c.fill();c.stroke();
      // Flame exhaust
      const fh=35+Math.sin(t*18)*15;
      c.fillStyle=S.ac2;c.beginPath();c.moveTo(-18,37);c.lineTo(0,37+fh);c.lineTo(18,37);c.fill();
      c.restore();
    }
  },

  // Abstract & High-Impact Metaphors
  bulb: {
    sfx: 'ding',
    d: (c, p, S) => {
      c.save();c.shadowColor=S.ac;c.shadowBlur=40*p;
      E(c,0,-20,40,40);c.strokeStyle=S.ac;c.lineWidth=5;c.stroke();
      A(c,0.85*p);c.fillStyle=S.ac;c.fill();c.restore();
      // Base
      R(c,-18,22,36,26,4);c.fillStyle=S.fg;c.fill();
    }
  },
  lightning: {
    sfx: 'hit',
    d: (c, p, S) => {
      c.fillStyle=S.ac;c.shadowColor=S.ac;c.shadowBlur=30*p;
      const P=[[15,-80],[-35,5],[-5,5],[-20,80],[40,-5],[10,-5]];
      c.beginPath();P.forEach((q,i)=>i?c.lineTo(...q):c.moveTo(...q));c.closePath();c.fill();
    }
  },
  warn: {
    sfx: 'alarm',
    d: (c, p, S, t) => {
      c.strokeStyle=S.ac2;c.lineWidth=6;c.fillStyle=S.ac2;
      L(c,[[0,-80],[75,55],[-75,55]],1);
      c.font='bold 72px Inter,sans-serif';c.textAlign='center';
      c.fillText('!',0,24+Math.sin(t*12)*3);
    }
  },
  clock: {
    sfx: 'tick',
    d: (c, p, S) => {
      E(c,0,0,74,74);c.strokeStyle=S.fg;c.lineWidth=5;c.stroke();
      c.save();c.rotate(p*Math.PI*4);
      c.lineWidth=5;c.lineCap='round';
      L(c,[[0,0],[0,-52]]);c.restore();
      E(c,0,0,6,6);c.fillStyle=S.ac;c.fill();
    }
  },
  brain: {
    sfx: 'pop',
    d: (c, p, S, t) => {
      c.strokeStyle=S.ac;c.lineWidth=4;
      const nodes=[[-40,-40],[40,-40],[-50,10],[50,10],[-25,55],[25,55],[0,-15]];
      nodes.forEach((n,i)=>{
        nodes.forEach((m,j)=>{if(i<j&&Math.hypot(n[0]-m[0],n[1]-m[1])<80)L(c,[n,m])});
        A(c,0.4+0.6*Math.abs(Math.sin(t*3+i)));
        c.fillStyle=S.fg;E(c,n[0],n[1],8,8);c.fill();c.restore();
      });
    }
  },
  hourglass: {
    sfx: 'tick',
    d: (c, p, S) => {
      c.strokeStyle=S.fg;c.lineWidth=5;
      L(c,[[-50,-70],[50,-70],[0,0],[-50,70],[50,70],[0,0]],1);
      // Falling sand
      c.fillStyle=S.ac;
      c.fillRect(-2,-2,4,45*p);
      c.beginPath();c.arc(0,68,25*p,Math.PI,0);c.fill();
    }
  },
  building: {
    sfx: 'pop',
    d: (c, p, S) => {
      c.strokeRect(-55,-85,110,170);c.strokeStyle=S.fg;c.lineWidth=4;
      for(let i=0;i<15;i++){
        A(c,i/15<p?1:0.2);c.fillStyle=S.ac;
        c.fillRect(-40+(i%3)*30,-70+Math.floor(i/3)*30,18,18);c.restore();
      }
    }
  },
  key: {
    sfx: 'click',
    d: (c, p, S) => {
      c.translate((1-p)*80,0);c.strokeStyle=S.ac;c.lineWidth=5;
      E(c,-45,0,24,24);c.stroke();
      L(c,[[-21,0],[65,0]]);L(c,[[42,0],[42,20]]);L(c,[[58,0],[58,16]]);
    }
  }
};

const KW = [
  [/door|gate|entrance|open/,'door'],
  [/unlock|breach|crack|bypass/,'unlock'],
  [/lock|locked|secure|encrypt/,'lock'],
  [/money|cash|dollars?|paid|profit|rich|revenue|wealth/,'cash'],
  [/coin|crypto|token|savings|piggy/,'coins'],
  [/chain|blockchain|bound|linked|shackle/,'chain'],
  [/shield|protect|defend|safe|security/,'shield'],
  [/firewall|barrier|wall|block/,'firewall'],
  [/server|database|data|cloud|host|rack/,'server'],
  [/terminal|code|cli|script|command/,'terminal'],
  [/world|global|internet|web|network/,'globe'],
  [/grow|rise|increase|boost|gain|scale/,'chartup'],
  [/fall|drop|crash|decline|lose|loss|debt/,'chartdown'],
  [/phone|app|mobile|text|message|feed/,'phone'],
  [/search|find|look|scan|discover|check/,'magnify'],
  [/target|aim|goal|focus|bullseye/,'target'],
  [/rocket|launch|scale|moon|fast/,'rocket'],
  [/idea|think|smart|learn|trick|loophole|secret/,'bulb'],
  [/lightning|shock|speed|fast|electric/,'lightning'],
  [/danger|warning|scam|risk|hack|attack|virus|illegal/,'warn'],
  [/time|clock|hours?|deadline|years?|days?/,'clock'],
  [/brain|ai|algorithm|neural|mind/,'brain'],
  [/wait|delay|hourglass|patience/,'hourglass'],
  [/company|building|business|city|office|bank|founder/,'building'],
  [/key|password|login|access/,'key']
];
