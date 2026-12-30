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
   const closed=t>='14:55'||(t>='11:30'&&t<'13:00')||[0,6].includes(local.getUTCDay());
   if(closed||t<'09:31')return {date:today(),server:local.toISOString().replace('Z','+08:00'),state:closed?'closed':'before'};
   return encrypted(endpoint);
 }
 async function encrypted(url){
   const r=await fetch(url,{headers:{Authorization:'Bearer '+reader},cache:'no-store',signal:AbortSignal.timeout(10000)});
   if(r.status!==200)throw Error();
   const bytes=Uint8Array.from(atob(await r.text()),c=>c.charCodeAt(0));
   const data=await crypto.subtle.decrypt({name:'AES-GCM',iv:bytes.slice(0,12)},keyBytes,bytes.slice(12));
   return JSON.parse(new TextDecoder().decode(data));
 }
 const busy=()=>records.some(r=>!r.exit||r.date===today());
 function clearPick(){radar.reset();el('recordPick').hidden=true;el('recordPick').onclick=null}
 window.addEventListener('positions',()=>{
   if(token||reader){clearPick();update()}
 });

 const states={closed:'当前不在入场时段',before:'等待交易日 09:31',waiting:'等待 09:45 行情',stale:'行情不完整，暂停模拟入场',none:'今日无符合条件的信号',blocked:'报价过期或涨停，跳过',expired:'今日入场窗口已结束'};
 let expiry;
 function pause(){
  clearPick();
  title.textContent='连接中断，暂停提示';
  badge.textContent='私人信号 / OFFLINE';
  info.textContent='等待新行情，页面会自动重试。不要依据旧信号补买。';
 }
 let nextWake=0;
 async function recover(){
   if(token||!reader||document.hidden||Date.now()<nextWake)return;
   nextWake=Date.now()+60000;
   title.textContent='正在唤醒行情服务…';
   try{
     const r=await fetch(endpoint.replace('/today','/wake'),{headers:{Authorization:'Bearer '+reader},cache:'no-store',signal:AbortSignal.timeout(25000)});
     const status=await r.text();
     title.textContent=({ready:'后端已在线，等待最新行情',warming:'正在刷新今日股票池',closed:'当前不在服务时段'})[status]||'后端暂未响应，自动重试中';
   }catch{title.textContent='唤醒请求超时，自动重试中'}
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
   if(!Number.isFinite(server)||age>45000||age< -30000||d.date!==today())throw Error();
   clearTimeout(expiry);
   const practice=d.mode==='practice';
   badge.textContent=(practice?'盘中练习 · 规则筛选':(d.state==='closed'||d.state==='before')?'交易时段':'早盘 · V0')+' / 北京时间 '+d.server.slice(11,19);
   const afternoon=d.server.slice(11,16)>='13:00';
   const early=d.server.slice(11,16)<'09:45';
   const end=Date.parse(d.date+'T'+(practice?(afternoon?'14:55':early?'09:45':'11:30'):'09:50')+':00+08:00');
   const start=Date.parse(d.date+'T'+(practice?(afternoon?'13:00':early?'09:31':'09:50'):'09:45')+':00+08:00');
   clearPick();
   if(d.state==='ready'&&d.picks?.length&&Date.now()<end&&server<end&&server>=start&&Date.now()>=start){
     const deadline=Math.min(server+45000,end,Date.now()+30000);
     radar.show(d,busy(),deadline);
     const first=d.picks[0],record=el('recordPick');
     const stamp=first.quote.slice(8).match(/../g).join(':');
     title.textContent=busy()?'暂不买入':'模拟买入候选 · '+first.name+' '+first.code;
     info.textContent=busy()?'已有持仓或今日已买入，下面的排行仅供观察。':
       stamp+' 参考价 ¥'+first.price.toFixed(2)+' · '+(practice?'涨幅排名第一，仅供模拟练习':'V0 封板分 '+(first.score*100).toFixed(1)+'%')+'。核对同花顺现价，涨停跳过。';
     if(!busy()){
       record.hidden=false;
       record.onclick=()=>{if(!busy()&&Date.now()<deadline)edit(null,'buy',first)};
     }
     expiry=setTimeout(pause,deadline-Date.now());
   }else{
     title.textContent='暂不买入 · '+(states[d.state]||'等待行情');
     info.textContent=(d.coverage!==undefined?'行情覆盖 '+d.coverage+'/'+d.total+' · '+d.asof.slice(11,19)+' 快照。':'')+'只在交易日操作，未收到有效信号保持空仓。';
     if(['closed','before'].includes(d.state))info.textContent='交易日 09:31 开始筛选，09:45–09:50 早盘模型，09:50–11:30、13:00–14:55 盘中练习。';
   }
  }catch{pause();await recover()}finally{running=false}
 }
 async function marks(){
   if(el('refresh').disabled)return;
   el('refresh').disabled=true;
   el('refresh').textContent='更新中…';
   try{
     const data=token?await (await fetch('http://127.0.0.1:18461/api/quotes',{headers:{Authorization:'Bearer '+token},signal:AbortSignal.timeout(8000)})).json():await encrypted(endpoint.replace('/today','/quotes'));
     if(!data.prices||!Number.isFinite(Date.parse(data.asof)))throw Error();
     market=data;feedState='腾讯行情';
     try{localStorage.setItem('huatai-marks',JSON.stringify(data))}catch{}
   }catch{feedState=market.asof?'更新失败 · 使用缓存':'暂无行情'}
   el('refresh').disabled=false;
   el('refresh').textContent='刷新行情';
   paintPortfolio();
 }
 function start(){
   el('refresh').onclick=marks;
   marks();
   setInterval(()=>{if(!document.hidden)marks()},60000);
   document.addEventListener('visibilitychange',()=>{if(!document.hidden)marks()});
   main.hidden=nav.hidden=el('lock').hidden=false;
   el('unlock').hidden=true;
   update();
   setInterval(update,15000);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden){pause();update()}});
 }
 if(token)start();
 else{el('unlock').hidden=false;el('unlock').onsubmit=unlock}
})();
