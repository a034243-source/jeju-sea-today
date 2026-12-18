/* 오늘의 제주 바다 · 숨비에게 스팟 묻기 (챗봇)
   인사 → 질문 받기 → 저장된 정보로 답하기. AI가 아니라 정해진 규칙으로 답해요.
   쓰는 자료: spots.js(SPOTS), chat-data.js(별명·되묻기), index.html(EVAL·LEVELS·suit·SPECIES), taste.js(spotSea)
   자료에 없는 것은 지어내지 않고 "자료에 없어요"라고 말해요. 안전 판단은 바꾸지 않아요. */
(function(){
const box=document.getElementById('chat');
const LV_IN={intro:['입문'],ow:['입문','초급'],aow:['입문','초급','중급']};      // taste.js와 같아요. 상급은 누구에게도 권하지 않아요
const BY_ID=Object.fromEntries(SPOTS.map(s=>[s.id,s]));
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
  ['price',/얼마|가격|비용|요금|예약|센터.*(추천|좋|어디|알려)|어느센터|업체|샵/,'worry',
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

/* ---------- 화면 ---------- */
const ctx={spot:null,wait:null};      // 지금 이야기하는 스팟, 되묻고 기다리는 질문
let busy=false;
function frame(){
  box.innerHTML=`<div class="cw">
    <div class="tt"><span></span><b>숨비에게 묻기</b><button class="tb r" id="cClose">닫기</button></div>
    <button class="clv" id="cLv"><span id="cLvNow"></span><em>바꾸기</em></button>
    <div class="clog" id="cLog" role="log" aria-live="polite" aria-label="숨비 삼촌과 나눈 대화"></div>
    <form class="cin" id="cForm"><label class="sr" for="cText">숨비 삼촌에게 물어볼 말</label>
      <input id="cText" maxlength="80" autocomplete="off" enterkeyhint="send" placeholder="예: 콧구멍은 뭘 봐요?">
      <button class="csend" aria-label="보내기">↑</button></form>
    <p class="cfine">스팟 30곳 자료로만 답해요. 들어갈지는 다이빙센터와 강사가 정해요.</p></div>`;
  $('cClose').onclick=()=>history.back();
  $('cLv').onclick=openLevel;
  $('cForm').onsubmit=e=>{ e.preventDefault(); const t=$('cText').value.trim(); if(!t||busy) return; $('cText').value=''; ask(t); };
  showLv();
}
function showLv(){ if($('cLvNow')) $('cLvNow').textContent=`${LEVELS[LV].name} 기준으로 답해요`; }
const log=()=>$('cLog');
function scroll(){ const l=log(); l.scrollTop=l.scrollHeight; }
function me(t){ log().insertAdjacentHTML('beforeend',`<div class="cm me"><p>${esc(t)}</p></div>`); scroll(); }
// 숨비 말 한 개: 글, 카드, 버튼
function bot(html,{mood='happy',card='',chips=[]}={}){
  const id='c'+Math.random().toString(36).slice(2,8);
  log().insertAdjacentHTML('beforeend',`<div class="cm bot"><div class="cav">${sumbiSVG(mood)}</div><div class="cb"><small>숨비 삼촌</small>${html}</div></div>
    ${card}${chips.length?`<div class="chips cchips" id="${id}">${chips.map((c,i)=>`<button data-i="${i}">${esc(c[0])}</button>`).join('')}</div>`:''}`);
  if(chips.length) $(id).querySelectorAll('button').forEach(b=>b.onclick=()=>{ const c=chips[+b.dataset.i]; $(id).remove(); c[1](); });
  log().querySelectorAll('.ccard [data-go]').forEach(b=>b.onclick=()=>go(b.dataset.go,b.dataset.s));
  scroll();
}
function go(what,id){
  const s=BY_ID[id];
  if(what==='spot') openSpot(id);
  else { if(s.app[1]) PICK[s.app[0]]=s.app[1]; openSheet(s.app[0]); }
}
function card(s){
  const ok=fit(s), tag=s.level==='상급'?'상급이라 그림과 자료로만 봐요':ok?`${lvName()}도 갈 수 있어요`:`${lvName()}에겐 어려워요${s.app?' · 3D로만 보기':''}`;
  return `<div class="ccard">${spotPic(s)}<h3>${s.name}</h3>
    <p class="meta">${s.area} · ${s.level}${s.check.level?' 🔎':''} · ${s.entry} 입수 · ${s.depth.every(x=>x==null)?'수심 자료 없음':depthText(s)}</p>
    <p class="cfit ${ok&&s.level!=='상급'?'ok':'no'}">${tag}</p>
    <div class="cbtn"><button class="ghost" data-go="spot" data-s="${s.id}">스팟 안내 보기</button>${s.app?`<button class="ghost" data-go="dive" data-s="${s.id}">오늘 바다와 3D</button>`:''}</div></div>`;
}
const SAMPLE=[['콧구멍은 뭘 봐요?'],['섶섬 작은 한개창, 처음이어도 돼요?'],['문섬 새끼섬 얼마나 깊어요?'],['비양도 꽃동산은 비 와도 돼요?']];
const about=s=>[[`뭘 볼 수 있어요?`],[`얼마나 깊어요?`],[`제 경험으로 가도 돼요?`],[`${dayWord()} 바다는 어때요?`]].map(q=>[q[0],()=>ask(q[0],s,q[0])]);
function picker(then){
  const areas=[...new Set(SPOTS.map(s=>s.area))];
  bot('어느 쪽 바다예요?',{chips:areas.map(a=>[a,()=>bot(`${a} 스팟이에요. 하나 골라요.`,{chips:SPOTS.filter(s=>s.area===a).map(s=>[s.name,()=>then(s)])})])});
}

/* ---------- 묻고 답하기 ---------- */
function ask(t,spot,label){
  log().querySelectorAll('.cchips').forEach(c=>c.remove());      // 지난 버튼은 치워요
  me(label||(spot?`${spot.name}, ${t}`:t));
  busy=true; log().insertAdjacentHTML('beforeend','<div class="cm bot typing" id="cTyping"><div class="cav">'+sumbiSVG('happy')+'</div><div class="cb"><i></i><i></i><i></i></div></div>'); scroll();
  setTimeout(()=>{ $('cTyping')&&$('cTyping').remove(); busy=false; reply(t,spot); },matchMedia('(prefers-reduced-motion:reduce)').matches?0:450);
}
function reply(t,spot){
  const k=KEY(t);
  for(const [,re,mood,msg] of FIXED) if(re.test(k)) return bot(msg,{mood});
  const hit=spot?[{스팟:[spot.id],말:spot.name}]:findSpots(t), kinds=ASK.filter(([,re])=>re.test(k)).map(a=>a[0]);
  if(!hit.length&&HELLO.test(k)) return bot('반갑수다! 궁금한 스팟 이름과 함께 물어봐요.',{chips:SAMPLE.map(q=>[q[0],()=>ask(q[0])])});
  const odd=unknownPlace(t,hit);
  if(odd) return bot(`‘${esc(odd)}’${J(odd,'은','는').slice(odd.length)} 제 자료 30곳에 없는 바다우다. 없는 걸 지어내서 말할 순 없어요.`,{mood:'worry',chips:[['자료에 있는 스팟 고르기',()=>picker(s=>ask(t,s,s.name))]]});
  // 두 스팟을 견줘 달라고 할 때
  const two=hit.filter(h=>h.스팟.length===1);
  if(kinds.includes('compare')&&two.length>=2&&two[0].스팟[0]!==two[1].스팟[0]){
    const [a,b]=[BY_ID[two[0].스팟[0]],BY_ID[two[1].스팟[0]]]; ctx.spot=a;
    return bot(compare(a,b),{card:card(a)+card(b)});
  }
  // 여러 곳이 맞는 이름이면 되물어요
  const many=hit.find(h=>h.스팟.length>1);
  if(many&&!two.length){
    const q=CHAT_DATA.되묻기[many.말]||`${J(many.말,'은','는')} 여러 곳이 있수다. 어느 쪽이우꽈?`;
    return bot(q.replace(/\s*\(.*\)$/,''),{chips:many.스팟.map(i=>[BY_ID[i].name,()=>ask(t,BY_ID[i],BY_ID[i].name)])});
  }
  const s=two.length?BY_ID[two[0].스팟[0]]:ctx.spot;
  if(!s){
    if(kinds.length||GENERIC.test(k)) return bot('어느 스팟이 궁금해요? 이름을 알려 주거나 아래에서 골라요.',{chips:[['스팟 고르기',()=>picker(x=>ask(t,x,x.name))]]});
    return bot('그건 제가 모르는 이야기우다. 제주 다이빙 스팟 이야기만 할 수 있어요.',{mood:'worry',chips:SAMPLE.map(q=>[q[0],()=>ask(q[0])])});
  }
  const fresh=s!==ctx.spot; ctx.spot=s;
  const use=kinds.filter(x=>x!=='compare'&&A[x]&&!(x==='look'&&(kinds.includes('turtle')||kinds.includes('coral')))).slice(0,3);
  if(!use.length){
    if(two.length&&(GENERIC.test(k)||KEY(t).length<=KEY(two[0].말).length+6)) return bot(A.overview(s),{card:card(s),chips:about(s)});
    if(!two.length) return bot('그건 제 자료에 없는 이야기우다. 지어내서 말할 순 없어요.<p>스팟의 생물, 지형, 수심, 난이도, 바다 상태 같은 걸 물어봐 줘요.</p>',{mood:'worry',chips:about(s)});
    return bot(`그건 ${named(s)} 자료에 없어요. 지어내서 말할 순 없으니 다이빙센터에 물어봐요.`,{mood:'worry',card:fresh?card(s):'',chips:about(s)});
  }
  const firm=use.includes('level')&&(!fit(s)||s.level==='상급');
  const next=about(s).filter((c,i)=>!use.includes(['look','depth','level','today'][i]));      // 아직 안 물어본 것만
  bot(use.map(x=>`<div class="cpart">${A[x](s)}</div>`).join(''),{mood:firm?'firm':'happy',card:fresh||use.includes('dive3d')?card(s):'',chips:next});
}

/* ---------- 열고 닫기 ---------- */
function show(spot){
  box.hidden=false; document.body.classList.add('tasting');
  frame(); ctx.spot=null;
  if(spot){ ctx.spot=spot; bot(`혼저옵서예! ${N(spot,'이','가')} 궁금하우꽈? 제 자료로 아는 만큼 알려 줄게요.`,{card:card(spot),chips:about(spot)}); }
  else bot('혼저옵서예! 숨비 삼촌이우다. 궁금한 다이빙 스팟을 물어봐요.<p>제 자료에 있는 스팟 30곳 이야기만 할 수 있어요. 모르는 건 모른다고 말할게요.</p>',{chips:SAMPLE.map(q=>[q[0],()=>ask(q[0])])});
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
const oldLv=setLv; setLv=v=>{ oldLv(v); showLv(); };      // 경험을 바꾸면 위 표시도 바꿔요
window.openChat=openChat;
document.querySelectorAll('[data-chat]').forEach(b=>b.onclick=()=>openChat());
if(history.state&&history.state.c) history.replaceState(null,'');
if(new URLSearchParams(location.search).has('chat')) openChat();
})();
