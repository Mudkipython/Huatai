'use strict';
function showExit(rows,date){
 const open=rows.filter(r=>!r.exit);
 const due=open.filter(r=>r.date<date);
 const plan=document.getElementById('plan');
 plan.hidden=!open.length;
 plan.querySelector('small').textContent=due.length?'交易日 · 09:35':'下一交易日 · 09:35';
 plan.querySelector('h3').firstChild.textContent=due.length?'隔夜持仓核对　':'下次开盘提醒　';
 document.getElementById('sell').textContent=(due.length?due:open)
   .map(r=>displayStock(r)+' × '+r.qty.toLocaleString('zh-CN')+' 股').join('、');
 document.getElementById('exitPlan').textContent=due.length?
   '请核对同花顺可卖数量和模拟成交情况。休市顺延，未成交保留记录。':
   '今日买入，下一交易日开盘后核对模拟卖出。休市顺延。';
}
