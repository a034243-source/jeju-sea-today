"""관리자 정하기. 가입 화면으로는 관리자를 만들 수 없고, 내 컴퓨터에서 이 명령으로만 정해요.

  python test-server/make_admin.py 아이디            있는 회원을 관리자로 바꿔요 (없으면 새 관리자 계정을 만들고 비밀번호를 물어요)
  python test-server/make_admin.py 아이디 --remove   관리자를 다시 일반으로 바꿔요
  python test-server/make_admin.py --list            관리자 목록을 보여 줘요

비밀번호는 화면에 보이지 않게 입력받고, 해시로만 저장해요.
(자동 점검용: --password-stdin 을 붙이면 비밀번호를 표준 입력에서 한 줄 읽어요)
"""
import getpass, secrets, sys

import accounts
from accounts import Fail, LOCK, load, save, now, role_of


def main(args):
    if args[:1] == ['--list']:
        rows = [u['username'] for u in load(accounts.USERS, 'users') if role_of(u) == 'admin']
        print('관리자:', ', '.join(rows) if rows else '없어요')
        return 0
    if not args or args[0].startswith('-'):
        print(__doc__)
        return 1
    name, remove, from_stdin = args[0], '--remove' in args, '--password-stdin' in args
    with LOCK:
        users = load(accounts.USERS, 'users')
        user = next((u for u in users if u['username'].lower() == name.lower()), None)
        if remove:
            if not user or role_of(user) != 'admin':
                print(f'{name} 은(는) 관리자가 아니에요')
                return 1
            user['role'] = 'user'
            print(f'{user["username"]} 을(를) 일반 회원으로 바꿨어요')
        elif user:
            user['role'] = 'admin'
            print(f'{user["username"]} 을(를) 관리자로 바꿨어요. 다음 요청부터 관리자 메뉴를 쓸 수 있어요')
        else:
            if from_stdin:
                pw = pw2 = sys.stdin.readline().rstrip('\r\n')
            else:
                pw = getpass.getpass('새 관리자 비밀번호(8~64자, 화면에 안 보여요): ')
                pw2 = getpass.getpass('한 번 더: ')
            if pw != pw2:
                print('두 비밀번호가 달라요')
                return 1
            try:
                u, p = accounts.creds({'username': name, 'password': pw})
            except Fail as e:
                print(e.msg)
                return 1
            users.append({'id': 'u_' + secrets.token_hex(4), 'username': u, 'pw_hash': accounts.hash_pw(p),
                          'role': 'admin', 'created': now()})
            print(f'관리자 계정 {u} 을(를) 만들었어요')
        save(accounts.USERS, 'users', users)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
