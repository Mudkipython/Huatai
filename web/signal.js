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
   }else if(token)update();
   else title.textContent='等待连接 Instabox';
 });
 if(!token)return;
 const states={waiting:'等待 09:45 行情',stale:'行情不完整，暂停模拟入场',none:'今日无符合条件的信号',blocked:'报价过期或涨停，跳过',expired:'今日入场窗口已结束'};
 let expiry;
 function pause(){
  clearPick();
  title.textContent='连接中断，暂停提示';
  badge.textContent='私人信号 / OFFLINE';
  info.textContent='检查 SSH 窗口是否仍打开。不要依据旧信号补买。';
 }
 async function update(){
  try{
   const r=await fetch('http://127.0.0.1:18461/api/today',{headers:{Authorization:'Bearer '+token},cache:'no-store',signal:AbortSignal.timeout(5000)});
   if(!r.ok)throw Error();
   const d=await r.json(),server=Date.parse(d.server);
   if(!Number.isFinite(server)||Math.abs(Date.now()-server)>120000||d.date!==today())throw Error();
   clearTimeout(expiry);
   badge.textContent='模拟买入 · V0 / 北京时间　'+d.server.slice(11,19);
   const end=Date.parse(d.date+'T09:50:00+08:00');
   clearPick();
   if(busy()){
     title.textContent='暂停新增买入';
     info.textContent='已有持仓或今日已有买入记录。每天最多一笔。';
   }else if(d.state==='ready'&&d.pick&&Date.now()<end&&server<end){
     const s=d.pick;
     pick=s;fill.hidden=false;
     title.textContent='模拟买入 · '+s.code+' '+s.name;
     info.textContent=s.quote.slice(8,10)+':'+s.quote.slice(10,12)+':'+s.quote.slice(12)+' 参考价 ¥'+s.price.toFixed(2)+' · 封板模型分数 '+(100*s.score).toFixed(1)+'%（非获利概率）。仅空仓时练习一笔，涨停或错过 09:50 跳过。';
     expiry=setTimeout(pause,Math.min(35000,end-Date.now()));
   }else{
     title.textContent=states[d.state]||'暂停模拟入场';
     info.textContent=(d.coverage!==undefined?'行情覆盖 '+d.coverage+'/'+d.total+' · '+d.asof.slice(11,19)+' 快照。':'')+'只在交易日操作，未收到有效信号保持空仓。';
   }
  }catch{pause()}
 }
 update();
 setInterval(update,20000);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden){pause();update()}});
})();
