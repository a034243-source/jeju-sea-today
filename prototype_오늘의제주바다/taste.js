/* 오늘의 제주 바다 · 취향으로 고르기
   질문 4개 → 확인 → 고르는 중 → 추천 한 곳(맞는 곳이 없으면 안내). index.html의 EVAL·setLv·openSpot과 spots.js의 SPOTS를 써요.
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

// 보여 줄 목록. fit: 조건에 맞는 곳만, wide: 지역과 취향을 넓혀서, calm: 거친 날 나중에 가 볼 곳
function pickList(){
  const all=rank();
  if(mode==='calm') return all;
  return all.filter(x=>!x.stop&&(mode==='wide'||((A.area==='any'||x.here)&&(x.see||x.tags.length))));
}

/* ---------- 그리기 ---------- */
const box=document.getElementById('taste');
let cur=null, at=-1, list=[], nth=0, mode='fit', ready=false, over=false;
function fresh(){ nth=0; mode='fit'; ready=false; over=false; aiAns=null; }      // 답이 바뀌면 처음부터 다시 골라요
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
    A[Q.k]=b.dataset.v; fresh();
    box.querySelectorAll('.to button').forEach(x=>{ const on=x===b; x.classList.toggle('on',on); x.setAttribute('aria-pressed',on); });
    setTimeout(()=>{ if(box.hidden||at!==i) return; history.state.edit?history.back():go(i+1); },180);
  });
}
function check(){
  frame(N,say('다 골랐수다! 이대로 찾아볼까요?','고치고 싶은 건 눌러서 다시 골라요.')+
    `<div class="tc">${QS.map((Q,i)=>{ const a=pickOf(Q.k); return `<button data-i="${i}"><span>${Q.label}</span><b>${a[1]} ${a[2]}</b><em>바꾸기</em></button>`; }).join('')}</div>
     <button class="cta" id="tGo">추천 받기</button>`);
  box.querySelectorAll('.tc button').forEach(b=>b.onclick=()=>go(+b.dataset.i,true));
  $('tGo').onclick=()=>{ fresh(); go(N+1); };
}
function applyLv(){
  if(LV===A.lv&&EVAL.length) return;
  if(EVAL.length) setLv(A.lv); else { LV=A.lv; try{ localStorage.setItem('jejuSea.lv',LV); }catch(e){} }
}

/* ---------- 고르는 동안 ---------- */
const wait=ms=>new Promise(f=>setTimeout(f,ms));
const STEPS=['숨 한 번 크게! 후~','바람과 파도를 살펴봐요','내 취향에 맞는 바다를 골라요'];
let run=0;
const alive=my=>my===run&&!box.hidden&&at===N+1;
function loading(){
  frame(N+1,say('바당(바다)에 얼른 다녀오쿠다!','추천을 고르는 중…').replace('class="ts"','class="ts only"')+
    `<div class="tsea" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><div class="avatar">${sumbiSVG('happy')}</div></div>
     <ol class="tsteps" role="status" aria-label="추천을 고르는 중">${STEPS.map(x=>`<li>${x}</li>`).join('')}</ol>`);
}
function step(i){ box.querySelectorAll('.tsteps li').forEach((li,k)=>{ li.className=k<i?'ok':k===i?'on':''; }); }
async function forecast(){ for(let i=0;i<20&&!EVAL.length;i++) await wait(500); applyLv(); }      // 바다 예보를 먼저 받아요
async function search(){
  const my=++run;
  loading(); step(0); await wait(700); if(!alive(my)) return;
  step(1); await Promise.all([forecast(),wait(700)]); if(!alive(my)) return;
  step(2); await wait(700); if(!alive(my)) return;
  ready=true; result();
}

