/* 오늘의 제주 바다 · 로그인 없이 쓰기 / 로그인하고 쓰기 / 내 기록
   - 처음 열 때 둘 중 하나를 골라요. 고른 방법만 브라우저에 기억해요(설정이에요, 기록이 아니에요).
   - 로그인 없이 쓰면 3D 다이빙 기록도, 도감도 남기지 않아요.
   - 로그인하고 쓰면 기록을 서버에 저장하고, 내 기록만 보여 줘요.
     서버: supabase-config.js를 채웠으면 Supabase(supabase/1_schema.sql), 비워 두면 내 컴퓨터 테스트 서버(test-server/accounts.py)
   - 요청은 모두 backend.js의 jejuFetch로 보내요. */
(function(){
const MODE_KEY='jejuSea.mode';
const ACC={server:false,user:null,records:[]};
window.ACC=ACC;
const esc=x=>String(x).replace(/[&<>"']/g,c=>`&#${c.charCodeAt(0)};`);
const RESULT={great:['다이빙 성공','var(--best)'],ok:['수면 도착','var(--ok)'],emergency:['비상 상승','var(--stop)']};
const readMode=()=>{ try{ return localStorage.getItem(MODE_KEY); }catch(e){ return null; } };
const writeMode=m=>{ try{ localStorage.setItem(MODE_KEY,m); }catch(e){} };

async function api(path,opt={}){
  const res=await jejuFetch(path,{credentials:'same-origin',...opt,headers:{'Content-Type':'application/json',...(opt.headers||{})}});
  let data=null; try{ data=await res.json(); }catch(e){}
  if(!res.ok||!data) throw new Error((data&&data.error)||'서버와 이야기하지 못했어요');
  return data;
}

/* ---------- 도감: 로그인했으면 내 기록에서 모으고, 아니면 비어 있어요 ---------- */
window.getDogam=()=>ACC.user?[...new Set(ACC.records.flatMap(r=>r.species))]:[];
window.saveDogam=()=>{};      // 브라우저에는 도감을 남기지 않아요
async function loadRecords(){
  ACC.records=ACC.user?(await api('/api/records').catch(()=>({records:[]}))).records:[];
  if(typeof renderDogam==='function') renderDogam();
}

/* ---------- 위쪽 버튼 ---------- */
function showAcc(){
  const b=$('accBtn'); if(!b) return;
  b.innerHTML=ACC.user?`<span>${ACC.user.role==='admin'?'🛠':'👤'} <b>${esc(ACC.user.username)}</b> · ${ACC.user.role==='admin'?'관리자':'기록 저장 중'}</span><em>내 기록</em>`
    :readMode()==='guest'?`<span>🚫 로그인 없이 쓰는 중 · 기록을 남기지 않아요</span><em>바꾸기</em>`
    :`<span>👤 로그인할지 골라 주세요</span><em>고르기</em>`;
  b.onclick=ACC.user?openRecords:openStart;
  // 관리자 메뉴 버튼은 관리자에게만 만들어요. 서버도 요청마다 관리자인지 다시 확인해요
  let a=$('adminLink');
  if(ACC.user&&ACC.user.role==='admin'){
    if(!a){ a=document.createElement('a'); a.id='adminLink'; a.className='accbtn adminlink'; a.href='admin.html'; b.after(a); }
    a.innerHTML='<span>🛠 관리자 메뉴</span><em>열기</em>';
  } else if(a) a.remove();
}

/* ---------- 처음 고르기 ---------- */
function openStart(){
  $('sheet').innerHTML=`<div class="grab"></div><h3>어떻게 쓸까요?</h3>
    <p class="desc">로그인하면 3D 미리 다이빙 기록을 모아 두고 다시 볼 수 있어요. 아이디와 비밀번호만 받아요.</p>
    <div class="levels">
      <button id="stGuest"><i>🚫</i><span><b>로그인 없이 쓰기</b>바로 써요. 기록과 도감은 남기지 않아요</span></button>
      <button id="stLogin" ${ACC.server?'':'disabled aria-disabled="true"'}><i>👤</i><span><b>로그인하고 쓰기</b>${ACC.server?'내 다이빙 기록을 저장하고 다시 봐요':'지금은 내 컴퓨터 테스트 서버에서만 돼요'}</span></button>
    </div>`;
  $('sheet').scrollTop=0; showSheet();
  $('stGuest').onclick=async()=>{ if(ACC.user) await logout(); writeMode('guest'); showAcc(); closeSheet(); next(); };
  if(ACC.server) $('stLogin').onclick=()=>openLogin('login');
}
function next(){ if(!LEVELS[readLvSafe()]&&!new URLSearchParams(location.search).has('lv')) openLevel(); }      // 경험을 아직 안 골랐으면 이어서 물어요
const readLvSafe=()=>{ try{ return localStorage.getItem('jejuSea.lv'); }catch(e){ return 'intro'; } };

/* ---------- 로그인 · 가입 ---------- */
function openLogin(tab){
  const join=tab==='join';
  $('sheet').innerHTML=`<div class="grab"></div><h3>${join?'가입하기':'로그인'}</h3>
    <div class="acctab" role="tablist"><button role="tab" aria-selected="${!join}" data-t="login">로그인</button><button role="tab" aria-selected="${join}" data-t="join">가입하기</button></div>
    <form class="accf" id="accForm" novalidate>
      <label for="accId">아이디</label>
      <input id="accId" name="username" autocomplete="username" autocapitalize="off" spellcheck="false" maxlength="20" required>
      <small>영문, 숫자, _ 로 4~20자</small>
      <label for="accPw">비밀번호</label>
      <input id="accPw" name="password" type="password" autocomplete="${join?'new-password':'current-password'}" maxlength="64" required>
      <small>8자 이상. 비밀번호는 되돌릴 수 없는 해시로 바꿔서 저장해요</small>
      <p class="accerr" id="accErr" role="alert"></p>
      <button class="cta" id="accGo">${join?'가입하고 시작하기':'로그인하기'}</button>
    </form>
    <p class="accnote">이름, 이메일, 전화번호는 받지 않아요. 연습용 서버라 다른 곳에서 쓰는 비밀번호는 넣지 마세요.</p>
    <button class="ghost" id="accBack">돌아가기</button>`;
  $('sheet').scrollTop=0; showSheet();
  $('sheet').querySelectorAll('.acctab button').forEach(b=>b.onclick=()=>openLogin(b.dataset.t));
  $('accBack').onclick=openStart;
  $('accId').focus();
  $('accForm').onsubmit=async e=>{
    e.preventDefault();
    const username=$('accId').value.trim(), password=$('accPw').value;
    if(!/^[A-Za-z0-9_]{4,20}$/.test(username)) return $('accErr').textContent='아이디는 영문, 숫자, _ 로 4~20자예요';
    if(password.length<8) return $('accErr').textContent='비밀번호는 8자 이상이에요';
    $('accGo').disabled=true; $('accErr').textContent='';
    $('accPw').value='';      // 보낸 뒤에는 화면(입력칸)에 비밀번호를 남기지 않아요. 틀리면 다시 입력해요
    try{
      const d=await api(join?'/api/signup':'/api/login',{method:'POST',body:JSON.stringify({username,password})});
      ACC.user={username:d.username, role:d.role==='admin'?'admin':'user'}; writeMode('user'); showAcc(); await loadRecords(); closeSheet(); next();
    }catch(err){ $('accErr').textContent=err.message; $('accGo').disabled=false; }
  };
}
async function logout(){
  await api('/api/logout',{method:'POST'}).catch(()=>{});
  ACC.user=null; ACC.records=[]; if(typeof renderDogam==='function') renderDogam();
}

/* ---------- 내 기록 ---------- */
const box=()=>$('recs');
const date=s=>{ const d=new Date(s); return `${d.getFullYear()}.${d.getMonth()+1}.${d.getDate()} ${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`; };
const time=t=>`${Math.floor(t/60)}분 ${t%60}초`;
function frame(title,body,back){
  box().innerHTML=`<div class="cw recw">
    <div class="tt">${back?'<button class="tb" id="rBack">‹ 목록</button>':'<span></span>'}<b>${title}</b><button class="tb r" id="rClose">닫기</button></div>
    <div class="rbody">${body}</div></div>`;
  $('rClose').onclick=()=>history.back();
  if(back) $('rBack').onclick=listView;
}
async function openRecords(){
  box().hidden=false; document.body.classList.add('tasting');
  history.pushState({r:1},'');
  frame('내 기록','<p class="rnote">불러오는 중…</p>');
  await loadRecords(); listView();
}
function listView(){
  const R=ACC.records;
  frame('내 기록',`<div class="ruser"><span>👤 <b>${esc(ACC.user.username)}</b>의 3D 미리 다이빙 기록 ${R.length}개</span><button class="tb r" id="rOut">로그아웃</button></div>
    ${R.length?`<ul class="rlist">${R.map(r=>{ const [lab,c]=RESULT[r.result];
      return `<li><button data-id="${r.id}"><span class="rd">${date(r.saved)}</span><b>${esc(r.point.name)}</b>
        <span class="rm"><i style="color:${c}">●</i> ${lab} · 최대 ${r.maxDepth}m · 생물 ${r.species.length}종</span></button></li>`; }).join('')}</ul>`
      :`<div class="rempty">${sumbiSVG('happy')}<p>아직 기록이 없어요.<br>3D 미리 다이빙을 끝내면 여기에 남아요.</p></div>`}
    <p class="rnote">이 기록은 ${esc(ACC.user.username)} 님만 볼 수 있어요. ${window.JEJU_BACKEND==='supabase'?'서버(Supabase)의 데이터베이스':'테스트 서버의 파일'}에 저장돼요.</p>`);
  $('rOut').onclick=async()=>{ await logout(); writeMode('guest'); showAcc(); history.back(); };
  box().querySelectorAll('.rlist button').forEach(b=>b.onclick=()=>detailView(b.dataset.id));
}
async function detailView(id){
  let r;
  try{ r=(await api('/api/records/'+encodeURIComponent(id))).record; }catch(e){ return frame('기록',`<p class="rnote">${esc(e.message)}</p>`,true); }
  const [lab,c]=RESULT[r.result], row=(k,v,cls='')=>`<div class="r"><span>${k}</span><b class="${cls}">${v}</b></div>`;
  const chips=(a,none)=>`<div class="fr">${a.length?a.map(x=>`<span>${esc(x)}</span>`).join(''):`<span>${none}</span>`}</div>`;
  frame('기록 자세히',`<div class="rlog">
    <h2><span>🔬 ${esc(r.point.name)}</span><b style="color:${c}">${lab}</b></h2>
    ${row('저장한 때',date(r.saved))}
    ${row('그때 경험',(LEVELS[r.lv]||{name:r.lv}).name)}
    ${row('수온 · 시야',`${r.sea.sst}°C · ${r.sea.vis}m${r.sea.mode==='live'?'':' (예시 날씨)'}`)}
    ${row('최대 수심',r.maxDepth+' m')}${row('다이빙 시간',time(r.diveTime))}${row('남은 공기',r.airLeft+' bar')}
    ${row('안전정지',r.safetyStop?'완료 ✓':'못 함 ✗',r.safetyStop?'ok':'ng')}${row('빠른 상승 경고',r.fastAscent+'회',r.fastAscent?'ng':'ok')}
    <div class="sec">🐠 관찰한 생물 (${r.species.length})</div>${chips(r.species,'없어요')}
    <div class="sec">📍 탐사한 지형 (${r.landmarks.length})</div>${chips(r.landmarks,'없어요')}
    <div class="sec">🏅 끝낸 퀘스트 (${r.quests.length})</div>${chips(r.quests,'없어요')}
    <div class="sec">♻️ 주운 쓰레기 ${r.trash.total}개</div>${chips(Object.entries(r.trash.by).map(([k,v])=>`${k} ×${v}`),'없어요')}
  </div>
  <div id="rDelBox"><button class="ghost rdel" id="rDel">🗑️ 이 기록 지우기</button></div>`,true);
  $('rDel').onclick=()=>{
    $('rDelBox').innerHTML=`<div class="rconf" role="alert"><p><b>정말 지울까요?</b> 지운 기록은 되돌릴 수 없어요.</p>
      <div class="cbtn"><button class="ghost" id="rNo">그만두기</button><button class="ghost rdel" id="rYes">지우기</button></div></div>`;
    $('rNo').onclick=()=>detailView(id);
    $('rYes').onclick=async()=>{
      $('rYes').disabled=true;
      try{ await api('/api/records/'+encodeURIComponent(id),{method:'DELETE'}); await loadRecords(); listView(); }
      catch(e){ $('rDelBox').innerHTML=`<p class="accerr">${esc(e.message)}</p>`; }
    };
  };
}
addEventListener('popstate',e=>{
  if(!box()||box().hidden) return;
  if(!(e.state&&e.state.r)){ box().hidden=true; box().innerHTML=''; if($('taste').hidden&&$('chat').hidden) document.body.classList.remove('tasting'); }
});

/* ---------- 시작 ---------- */
ACC.ready=(async()=>{
  try{
    const ctl=new AbortController(), tm=setTimeout(()=>ctl.abort(),4000);
    const d=await api('/api/me',{signal:ctl.signal}); clearTimeout(tm);
    ACC.server=d.server===true; ACC.user=d.user;
  }catch(e){ ACC.server=false; ACC.user=null; }
  if(ACC.user) writeMode('user');
  else if(readMode()==='user') writeMode('');      // 서버를 다시 켜서 로그인이 풀렸으면 다시 골라요
  showAcc(); await loadRecords();
  return ACC;
})();
window.openStart=openStart;
window.openRecords=openRecords;
window.needStart=()=>!ACC.user&&readMode()!=='guest';
if(history.state&&history.state.r) history.replaceState(null,'');
})();
