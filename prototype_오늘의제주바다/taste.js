/* 오늘의 제주 바다 · 취향으로 고르기
   질문 4개 → 확인 → 추천 한 곳. index.html의 EVAL·setLv·openSpot과 spots.js의 SPOTS를 써요.
   휴대폰의 뒤로 가기로도 이전 질문에 갈 수 있게 단계마다 기록(history)을 남겨요. */
(function(){
const QS=[
  {k:'lv', label:'경험', q:'다이빙해 본 적 있수과?', sub:'경험에 맞는 바다만 골라 줄게요.',
   a:[['intro','🫧','처음이에요','강사와 함께하는 체험다이빙'],['ow','🤿','오픈워터 자격이 있어요','기본 자격으로 펀다이빙'],['aow','🌊','어드밴스드 이상이에요','깊은 곳도 가이드와 함께']]},
  {k:'see', label:'보고 싶은 것', q:'바당(바다)에서 뭘 제일 보고 싶어요?', sub:'딱 하나만! 욕심내면 숨이 차마씸.',
   a:[['coral','🪸','알록달록 산호','바위에 핀 바닷속 꽃밭'],['fish','🐟','물고기','제주 바다에 사는 물고기들'],['land','🪨','신기한 지형','동굴, 아치, 난파선, 절벽'],['small','🌿','해초와 작은 생물','천천히 들여다보는 재미']]},
  {k:'mood', label:'기분', q:'어떤 기분으로 들어갈까요?', sub:'느긋해도 좋고, 두근두근해도 좋수다.',
   a:[['calm','😌','편안하게','느긋하고 조용한 바다'],['photo','📷','화려하게','사진으로 남기고 싶은 바다'],['magic','✨','신비롭게','햇살과 이야기가 있는 바다'],['brave','💪','모험하듯','크고 웅장한 바다']]},
  {k:'area', label:'지역', q:'어느 쪽 바다가 가기 편해요?', sub:'오늘 쉬어야 하는 바다는 숨비가 빼 줄게요.',
   a:[['south','🍊','서귀포 쪽','문섬, 범섬, 섶섬'],['west','🌅','서쪽','협재, 비양도, 사계'],['north','✈️','제주시 쪽','공항과 애월 가까이'],['east','⛰️','동쪽','성산, 우도, 표선'],['any','🧭','어디든 좋아요','숨비에게 맡길게요']]},
];
const N=QS.length, A={};
const LV_IN={intro:['입문'],ow:['입문','초급'],aow:['입문','초급','중급']};      // 상급은 추천하지 않아요
const LV_ORDER=['입문','초급','중급'];
const MOOD={calm:['편안한','고요한'],photo:['화려한','사진 명소'],magic:['신비로운','햇살','밤바다'],brave:['모험','웅장한']};
const AREA={south:['서귀포'],west:['서쪽','남서쪽'],north:['북쪽'],east:['동쪽']};
const LAND=/동굴|아치|난파선|직벽|절벽|협곡|분화구|능선|오름|봉우리|어초/;
// 오늘 바다 상태를 빌려 볼 수 있는 가까운 포인트. 없는 곳은 아직 예보를 보지 못해요
const NEAR={garinyeo:'beom',wollyeong:'hyeop','biyang-flower':'hyeop','biyang-wreck':'hyeop'};
function nearId(s){ const i=s.id.split('-')[0]; return s.app?s.app[0]:NEAR[s.id]||(POINTS.some(p=>p.id===i)?i:null); }
const sea=s=>{ const id=nearId(s); return id?EVAL.find(e=>e.p.id===id):null; };
const pickOf=k=>QS.find(q=>q.k===k).a.find(a=>a[0]===A[k]);

// 보고 싶은 것과 맞는 이유. 자료에서 확인한 생물과 지형만 써요
function seeHit(s){
  const l=s.life, [name,arr]={coral:['볼 수 있는 산호',l.coral],fish:['만날 수 있는 물고기',l.fish],
    land:['신기한 지형',s.terrain.filter(x=>LAND.test(x))],small:['천천히 볼 것',[...l.plant,...l.etc]]}[A.see];
  return arr.length?`${name}: ${arr.slice(0,3).join(', ')}`:'';
}
function rank(){
  return SPOTS.filter(s=>LV_IN[A.lv].includes(s.level)).map(s=>{
    const tags=s.mood.filter(m=>MOOD[A.mood].includes(m)), see=seeHit(s), e=sea(s), here=A.area!=='any'&&AREA[A.area].includes(s.area);
    const stop=e?e.st==='stop':EVAL.length>0&&allStopped();   // 예보를 못 보는 곳도, 일곱 곳이 모두 쉬는 날엔 쉬어요
    // 지역이 가장 먼저, 그다음 보고 싶은 것과 기분. 쉬는 바다는 뒤로 보내고, 확인 안 된 값이 많으면 조금 빼요
    return {s,tags,see,e,here,stop,v:(stop?-100:0)+(here?20:0)+(see?4:0)+tags.length*2+(e&&e.st==='best'?1:0)+LV_ORDER.indexOf(s.level)*.5-Object.keys(s.check).length*.3};
  }).sort((a,b)=>b.v-a.v);
}

/* ---------- 그리기 ---------- */
const box=document.getElementById('taste');
let cur=null, at=-1, list=[], nth=0;
function frame(step,body){
  const done=step>=N;
  box.innerHTML=`<div class="tw">
    <div class="tt">${step>0?'<button class="tb" id="tBack">‹ 이전</button>':'<span></span>'}
      <b>${done?(step===N?'확인':'추천'):`${step+1}/${N}`}</b><button class="tb r" id="tClose">닫기</button></div>
    <div class="tp" ${done?'aria-hidden="true"':`role="progressbar" aria-label="질문 진행" aria-valuemin="1" aria-valuemax="${N}" aria-valuenow="${step+1}"`}><i style="width:${Math.min(step+1,N)/N*100}%"></i></div>
    ${body}</div>`;
  box.scrollTop=0;
  if(step>0) $('tBack').onclick=()=>history.back();
  $('tClose').onclick=()=>history.go(-history.state.d);
  const h=box.querySelector('h2'); if(h) h.focus({preventScroll:true});
}
const say=(q,sub,mood)=>`<div class="ts"><div class="avatar">${sumbiSVG(mood||'happy')}</div><div class="bubble"><small>숨비 삼촌</small><h2 tabindex="-1">${q}</h2><p>${sub}</p></div></div>`;

function ask(i){
  const Q=QS[i];
  frame(i,say(Q.q,Q.sub)+`<div class="to" role="group" aria-label="${Q.label}">${Q.a.map(a=>`<button data-v="${a[0]}" class="${A[Q.k]===a[0]?'on':''}" aria-pressed="${A[Q.k]===a[0]}"><i aria-hidden="true">${a[1]}</i><span><b>${a[2]}</b>${a[3]}</span></button>`).join('')}</div>`);
  let once=false;      // 두 번 눌러도 한 번만 넘어가요
  box.querySelectorAll('.to button').forEach(b=>b.onclick=()=>{
    if(once) return; once=true;
    A[Q.k]=b.dataset.v;
    box.querySelectorAll('.to button').forEach(x=>{ const on=x===b; x.classList.toggle('on',on); x.setAttribute('aria-pressed',on); });
    setTimeout(()=>{ if(box.hidden||at!==i) return; history.state.edit?history.back():go(i+1); },180);
  });
}
function check(){
  frame(N,say('다 골랐수다! 이대로 찾아볼까요?','고치고 싶은 건 눌러서 다시 골라요.')+
    `<div class="tc">${QS.map((Q,i)=>{ const a=pickOf(Q.k); return `<button data-i="${i}"><span>${Q.label}</span><b>${a[1]} ${a[2]}</b><em>바꾸기</em></button>`; }).join('')}</div>
     <button class="cta" id="tGo">추천 받기</button>`);
  box.querySelectorAll('.tc button').forEach(b=>b.onclick=()=>go(+b.dataset.i,true));
  $('tGo').onclick=()=>{
    if(EVAL.length) setLv(A.lv); else { LV=A.lv; try{ localStorage.setItem('jejuSea.lv',LV); }catch(e){} }
    nth=0; aiAns=null; go(N+1);
  };
}
// 오늘 바다 상태 한 줄: [색, 글]
function nowOf(r,w){
  return r.stop?['var(--stop)',`<b>${w}은 쉬어요.</b> ${reason(r.e||EVAL[0])} 잔잔한 날 가 볼 곳으로 남겨 둬요.`]
    :!r.e?['var(--muted)',`여기는 아직 ${w} 예보를 보지 못해요. 바다 상태를 센터에 꼭 물어봐요.`]
    :[ST[r.e.st][1],`<b>${w} ${r.e.p.name} 쪽 바다는 ‘${ST[r.e.st][0]}’${r.e.st==='care'?'예요':'이에요'}.</b> ${reason(r.e)}`];
}
function result(note){
  list=rank();
  const r=list[nth], s=r.s, w=dayWord(), why=[], none=list.every(x=>x.stop);
  if(r.see) why.push(r.see);
  if(r.tags.length) why.push(`${r.tags.map(t=>'#'+t.replace(/ /g,'')).join(' ')} 분위기예요`);
  why.push(`${s.level} 난이도라 ${A.lv==='intro'?'처음인 사람':LEVELS[A.lv].name+' 자격'}에게 맞춰 골랐어요`.replace('자격에게','자격에'));
  if(A.area!=='any'&&!r.here){ const there=list.filter(x=>x.here), name=pickOf('area')[2];
    why.push(!there.length?`${name}에는 내 경험에 맞는 스팟이 아직 없어서 다른 바다로 골랐어요`:!none&&there.every(x=>x.stop)?`${name} 바다는 ${w} 쉬어야 해서 다른 바다로 골랐어요`:there.some(x=>x.stop)?`남은 ${name} 바다는 ${w} 쉬어야 해서 다른 바다로 골랐어요`:`${name}은 다 봐서 다른 바다를 골랐어요`); }
  const now=nowOf(r,w);
  frame(N+1,say(none?`${w}은 안 돼마씸! 바당(바다)이 거칠어요.`:`${nth?'그럼':'내 취향엔'} <b>${s.name}</b> 추천이우다!`,none?'대신 잔잔한 날 가 볼 곳을 골라 뒀어요.':A.lv==='intro'?'강사와 꼭 함께! 숨 한 번 크게! 후~':'버디, 가이드와 함께! 숨 한 번 크게! 후~',none?'firm':'happy')+
    `<div class="pick tr ${r.stop?'stop':''}"><small>${r.stop?'잔잔한 날 가 볼 곳':'⭐ 내 취향에 맞는 한 곳'}</small><h3>${s.name}</h3>
      <p class="meta">${s.area} · ${s.level} · ${s.entry} 입수</p><p class="why">${s.intro}</p>
      <ul>${why.map(x=>`<li>${x}</li>`).join('')}</ul>
      <p class="tn" style="--c:${now[0]}">${now[1]}</p>
      <button class="cta" id="tSpot">어떤 바다인지 보기</button></div>
    ${nth+1<list.length?'<button class="ghost" id="tNext">다른 바다 보기</button>':''}
    <button class="ghost" id="tAgain">처음부터 다시 고르기</button>
    ${note?`<p class="fine">${note}</p>`:''}
    <p class="fine">난이도와 생물은 아직 확인이 필요한 정보가 있어요. 들어갈 수 있는지는 다이빙센터와 강사가 정해요.</p>`);
  $('tSpot').onclick=()=>openSpot(s.id);
  if($('tNext')) $('tNext').onclick=()=>{ nth++; result(note); };
  $('tAgain').onclick=again;
}
const again=()=>{ QS.forEach(Q=>delete A[Q.k]); history.go(1-history.state.d); };

/* ---------- AI 추천 (내 컴퓨터의 테스트 서버에서만) ----------
   주소에 ai=1이 있고 localhost일 때만 켜져요. 공개 앱은 위의 점수 추천을 그대로 써요. */
const AI=['localhost','127.0.0.1'].includes(location.hostname)&&new URLSearchParams(location.search).has('ai');
const esc=x=>String(x).replace(/[&<>"']/g,c=>`&#${c.charCodeAt(0)};`);
let aiRun=0, aiAns=null;
async function aiResult(){
  if(aiAns) return aiShow(aiAns);
  const run=++aiRun, mine=()=>run===aiRun&&!box.hidden&&at===N+1;
  frame(N+1,say('추천을 고르는 중…','숨비가 바당(바다)을 하나하나 살펴보고 있수다. 조금만 기다려 줘요.')+
    '<div class="tload" role="status" aria-label="추천을 고르는 중"><i></i><i></i><i></i></div>');
  try{
    for(let i=0;i<20&&!EVAL.length;i++) await new Promise(f=>setTimeout(f,500));      // 바다 예보를 먼저 받아요
    const rows=rank(), seaNow={}, rest=rows.every(x=>x.stop), day=DAY;
    rows.forEach(x=>{ if(x.e||x.stop) seaNow[x.s.id]={st:x.stop?'stop':x.e.st,why:reason(x.e||EVAL[0])}; });
    const res=await fetch('/api/recommend',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({taste:A,day,rest,sea:seaNow})});
    const data=await res.json();
    if(!res.ok) throw new Error(data.error);
    if(mine()) aiShow(aiAns={data,rows,rest,w:dayWord()});
  }catch(e){ console.warn('AI 추천 실패:',e.message); if(mine()) result('테스트 AI가 답하지 못해서 점수로 고른 추천을 보여 줘요.'); }
}
function aiShow({data,rows,rest,w}){
  frame(N+1,say(esc(data.say),A.lv==='intro'?'강사와 꼭 함께해요.':'버디, 가이드와 꼭 함께해요.',rest?'firm':'happy')+
    data.picks.map((p,i)=>{ const r=rows.find(x=>x.s.id===p.id), s=r.s, now=nowOf(r,w);
      return `<div class="pick tr ${r.stop?'stop':i?'sub':''}"><small>${r.stop?'잔잔한 날 가 볼 곳':i?`${i+1}번째 추천`:'⭐ 가장 잘 맞는 곳'}</small><h3>${s.name}</h3>
      <p class="meta">${s.area} · ${s.level} · ${s.entry} 입수</p>
      <p class="tl">추천 이유</p><p class="tx">${esc(p.why)}</p><p class="tl">코스 설명</p><p class="tx">${esc(p.course)}</p>
      <p class="tn" style="--c:${now[0]}">${now[1]}</p>
      <button class="${i?'ghost':'cta'}" data-s="${s.id}">어떤 바다인지 보기</button></div>`; }).join('')+
    `<button class="ghost" id="tAgain">처음부터 다시 고르기</button>
    <p class="fine">AI 테스트 화면이에요. 틀린 내용이 있을 수 있어요. 들어갈 수 있는지는 다이빙센터와 강사가 정해요.</p>`);
  box.querySelectorAll('[data-s]').forEach(b=>b.onclick=()=>openSpot(b.dataset.s));
  $('tAgain').onclick=again;
}

/* ---------- 이동 ---------- */
function show(step){
  // 답이 비어 있으면(다시 고르기 뒤에 앞으로 가기 등) 빈 질문부터
  const miss=QS.findIndex(Q=>!A[Q.k]);
  if(miss>=0&&step>miss) step=miss;
  at=step; box.hidden=false; document.body.classList.add('tasting');
  step<N?ask(step):step===N?check():AI?aiResult():result();
}
function hide(){ at=-1; box.hidden=true; document.body.classList.remove('tasting'); $('tasteBtn').focus({preventScroll:true}); }
function go(step,edit){ cur={t:step,d:((history.state&&history.state.d)||0)+1,edit:!!edit}; history.pushState(cur,''); show(step); }
addEventListener('popstate',e=>{
  const st=e.state, on=st&&st.t!=null;
  if(!box.hidden&&$('sheet').classList.contains('on')){ closeSheet(); history.pushState(cur,''); return; }   // 안내가 펼쳐져 있으면 안내만 닫아요
  if(on){ cur=st; show(st.t); } else if(!box.hidden) hide();
});
if(history.state&&history.state.t!=null) history.replaceState(null,'');
function openTaste(){ QS.forEach(Q=>delete A[Q.k]); go(0); }
$('tasteBtn').onclick=openTaste;
if(new URLSearchParams(location.search).has('taste')) openTaste();
})();
