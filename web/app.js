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
  ['号源查询','明天呼吸内科有号吗？'],['就诊卡','查我的就诊卡'],['报告查询','查我的报告']
]) shortcut(label,q,'shortcuts');
for(const q of ['我明天去呼吸内科复查，报到要带什么证件，还有号吗？','纸质影像报告在哪里打印？','带老人来院，哪个入口能借轮椅？']) shortcut(q,q,'examples');
$('reset').onclick=()=>location.reload();
$('auth').onchange=()=>{
  sid=newSession();
  box.querySelectorAll('.ask,.result').forEach(e=>e.remove());
  $('intro').hidden=false;
};
fetch('/api/health').then(r=>r.json()).then(x=>$('mode').textContent='● '+x.mode).catch(()=>$('mode').textContent='连接失败');
$('query').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();form.requestSubmit();}};
form.onsubmit=async e=>{
  e.preventDefault();
  const q=$('query').value.trim();
  if(!q||busy)return;
  busy=$('send').disabled=$('auth').disabled=true;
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
    make('small','就医前台',answer);
    for(const row of data.items){
      make('p',row.text,answer);
      if(row.url){
        const link=make('a','['+row.id+'] '+row.title+' · '+row.section+' ↗',answer);
        link.href=row.url;link.target='_blank';link.rel='noopener noreferrer';
      }
    }
    const trace=make('details','',answer);
    make('summary','查看本次查询过程',trace);
    make('div',data.trace.mode+' · '+data.trace.intent+' · '+data.trace.id,trace);
    for(const c of data.trace.calls)make('div',c.tool+' → '+c.result.join('、'),trace);
    if(data.trace.retrieved)make('div','召回分数 '+data.trace.retrieved.map(r=>r.join(' ')).join(' / '),trace);
  }catch{answer.textContent='暂时无法查询，请稍后重试。';}
  finally{busy=$('send').disabled=$('auth').disabled=false;box.scrollTop=box.scrollHeight;$('query').focus();}
};
