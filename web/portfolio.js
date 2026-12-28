'use strict';
function valuation(rows,prices,date){
 const day=date.replaceAll('-','');
 const sum=(xs,k)=>xs.reduce((n,x)=>n===null||x[k]==null?null:n+x[k],0);
 const lines=rows.map(r=>{
   const [last,prev,at]=prices[r.code]||[];
   const valid=last>0&&at?.slice(0,8)>=r.date.replaceAll('-','')&&at.slice(0,8)<=day;
   const mark=r.exit||(valid?last:null);
   const cost=Math.round(r.price*100)*r.qty;
   const value=mark==null?null:Math.round(mark*100)*r.qty;
   const pnl=value==null?null:value-cost;
   const daily=r.exit&&r.end!==date?0:r.date===date?pnl:
     at?.slice(0,8)===day&&prev>0&&value!=null?value-Math.round(prev*100)*r.qty:null;
   return {r,mark,at:valid?at:null,cost,value,pnl,daily};
 });
 const open=lines.filter(x=>!x.r.exit),closed=lines.filter(x=>x.r.exit);
 const unreal=sum(open,'pnl'),real=sum(closed,'pnl');
 return {lines,open,cost:sum(open,'cost'),value:sum(open,'value'),unreal,real,
   total:unreal==null?null:unreal+real,daily:sum(lines,'daily')};
}

function review(lines){
 const done=lines.filter(x=>x.r.exit);
 const wins=done.filter(x=>x.pnl>0),losses=done.filter(x=>x.pnl<0);
 const mean=(xs,fn)=>xs.length?xs.reduce((n,x)=>n+fn(x),0)/xs.length:null;
 const profit=mean(wins,x=>x.pnl),loss=mean(losses,x=>-x.pnl);
 return {n:done.length,w:wins.length,l:losses.length,profit,loss,
   ratio:loss&&profit?profit/loss:null,
   days:mean(done,x=>(Date.parse(x.r.end)-Date.parse(x.r.date))/86400000)};
}
let market={prices:{}},feedState='等待行情';
try{const cached=JSON.parse(localStorage.getItem('huatai-marks'));if(cached?.prices){market=cached;feedState='本地快照'}}catch{}
function paintPortfolio(){
 const v=valuation(records,market.prices,today());
 const money=(n,sign=false)=>n==null?'—':(sign&&n>0?'+':'')+(n/100).toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2});
 const cell=(parent,label,n,signed=false,extra='')=>{
   const box=document.createElement('div'),b=document.createElement('b'),sub=document.createElement('small');
   box.textContent=label;
   b.textContent=money(n,signed);
   if(signed&&n)b.className=n>0?'profit':'loss';
   sub.textContent=extra;box.append(b,sub);parent.append(box);
 };
 const stats=review(v.lines),results=el('results');
 results.replaceChildren();
 const metrics=[
   ['完成交易',stats.n+' 笔'],
   ['胜率',stats.n?(100*stats.w/stats.n).toFixed(1)+'%':'—'],
   ['盈亏比',stats.ratio?.toFixed(2)??'—'],
   ['平均持有',stats.n?stats.days.toFixed(1)+' 自然日':'—'],
   ['平均盈利（元）',money(stats.profit)],
   ['平均亏损（元）',money(stats.loss)]];
 for(const [label,value] of metrics){
   const box=document.createElement('div'),b=document.createElement('b');
   box.textContent=label;b.textContent=value;box.append(b);results.append(box);
 }
 results.firstChild.append(stats.w+' 胜 / '+stats.l+' 负 / '+(stats.n-stats.w-stats.l)+' 平');
 const totals=el('totals');totals.replaceChildren();
 cell(totals,'持仓市值',v.value,false,'成本 '+money(v.cost));
 cell(totals,'今日盈亏',v.daily,true,'含今日卖出');
 cell(totals,'浮动盈亏',v.unreal,true,v.cost&&v.unreal!=null?pct(v.unreal/v.cost):'持仓收益率 —');
 cell(totals,'已实现盈亏',v.real,true,'全部已卖出记录');
 cell(totals,'累计盈亏',v.total,true,'浮动 + 已实现');
 const stamp=market.asof;
 const stale=stamp&&Date.now()-Date.parse(stamp)>300000;
 el('feed').textContent=feedState+(stamp?' · '+stamp.slice(0,16).replace('T',' ')+(stale?' 历史快照':''):'')+
   ' · 持仓报价 '+v.open.filter(x=>x.mark!=null).length+'/'+v.open.length;
 for(const box of document.querySelectorAll('.lot')){
   const x=v.lines[+box.dataset.index],r=x.r;
   box.replaceChildren();
   const time=x.at?x.at.slice(4,6)+'-'+x.at.slice(6,8)+' '+x.at.slice(8).match(/../g).join(':'):'暂无报价';
   cell(box,r.exit?'卖出价':'参考现价',x.mark==null?null:Math.round(x.mark*100),false,r.exit?r.end:time);
   cell(box,r.exit?'卖出金额':'持仓市值',x.value,false,'成本 '+money(x.cost));
   cell(box,r.exit?'已实现盈亏':'浮动盈亏',x.pnl,true,x.pnl==null?'—':pct(x.pnl/x.cost));
   if(!r.exit){
     const share=v.value?100*x.value/v.value:null;
     const weight=document.createElement('div'),value=document.createElement('b');
     weight.textContent='持仓占比';value.textContent=share==null?'—':share.toFixed(1)+'%';
     weight.append(value);
     if(share!=null){
       const bar=document.createElement('progress');bar.max=100;bar.value=share;
       bar.setAttribute('aria-label','持仓占比');weight.append(bar);
     }
     box.append(weight);
   }
   if(!r.exit||r.end===today())cell(box,'今日盈亏',x.daily,true);
 }
}
