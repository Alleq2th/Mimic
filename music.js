// Generative lo-fi synth pulse (no audio files needed), routed to speakers + export.
const Music=(()=>{let id,i=0;const bass=[55,0,55,0,65.4,0,49,0],pad=[220,261.6,196,246.9];
return{start(){i=0;id=setInterval(()=>{const s=i%8;if(s%4==0)SFX.kick();if(bass[s])SFX.tone(bass[s]*2,.28,'triangle',.1);if(s%2)SFX.hat();if(i%32==0)[1,1.19,1.5].forEach(r=>SFX.tone(pad[(i/32|0)%4]*r,2.4,'sine',.02));i++},312)},stop(){clearInterval(id)}}})();