// 오늘 바다 상태 한 줄: [색, 글]
function nowOf(r,w){
  return r.stop?['var(--stop)',`<b>${w}은 쉬어요.</b> ${reason(r.e||EVAL[0])} 잔잔한 날 가 볼 곳으로 남겨 둬요.`]
    :!r.e?['var(--muted)',`여기는 아직 ${w} 예보를 보지 못해요. 바다 상태를 센터에 꼭 물어봐요.`]
    :[ST[r.e.st][1],`<b>${w} ${r.e.p.name} 쪽 바다는 ‘${ST[r.e.st][0]}’${r.e.st==='care'?'예요':'이에요'}.</b> ${reason(r.e)}`];
}
// 인터넷이 안 되거나 시연용 날씨를 골랐으면 진짜 바다 상태가 아니라고 알려 줘요
const fake=()=>MODE!=='live'||/실패/.test(SRC);
const guide=()=>A.lv==='intro'?'강사와 꼭 함께! 숨 한 번 크게! 후~':'버디, 가이드와 함께! 숨 한 번 크게! 후~';
function result(note){
  list=pickList();
  if(!list.length||over) return empty();
  const r=list[nth], s=r.s, w=dayWord(), why=[], calm=mode==='calm';
  if(r.see) why.push(r.see);
  if(r.tags.length) why.push(`${r.tags.map(t=>'#'+t.replace(/ /g,'')).join(' ')} 분위기예요`);
  why.push(`${s.level} 난이도라 ${A.lv==='intro'?'처음인 사람에게':LEVELS[A.lv].name+' 자격에'} 맞춰 골랐어요`);
  if(!r.see) why.push(`‘${pickOf('see')[2]}’에 대한 자료는 아직 찾지 못했어요`);
  if(A.area!=='any'&&!r.here) why.push(`${pickOf('area')[2]} 말고 다른 지역까지 넓혀서 골랐어요`);
  const now=nowOf(r,w);
  frame(N+1,say(calm?`잔잔한 날엔 <b>${s.name}</b> 어떻수과?`:`${nth?'그럼':'내 취향엔'} <b>${s.name}</b> 추천이우다!`,calm?`${w}은 쉬고, 다음에 가 봐요.`:guide(),calm?'firm':'happy')+
    `<div class="pick tr ${r.stop?'stop':''}">${spotPic(s)}<small>${r.stop?'잔잔한 날 가 볼 곳':'⭐ 내 취향에 맞는 한 곳'}</small><h3>${s.name}</h3>
      <p class="meta">${s.area} · ${s.level} · ${s.entry} 입수</p><p class="why">${s.intro}</p>
      <ul>${why.map(x=>`<li>${x}</li>`).join('')}</ul>
      <p class="tn" style="--c:${now[0]}">${now[1]}${fake()?' <b>(예시 날씨예요)</b>':''}</p>
      <button class="cta" id="tSpot">어떤 바다인지 보기</button></div>
    ${actions()}
    ${note?`<p class="fine">${note}</p>`:''}
    <p class="fine">난이도와 생물은 아직 확인이 필요한 정보가 있어요. 들어갈 수 있는지는 다이빙센터와 강사가 정해요.</p>`);
  $('tSpot').onclick=()=>openSpot(s.id);
  wire(()=>{ if(nth+1<list.length) nth++; else over=true; result(note); },()=>shareText([{s,why:why.filter(x=>x.startsWith('#')||x===r.see),now:now[1]}]));
}

/* ---------- 결과 아래 버튼 ---------- */
const actions=()=>`<div class="tact"><button class="ghost" id="tRetry">🔄 다시 받기</button><button class="ghost" id="tEdit">✏️ 입력 바꾸기</button></div>
    <button class="ghost tcopy" id="tCopy" aria-live="polite">결과 복사하기</button>`;
function wire(retry,text){
  $('tRetry').onclick=retry;
  $('tEdit').onclick=()=>history.back();      // 바로 앞이 답을 모아 둔 확인 화면이에요
  $('tCopy').onclick=()=>copy(text());
}
const plain=h=>{ const d=document.createElement('div'); d.innerHTML=h; return d.textContent.trim(); };
function shareText(items){
  const t=new Date(Date.now()+(DAY==='tom'?864e5:0)), web=location.protocol==='https:'?location.origin+location.pathname:'https://a034243-source.github.io/jeju-sea-today/site/app/';
  return ['🌊 제주 다이빙, 여기 어때요?',
    ...items.map(({s,why,now},i)=>`${items.length>1?i+1+'. ':''}📍 ${s.name}\n${s.area} · ${s.level} · ${s.entry} 입수\n${s.intro}${why.length?'\n'+why.map(x=>'✔ '+x).join('\n'):''}\n\n${t.getMonth()+1}월 ${t.getDate()}일 바다 (${fake()?'예시 날씨':'예보 기준'})\n${plain(now).replace(/^(오늘|내일)은? /,'')}`),
    '들어갈 수 있는지는 다이빙센터와 강사에게 꼭 물어봐요.',
    `나한테 맞는 바다도 찾아봐요 👉 ${web}?taste=1`].join('\n\n');
}
async function copy(text){
  const b=$('tCopy'); let ok=false;
  try{ await navigator.clipboard.writeText(text); ok=true; }
  catch(e){ const a=document.createElement('textarea'); a.value=text; a.style.cssText='position:fixed;opacity:0'; box.append(a); a.select(); try{ ok=document.execCommand('copy'); }catch(e2){} a.remove(); }
  if(!b.isConnected) return;
  if(ok){ b.textContent='복사했어요 ✓ 친구에게 붙여 넣어요'; clearTimeout(b.t); b.t=setTimeout(()=>{ b.textContent='결과 복사하기'; },3500); return; }
  b.textContent='복사가 안 돼요. 아래 글을 길게 눌러요';
  if(!$('tText')){ b.insertAdjacentHTML('afterend','<textarea class="tcopytx" id="tText" readonly aria-label="친구에게 보낼 글"></textarea>'); $('tText').value=text; }
}

