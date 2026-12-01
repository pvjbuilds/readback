#!/usr/bin/env python3
from __future__ import annotations
import argparse, hashlib, json, os, re, shlex, shutil, subprocess, sys, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'core'))
import readback as rb
MODEL_BASE = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0'
MODELS = {'kokoro-v1.0.onnx': '7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5', 'voices-v1.0.bin': 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d'}

def hashes():
    if os.environ.get('READBACK_DRY_RUN') == '1' and os.environ.get('READBACK_TEST_HASHES'):
        return json.loads(os.environ['READBACK_TEST_HASHES'])
    return MODELS

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024), b''): h.update(b)
    return h.hexdigest()
def codex(): return Path(os.environ.get('CODEX_HOME', str(Path.home()/'.codex'))).expanduser()
def python():
    found = shutil.which('python3')
    return 'python3' if found and Path(found).resolve() == Path(sys.executable).resolve() else str(Path(sys.executable).resolve())
def quoted(p): return subprocess.list2cmdline([str(p)]) if os.name == 'nt' else shlex.quote(str(p))
def render(text): return text.replace('{{PY}}', quoted(python())).replace('{{READBACK}}', quoted(ROOT/'core/readback.py'))
def backup(path):
    target = path.with_name(path.name + '.readback-bak')
    if path.exists() and not target.exists(): shutil.copy2(path, target)
def write(path, text): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text)
def venv_python(): return rb.venv_python()
def preflight():
    if sys.version_info < (3,9): raise RuntimeError('Python 3.9 or newer is required')
    if not shutil.which('uv') and os.environ.get('READBACK_SKIP_VENV') != '1':
        raise RuntimeError('uv is required: ' + ('powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"' if os.name == 'nt' else 'curl -LsSf https://astral.sh/uv/install.sh | sh'))
    if sys.platform.startswith('linux') and not any(shutil.which(x) for x in ('paplay','aplay','ffplay')): raise RuntimeError('An audio player is required: install paplay, aplay or ffplay')
