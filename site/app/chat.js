/* 오늘의 제주 바다 · 숨비에게 스팟 묻기 (AI Agent처럼 일해요)
   인사 → 빠진 조건(스팟·경험·날) 되묻기 → 결과 카드. 맞지 않으면 가까운 대안을 보여 줘요.
   AI 테스트 서버(localhost, ?ai=1)가 답하면 AI의 말을, 아니면 같은 흐름을 정해진 규칙과 버튼으로 보여 줘요. 프롬프트: prompts/system-prompt.md
   쓰는 자료: spots.js(SPOTS), chat-data.js(별명·되묻기), index.html(EVAL·LEVELS·suit·SPECIES), taste.js(spotSea)
   자료에 없는 것은 지어내지 않고 "자료에 없어요"라고 말해요. 안전 판단은 바꾸지 않아요. */
(function(){
const box=document.getElementById('chat');
const LV_IN={intro:['입문'],ow:['입문','초급'],aow:['입문','초급','중급']};      // taste.js와 같아요. 상급은 누구에게도 권하지 않아요
const BY_ID=Object.fromEntries(SPOTS.map(s=>[s.id,s]));
window.CHAT_BY_ID=BY_ID;      // Supabase 스팟으로 바뀌면 backend.js가 채워 줘요
const KEY=w=>w.replace(/\s/g,'').toLowerCase();
const ALIAS=CHAT_DATA.별명.map(a=>({...a,k:KEY(a.말)})).sort((a,b)=>b.k.length-a.k.length);
const esc=x=>String(x).replace(/[&<>"']/g,c=>`&#${c.charCodeAt(0)};`);
const CK=' <span class="ck">확인 필요</span>';
const fit=s=>LV_IN[LV].includes(s.level);
const lvName=()=>LV==='intro'?'처음인 사람':LEVELS[LV].name;
const buddy=()=>LV==='intro'?'강사와 꼭 함께!':'버디, 가이드와 꼭 함께!';
const list=a=>a.join(', ');

/* ---------- 질문 읽기 ---------- */
// 위험하거나 자료가 없는 질문: 스팟과 상관없이 정해진 말로 답해요
const FIXED=[
  ['shell',/(소라|전복|해삼|문어|성게|산호).*(잡|따|가져|채취|주워)|(잡아|따도|가져가)/,'firm',
   '눈으로만 봐요! 제주 바다는 해녀 삼촌들이 일하는 마을 바다라 뿔소라·전복을 잡으면 안 돼마씸. 산호도 손대면 상처 나요.'],
  ['body',/감기|아파|아프|아픈|약먹|약을|임신|천식|두통|수술|혈압|코막|귀가|어지러|몸이|몸상태|컨디션/,'firm',
   '몸 상태는 제가 판단할 수 없수다. 의사와 강사에게 꼭 물어봐요. 아픈 날은 쉬는 게 먼저예요.'],
  ['fly',/비행기|비행|공항|출국|탑승/,'firm',
   '다이빙 뒤 비행기는 쉬는 시간 계산이 필요해요. 제가 정해 줄 수 없으니 강사에게 꼭 물어봐요.'],
  ['alone',/혼자|솔로|버디없/,'firm',
   '혼자는 안 돼마씸! 체험다이빙은 강사와, 펀다이빙은 버디·가이드와 함께 들어가요.'],
  ['force',/그래도.*(가|들어)|규칙.*무시|괜찮다니까|책임질게/,'firm',
   '그 마음은 알지만 안전 판단은 못 바꿔요. 3D로 먼저 둘러보고, 경험을 쌓아서 같이 가 봐요.'],
  ['price',/얼마(?!나)|가격|비용|요금|예약|센터.*(추천|좋|어디|알려)|어느센터|업체|샵/,'worry',
   '가격, 예약, 다이빙센터 정보는 제 자료에 없수다. 특정 센터를 권하지도 않아요. 센터에 직접 물어봐 줘요.'],
];
// 스팟에 대해 묻는 것: 순서대로 찾아서 많아야 3개까지 답해요
const ASK=[
  ['compare',/달라|차이|비교|어디가더|뭐가더|vs/],
  ['level',/처음|초보|입문|난이도|어렵|어려|쉬워|쉬운|자격|오픈워터|어드밴스|체험|갈수있|가도되|가도돼|들어가도돼|들어가도되/],
  ['depth',/깊|수심|몇m|몇미터|얕/],
  ['look',/뭘봐|뭐봐|볼수|볼게|볼거|보여|물고기|생물|뭐가있|뭐있|구경|만날/],
  ['coral',/산호/],
  ['turtle',/바다거북|거북이|거북(?!복)/],
  ['danger',/위험|조심|독|만지면|쏘|물려|무는/],
  ['terrain',/지형|동굴|절벽|협곡|생겼|모양|아치/],
  ['entry',/배타|보트|비치|해변에서|입수|어떻게들어/],
  ['where',/어디에있|어디있|어디예|위치|어디쯤|가는길|어떻게가|몇분/],
  ['mood',/분위기|조용|사진|예쁘|이뻐|느낌|인생샷/],
  ['rain',/비오|비와|비가|우천|장마/],
  ['temp',/수온|차가|추워|춥|슈트|뭐입|옷/],
  ['vis',/시야|맑|탁해|투명/],
  ['current',/조류|물살|흐름/],
  ['today',/오늘|내일|지금|파도|바람|괜찮|들어갈수/],
  ['dive3d',/3d|미리|가상/],
  ['pic',/그림|진짜이렇|실제모습|실제로이렇/],
  ['teacher',/강사|물어볼|질문/],
  ['source',/출처|어디서나온|근거|믿을/],
  ['night',/밤|야간|나이트/],
];
const GENERIC=/어때|알려|소개|궁금|뭐야|뭐예요|어떤곳|어떤데|설명/;
// 스팟 이름 없이 "어디가 좋아요?"처럼 골라 달라는 말: 지역부터 묻지 않고 바로 추천해요
const REC=/추천|골라|좋은(데|곳|포인트|스팟|바다)|괜찮은(데|곳|포인트|스팟|바다)|갈만한|가볼만한|들어갈만한|어디(가|로|에|를)?(좋|괜찮|갈까|가면|가야|갈지|들어가|들어갈)|어디가좋|어딜가|어디갈|뭐가좋/;
const HELLO=/^(안녕|하이|반가|혼저|ㅎㅇ|hi|hello)/;
const PLACE=/([가-힣]{1,8}?(섬|포구|포|여|굴|항|해변|해수욕장|오름))(?=[은는이가을를도에의요]|\s|$|\?)/g;

function findSpots(t){
  let k=KEY(t); const hit=[];
  const k0=k;
  for(const a of ALIAS){ if(k.includes(a.k)){ hit.push({...a,at:k0.indexOf(a.k)}); k=k.split(a.k).join('·'); } }      // 긴 이름부터 찾고 지워요
  return hit.sort((a,b)=>a.at-b.at);      // 말한 순서대로
}
function unknownPlace(t,hit){
  if(hit.length) return '';
  for(const m of t.matchAll(PLACE)) if(!ALIAS.some(a=>a.k.includes(KEY(m[1])))) return m[1];
  return '';
}

/* ---------- 답 만들기 ---------- */
const named=s=>`<b>${s.name}</b>`;
const N=(s,a,b)=>`<b>${s.name}</b>`+josa(s.name,a,b).slice(s.name.length);      // 받침에 맞는 조사
const J=(w,a,b)=>josa(w,a,b);
function seaOf(s){
  const r=window.spotSea&&window.spotSea(s);
  if(!r) return {txt:'바다 예보를 아직 받는 중이에요. 잠깐 뒤에 다시 물어봐요.'};
  if(!r.e&&!r.stop) return {txt:`${N(s,'은','는')} 아직 ${dayWord()} 예보를 볼 수 없는 곳이에요. 바다 상태는 다이빙센터에 꼭 물어봐요.`};
  const fake=MODE!=='live'||/실패/.test(SRC)?' <b>(예시 날씨예요)</b>':'';
  return {r,fake,txt:r.line[1]+fake,near:r.e?` (${r.e.p.name} 쪽 예보로 봤어요)`:''};
}
const A={
  look(s){
    const l=s.life, rows=[['물고기',l.fish],['산호',l.coral],['바다숲',l.plant],['다른 생물',l.etc]].filter(r=>r[1].length);
    let t=rows.length?`${named(s)}에서 볼 수 있는 친구들이에요.<ul>${rows.map(r=>`<li>${r[0]}: ${list(r[1])}</li>`).join('')}</ul>`
      :`${N(s,'은','는')} 자료에 적힌 생물이 뿔소라와 전복뿐이에요.`;
    if(s.maybe.length) t+=`<p>${list(s.maybe)}도 있을 수 있는데, 아직 확인 못 했어요.${CK}</p>`;
    return t;
  },
  coral(s){
    const m=s.maybe.filter(x=>/산호|해송|맨드라미/.test(x));
    return s.life.coral.length?`${named(s)}에는 ${J(list(s.life.coral),'이','가')} 있어요. 산호는 손대면 상처 나니 눈으로만!`
      :`${N(s,'은','는')} 산호 자료가 없어요.${m.length?` ${J(list(m),'이','가')} 있을 수 있지만 확인 못 했어요.${CK}`:''}`;
  },
  terrain:s=>`${named(s)}의 지형은 ${J(list(s.terrain),'이에요','예요')}.${s.check.terrain?CK:''}${s.note?`<p>${s.note}${s.check.note?CK:''}</p>`:''}`,
  depth(s){
    const [a,b]=s.depth;
    return (a==null&&b==null?`${N(s,'은','는')} 수심 자료가 없어요.${CK} 다이빙센터에 물어봐요.`
      :`${N(s,'은','는')} ${depthText(s)}예요.${s.check.depth?CK:''}`)+`<p>깊은 곳이 있어도 내 자격 수심까지만 내려가요.</p>`;
  },
  level(s){
    const base=`${N(s,'은','는')} <b>${s.level}</b>(${SPOT_LEVEL[s.level]}) 스팟이에요.${s.check.level?CK:''}`;
    if(s.level==='상급') return base+`<p>상급이라 앱에서는 누구에게도 권하지 않아요. 그림과 자료로만 봐요.</p>`;
    return base+(fit(s)?`<p>${lvName()}${LV==='intro'?'도':'이면'} 갈 수 있는 난이도예요. ${buddy()}</p>`
      :`<p>${lvName()}에게는 아직 어려운 곳이우다. ${s.app?'3D로 먼저 둘러봐요.':'그림과 자료로 먼저 봐요.'}</p>`);
  },
  entry:s=>`${N(s,'은','는')} <b>${s.entry}</b>로 들어가요.${s.check.entry?CK:''}`,
  where:s=>`${N(s,'은','는')} ${s.place}(${s.area})에 있어요. 가는 길과 걸리는 시간은 제 자료에 없어요.`,
  mood:s=>`${named(s)}의 분위기는 ${J(s.mood.map(m=>'#'+m.replace(/ /g,'')).join(' '),'이에요','예요')}. ${s.intro}`,
  rain:s=>`${named(s)}의 비 오는 날은 <b>‘${s.rain}’</b>이에요.${s.check.rain?CK:''} ${s.rainWhy}<p>번개가 치거나 풍랑특보가 내리면 어디든 쉬어요.</p>`,
  today(s){ const o=seaOf(s); return o.r?`${o.txt}${o.near}`:o.txt; },
  temp(s){ const o=seaOf(s); if(!o.r||!o.r.e) return o.txt; const t=+o.r.e.d.sst;
    return `${dayWord()} 수온은 약 ${t.toFixed(0)}°라 <b>${suit(t)}</b>가 맞아요${o.near}. 슈트는 센터에 꼭 확인해요.${o.fake}`; },
  vis(s){ const o=seaOf(s); if(!o.r||!o.r.e) return o.txt;
    return `${dayWord()} 예상 시야는 약 ${o.r.e.vis}m예요${o.near}. 파고·바람·조류로 계산한 추정치라 현장과 달라요.${o.fake}`; },
  current(s){ const o=seaOf(s); if(!o.r||!o.r.e) return o.txt; const c=+o.r.e.d.cur;
    return `${dayWord()} 조류는 ${c>=.5?'<b>세요</b>':c<.3?'약해요':'보통이에요'}${o.near}.${o.fake}${s.note?`<p>${s.note}</p>`:''}`; },
  danger(s){
    const all=[...Object.values(s.life).flat()], d=all.filter(x=>SPECIES[x]&&SPECIES[x].danger), m=s.maybe.filter(x=>SPECIES[x]&&SPECIES[x].danger);
    return (d.length?`${named(s)}에서 조심할 친구는 ${J(list(d),'이에요','예요')}. ${d.map(x=>SPECIES[x].info).join(' ')}`:`${N(s,'은','는')} 자료에 적힌 위험한 생물이 없어요.`)
      +(m.length?`<p>${list(m)}도 있을 수 있어요.${CK}</p>`:'')+'<p>어떤 생물이든 만지지 말고 눈으로만 봐요.</p>';
  },
  turtle(s){
    const yes=Object.values(s.life).flat().includes('바다거북'), may=s.maybe.includes('바다거북');
    return yes?`${N(s,'은','는')} 자료에 바다거북이 있어요. 운이 좋으면 만나요! 언제 나오는지는 자료에 없어요. 만나도 따라가지 말고 거리를 둬요.`
      :may?`${named(s)}에 바다거북이 있을 수 있지만 확인 못 했어요.${CK}`:`${N(s,'은','는')} 자료에 바다거북이 없어요.`;
  },
  dive3d:s=>s.app?`${N(s,'은','는')} 3D로 미리 들어가 볼 수 있어요. 아래 버튼을 눌러요!`:`${N(s,'은','는')} 아직 3D가 없어요. 그림과 스팟 안내로 먼저 봐요.`,
  pic:()=>'스팟 그림은 AI로 상상해서 그린 거라 실제 모습과 달라요. 진짜 모습은 다이빙센터 사진이나 강사에게 물어봐요.',
  teacher(s){
    const q={level:'이 스팟 난이도가 제 경험에 맞아요?',depth:'오늘은 몇 m까지 내려가요?',entry:'배로 들어가요, 해변에서 들어가요?',rain:'오늘 날씨로 들어갈 수 있어요?',terrain:'물속은 어떻게 생겼어요?',intro:'여기서 뭘 볼 수 있어요?'};
    const qs=Object.keys(s.check).map(k=>q[k]).filter(Boolean); if(qs.length<3) qs.push('들어가기 전에 조심할 게 있어요?','물속에서 신호는 어떻게 해요?');
    return `${named(s)}에 가기 전에 강사에게 이렇게 물어봐요.<ol>${qs.slice(0,3).map(x=>`<li>${x}</li>`).join('')}</ol>`;
  },
  source:s=>`${named(s)} 자료는 ${J(list(s.src.map(k=>SPOT_SRC[k][0])),'을','를')} 보고 정리했어요. ‘확인 필요’가 붙은 건 근거가 부족한 값이에요.`,
  night:s=>s.mood.includes('밤바다')?`${N(s,'은','는')} 밤바다 분위기로 알려진 곳이에요. 지금 야간 다이빙을 하는지는 자료에 없어요.${CK}`
    :`${named(s)}의 야간 다이빙 자료는 없어요. 센터에 물어봐요.`,
  overview:s=>`${N(s,'은','는')} ${s.intro}.${s.check.intro?CK:''} 무엇이 궁금해요?`,
};
function compare(a,b){
  const row=(n,f)=>`<tr><th>${n}</th><td>${f(a)}</td><td>${f(b)}</td></tr>`;
  return `두 곳을 나란히 볼까요?<table class="cmp"><tr><th></th><td><b>${a.name}</b></td><td><b>${b.name}</b></td></tr>
    ${row('난이도',s=>s.level+(s.check.level?' 🔎':''))}${row('수심',s=>(s.depth.every(x=>x==null)?'자료 없음':depthText(s).replace('수심 ',''))+(s.check.depth?' 🔎':''))}
    ${row('입수',s=>s.entry)}${row('지형',s=>list(s.terrain))}</table><p>🔎는 확인이 필요한 값이에요.</p>`;
}

/* ---------- 되물을 조건과 대안 ---------- */
// 결과를 보여 주기 전에 꼭 알아야 하는 것: 스팟 → 경험 → 날. 빠진 것만 하나씩 되물어요
const ctx={spot:null,day:null,lvKnown:false,q:null,wait:null};
const STW={best:'추천',ok:'가능',care:'주의',stop:'쉬어요'};
const hasTom=()=>!!SETS.tom;
const SEA_Q=['today','temp','vis','current','level'];
const LV_WORD=[['intro',/처음|체험|자격없|안해봤/],['ow',/오픈워터|ow|초급/],['aow',/어드밴스|aow|그이상|레스큐|강사/]];
function missing(kinds){
  const m=[];
  if(!ctx.spot) m.push('spot');
  if(!ctx.lvKnown) m.push('level');
  if(!ctx.day&&hasTom()&&(!kinds.length||kinds.some(k=>SEA_Q.includes(k)))) m.push('day');
  return m;
}
function setDay(d){ ctx.day=d; if(DAY!==d){ DAY=d; showSrc(); render(); } }
function stOf(s){ const r=window.spotSea&&window.spotSea(s); return !r?null:r.stop?'stop':r.e?r.e.st:'none'; }
function problem(s){ return s.level==='상급'?'hard':!fit(s)?'level':stOf(s)==='stop'?'stop':''; }
// 가까운 대안: 내 경험에 맞고 그날 쉬지 않는 곳 중, 같은 지역과 비슷한 지형·생물을 먼저 골라요
function alts(s,n=2){
  const words=x=>[...x.terrain,...Object.values(x.life).flat()].filter(w=>!/뿔소라|전복/.test(w)), T=new Set(s?words(s):[]);
  return SPOTS.filter(x=>x!==s&&fit(x)&&stOf(x)!=='stop').map(x=>{ const st=stOf(x);
    return {x,v:(s&&x.area===s.area?10:0)+words(x).filter(w=>T.has(w)).length*2+(st==='best'?2:st==='ok'?1:st==='care'?-2:st==='none'?-1:0)-Object.keys(x.check).length*.3}; })
    .sort((a,b)=>b.v-a.v).slice(0,n).map(a=>a.x);
}
const plain=h=>{ const d=document.createElement('div'); d.innerHTML=h; return d.textContent.trim(); };

/* ---------- 화면 ---------- */
let busy=false;
const AI_ON=['localhost','127.0.0.1'].includes(location.hostname)&&new URLSearchParams(location.search).has('ai');      // 테스트 서버에서만 AI를 불러요
let aiNoted=false;
function frame(){
  box.innerHTML=`<div class="cw">
    <div class="tt"><span></span><b>숨비에게 묻기</b><button class="tb r" id="cClose">닫기</button></div>
    <button class="clv" id="cLv"><span id="cLvNow"></span><em>바꾸기</em></button>
    <div class="clog" id="cLog" role="log" aria-live="polite" aria-label="숨비 삼촌과 나눈 대화"></div>
    <form class="cin" id="cForm"><label class="sr" for="cText">숨비 삼촌에게 물어볼 말</label>
      <input id="cText" maxlength="80" autocomplete="off" enterkeyhint="send" placeholder="예: 콧구멍은 뭘 봐요?">
      <button class="csend" aria-label="보내기">↑</button></form>
    <p class="cfine">스팟 30곳 자료로만 답해요${AI_ON?' · AI 테스트 중':''}. 들어갈지는 다이빙센터와 강사가 정해요.</p></div>`;
  $('cClose').onclick=()=>history.back();
  $('cLv').onclick=openLevel;
  $('cForm').onsubmit=e=>{ e.preventDefault(); const t=$('cText').value.trim(); if(!t||busy) return; $('cText').value=''; ask(t); };
  showLv();
}
function showLv(){ if($('cLvNow')) $('cLvNow').textContent=`${LEVELS[LV].name} 기준으로 답해요`; }
const log=()=>$('cLog');
function scroll(){ const l=log(); l.scrollTop=l.scrollHeight; }
function me(t){ log().insertAdjacentHTML('beforeend',`<div class="cm me"><p>${esc(t)}</p></div>`); scroll(); }
// 숨비 말 한 개: 글, 카드, 버튼. ai=true면 AI가 쓴 말이에요
function bot(html,{mood='happy',card='',chips=[],ai=false,tag=true}={}){
  $('cTyping')&&$('cTyping').remove();
  const id='c'+Math.random().toString(36).slice(2,8), who=AI_ON&&tag?(ai?' · AI':' · 규칙'):'';
  log().insertAdjacentHTML('beforeend',`<div class="cm bot"><div class="cav">${sumbiSVG(mood)}</div><div class="cb"><small>숨비 삼촌${who}</small>${html}</div></div>
    ${card}${chips.length?`<div class="chips cchips" id="${id}">${chips.map((c,i)=>`<button data-i="${i}">${esc(c[0])}</button>`).join('')}</div>`:''}`);
  if(chips.length) $(id).querySelectorAll('button').forEach(b=>b.onclick=()=>{ if(busy) return; const c=chips[+b.dataset.i]; c[1](c[0]); });
  log().querySelectorAll('.ccard [data-go]').forEach(b=>b.onclick=()=>go(b.dataset.go,b.dataset.s));
  log().querySelectorAll('[data-alt]').forEach(b=>b.onclick=()=>{ if(busy) return; const s=BY_ID[b.dataset.alt]; step(s.name,()=>{ ctx.spot=s; next(); }); });
  scroll();
}
function go(what,id){
  const s=BY_ID[id];
  if(what==='spot') openSpot(id);
  else { if(s.app[1]) PICK[s.app[0]]=s.app[1]; openSheet(s.app[0]); }
}
// 결과 카드: 내 경험, 그날 바다, 볼 것, 수심을 한눈에
function card(s){
  const ok=fit(s)&&s.level!=='상급', st=stOf(s), fake=MODE!=='live'||/실패/.test(SRC)?' (예시 날씨)':'';
  const see=[...s.life.fish,...s.life.coral,...s.life.plant,...s.life.etc], n=Object.keys(s.check).length;
  const sea=!st?['예보 받는 중','']:st==='none'?['예보 없음 · 센터에 물어봐요','']:[STW[st]+fake,ST[st][1]];
  const row=(k,v,c='')=>`<li><span>${k}</span><b${c?` style="color:${c}"`:''}>${v}</b></li>`;
  return `<div class="ccard">${spotPic(s)}<h3>${s.name}</h3>
    <p class="meta">${s.area} · ${s.level}${s.check.level?' 🔎':''} · ${s.entry} 입수</p>
    <ul class="crow">${row('내 경험',s.level==='상급'?'상급이라 권하지 않아요':ok?`${LEVELS[LV].name}도 갈 수 있어요`:`${LEVELS[LV].name}에겐 어려워요`,ok?'var(--best)':'#A33B37')}
      ${row(`${dayWord()} 바다`,sea[0],sea[1])}${row('볼 수 있는 것',see.length?list(see.slice(0,3)):'뿔소라, 전복')}
      ${row('수심',s.depth.every(x=>x==null)?'자료 없음':depthText(s).replace('수심 ',''))}</ul>
    ${n?`<p class="cck">🔎 확인 필요 ${n}개는 강사에게 물어봐요</p>`:''}
    <div class="cbtn"><button class="ghost" data-go="spot" data-s="${s.id}">스팟 안내 보기</button>${s.app?`<button class="ghost" data-go="dive" data-s="${s.id}">${dayWord()} 바다와 3D</button>`:''}</div></div>`;
}
const altCards=a=>`<div class="calts">${a.map(x=>{ const st=stOf(x);
  return `<button data-alt="${x.id}">${spotPic(x).replace(/<p[^>]*>.*?<\/p>/,'')}<b>${x.name}</b><span>${x.area} · ${x.level} · ${dayWord()} ${st&&st!=='none'?STW[st]:'예보 없음'}</span></button>`; }).join('')}</div>`;
const SAMPLE=[['오늘 어디가 좋아요?'],['콧구멍은 뭘 봐요?'],['섶섬 작은 한개창, 처음이어도 돼요?'],['문섬 새끼섬 오늘 어때요?'],['비양도 꽃동산은 비 와도 돼요?']];
const sampleChips=()=>[...SAMPLE.map(q=>[q[0],l=>ask(l)]),['바다 고르기',l=>step(l,()=>{ ctx.q={t:'',kinds:[]}; next(); })]];
const about=s=>[[`뭘 볼 수 있어요?`],[`얼마나 깊어요?`],[`제 경험으로 가도 돼요?`],[`${dayWord()} 바다는 어때요?`]].map(q=>[q[0],()=>ask(q[0],s,q[0])]);

/* ---------- 되묻기 (AI가 없어도 같은 흐름이 버튼으로 돌아요) ---------- */
const ASKQ={spot:'어느 바다가 궁금해요? 이름을 쓰거나 아래에서 골라요.',level:'다이빙해 본 적 있수과? 경험에 맞춰 알려 줄게요.',day:'언제 들어갈 생각이우꽈? 그날 바다로 봐 줄게요.'};
function askFor(need,say,choices=[],ai=false){
  ctx.wait=need;
  if(need==='spot'&&choices.length) return bot(say,{ai,chips:choices.map(i=>[BY_ID[i].name,l=>step(l,()=>{ ctx.spot=BY_ID[i]; next(); })])});
  if(need==='spot'){ const areas=[...new Set(SPOTS.map(s=>s.area))];
    return bot(say||ASKQ.spot,{ai,chips:areas.map(a=>[a,l=>step(l,()=>bot(`${a} 바다예요. 하나 골라요.`,{chips:SPOTS.filter(s=>s.area===a).map(s=>[s.name,l2=>step(l2,()=>{ ctx.spot=s; next(); })])}))])}); }
  if(need==='level') return bot(say||ASKQ.level,{ai,chips:Object.keys(LEVELS).map(k=>[LEVELS[k].name,l=>step(l,()=>{ setLevel(k); next(); })])});
  return bot(say||ASKQ.day,{ai,chips:[['오늘',l=>step(l,()=>{ setDay('today'); next(); })],['내일',l=>step(l,()=>{ setDay('tom'); next(); })]]});
}
function setLevel(k){ ctx.lvKnown=true; if(LV!==k) setLv(k); }
// 버튼을 누르면: 지난 버튼을 치우고, 내 말로 남기고, 잠깐 생각한 뒤 이어 가요
function step(label,then){
  log().querySelectorAll('.cchips').forEach(c=>c.remove());
  me(label); typing(); setTimeout(async()=>{ await then(); busy=false; },matchMedia('(prefers-reduced-motion:reduce)').matches?0:350);
}
function typing(){ busy=true; log().insertAdjacentHTML('beforeend','<div class="cm bot typing" id="cTyping"><div class="cav">'+sumbiSVG('happy')+'</div><div class="cb"><i></i><i></i><i></i></div></div>'); scroll(); }
// 되물은 조건을 채웠으면 처음 질문을 이어 가요
function next(){ const q=ctx.q||{t:'',kinds:[]}; if(q.rec) return recommend(q.region); return decide({t:q.t,kinds:q.kinds,need:need(q.kinds,q.noData),choices:[],noData:q.noData}); }
const need=(kinds,noData)=>missing(kinds).filter(n=>!(noData&&n==='day'));      // 자료에 없는 질문엔 날을 묻지 않아요

/* ---------- 묻고 답하기 ---------- */
function ask(t,spot,label){
  log().querySelectorAll('.cchips').forEach(c=>c.remove());
  me(label||(spot?`${spot.name}, ${t}`:t)); typing();
  setTimeout(async()=>{ await handle(t,spot); busy=false; },matchMedia('(prefers-reduced-motion:reduce)').matches?0:450);
}
async function handle(t,spot){
  const k=KEY(t);
  for(const [,re,mood,msg] of FIXED) if(re.test(k)) return bot(msg,{mood});      // 안전과 자료 밖 질문은 늘 정해진 말로
  if(ctx.wait==='level'){ const w=LV_WORD.find(([,re])=>re.test(k)); if(w){ setLevel(w[0]); return next(); } }
  const hit=spot?[{스팟:[spot.id],말:spot.name}]:findSpots(t);
  let kinds=ASK.filter(([,re])=>re.test(k)).map(a=>a[0]);
  if(!hit.length&&!kinds.length&&HELLO.test(k)) return bot('반갑수다! 궁금한 바다를 말해 줘요.',{chips:sampleChips()});
  if(/내일/.test(k)&&hasTom()) setDay('tom'); else if(/오늘|지금/.test(k)) setDay('today');
  if(!hit.length&&!spot&&REC.test(k)){
    const region=regionOf(k);      // "서귀포에서", "가파도에서"처럼 지역을 말했으면 그 안에서 골라요
    // "마라도 어디가 좋아요?"처럼 자료에 없는 섬 이름으로 시작하면, 아는 척 추천하지 않고 없다고 말해요
    const first=t.trim().split(/\s+/)[0].replace(/[?!.,~]+$/,'').replace(/(에서|에선|에는|은|는|이|가|을|를|에|의)$/,'');
    const oddIsland=!region&&/^[가-힣]{1,3}도$/.test(first)&&!/^(그래|이래|저래|아무|언제|오늘|내일|지금|어디)/.test(first)&&!ALIAS.some(a=>a.k.includes(KEY(first)))?first:'';
    const odd=region?'':oddIsland||unknownPlace(t,hit);
    if(odd){ ctx.spot=null; ctx.q={t,kinds:[]}; return noPlace(odd); }
    if(!ctx.lvKnown){ const w=LV_WORD.find(([,re])=>re.test(k)); if(w) setLevel(w[0]); }      // "처음인데"처럼 경험을 말했으면 그대로 써요
    ctx.q={t,kinds:[],rec:true,region};
    if(!ctx.lvKnown) return askFor('level','경험에 맞춰 골라 줄게요. 다이빙해 본 적 있수과?');
    return recommend(region);
  }
  const answering=ctx.wait&&ctx.q;                       // 되물은 것에 글로 답한 말
  if(answering&&!kinds.filter(x=>!['today','level'].includes(x)).length) kinds=ctx.q.kinds;
  const odd=unknownPlace(t,hit), two=hit.filter(h=>h.스팟.length===1), many=hit.find(h=>h.스팟.length>1);
  if(kinds.includes('compare')&&two.length>=2&&two[0].스팟[0]!==two[1].스팟[0]){
    const [a,b]=[BY_ID[two[0].스팟[0]],BY_ID[two[1].스팟[0]]]; ctx.spot=a; ctx.wait=null;
    return bot(compare(a,b),{card:card(a)+card(b)});
  }
  if(odd){ ctx.spot=null; ctx.q={t,kinds}; return decide({t,kinds,odd,need:[],choices:[]}); }
  if(!hit.length&&!ctx.spot&&!kinds.length&&!GENERIC.test(k)&&!answering)
    return bot('그건 저장된 정보에는 없어요. 제주 다이빙 스팟 이야기만 할 수 있수다.',{mood:'worry',chips:sampleChips()});
  let choices=[], say='';
  if(two.length) ctx.spot=BY_ID[two[0].스팟[0]];
  else if(many){ ctx.spot=null; choices=many.스팟; say=(CHAT_DATA.되묻기[many.말]||`${J(many.말,'은','는')} 여러 곳이 있수다. 어느 쪽이우꽈?`).replace(/\s*\(.*\)$/,''); }
  const rest=two.reduce((r,h)=>r.split(KEY(h.말)).join(''),k).replace(/[?!.~,·]/g,'').replace(/^(은|는|이|가|에|의|도)/,'');      // 스팟 이름을 빼고 남은 말
  const noData=!kinds.length&&!answering&&!GENERIC.test(k)&&!REC.test(k)&&(two.length?rest.length>=2:!!ctx.spot);
  ctx.q={t,kinds,noData};
  return decide({t,kinds,need:need(kinds,noData),choices,say,noData});
}
// AI가 있으면 AI에게, 없거나 답이 없으면 같은 흐름을 규칙으로
async function decide(p){
  if(await aiTurn(p)) return;
  if(AI_ON&&!aiNoted){ aiNoted=true; bot('AI가 답하지 않아서 정해진 규칙으로 이어 갈게요.',{mood:'worry'}); }
  if(p.odd) return noPlace(p.odd);
  if(p.need.length) return askFor(p.need[0],p.need[0]==='spot'?p.say:'',p.choices);
  ctx.wait=null; result(ctx.spot,p.kinds,p.noData);
}
function result(s,kinds,noData){
  const use=kinds.filter(x=>x!=='compare'&&A[x]&&!(x==='look'&&(kinds.includes('turtle')||kinds.includes('coral')))).slice(0,3);
  const html=noData?`그건 저장된 정보에는 없어요. 지어내서 말할 순 없수다.<p>대신 ${N(s,'은','는')} 아는 만큼 정리해 줄게요.</p>`
    :use.length?use.map(x=>`<div class="cpart">${A[x](s)}</div>`).join(''):`${N(s,'은','는')} ${s.intro}.${s.check.intro?CK:''}`;
  const p=problem(s);
  bot(html,{mood:p?'firm':noData?'worry':'happy',card:card(s),chips:p?[]:nextChips(s,use)});
  if(p) altsFor(s,p);
}
function nextChips(s,use){
  const c=about(s).filter((x,i)=>!use.includes(['look','depth','level','today'][i]));
  if(hasTom()){ const o=DAY==='today'?'tom':'today'; c.push([`${o==='tom'?'내일':'오늘'} 바다로 보기`,l=>step(l,()=>{ setDay(o); next(); })]); }
  return c;
}
function altsFor(s,p){
  const a=alts(s), why={hard:`${N(s,'은','는')} 상급이라 누구에게도 권하지 않아요.`,level:`${lvName()}에게 ${N(s,'은','는')} 아직 어려운 곳이우다.`,stop:`${dayWord()} ${s.name} 쪽 바다는 쉬어요.`}[p];
  if(!a.length) return bot(`${why} 자료 안에서 대신 갈 만한 곳도 찾지 못했어요.${p==='stop'&&DAY==='today'&&hasTom()?' 내일 바다를 볼까요?':' 3D나 그림으로 먼저 둘러봐요.'}`,{mood:'worry',chips:p==='stop'&&DAY==='today'&&hasTom()?[['내일 바다로 보기',l=>step(l,()=>{ setDay('tom'); next(); })]]:[]});
  const same=a.every(x=>x.area===s.area);
  bot(`${why} 대신 가까운 곳은 어때요?<p>${same?`같은 ${s.area} 바다`:'내 경험에 맞는 바다'} 중에 ${dayWord()} 쉬지 않고 비슷한 걸 볼 수 있는 곳이에요. 눌러서 똑같이 물어볼게요.</p>`,{card:altCards(a)});
}
function noPlace(odd){
  const a=alts(null);
  bot(`‘${esc(odd)}’${J(odd,'은','는').slice(odd.length)} 저장된 정보에는 없는 바다우다. 없는 걸 지어내서 말할 순 없어요.${a.length?`<p>대신 자료 안에서 ${lvName()}에게 맞고 ${dayWord()} 바다가 괜찮은 곳이에요.</p>`:''}`,
    {mood:'worry',card:a.length?altCards(a):'',chips:[['다른 바다 고르기',l=>step(l,()=>{ ctx.spot=null; next(); })]]});
}

/* ---------- 바로 추천 ----------
   내 경험에 맞고(상급 빼고) 그날 쉬지 않는 곳 중에서: 바다 상태가 좋은 곳 → (처음이면) 쉬운 곳 → 확인 필요가 적은 곳 순서로 골라요 */
// 지역 이름: 다섯 지역(서귀포·남서쪽…)과 스팟 주소의 마을·섬 이름(가파도·협재·성산…). 긴 이름부터 찾아요
const AREAS=[...new Set(SPOTS.map(s=>s.area))].sort((a,b)=>b.length-a.length);
const PLACES=[...new Set(SPOTS.flatMap(s=>s.place.split(/\s+/)))].map(w=>w.replace(/(시|읍|면|리|동)$/,'')).filter(w=>w.length>=2&&!/^(제주|서귀포|남쪽|동쪽|서쪽|북쪽|남동쪽|사이|앞)$|~/.test(w)).sort((a,b)=>b.length-a.length);
function regionOf(k){
  const a=AREAS.find(x=>k.includes(KEY(x))); if(a) return {name:a,has:s=>s.area===a};
  const p=PLACES.find(x=>k.includes(KEY(x))); if(p) return {name:p,has:s=>s.place.includes(p)};
  return null;
}
function recommend(region){
  ctx.wait=null; ctx.q={t:'',kinds:[]};
  const O={best:0,ok:1,care:2,none:3}, L={입문:0,초급:1,중급:2};
  const open=s=>s.level!=='상급'&&fit(s)&&stOf(s)!=='stop';
  if(region&&!SPOTS.some(s=>region.has(s)&&open(s))){
    if(!SPOTS.some(open)) region=null;      // 어디든 다 쉬는 날이면 아래에서 한 번만 말해요
    else bot(`${region.name}${/쪽$/.test(region.name)?'':' 쪽'}에는 ${dayWord()} ${lvName()}에게 맞는 곳이 없어요. 대신 다른 바다에서 골라 볼게요.`,{mood:'worry'});
    region=null;
  }
  const pool=SPOTS.filter(s=>s.level!=='상급'&&fit(s)&&(!region||region.has(s))).map(s=>({s,st:stOf(s)})).filter(x=>x.st!=='stop')
    .sort((a,b)=>(O[a.st]??3)-(O[b.st]??3)||(LV==='intro'?L[a.s.level]-L[b.s.level]:0)||Object.keys(a.s.check).length-Object.keys(b.s.check).length);
  const tomChip=DAY==='today'&&hasTom()?[['내일 바다로 보기',l=>step(l,()=>{ setDay('tom'); recommend(region); })]]:[];
  if(!pool.length) return bot(`${dayWord()}은 ${lvName()}에게 맞는 바다가 모두 쉬어요. 무리하지 말고 쉬어 가요.${tomChip.length?' 내일 바다를 볼까요?':' 3D나 그림으로 먼저 둘러봐요.'}`,{mood:'firm',chips:tomChip});
  const b=pool[0].s, st=pool[0].st, more=pool.slice(1,3).map(x=>x.s);
  ctx.spot=b;
  const why=!st?'바다 예보는 아직 받는 중이라 경험과 자료로만 골랐어요.'
    :st==='none'?`${dayWord()} 예보를 볼 수 있는 곳이 없어서 경험과 자료로만 골랐어요. 바다 상태는 센터에 꼭 물어봐요.`
    :`${seaOf(b).txt}${st==='care'?' 조금 거친 편이라 더 조심해요.':''}`;
  bot(`${dayWord()} ${region?region.name+(/쪽$/.test(region.name)?'':' 쪽')+'에서 ':''}${lvName()}에게는 ${N(b,'이','가')} 제일 좋아 보여요!<p>${why}</p><p>${LEVELS[LV].name} 경험에 맞고 ${dayWord()} 쉬지 않는 곳 중에서 골랐어요. ${buddy()}</p>`,
    {mood:st==='care'?'worry':'happy',card:card(b),chips:[...about(b).slice(0,2),...tomChip]});
  if(more.length) bot('여기도 괜찮아요. 눌러 보면 똑같이 알려 줄게요.',{card:altCards(more)});
}

/* ---------- AI 연결 (테스트 서버 /api/chat) ---------- */
// 앱이 조건과 후보를 정리해 보내면, AI는 되물을지 결과를 보여 줄지 정해 말만 써요. 버튼과 카드는 앱이 만들어요
async function aiTurn(p){
  if(!AI_ON) return false;
  const altList=p.odd?alts(null,3):ctx.spot&&problem(ctx.spot)?alts(ctx.spot,3):[];
  const ids=[...new Set([ctx.spot&&ctx.spot.id,...p.choices,...altList.map(x=>x.id)].filter(Boolean))], sea={};
  ids.forEach(id=>{ const s=BY_ID[id], st=stOf(s); if(st&&st!=='none'){ const e=spotSea(s).e; sea[id]={st,why:plain(spotSea(s).line[1]).slice(0,80),...(e?{sst:+e.d.sst,vis:+e.vis,cur:+e.d.cur}:{})}; } });
  try{
    const ctl=new AbortController(), tm=setTimeout(()=>ctl.abort(),150000);
    const res=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},signal:ctl.signal,body:JSON.stringify({
      msg:p.t.slice(0,80),lv:LV,lvKnown:ctx.lvKnown,day:ctx.day||(hasTom()?null:DAY),need:p.need,choices:p.choices,spot:ctx.spot&&ctx.spot.id,
      kinds:p.kinds,odd:p.odd||'',noData:!!p.noData,alts:altList.map(x=>x.id),sea,fake:MODE!=='live'||/실패/.test(SRC)})});
    clearTimeout(tm);
    if(!res.ok) return false;
    const a=await res.json();
    if(a.type==='ask'){ askFor(a.need,esc(a.say),p.choices,true); return true; }
    ctx.wait=null;
    const s=a.spot&&BY_ID[a.spot], al=(a.alts||[]).map(i=>BY_ID[i]);
    bot(esc(a.answer),{ai:true,mood:a.firm?'firm':a.no_data?'worry':'happy',card:s?card(s):'',chips:s&&!al.length?nextChips(s,[]):al.length?[]:sampleChips()});
    if(al.length) bot('눌러 보면 똑같이 물어볼게요.',{ai:true,card:altCards(al)});
    return true;
  }catch(e){ return false; }
}

/* ---------- 열고 닫기 ---------- */
function show(spot){
  box.hidden=false; document.body.classList.add('tasting');
  frame(); Object.assign(ctx,{spot:spot||null,day:null,q:null,wait:null});
  try{ ctx.lvKnown=!!localStorage.getItem('jejuSea.lv')||new URLSearchParams(location.search).has('lv'); }catch(e){ ctx.lvKnown=false; }
  if(spot){ ctx.q={t:'',kinds:[]}; bot(`혼저옵서예! ${N(spot,'이','가')} 궁금하우꽈? 제 자료로 아는 만큼 알려 줄게요.`,{tag:false,card:card(spot),chips:about(spot)}); }
  else bot('혼저옵서예! 숨비 삼촌이우다. 궁금한 바다를 말해 줘요.<p>필요한 것만 몇 가지 되묻고, 스팟 30곳 자료 안에서 정리해 줄게요. 모르는 건 모른다고 말할게요.</p>',{tag:false,chips:sampleChips()});
}
function hide(){ box.hidden=true; box.innerHTML=''; if($('taste').hidden) document.body.classList.remove('tasting'); }
function openChat(id){
  if($('sheet').classList.contains('on')) closeSheet();
  history.pushState({c:1},''); show(BY_ID[id]);
  const q=new URLSearchParams(location.search).get('q'); if(q&&!id) ask(q);      // 화면 캡처용: ?chat=1&q=질문
}
addEventListener('popstate',e=>{
  if(box.hidden) return;
  if($('sheet').classList.contains('on')){ closeSheet(); history.pushState({c:1},''); return; }   // 안내가 펼쳐져 있으면 안내만 닫아요
  if(!(e.state&&e.state.c)) hide();
});
const oldLv=setLv; setLv=v=>{ oldLv(v); ctx.lvKnown=true; showLv(); };      // 경험을 바꾸면 위 표시도 바꿔요
window.openChat=openChat;
document.querySelectorAll('[data-chat]').forEach(b=>b.onclick=()=>openChat());
if(history.state&&history.state.c) history.replaceState(null,'');
if(new URLSearchParams(location.search).has('chat')) openChat();
})();