/* ---------- 맞는 바다가 없을 때 ---------- */
function empty(){
  const all=rank(), w=dayWord(), name=pickOf('area')[2], near=all.filter(x=>A.area==='any'||x.here), rest=all.every(x=>x.stop);
  // 왜 없는지, 어떤 답을 바꾸면 좋은지
  const [q,sub,bad]=rest?[`${w}은 안 돼마씸! 바당(바다)이 거칠어요.`,`${w}은 들어갈 바다가 없어요. ${reason(EVAL[0])}`,[]]
    :over?['맞는 바다는 이게 다우다!',`보여 준 ${list.length}곳 말고는 조건에 맞는 곳이 없어요.`,[]]
    :!near.length?['딱 맞는 바다를 못 찾았수다.',`${name}에는 내 경험에 맞는 곳이 아직 없어요.`,['area']]
    :near.every(x=>x.stop)?[`${name} 바다는 ${w} 쉬어야 해마씸.`,reason((near.find(x=>x.e)||{e:EVAL[0]}).e),['area']]
    :['딱 맞는 바다를 못 찾았수다.','보고 싶은 것과 기분에 맞는 곳이 없어요.',['see','mood']];
  const tom=rest&&DAY==='today'&&SETS.tom, wide=!rest&&mode==='fit'&&all.some(x=>!x.stop&&!list.includes(x)), back=over&&list.length;
  frame(N+1,say(q,sub,rest?'firm':'worry')+
    `<div class="tno"><h3>${bad.length?'빨간 답을 바꾸면 찾기 쉬워요':'내가 고른 답'}</h3>
      <div class="tc">${QS.map((Q,i)=>{ const a=pickOf(Q.k); return `<button data-i="${i}" class="${bad.includes(Q.k)?'bad':''}"><span>${Q.label}${bad.includes(Q.k)?' · 바꿔 보세요':''}</span><b>${a[1]} ${a[2]}</b><em>바꾸기</em></button>`; }).join('')}</div></div>
     ${tom?'<button class="cta" id="tTom">내일 바다로 찾기</button>':''}
     ${rest?'<button class="ghost" id="tCalm">잔잔한 날 가 볼 곳 보기</button>':''}
     ${wide?`<button class="cta" id="tWide">${A.area==='any'?'취향을 넓혀서 찾기':'다른 지역까지 찾기'}</button>`:''}
     ${back?'<button class="ghost" id="tFirst">추천을 처음부터 다시 보기</button>':''}`);
  box.querySelectorAll('.tno [data-i]').forEach(b=>b.onclick=()=>go(+b.dataset.i,true));
  const on=(id,f)=>{ if($(id)) $(id).onclick=f; };
  on('tTom',()=>{ DAY='tom'; showSrc(); render(); search(); });
  on('tCalm',()=>{ mode='calm'; nth=0; over=false; result(); });
  on('tWide',()=>{ mode='wide'; nth=0; over=false; search(); });
  on('tFirst',()=>{ nth=0; over=false; result(); });
}

/* ---------- AI 추천 (내 컴퓨터의 테스트 서버에서만) ----------
   주소에 ai=1이 있고 localhost일 때만 켜져요. 공개 앱은 위의 점수 추천을 그대로 써요. */