def install_venv():
    if os.environ.get('READBACK_SKIP_VENV') == '1': return 'skipped'
    py = venv_python()
    if py.exists() and subprocess.run([str(py), '-c', 'import kokoro_onnx'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0: return 'ready'
    subprocess.run(['uv', 'venv', str(rb.home()/'venv'), '--python', '3.12'], check=True)
    subprocess.run(['uv','pip','install','--python',str(py),'kokoro-onnx==0.4.7','soundfile'], check=True)
    return 'ready'
def install_models():
    dest = ROOT/'models'; dest.mkdir(exist_ok=True)
    for name, expected in hashes().items():
        p = dest/name
        if p.exists() and digest(p) == expected: continue
        p.unlink(missing_ok=True)
        source = os.environ.get('READBACK_MODELS_FROM')
        if source: shutil.copyfile(Path(source)/name, p)
        else: urllib.request.urlretrieve(MODEL_BASE + '/' + name, p)
        if digest(p) != expected: p.unlink(missing_ok=True); raise RuntimeError('Model hash mismatch: ' + name)
    return 'ready'
def render_test():
    # A broken voice must fail the install, not surface later as silence.
    if os.environ.get('READBACK_SKIP_VENV') == '1': return True
    out = rb.home()/'state/install-test.wav'; out.parent.mkdir(parents=True, exist_ok=True); out.unlink(missing_ok=True)
    p = subprocess.run([str(venv_python()), str(ROOT/'core/say.py'), 'bm_george', str(out), '1.3'], input='Readback is installed.', text=True, capture_output=True)
    if p.returncode or not out.exists(): print((p.stderr or '').strip()[-400:], file=sys.stderr); return False
    return True
def hook_command(): return quoted(python()) + ' ' + quoted(ROOT/'adapters/claude_code_stop.py')
def claude_install():
    base = Path.home()/'.claude'; settings = base/'settings.json'
    data = json.loads(settings.read_text()) if settings.exists() else {}
    hooks = data.setdefault('hooks', {}).setdefault('Stop', [])
    if not any('claude_code_stop.py' in h.get('command','') for entry in hooks for h in entry.get('hooks', [])):
        backup(settings); hooks.append({'hooks':[{'type':'command','command':hook_command(),'timeout':10}]}); write(settings, json.dumps(data, indent=2)+'\n')
    for p in (ROOT/'integrations/claude-code/commands').glob('*.md'): write(base/'commands'/p.name, render(p.read_text()))
    write(base/'skills/readback/SKILL.md', render((ROOT/'skill/readback/SKILL.md').read_text()))
    return 'ready'
def notify_line(): return 'notify = ' + json.dumps([python(), str(ROOT/'adapters/codex_notify.py')], ensure_ascii=False)
def notify_match(text):
    prefix = re.split(r'^\s*\[', text, maxsplit=1, flags=re.M)[0]
    return re.search(r'^\s*notify\s*=.*$', prefix, re.M)
def codex_install():
    base=codex(); p=base/'config.toml'; text=p.read_text() if p.exists() else ''
    write(base/'skills/readback/SKILL.md', render((ROOT/'skill/readback/SKILL.md').read_text()))
    match=notify_match(text)
    if match:
        if 'codex_notify.py' in match.group(): return 'ready'
        print('Manual step: move the old notify array into readback via ' + quoted(python()) + ' ' + quoted(ROOT/'core/readback.py') + ' set codex_forward_notify \'["old", "arguments"]\', then point notify at ' + notify_line())
        return 'manual step needed'
    backup(p); table=re.search(r'^\s*\[', text, re.M); at=table.start() if table else len(text)
    prefix=text[:at]; prefix += '' if not prefix or prefix.endswith('\n') else '\n'
    write(p, prefix+'# Readback completion notifications.\n'+notify_line()+'\n'+text[at:]); return 'ready'
def targets(value):
    if value == 'none': return []
    if value == 'auto': return [x for x,p in [('claude',Path.home()/'.claude'),('codex',codex())] if p.is_dir()]
    items=value.split(',')
    if any(x not in ('claude','codex') for x in items): raise RuntimeError('Unknown agent selection')
    return list(dict.fromkeys(items))
def install(args):
    preflight(); v = install_venv(); m=install_models()
    cfg=rb.load_config(); cfg['home']=str(ROOT); rb.save_config(cfg)
    if not render_test(): raise RuntimeError('Voice render failed (error above). Run: python3 install.py verify')
    results=[]
    for agent in targets(args.agents): results.append((agent, claude_install() if agent == 'claude' else codex_install()))
    if not args.no_sound: rb.speak('Readback is installed.', cfg, raw=True)
    print('venv: '+v); print('models: '+m)
    for agent, result in results: print(agent+': '+result)
    print('Auto-speak is OFF. Turn it on: /readback-auto on (Claude Code) or python3 core/readback.py on')
def verify():
    checks=[]
    py=venv_python(); checks.append(('venv', py.exists() and subprocess.run([str(py),'-c','import kokoro_onnx'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode == 0))
    checks.append(('models', all((ROOT/'models'/n).exists() and digest(ROOT/'models'/n)==h for n,h in hashes().items())))
    config=rb.home()/'config.json'; checks.append(('config', config.exists() and rb.load_config()['home']==str(ROOT)))
    checks.append(('voice render', checks[0][1] and checks[1][1] and render_test()))
    for agent in targets('auto'):
        if agent == 'claude':
            base=Path.home()/'.claude'
            try: data=json.loads((base/'settings.json').read_text()); ok=any('claude_code_stop.py' in h.get('command','') for e in data.get('hooks',{}).get('Stop',[]) for h in e.get('hooks',[]))
            except (OSError, ValueError): ok=False
            ok=ok and all((base/'commands'/p.name).exists() for p in (ROOT/'integrations/claude-code/commands').glob('*.md')) and (base/'skills/readback/SKILL.md').exists()
        else:
            base=codex()
            try: match=notify_match((base/'config.toml').read_text()); ok=bool(match and 'codex_notify.py' in match.group())
            except OSError: ok=False
            ok=ok and (base/'skills/readback/SKILL.md').exists()
        checks.append((agent, ok))
    for name, ok in checks: print(name+': '+('ok' if ok else 'FAIL'))
    return all(ok for _,ok in checks)
def uninstall(purge):
    base=Path.home()/'.claude'; p=base/'settings.json'
    if p.exists():
        data=json.loads(p.read_text()); stops=data.get('hooks',{}).get('Stop',[])
        updated=[]
        for entry in stops:
            if not any('claude_code_stop.py' in h.get('command','') for h in entry.get('hooks',[])):
                updated.append(entry); continue
            entry['hooks']=[h for h in entry['hooks'] if 'claude_code_stop.py' not in h.get('command','')]
            if entry['hooks']: updated.append(entry)
        if 'Stop' in data.get('hooks',{}): data['hooks']['Stop']=updated
        write(p,json.dumps(data,indent=2)+'\n')
    for template in (ROOT/'integrations/claude-code/commands').glob('*.md'):
        dest=base/'commands'/template.name
        if dest.exists() and dest.read_text()==render(template.read_text()): dest.unlink()
    for b in (base,codex()):
        p=b/'skills/readback/SKILL.md'
        if p.exists() and p.read_text()==render((ROOT/'skill/readback/SKILL.md').read_text()): p.unlink()
    p=codex()/'config.toml'
    if p.exists():
        text=p.read_text(); match=notify_match(text)
        if match and 'codex_notify.py' in match.group():
            start=match.start(); before=text[:start]; before=re.sub(r'# Readback completion notifications\.\n$', '', before)
            write(p,before+text[match.end():].lstrip('\n'))
    if purge: shutil.rmtree(rb.home(), ignore_errors=True)
    print('Uninstalled integrations.'+('' if purge else ' The voice environment stays in '+str(rb.home())+' (use --purge to delete it).')+' The model files stay in '+str(ROOT/'models')+' until you delete the repo.')
def main():
    parser=argparse.ArgumentParser(); sub=parser.add_subparsers(dest='action')
    ins=sub.add_parser('install'); ins.add_argument('--agents',default='auto'); ins.add_argument('--no-sound',action='store_true')
    sub.add_parser('verify'); un=sub.add_parser('uninstall'); un.add_argument('--purge',action='store_true')
    args=parser.parse_args(['install']+sys.argv[1:] if not sys.argv[1:] or sys.argv[1].startswith('--') else None)
    if args.action=='install': install(args)
    elif args.action=='verify': return 0 if verify() else 1
    elif args.action=='uninstall': uninstall(args.purge)
    else: parser.print_help(); return 1
    return 0
if __name__=='__main__':
    try: sys.exit(main())
    except Exception as exc: print(str(exc),file=sys.stderr); sys.exit(1)
