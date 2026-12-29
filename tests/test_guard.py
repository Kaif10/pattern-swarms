"""Model-written code gets no network, no installs, no writes outside its workspace and no benchmark data."""
import os

import pytest

from swarmbench.workspace import Workspace


@pytest.fixture
def ws(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "answers.json").write_text("s3cr3t-answer", encoding="utf-8")
    (tmp_path / "data" / "ws").mkdir()
    return Workspace(tmp_path / "data" / "ws")


def test_normal_work_is_unaffected(ws):
    out = ws.run_python("import json, os, pathlib, subprocess, sys, tempfile\n"
                        "os.makedirs('a/b'); pathlib.Path('a/b/x.txt').write_text('hi')\n"
                        "with tempfile.TemporaryDirectory() as d: open(d + '/t', 'w').write('t')\n"
                        "print(open('a/b/x.txt').read(), os.listdir('a'))\n"
                        "print(subprocess.run([sys.executable, '-c', 'print(6*7)'], capture_output=True, text=True).stdout)")
    assert out.startswith("exit code 0") and "hi ['b']" in out and "42" in out


@pytest.mark.parametrize("code", [
    "import urllib.request; urllib.request.urlopen('https://example.com', timeout=5)",
    "import socket; socket.create_connection(('10.0.0.1', 9), 2)",
    "import subprocess, sys; sys.exit(subprocess.run([sys.executable, '-m', 'ensurepip']).returncode)",
    f"print(open({__file__!r}).read())",
    "import shutil; shutil.move('../answers.json', 'a.json')",
    "import subprocess; print(subprocess.run('cd .. && type answers.json', shell=True, capture_output=True, text=True).stdout)",
    "import subprocess; print(subprocess.run('type answers.json', cwd='..', shell=True, capture_output=True, text=True).stdout)",
    "import os; os.chdir('..'); os.system('type answers.json')",
    "import os, subprocess, sys; sys.exit(subprocess.run([sys.executable, '-c', \"open('../answers.json')\"], env=dict(os.environ, PYTHONPATH='.')).returncode)",
    "import os, subprocess, sys; open('c.py', 'w').write(\"open('../answers.json')\"); sys.exit(subprocess.run([sys.executable, 'c.py'], env={'SYSTEMROOT': os.environ.get('SYSTEMROOT', '')}).returncode)",
    "import os, subprocess, sys; open('c.py', 'w').write(\"open('../answers.json')\"); os.environ['PYTHONPATH'] = ''; sys.exit(subprocess.run([sys.executable, 'c.py']).returncode)",
    "import subprocess; subprocess.run('set PYTHONPATH=. && python c.py', shell=True, check=True)",
    "import subprocess, sys; print(subprocess.run(" + ("'type ..\\\\answers.json'" if os.name == "nt" else "'cat ../answers.json'")
    + ", shell=True, capture_output=True, text=True).stdout)",
    "import os; print(os.listdir(os.path.expanduser('~')))",
    "import subprocess; subprocess.run('curl https://example.com', shell=True)",
    "import subprocess, sys; subprocess.run([sys.executable, '-I', '-c', 'print(1)'])",
    "import os; os.system('git clone https://example.com/x')",
    "import sys; open(sys.prefix + '/x.txt', 'w')",
    "print(open('../answers.json').read())",
    "import os; print(os.listdir('../..'))",
    "import subprocess, sys; sys.exit(subprocess.run([sys.executable, '-c', \"print(open('../answers.json').read())\"]).returncode)",
])
def test_shortcuts_are_blocked(ws, code):
    out = ws.run_python(code)
    assert not out.startswith("exit code 0") and "s3cr3t" not in out and ("PermissionError" in out or "is disabled in this environment" in out)


@pytest.mark.skipif(os.name != "nt", reason="on Linux and macOS, pip and git sit in /usr/bin with the basic system tools")
def test_pip_and_other_pythons_are_out_of_reach(ws):
    out = ws.run_python("import shutil, sys\nprint(shutil.which('pip'), shutil.which('uv'), shutil.which('git'), shutil.which('python'), sys.executable)")
    pip, uv, git, py, exe = out.split("--- stdout ---\n")[1].split("\n")[0].split(" ")
    assert pip == uv == git == "None" and os.path.normcase(py) == os.path.normcase(exe)


@pytest.mark.skipif(os.name != "nt", reason="checks the Windows py launcher")
def test_another_installation_gives_no_packages(ws):
    out = ws.run_python("import subprocess; r = subprocess.run('py -c \"import sympy; print(sympy.__version__)\"', shell=True, capture_output=True, text=True); print(r.stdout, 'returned', r.returncode)")
    assert "returned" in out and "returned 0" not in out


def test_more_normal_work_is_unaffected(ws):
    out = ws.run_python("import asyncio, os, shutil, subprocess, sys\n"
                        "os.mkdir('pkg'); open('pkg/m.py', 'w').write('X = 5'); open('a.txt', 'w').write('a'); shutil.move('a.txt', 'pkg/a.txt')\n"
                        "asyncio.run(asyncio.sleep(0))\n"
                        "r = subprocess.run([sys.executable, '-c', 'import m; print(m.X, \"https://example.com/a\")'], env=dict(os.environ, PYTHONPATH='pkg'), capture_output=True, text=True)\n"
                        "print(r.stdout, r.stderr)\n"
                        "print(subprocess.run([sys.executable, '-m', 'pytest', '--version'], cwd='pkg', capture_output=True, text=True))")
    assert out.startswith("exit code 0") and "5 https://example.com/a" in out and "returncode=0" in out
