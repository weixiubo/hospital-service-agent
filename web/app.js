const $ = id => document.getElementById(id);
const box = $('history'), form = document.querySelector('form');
const newSession = () => Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
let sid = newSession(), busy = false;
const make = (tag, text, parent) => {
  const e = document.createElement(tag);
  e.textContent = text;
  parent.appendChild(e);
  return e;
};
function shortcut(label, q, id){
  make('button',label,$(id)).onclick=()=>{if(!busy){ $('query').value=q;form.requestSubmit(); }};
}
for (const [label,q] of [
  ['院内导航','门诊放射科怎么走，坐几号电梯？'],['科室介绍','病理科负责什么？'],
  ['号源查询','明天呼吸内科有号吗？'],['就诊卡','查我的就诊卡'],['报告查询','查我的报告'],['收费与医保','怎样查询药品价格和收费标准？']
]) shortcut(label,q,'shortcuts');
for(const q of ['我明天去呼吸内科复查，报到要带什么证件，还有号吗？','纸质影像报告在哪里打印？','明天带老人来复查，挂哪个科，从哪个门进来方便？','门诊放射科怎么走，坐几号电梯？']) shortcut(q,q,'examples');
$('print').onclick=()=>window.print();
$('reset').onclick=()=>{ $('auth').checked=false; $('auth').onchange();$('query').value=''; };
$('auth').onchange=()=>{
  sid=newSession();
  box.querySelectorAll('.ask,.result').forEach(e=>e.remove());
  $('intro').hidden=false; $('print').hidden=true;
};
fetch('/api/health').then(r=>r.json()).then(x=>$('mode').textContent='● '+x.mode).catch(()=>$('mode').textContent='连接失败');
$('query').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();form.requestSubmit();}};
form.onsubmit=async e=>{
  e.preventDefault();
  const q=$('query').value.trim();
  if(!q||busy)return;
  busy=$('send').disabled=$('auth').disabled=$('reset').disabled=true;
  $('intro').hidden=true;
  $('query').value='';
  make('div',q,box).className='ask';
  const answer=make('div','正在查询…',box);
  answer.className='result';
  box.scrollTop=box.scrollHeight;
  try{
    const response=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({session:sid,question:q,authorized:$('auth').checked})});
    const data=await response.json();
    if(!response.ok) throw new Error();
    answer.replaceChildren();
    $('print').hidden=false;
    make('small',data.trace.intent==='安全拦截'?'服务提示':'就医前台',answer);
    if(data.trace.mode==='离线降级')make('p','模型暂不可用，本次使用离线检索。',answer);
    for(const row of data.items){
      const text=make('p',row.text,answer);
      if(row.text.startsWith('【演示'))text.className='sim';
      if(data.trace.intent==='安全拦截')text.className='alert';
      if(row.url){
        const link=make('a','['+row.id+'] '+row.title+' · '+row.section+' ↗',answer);
        link.href=row.url;link.target='_blank';link.rel='noopener noreferrer';
      }
    }
    make('small',data.notice,answer);
    const trace=make('details','',answer);
    make('summary','查看本次查询过程',trace);
    make('div',data.trace.mode+' · '+data.trace.intent+' · '+data.trace.id,trace);
    if(Array.isArray(data.trace.planner))make('div','模型建议 '+data.trace.planner.join(' → '),trace);
    for(const c of data.trace.calls)make('div',c.tool+'  '+JSON.stringify(c.params)+' → '+c.result.join('、')+(c.attempts>1?'（已重试）':''),trace);
    if(data.trace.retrieved)make('div','召回分数 '+data.trace.retrieved.map(r=>r.join(' ')).join(' / '),trace);
    for(const h of data.trace.evidence||[])make('div','['+h.id+'] 重排 '+h.rerank+' · '+h.text,trace);
    if(data.trace.extract)make('div','模型摘录 '+data.trace.extract.text,trace);
    if(data.trace.extract_status)make('div',data.trace.extract_status,trace);
  }catch{answer.textContent='暂时无法查询，请稍后重试。';}
  finally{busy=$('send').disabled=$('auth').disabled=$('reset').disabled=false;box.scrollTop=box.scrollHeight;$('query').focus();}
};
