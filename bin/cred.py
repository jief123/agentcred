#!/usr/bin/env python3
"""
cred — 跨平台凭据代理 (macOS Keychain / Windows Credential Locker / Linux Secret Service)

Agent 只引用「角色名」,真实密码存在系统钥匙串里,通过 stdin 或环境变量
喂给目标命令 —— 密码绝不出现在命令行参数 / 对话记录中。

依赖: pip install keyring

子命令:
  set   <role>                     交互式存入一个密码(值不回显、不进 argv/历史)
  del   <role>                     删除某个角色的密码
  list                             列出已存的角色名(只有名字,没有值)
  run   <role> [--env VAR] -- cmd  解析密码 -> 注入环境变量 VAR -> 运行 cmd
                                   (默认 VAR=CRED_SECRET)
  pipe  <role> -- cmd              解析密码 -> 写到 cmd 的 stdin -> 运行 cmd
                                   (适合 sudo -S / mysql -p 等只读 stdin 的程序)

示例(Agent 用法,记录里只有 'db-prod' 这种角色名):
  cred set  db-prod
  cred run  db-prod --env PGPASSWORD -- psql -h host -U user
  cred pipe sudo-local -- sudo -S -p '' systemctl restart nginx
  echo 'SELECT 1' | cred pipe db-prod -- mysql -u root -p   # 见下方说明
"""
import sys
import os
import getpass
import subprocess
import argparse

SERVICE = "claude-cred"  # keyring service 命名空间;同一账户下用 role 作为 username


def _kr():
    try:
        import keyring
    except ImportError:
        sys.exit("缺少依赖,请先运行: pip install keyring")
    return keyring


def _index_add(keyring, role):
    idx = keyring.get_password(SERVICE, "__roles__") or ""
    roles = [r for r in idx.split(",") if r]
    if role not in roles:
        roles.append(role)
        keyring.set_password(SERVICE, "__roles__", ",".join(roles))


def _index_remove(keyring, role):
    idx = keyring.get_password(SERVICE, "__roles__") or ""
    roles = [r for r in idx.split(",") if r and r != role]
    keyring.set_password(SERVICE, "__roles__", ",".join(roles))


def cmd_set(args):
    keyring = _kr()
    # 优先从 stdin 读(便于脚本化且不回显);否则交互式提示
    if not sys.stdin.isatty():
        secret = sys.stdin.readline().rstrip("\n")
    else:
        secret = getpass.getpass(f"为角色 '{args.role}' 输入密码(不回显): ")
    if not secret:
        sys.exit("空密码,已取消")
    keyring.set_password(SERVICE, args.role, secret)
    _index_add(keyring, args.role)
    print(f"✅ 已保存角色 '{args.role}' 到系统钥匙串")


def cmd_del(args):
    keyring = _kr()
    try:
        keyring.delete_password(SERVICE, args.role)
        _index_remove(keyring, args.role)
        print(f"✅ 已删除角色 '{args.role}'")
    except keyring.errors.PasswordDeleteError:
        sys.exit(f"角色 '{args.role}' 不存在")


def cmd_list(args):
    # keyring 没有统一的"列出所有条目"API;维护一个角色索引
    keyring = _kr()
    idx = keyring.get_password(SERVICE, "__roles__") or ""
    roles = [r for r in idx.split(",") if r]
    if roles:
        print("\n".join(roles))
    else:
        print("(暂无已存角色;用 'cred set <role>' 添加)", file=sys.stderr)


def _get_secret(role):
    keyring = _kr()
    secret = keyring.get_password(SERVICE, role)
    if secret is None:
        sys.exit(f"角色 '{role}' 不存在,请先运行: cred set {role}")
    return secret


def cmd_run(args):
    secret = _get_secret(args.role)
    env = dict(os.environ)
    env[args.env] = secret
    if not args.command:
        sys.exit("缺少要运行的命令,用 -- 分隔。例: cred run db --env PGPASSWORD -- psql")
    # 真值只进子进程环境,不进 argv
    sys.exit(subprocess.run(args.command, env=env).returncode)


def cmd_pipe(args):
    secret = _get_secret(args.role)
    if not args.command:
        sys.exit("缺少要运行的命令,用 -- 分隔。例: cred pipe sudo -- sudo -S -p '' whoami")
    # 把密码 + 换行写到目标命令 stdin
    proc = subprocess.run(args.command, input=(secret + "\n").encode())
    sys.exit(proc.returncode)


def main():
    p = argparse.ArgumentParser(prog="cred", add_help=True)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("set", help="存入密码"); s.add_argument("role"); s.set_defaults(func=cmd_set)
    d = sub.add_parser("del", help="删除密码"); d.add_argument("role"); d.set_defaults(func=cmd_del)
    l = sub.add_parser("list", help="列出角色"); l.set_defaults(func=cmd_list)

    r = sub.add_parser("run", help="注入环境变量后运行命令")
    r.add_argument("role"); r.add_argument("--env", default="CRED_SECRET")
    r.set_defaults(func=cmd_run)

    pi = sub.add_parser("pipe", help="把密码喂到命令 stdin")
    pi.add_argument("role")
    pi.set_defaults(func=cmd_pipe)

    # 手动按第一个 '--' 切分:之前的交给 argparse,之后的整体作为 command
    argv = sys.argv[1:]
    command = []
    if "--" in argv:
        i = argv.index("--")
        argv, command = argv[:i], argv[i + 1:]

    args = p.parse_args(argv)
    args.command = command
    args.func(args)


if __name__ == "__main__":
    main()
