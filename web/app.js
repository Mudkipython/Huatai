'use strict';
const el=id=>document.getElementById(id),today=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai'}).format(new Date());
const key='huatai-paper-v1';
const pct=n=>(n>0?'+':'')+(100*n).toFixed(2)+'%';
let page=0,selected=null,records=[];
try{records=JSON.parse(localStorage.getItem(key)||'[]');if(!Array.isArray(records))records=[]}catch{records=[]}
function navigate(n){
 page=n;
 el('stamp').textContent=today()+' · 北京时间';
 el('heading').textContent=page?'模拟成交记录':'今日模拟买卖';
 el('tasks').hidden=page!==0;
 document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',+b.dataset.page===page));
 book();
}
el('check').onclick=()=>el('book').scrollIntoView({behavior:'smooth'});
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
navigate(0);
setInterval(()=>{if(!el('stamp').textContent.startsWith(today()))navigate(page)},60000);
