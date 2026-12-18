/* 오늘의 제주 바다 · 서버 연결 한 곳
   화면(account.js, dive.html, admin.html)은 예전처럼 jejuFetch('/api/...')로 요청해요.
   - supabase-config.js에 주소와 키가 있으면: Supabase의 jeju_... 함수(supabase/1_schema.sql)로 바꿔 보내요.
     로그인 표는 이 브라우저(localStorage)에만 두고, 비밀번호는 저장하지 않아요.
   - 비어 있으면: 내 컴퓨터 테스트 서버(test-server/server.py)로 그대로 보내요.
   어느 쪽이든 로그인·관리자 확인은 서버(Supabase 함수)가 요청마다 다시 해요. 이 파일을 고쳐도 권한은 생기지 않아요. */
(function(){
const CFG=window.JEJU_SUPABASE||{}, ON=!!(CFG.url&&CFG.key);
const TOKEN='jejuSea.token';
const tok=()=>{ try{ return localStorage.getItem(TOKEN); }catch(e){ return null; } };
const setTok=t=>{ try{ t?localStorage.setItem(TOKEN,t):localStorage.removeItem(TOKEN); }catch(e){} };
const reply=(status,data)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}});

async function rpc(fn,args,signal){
  const res=await fetch(CFG.url.replace(/\/$/,'')+'/rest/v1/rpc/'+fn,{method:'POST',signal,
    headers:{apikey:CFG.key,'Content-Type':'application/json'},body:JSON.stringify(args||{})});
  let d=null; try{ d=await res.json(); }catch(e){}
  if(!res.ok) return reply(res.status>=500?503:400,{error:'서버와 이야기하지 못했어요'});
  if(d&&d.error&&d.status) return reply(d.status,{error:d.error});
  return reply(200,d);
}
function body(opt){ try{ return JSON.parse(opt.body||'{}'); }catch(e){ return {}; } }

/* 예전 주소 → Supabase 함수 */
async function sb(path,opt={}){
  const m=(opt.method||'GET').toUpperCase(), t=tok(), b=()=>body(opt), sig=opt.signal;
  const p=path.split('?')[0], seg=p.split('/').slice(2).map(decodeURIComponent);      // ['records','r_1'] 같은 모양
  if(p==='/api/me'&&m==='GET') return rpc('jeju_me',{p_token:t},sig);
  if((p==='/api/signup'||p==='/api/login')&&m==='POST'){
    const {username,password}=b();
    const r=await rpc(p==='/api/signup'?'jeju_signup':'jeju_login',{p_username:username,p_password:password},sig);
    if(!r.ok) return r;
    const d=await r.json(); setTok(d.token);
    return reply(200,{username:d.username,role:d.role});      // 표는 화면 코드에 넘기지 않아요
  }
  if(p==='/api/logout'&&m==='POST'){ const r=await rpc('jeju_logout',{p_token:t},sig); setTok(null); return r; }
  if(seg[0]==='records'){
    if(m==='GET'&&seg.length===1) return rpc('jeju_records',{p_token:t},sig);
    if(m==='GET'&&seg.length===2) return rpc('jeju_record',{p_token:t,p_id:seg[1]},sig);
    if(m==='POST'&&seg.length===1) return rpc('jeju_record_add',{p_token:t,p_record:b()},sig);
    if(m==='DELETE'&&seg.length===2) return rpc('jeju_record_delete',{p_token:t,p_id:seg[1]},sig);
  }
  if(seg[0]==='admin'){
    const a=seg.slice(1), admin=(action,args)=>rpc('jeju_admin',{p_token:t,p_action:action,p_args:args||{}},sig);
    if(m==='GET'&&a.join('/')==='members') return admin('members');
    if(m==='GET'&&a.length===3&&a[0]==='members'&&a[2]==='records') return admin('member_records',{id:a[1]});
    if(m==='GET'&&a.join('/')==='stats') return admin('stats');
    if(a.join('/')==='spots'&&m==='GET') return admin('spots');
    if(a.join('/')==='spots'&&m==='POST') return admin('spot_add',b());
    if(a.length===2&&a[0]==='spots'&&(m==='PUT'||m==='DELETE')) return admin(m==='PUT'?'spot_edit':'spot_delete',{...b(),id:a[1]});
    return reply(404,{error:'없는 관리자 요청이에요'});
  }
  return reply(405,{error:'할 수 없는 요청이에요'});
}

window.JEJU_BACKEND=ON?'supabase':'local';
window.jejuFetch=(path,opt={})=>ON&&path.startsWith('/api/')&&!/^\/api\/(recommend|chat)\b/.test(path)?sb(path,opt):fetch(path,opt);

/* 앱 화면: Supabase에 있는 스팟(관리자가 고친 것)으로 바꿔 보여 줘요. 실패하면 spots.js 그대로 */
if(ON&&typeof SPOTS!=='undefined'){
  addEventListener('DOMContentLoaded',async()=>{
    try{
      const r=await rpc('jeju_spots',{}); if(!r.ok) return;
      const rows=(await r.json()).spots;
      if(!Array.isArray(rows)||!rows.length) return;
      SPOTS.splice(0,SPOTS.length,...rows);
      const B=window.CHAT_BY_ID; if(B){ for(const k in B) delete B[k]; rows.forEach(s=>B[s.id]=s); }
      if(typeof window.refreshSpots==='function') window.refreshSpots();
    }catch(e){}
  });
}
})();
