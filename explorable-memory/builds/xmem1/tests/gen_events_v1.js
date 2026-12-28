// Makes the event files. sim.txt comes from the simulator page's own sensor code.
const fs=require('fs');const h=fs.readFileSync(process.argv[2],'utf8');
const m=h.match(/<script id="model">([\s\S]*?)<\/script>/)[1];
const out=new Function(m+`const E=[];record=function(S,s,v){E.push([S.t-32400,s,v]);S.cur[s]=v};
const S=fresh();SEN.forEach((_,s)=>record(S,s,S.cur[s]));for(let i=0;i<20000;i++)second(S);return E`)();
const w=(f,E)=>fs.writeFileSync(f,E.map(e=>e.join(' ')).join('\n')+'\n');w('events_sim.txt',out);
let z=99;const R=k=>(z=(z*16807)%2147483647)%k;
let E=[],t=0;for(let i=0;i<9000;i++){t+=R(3)?0:1+R(4);if(!R(900))t+=R(5000);E.push([t,R(3)?R(3):R(8),R(256)])}w('events_random.txt',E);
E=[];for(let t=0;t<40000;t++)if(t===0||t===9000)for(let s=0;s<(t?8:1);s++)E.push([t,s,s+(t?1:0)]);E.push([40000,0,200]);w('events_quiet.txt',E);
E=[];for(let t=0;t<1500;t++)for(let s=0;s<8;s++)E.push([t,s,(t*7+s)&255]);w('events_flood.txt',E);
