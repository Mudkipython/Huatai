'use strict';
(()=>{
 const hero=document.querySelector('.hero');
 const title=hero.querySelector('h2'),info=hero.querySelector('p'),badge=hero.querySelector('.eyebrow');
 const m=location.hash.match(/^#paper=([\w-]{43})$/);
 if(m){
   history.replaceState(null,'',location.pathname);
   sessionStorage.setItem('paperKey',m[1]);
 }
 const token=sessionStorage.getItem('paperKey');
 const main=document.querySelector('main'), nav=document.querySelector('nav');
 nav.hidden=true;
 const endpoint='https://huatai-paper-feed.onrender.com/today';
 const digest=async text=>crypto.subtle.digest('SHA-256',new TextEncoder().encode(text));
 const hex=b=>Array.from(new Uint8Array(b),v=>v.toString(16).padStart(2,'0')).join('');
 let reader, keyBytes, running=false;
 el('lock').onclick=()=>{sessionStorage.removeItem('paperKey');location.reload()};
 async function unlock(e){
   e.preventDefault();
   const password=el('pass').value.trim();
   el('pass').value='';
   const candidate=hex(await digest('read:'+password));
   if(hex(await digest(candidate))!=='4cd0aca9de6bbc201e8f9bb4fdc10b3c259e9f5d89a3e5d753b244c456dd0c2e'){
     el('problem').textContent='密码不正确，请重试。';return;
   }
   keyBytes=await crypto.subtle.importKey('raw',await digest('key:'+password),'AES-GCM',false,['decrypt']);
   reader=candidate;
   start();
 }
 async function mobile(){
   const local=new Date(Date.now()+28800000);
   const t=local.toISOString().slice(11,16);
   const closed=t>='09:50'||[0,6].includes(local.getUTCDay());
   if(closed||t<'09:31')return {date:today(),server:local.toISOString().replace('Z','+08:00'),state:closed?'closed':'before'};
   const r=await fetch(endpoint,{headers:{Authorization:'Bearer '+reader},cache:'no-store',signal:AbortSignal.timeout(10000)});
   if(r.status!==200)throw Error();
   const bytes=Uint8Array.from(atob(await r.text()),c=>c.charCodeAt(0));
   const data=await crypto.subtle.decrypt({name:'AES-GCM',iv:bytes.slice(0,12)},keyBytes,bytes.slice(12));
   return JSON.parse(new TextDecoder().decode(data));
 }
 let pick=null;
 const fill=el('fill');
 fill.onclick=()=>{if(pick){edit(null);el('symbol').value=pick.code}};
 const busy=()=>records.some(r=>!r.exit||r.date===today());
 function clearPick(){pick=null;fill.hidden=true}
 window.addEventListener('positions',()=>{
   if(busy()){
     clearPick();
     title.textContent='暂停新增买入';
     info.textContent='已有持仓或今日已有买入记录。每天最多一笔。';
   }else if(token||reader)update();
   else title.textContent='等待连接 Instabox';
 });

 const states={closed:'当前不在入场时段',before:'交易日 09:45 扫描',waiting:'等待 09:45 行情',stale:'行情不完整，暂停模拟入场',none:'今日无符合条件的信号',blocked:'报价过期或涨停，跳过',expired:'今日入场窗口已结束'};
 let expiry;
 function pause(){
  clearPick();
  title.textContent='连接中断，暂停提示';
  badge.textContent='私人信号 / OFFLINE';
  info.textContent='等待新行情，页面会自动重试。不要依据旧信号补买。';
 }
 async function update(){
  if(running)return;
  running=true;
  try{
   let d;
   if(token){
     const r=await fetch('http://127.0.0.1:18461/api/today',{headers:{Authorization:'Bearer '+token},cache:'no-store',signal:AbortSignal.timeout(5000)});
     if(!r.ok)throw Error();
     d=await r.json();
   }else d=await mobile();
   const server=Date.parse(d.server),age=Date.now()-server;
   if(!Number.isFinite(server)||age>45000||age< -10000||d.date!==today())throw Error();
   clearTimeout(expiry);
   badge.textContent='模拟买入 · V0 / 北京时间　'+d.server.slice(11,19);
   const end=Date.parse(d.date+'T09:50:00+08:00');
   clearPick();
   if(busy()){
     title.textContent='暂停新增买入';
     info.textContent='已有持仓或今日已有买入记录。每天最多一笔。';
   }else if(d.state==='ready'&&d.pick&&Date.now()<end&&server<end&&server>=end-300000){
     const s=d.pick;
     pick=s;fill.hidden=false;
     title.textContent='模拟买入 · '+s.code+' '+s.name;
     info.textContent=s.quote.slice(8,10)+':'+s.quote.slice(10,12)+':'+s.quote.slice(12)+' 参考价 ¥'+s.price.toFixed(2)+' · 封板模型分数 '+(100*s.score).toFixed(1)+'%（非获利概率）。仅空仓时练习一笔，涨停或错过 09:50 跳过。';
     expiry=setTimeout(pause,Math.min(30000,45000-age,end-Date.now()));
   }else{
     title.textContent=states[d.state]||'暂停模拟入场';
     info.textContent=(d.coverage!==undefined?'行情覆盖 '+d.coverage+'/'+d.total+' · '+d.asof.slice(11,19)+' 快照。':'')+'只在交易日操作，未收到有效信号保持空仓。';
   }
  }catch{pause()}finally{running=false}
 }
 function start(){
   main.hidden=nav.hidden=el('lock').hidden=false;
   el('unlock').hidden=true;
   update();
   setInterval(update,15000);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden){pause();update()}});
 }
 if(token)start();
 else{el('unlock').hidden=false;el('unlock').onsubmit=unlock}
})();
