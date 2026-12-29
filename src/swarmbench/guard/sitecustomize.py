"""Loaded by every Python process that model-written code starts (Workspace.run_python puts this folder on PYTHONPATH).

The code may use its workspace, its own temporary folder and the Python it runs in. Everything else is refused: the
network, installing packages, writing elsewhere, and reading the rest of the machine (other Python installations can
hold a newer release of the project being fixed, and other folders hold benchmark data). It stops accidents and
shortcuts. It is not a security sandbox: code that sets out to escape it can (see docs/SECURITY.md).
"""
import os
import re
import sys


def _norm(p):
    return os.path.normcase(os.path.realpath(p))


_write = [_norm(os.environ[k]) for k in ("SWARMBENCH_ROOT", "SWARMBENCH_TMP")]
# the harness's own Python, not this process's: starting another installation gives no access to its packages
_read = [*_write, *map(_norm, os.environ["SWARMBENCH_PYTHON"].split(os.pathsep)), _norm(os.path.dirname(__file__)),
         _norm(os.environ.get("SYSTEMROOT") or "/usr")]
# programs that download things or start a shell the guard cannot see into, and Python flags that skip this file
_programs = re.compile(r"(^|[\\/\s\"'&|;])(curl|wget|powershell|pwsh|uvx?|bitsadmin|certutil|ssh|scp)(\.exe)?([\s\"']|$)"
                       r"|\bgit(\.exe)?[\"']?\s+(clone|fetch|pull)\b|\bpython[\w.]*[\"']?\s+-[a-zA-Z]*[IES]", re.I)
# in a command: absolute paths (not URLs), paths from the drive's root, and anything that climbs with ".."
_path_in_command = re.compile(r"""(?<![a-zA-Z])[a-zA-Z]:[\\/][^"'\s|&;<>]*|(?:^|(?<=[\s"']))\\[^\\"'\s|&;<>][^"'\s|&;<>]*"""
                              r"""|(?:[^"'\s|&;<>=(]*[\\/])?(?<![\w.])\.\.(?=$|[\\/"'\s|&;<>)])[^"'\s|&;<>)]*""")
_keep = {k: os.environ[k] for k in ("SWARMBENCH_ROOT", "SWARMBENCH_TMP", "SWARMBENCH_PYTHON")}
_here = os.path.dirname(os.path.abspath(__file__))


def _guard_child(env):
    """Every child process gets this guard too, also when the code gives it an environment or PYTHONPATH of its own."""
    for e in (os.environ, env):
        if isinstance(e, dict) or e is os.environ:
            if any(e.get(k) != v for k, v in _keep.items()):
                e.update(_keep)
            paths = (e.get("PYTHONPATH") or "").split(os.pathsep)
            if paths[0] != _here:
                e["PYTHONPATH"] = os.pathsep.join([_here, *(p for p in paths if p)])
        elif e is not None:
            raise PermissionError("pass the environment as a dict: other kinds are disabled in this environment")


def _under(path, folders):
    return any(path == f or path.startswith(f.rstrip(os.sep) + os.sep) for f in folders)


def _check(path, writing=False):
    if path.lower() in ("nul", "con", os.devnull.lower()) or path.startswith("\\\\.\\"):
        return
    path = _norm(path or ".")
    if writing and not _under(path, _write):
        raise PermissionError(f"writing outside the working directory is disabled in this environment: {path}")
    if not _under(path, _read):
        raise PermissionError(f"this path is not part of the task and is disabled in this environment: {path}")


def _command(cmd, cwd, env):
    cmd = cmd if isinstance(cmd, (str, bytes)) else " ".join(os.fsdecode(c) for c in cmd)
    cmd = os.path.expandvars(os.fsdecode(cmd))
    if _programs.search(cmd) or re.search(r"\bPYTHONPATH\s*=", cmd):
        raise PermissionError(f"this program or setting is disabled in this environment: {cmd[:80]}")
    cwd = os.path.join(os.getcwd(), os.fsdecode(cwd or "."))
    _check(cwd, True)  # a command may only run inside the workspace
    for p in _path_in_command.findall(cmd):
        _check(os.path.join(cwd, p))
    _guard_child(env)


def _hook(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.gethostbyname", "socket.sendto"):
        host = args[1] if event in ("socket.connect", "socket.sendto") else args[0]
        host = host[0] if isinstance(host, tuple) else host
        if host not in ("127.0.0.1", "::1", "localhost"):  # asyncio needs the machine's own address
            raise PermissionError("network access is disabled in this environment")
    elif event == "subprocess.Popen":
        _command(args[1], args[2], args[3])
    elif event == "os.system":
        _command(args[0], None, None)
    elif event in ("os.exec", "os.spawn", "os.posix_spawn"):
        _command(args[-2], None, args[-1])
    elif event == "os.startfile":
        raise PermissionError("opening files in other programs is disabled in this environment")
    elif event == "_winapi.CreateProcess":
        _guard_child(None)
    elif event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        mode, flags = args[1] or "", args[2] or 0
        _check(os.fsdecode(args[0]), any(c in mode for c in "wax+") or bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT)))
    elif event in ("os.rename", "os.link", "os.symlink"):
        _check(os.fsdecode(args[0]), True)
        _check(os.fsdecode(args[1]), True)
    elif event in ("os.mkdir", "os.remove", "os.rmdir", "os.truncate"):
        if not isinstance(args[0], int):
            _check(os.fsdecode(args[0]), True)
    elif event in ("os.listdir", "os.scandir") and (args[0] is None or isinstance(args[0], (str, bytes, os.PathLike))):
        _check(os.fsdecode(args[0] or "."))


sys.addaudithook(_hook)
