'use strict';
const el=id=>document.getElementById(id),today=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai'}).format(new Date());
const key='huatai-paper-v1', names=['V0','TwoStage','Hybrid'], colors=['#7757cd','#2555dd','#008577'];
const pct=n=>(n>0?'+':'')+(100*n).toFixed(2)+'%';
let page=0,selected=null,records=[];
try{records=JSON.parse(localStorage.getItem(key)||'[]');if(!Array.isArray(records))records=[]}catch{records=[]}
function navigate(n){
 page=n;
 el('stamp').textContent=today()+' · 北京时间';
 el('heading').textContent=['隔夜模拟工作台','策略研究','模拟成交记录'][page];
 el('tasks').hidden=page!==0;el('book').hidden=page===1;el('research').hidden=page===2;
 el('detail').hidden=page!==1;el('add').hidden=page===1;
 document.querySelectorAll('nav button').forEach((b,i)=>b.classList.toggle('active',i===page));
 book();chart();
}
document.querySelectorAll('[data-page]').forEach(b=>b.onclick=()=>navigate(+b.dataset.page));
function book(){
 const list=el('positions');list.replaceChildren();
 const due=records.filter(r=>!r.exit&&r.date<today());
 el('exitPlan').textContent=due.length?'隔夜退出提醒 · 下一交易日 09:35 核对模拟卖出，未成交继续保留。 '+due.map(r=>r.code+' × '+r.qty+' 股').join('、'):'';
 const visible=records.filter(r=>page===2||!r.exit);
 el('booktitle').textContent=(page===2?'全部成交':'模拟持仓')+' · '+visible.length;
 if(!visible.length)list.innerHTML='<div class="empty">暂无记录 · 在同花顺模拟盘成交后，可在此记账</div>';
 for(const r of visible){
  const row=document.createElement('div');row.className='row entry';
  const text=s=>{const b=document.createElement('span');b.textContent=s;row.append(b)};
  text(r.code+'　'+r.qty+' 股');text(r.date+' 买入 ¥'+r.price.toFixed(2));
  if(r.exit)text(r.end+' 卖出 ¥'+r.exit.toFixed(2)+'　税费前 '+pct(r.exit/r.price-1));
  else{
   const b=document.createElement('button');b.textContent=r.date>=today()?'买入当日':'记录模拟卖出';
   b.disabled=r.date>=today();b.onclick=()=>edit(r);row.append(b);
  }
  const del=document.createElement('button');del.textContent='删除';del.onclick=()=>{if(confirm('删除这笔本地模拟记录？'))save(records.filter(x=>x!==r))};row.append(del);list.append(row);
 }
}
function save(rows){
 try{localStorage.setItem(key,JSON.stringify(rows))}catch{alert('浏览器不允许保存，请检查存储设置。');return false}
 records=rows;book();return true;
}
function edit(r){
 selected=r;el('ticket').reset();el('caption').textContent=r?'记录模拟卖出':'记录模拟买入';
 el('symbol').value=r?.code||'';el('shares').value=r?.qty||'';
 el('symbol').readOnly=el('shares').readOnly=!!r;
 el('day').max=el('day').value=today();el('editor').showModal();
}
el('ticket').onsubmit=e=>{
 e.preventDefault();
 const date=el('day').value,price=+el('price').value;
 if(selected&&date<=selected.date)return alert('卖出日期须晚于买入日期。');
 const updated=selected?records.map(x=>x===selected?{...x,end:date,exit:price}:x):[{date,price,code:el('symbol').value,qty:+el('shares').value},...records];
 if(save(updated))el('editor').close();
};
el('add').onclick=()=>edit(null);el('cancel').onclick=()=>el('editor').close();
el('export').onclick=()=>{
 const csv=['代码,买入日,价格,股数,卖出日,卖出价格',...records.map(x=>[x.code,x.date,x.price,x.qty,x.end,x.exit].join(','))].join('\r\n');
 const a=document.createElement('a');a.download='Huatai-'+today()+'.csv';a.href=URL.createObjectURL(new Blob(['\ufeff'+csv],{type:'text/csv'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
};
function chart(){
 if(page===2)return;
 const rows=historyData[el('period').value+el('method').value], N=rows.length;
 el('range').textContent=rows[0][0]+' 至 '+rows[N-1][0]+'　·　'+N+' 个交易日　·　非实时';
 const series=names.map((name,i)=>{let value=1,peak=1,dd=0;const points=rows.map(r=>{value*=1+r[i+1];peak=Math.max(peak,value);dd=Math.min(dd,value/peak-1);return value-1});return {name,points,dd,net:value-1}});
 el('stats').innerHTML=series.map((s,i)=>'<div style="color:'+colors[i]+'">'+s.name+'<b>'+pct(s.net)+'</b></div>').join('');
 el('risk').innerHTML=series.map(s=>'<div class="row entry"><b>'+s.name+'</b><span>最大回撤 '+pct(s.dd)+'</span></div>').join('');
 const svg=el('chart'),tip=el('tip'),W=svg.clientWidth,H=svg.clientHeight;
 const values=series.flatMap(s=>s.points),low=Math.floor(Math.min(0,...values)*10)/10,hi=Math.ceil(Math.max(.01,...values)*10)/10;
 const X=i=>44+(W-69)*i/(N-1),Y=v=>12+(H-44)*(hi-v)/(hi-low);
 let html='';
 for(let j=0;j<=4;j++){
  const v=low+(hi-low)*j/4,y=Y(v);
  html+='<path stroke="#e4eaf2" d="M44 '+y+'H'+(W-25)+'"/><text x="0" y="'+(y+4)+'">'+(100*v).toFixed(1)+'%</text>';
 }
 rows.forEach((r,i)=>{if(!i||r[0].slice(0,4)!==rows[i-1][0].slice(0,4))html+='<text x="'+(X(i)-12)+'" y="'+(H-5)+'">'+r[0].slice(0,4)+'</text>'});
 series.forEach((s,j)=>{html+='<polyline fill="none" stroke-width="1.8" stroke="'+colors[j]+'" points="'+s.points.map((v,i)=>X(i).toFixed(1)+','+Y(v).toFixed(1)).join(' ')+'"/>'});
 svg.innerHTML='<g font-size="10" fill="#556987">'+html+'</g>';tip.hidden=true;
 svg.onpointermove=e=>{const x=e.clientX-svg.getBoundingClientRect().left,i=Math.min(N-1,Math.max(0,Math.round((x-44)/(W-69)*(N-1))));
 tip.textContent=[rows[i][0],...series.map(s=>s.name+'  '+pct(s.points[i]))].join('\n');tip.hidden=false;tip.style.left=Math.max(0,Math.min(W-tip.offsetWidth,x+10))+'px'};
 svg.onpointerleave=()=>tip.hidden=true;
}
el('period').onchange=el('method').onchange=window.onresize=chart;
navigate(0);
setInterval(()=>{if(!el('stamp').textContent.startsWith(today()))navigate(page)},60000);
