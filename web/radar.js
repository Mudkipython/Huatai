'use strict';
const radar = (() => {
  let snapshot, locked, deadline;
  const list = el('ranking'), order = el('sort');
  function reset(){
    snapshot=null;
    list.replaceChildren();
    el('panel').hidden=true;
  }
  function render(){
    if(!snapshot)return;
    const rows = [...snapshot.picks];
    if(order.value!=='rank')rows.sort((a,b)=>a[order.value]-b[order.value]);
    list.replaceChildren();
    const pct=n=>(n>0?'+':'')+n.toFixed(2)+'%';
    for(const s of rows){
      const row=document.createElement('div');
      row.className='candidate';
      const cell=(label,value,extra,cls='')=>{
        const box=document.createElement('div');
        box.className=cls;
        box.dataset.label=label;
        const v=document.createElement('b'), sub=document.createElement('small');
        v.textContent=value;sub.textContent=extra;box.append(v,sub);row.append(box);
      };
      cell('标的',s.name,s.code,'ticker');
      row.firstChild.dataset.rank=String(snapshot.picks.indexOf(s)+1).padStart(2,'0');
      cell('信号来源',s.source,s.score==null?'按涨幅排序':'封板分 '+(s.score*100).toFixed(1)+'%','source');
      cell('现价 / 涨幅','¥'+s.price.toFixed(2),pct(s.gain),'last');
      cell('距涨停',s.gap.toFixed(2)+'%','涨停 ¥'+s.cap.toFixed(2));
      cell('日高回落',pct(s.pullback),'最高 ¥'+s.high.toFixed(2));
      cell('盘中状态',s.touched?'触板回落':'未触板',s.quote.slice(8).match(/../g).join(':'),s.touched?'warn':'normal');
      const btn=document.createElement('button');
      btn.textContent=locked?'仅观察':'记成交';
      btn.disabled=locked;
      btn.setAttribute('aria-label',s.name+' '+btn.textContent);
      btn.onclick=()=>{
        if(Date.now()>=deadline||locked||!snapshot?.picks.includes(s))return;
        edit(null);el('symbol').value=s.code;
      };
      row.append(btn);list.append(row);
    }
  }
  order.onchange=render;
  return {reset,show(d,busy,end){
    snapshot=d;locked=busy;deadline=end;
    el('panel').hidden=false;
    el('summary').textContent='候选排行 · '+d.picks.length;
    el('coverage').textContent='行情 '+d.coverage+' / '+d.total+'　入围 '+d.count+'　复核 '+d.reviewed+'　扫描 '+d.asof.slice(11,19);
    render();
  }};
})();
