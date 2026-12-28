'use strict';
function showExit(rows,date){
 const open=rows.filter(r=>!r.exit);
 const due=open.filter(r=>r.date<date);
 document.getElementById('sell').textContent=due.length?
   due.map(r=>displayStock(r)+' × '+r.qty+' 股').join('、'):
   open.length?'今日买入，暂不卖出':'暂无隔夜持仓';
 document.getElementById('exitPlan').textContent=due.length?
   '仅在交易日 09:35 核对同花顺可卖数量并模拟卖出。休市顺延，未成交请保留记录。':
   '按本浏览器的成交记录提醒。请在同花顺模拟成交后手动记账。';
}
