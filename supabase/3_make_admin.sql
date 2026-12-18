-- 오늘의 제주 바다 · Supabase 설정 3/3: 관리자 정하기
-- 1) 먼저 앱에서 평소처럼 가입해요 (가입하면 누구나 '일반'이에요)
-- 2) 아래 '여기에_아이디'를 그 아이디로 바꾸고 SQL Editor에서 Run 해요
--    관리자는 이렇게 Supabase 대시보드(프로젝트 주인)에서만 정할 수 있어요. 앱 화면으로는 못 바꿔요.

update jeju.users set role = 'admin' where lower(username) = lower('여기에_아이디');

-- 관리자 목록 보기
select username, role, created from jeju.users where role = 'admin';

-- 관리자에서 다시 일반으로: 위 update의 'admin'을 'user'로 바꿔 Run 해요
