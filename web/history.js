'use strict';
function showExit(rows,date){
 const open=rows.filter(r=>!r.exit),due=open.filter(r=>r.date<date);
 const plan=document.getElementById('plan');
 plan.hidden=false;
 plan.querySelector('small').textContent='交易日 · 09:35';
 plan.querySelector('h3').firstChild.textContent='模拟卖出　';
 const list=document.getElementById('sell');
 list.replaceChildren();
 for(const r of due){
   const row=document.createElement('div'),btn=document.createElement('button');
   row.className='row';
   row.textContent=displayStock(r)+' × '+r.qty.toLocaleString('zh-CN')+' 股';
   btn.textContent='记录卖出';
   btn.onclick=()=>edit(r,'sell');
   row.append(btn);list.append(row);
 }
 if(!due.length)list.textContent=open.length?'今日买入，暂不卖出':'暂无隔夜持仓';
 document.getElementById('exitPlan').textContent=due.length?
   '隔夜持仓按计划在交易日 09:35 核对可卖数量。休市顺延，未成交请保留。':
   open.length?'下一交易日再核对。':'仅根据本机模拟记录提醒。';
}