const AI=['localhost','127.0.0.1'].includes(location.hostname)&&new URLSearchParams(location.search).has('ai');
const esc=x=>String(x).replace(/[&<>"']/g,c=>`&#${c.charCodeAt(0)};`);
let aiAns=null;
async function aiResult(){
  if(aiAns) return aiShow(aiAns);
  const my=++run, mine=()=>alive(my);
  loading(); step(1);
  try{
    await forecast(); step(2);
    const rows=rank(), seaNow={}, rest=rows.every(x=>x.stop), day=DAY;
    rows.forEach(x=>{ if(x.e||x.stop) seaNow[x.s.id]={st:x.stop?'stop':x.e.st,why:reason(x.e||EVAL[0])}; });
    const res=await fetch('/api/recommend',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({taste:A,day,rest,sea:seaNow})});
    const data=await res.json();
    if(!res.ok) throw new Error(data.error);
    if(mine()) aiShow(aiAns={data,rows,rest,w:dayWord()});
  }catch(e){ console.warn('AI 추천 실패:',e.message); if(mine()){ ready=true; result('테스트 AI가 답하지 못해서 점수로 고른 추천을 보여 줘요.'); } }
}
function aiShow({data,rows,rest,w}){
  frame(N+1,say(esc(data.say),A.lv==='intro'?'강사와 꼭 함께해요.':'버디, 가이드와 꼭 함께해요.',rest?'firm':'happy')+
    data.picks.map((p,i)=>{ const r=rows.find(x=>x.s.id===p.id), s=r.s, now=nowOf(r,w);
      return `<div class="pick tr ${r.stop?'stop':i?'sub':''}">${spotPic(s)}<small>${r.stop?'잔잔한 날 가 볼 곳':i?`${i+1}번째 추천`:'⭐ 가장 잘 맞는 곳'}</small><h3>${s.name}</h3>
      <p class="meta">${s.area} · ${s.level} · ${s.entry} 입수</p>
      <p class="tl">추천 이유</p><p class="tx">${esc(p.why)}</p><p class="tl">코스 설명</p><p class="tx">${esc(p.course)}</p>
      <p class="tn" style="--c:${now[0]}">${now[1]}</p>
      <button class="${i?'ghost':'cta'}" data-s="${s.id}">어떤 바다인지 보기</button></div>`; }).join('')+
    `${actions()}
    <p class="fine">AI 테스트 화면이에요. 틀린 내용이 있을 수 있어요. 들어갈 수 있는지는 다이빙센터와 강사가 정해요.</p>`);
  box.querySelectorAll('[data-s]').forEach(b=>b.onclick=()=>openSpot(b.dataset.s));
  wire(()=>{ aiAns=null; aiResult(); },()=>shareText(data.picks.map(p=>{ const r=rows.find(x=>x.s.id===p.id); return {s:r.s,why:[p.why],now:nowOf(r,w)[1]}; })));
}

/* ---------- 이동 ---------- */
function show(step){
  // 답이 비어 있으면(다시 고르기 뒤에 앞으로 가기 등) 빈 질문부터
  const miss=QS.findIndex(Q=>!A[Q.k]);
  if(miss>=0&&step>miss) step=miss;
  at=step; box.hidden=false; document.body.classList.add('tasting');
  step<N?ask(step):step===N?check():ready?result():AI?aiResult():search();
}
function hide(){ at=-1; box.hidden=true; document.body.classList.remove('tasting'); $('tasteBtn').focus({preventScroll:true}); }
function go(step,edit){ cur={t:step,d:((history.state&&history.state.d)||0)+1,edit:!!edit}; history.pushState(cur,''); show(step); }
addEventListener('popstate',e=>{
  const st=e.state, on=st&&st.t!=null;
  if(!box.hidden&&$('sheet').classList.contains('on')){ closeSheet(); history.pushState(cur,''); return; }   // 안내가 펼쳐져 있으면 안내만 닫아요
  if(on){ cur=st; show(st.t); } else if(!box.hidden) hide();
});
if(history.state&&history.state.t!=null) history.replaceState(null,'');
function openTaste(){ fresh(); QS.forEach(Q=>delete A[Q.k]); go(0); }
$('tasteBtn').onclick=openTaste;
if(new URLSearchParams(location.search).has('taste')) openTaste();
// 숨비에게 묻기(chat.js)가 스팟의 오늘 바다를 빌려 봐요
window.spotSea=s=>{ if(!EVAL.length) return null; const e=sea(s), stop=e?e.st==='stop':allStopped(); return {e,stop,line:nowOf({e,stop},dayWord())}; };
})();
