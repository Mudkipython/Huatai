'use strict';
const el=id=>document.getElementById(id),today=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai'}).format(new Date());
const key='huatai-paper-v1';
const pct=n=>(n>0?'+':'')+(100*n).toFixed(2)+'%';
const nameOf=r=>r.name||stockNames[r.code]||'';
const displayStock=r=>[nameOf(r)||'名称待补充',r.code].join(' · ');
let mode='buy';
let page=0,selected=null,records=[];
try{records=JSON.parse(localStorage.getItem(key)||'[]');if(!Array.isArray(records))records=[]}catch{records=[]}
function navigate(n){
 page=n;
 el('stamp').textContent=today()+' · 北京时间';
 el('heading').textContent=page?'模拟成交记录':'个股短线工作台';
 document.querySelector('.hero').hidden=el('ranking').closest('article').hidden=page!==0;
 document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',+b.dataset.page===page));
 book();
}
el('jump').onclick=el('check').onclick=()=>el('book').scrollIntoView({behavior:'smooth'});
document.querySelectorAll('[data-page]').forEach(b=>b.onclick=()=>navigate(+b.dataset.page));
function book(){
 const list=el('positions');list.replaceChildren();
 showExit(records,today());
 window.dispatchEvent(new Event('positions'));
 const visible=records.filter(r=>page===2||!r.exit);
 el('booktitle').textContent=(page===2?'全部成交':'模拟持仓')+' · '+visible.length;
 if(!visible.length)list.innerHTML='<div class="empty">暂无记录 · 在同花顺模拟盘成交后，可在此记账</div>';
 for(const r of visible){
  const row=document.createElement('div');row.className='row entry';
  const text=s=>{const b=document.createElement('span');b.textContent=s;row.append(b)};
  text(displayStock(r)+'　'+r.qty+' 股');text(r.date+' 买入 ¥'+r.price.toFixed(2));
  if(r.exit)text(r.end+' 卖出 ¥'+r.exit.toFixed(2)+'　税费前 '+pct(r.exit/r.price-1));
  else{
   const b=document.createElement('button');b.textContent=r.date>=today()?'买入当日':'记录模拟卖出';
   b.disabled=r.date>=today();b.onclick=()=>edit(r,"sell");row.append(b);
  }
  const modify=document.createElement('button');modify.textContent='编辑';
  modify.onclick=()=>edit(r,'modify');row.append(modify);
  const del=document.createElement('button');del.textContent='删除';del.onclick=()=>{if(confirm('删除这笔本地模拟记录？'))save(records.filter(x=>x!==r))};row.append(del);const lot=document.createElement('div');lot.className='lot';lot.dataset.index=records.indexOf(r);
  row.append(lot);list.append(row);
 }
 paintPortfolio();
}
function save(rows){
 try{localStorage.setItem(key,JSON.stringify(rows))}catch{alert('浏览器不允许保存，请检查存储设置。');return false}
 records=rows;book();return true;
}
function edit(r,action='buy',candidate=null){
 selected=r;mode=action;
 const sell=mode==='sell',closed=mode==='modify'&&!!r.exit;
 el('ticket').reset();
 el('caption').textContent=sell?'记录模拟卖出':mode==='buy'?'记录模拟买入':closed?'编辑已卖出记录':'编辑模拟持仓';
 el('symbol').value=r?.code||candidate?.code||'';
 el('stockName').value=r?nameOf(r):candidate?.name||'';
 el('shares').value=r?.qty||'';
 for(const id of ['symbol','stockName','shares'])el(id).readOnly=sell;
 el('dateLabel').textContent=sell?'卖出日期':'买入日期';
 el('priceLabel').textContent=sell?'卖出价格（元）':'买入价格（元）';
 el('day').max=el('endDay').max=today();
 el('day').value=sell?today():r?.date||today();
 el('price').value=sell?'':r?.price||'';
 el('sold').hidden=!closed;
 for(const id of ['endDay','exitPrice'])el(id).disabled=!(el(id).required=closed);
 el('endDay').value=r?.end||'';
 el('exitPrice').value=r?.exit||'';
 el('editor').showModal();
}
el('symbol').oninput=()=>{el('stockName').value=stockNames[el('symbol').value]||''};
el('ticket').onsubmit=e=>{
 e.preventDefault();
 const date=el('day').value,price=+el('price').value;
 const code=el('symbol').value,name=el('stockName').value.trim()||stockNames[code]||'';
 const row=mode==='sell'?{...selected,name,end:date,exit:price}:
   {...selected,date,price,code,name,qty:+el('shares').value};
 if(mode==='modify'&&selected.exit){
   row.end=el('endDay').value;row.exit=+el('exitPrice').value;
 }
 if(row.exit&&row.end<=row.date)return alert('卖出日期须晚于买入日期。');
 const updated=selected?records.map(x=>x===selected?row:x):[row,...records];
 if(save(updated))el('editor').close();
};
el('add').onclick=()=>edit(null);el('cancel').onclick=()=>el('editor').close();
el('export').onclick=()=>{
 const csvName=r=>'"'+nameOf(r).replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"';
 const csv=['代码,名称,买入日,价格,股数,卖出日,卖出价格',...records.map(x=>[x.code,csvName(x),x.date,x.price,x.qty,x.end,x.exit].join(','))].join('\r\n');
 const a=document.createElement('a');a.download='Huatai-'+today()+'.csv';a.href=URL.createObjectURL(new Blob(['\ufeff'+csv],{type:'text/csv'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
};
navigate(0);
setInterval(()=>{if(!el('stamp').textContent.startsWith(today()))navigate(page)},60000);
