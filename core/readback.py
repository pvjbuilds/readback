#!/usr/bin/env python3
from __future__ import annotations
import json, os, re, shutil, signal, subprocess, sys, tempfile, time, hashlib
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULTS = {'enabled': False, 'voice': 'bm_george', 'speed': 1.3, 'min_chars': 120, 'max_words_per_line': 30, 'dedupe_seconds': 30, 'wake_quiet_seconds': 300, 'chime': True, 'home': str(ROOT), 'codex_forward_notify': []}

def home(): return Path(os.environ.get('READBACK_HOME', str(Path.home() / '.readback'))).expanduser()
def state(): return home() / 'state'
def load_config(path=None):
    cfg = DEFAULTS.copy()
    try:
        data = json.loads(Path(path or home() / 'config.json').read_text())
        if not isinstance(data, dict): return cfg
        for k, default in DEFAULTS.items():
            v = data.get(k, default)
            valid = type(v) is type(default) or (type(default) is float and type(v) is int)
            if k == 'codex_forward_notify': valid = isinstance(v, list) and all(isinstance(x, str) for x in v)
            if valid: cfg[k] = v
    except (OSError, ValueError, TypeError): pass
    return cfg

def save_config(cfg):
    p = home() / 'config.json'; p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix='.config-')
    try:
        with os.fdopen(fd, 'w') as f: json.dump(cfg, f, indent=2); f.write('\n')
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def espeak_data_path(data, limit=120):
    # espeak-ng keeps its data path in a fixed-size buffer; a longer path fails with no clear error.
    if len(data) <= limit: return data
    link = home() / 'espeak-ng-data'; link.parent.mkdir(parents=True, exist_ok=True)
    if link.is_symlink() or link.is_file(): link.unlink()
    elif link.is_dir() and (link / '.source').exists() and (link / '.source').read_text() != data: shutil.rmtree(link)
    if not link.exists():
        try: link.symlink_to(data, target_is_directory=True)
        except OSError:  # Windows without symlink rights: copy once (about 10 MB)
            shutil.copytree(data, link); (link / '.source').write_text(data)
    return str(link)

def log(source, session, result):
    state().mkdir(parents=True, exist_ok=True)
    with (state() / 'fires.log').open('a') as f: f.write(f'{time.strftime("%F %T")} {source} {session or "-"} {result}\n')

def extract(text, cfg):
    if not isinstance(text, str) or len(text.strip()) < cfg['min_chars']: return ''
    text = re.sub(r'<oai-mem-citation>.*?</oai-mem-citation>', '', text, flags=re.S)
    text = re.sub(r'```.*?(?:```|\Z)|~~~.*?(?:~~~|\Z)', '', text, flags=re.S)
    text = re.sub(r'^\s*(?:-\s*)?::?codex-[^\n]*', '', text, flags=re.M)
    text = re.sub(r'`([^`]*)`', r'\1', text)
    text = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'https?://\S+', '', text)
    text = re.sub(r'(?<![\w/])/([a-z][a-z-]{2,})', r'slash \1', text)
    text = re.sub(r'[*_#>]+', ' ', text)
    text = re.sub(r'[\U0001F000-\U0001FAFF☀-➿\ufe0f]', '', text)
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('|') or set(line) <= set('-—|: ') or line.count('|') >= 2: continue
        # Keep bare leading digits: they may be meaningful quantities.
        line = re.sub(r'^(?:[-•*]|\d+[.)])\s+', '', line)
        words = line.split()
        if len(words) < 3: continue
        line = ' '.join(words[:max(1, cfg['max_words_per_line'])]).rstrip(' ,;:')
        lines.append(line + ('' if line[-1] in '.!?' else '.'))
    return lines[0] if len(lines) == 1 else '\n'.join((lines[0], lines[-1])) if lines else ''

@contextmanager
def locked(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+') as f:
        if os.name == 'nt':
            import msvcrt
            f.seek(0, 2)
            if not f.tell(): f.write(' '); f.flush()
            f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)
        try: yield f
        finally:
            if os.name == 'nt': f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else: fcntl.flock(f, fcntl.LOCK_UN)

def claim(spoken, state_dir, now=None, session='', woken=False, cfg=None):
    cfg = cfg or DEFAULTS; now = time.time() if now is None else now
    key = hashlib.sha1(spoken.encode()).hexdigest()
    with locked(Path(state_dir) / '.claim') as f:
        f.seek(0)
        try:
            st = json.load(f)
            if not isinstance(st, dict): st = {}
            t = float(st.get('t', 0)); sessions = st.get('sessions', {})
            if not isinstance(sessions, dict): sessions = {}
            sessions = {k: float(v) for k,v in sessions.items() if isinstance(v, (float, int))}
        except (ValueError, TypeError): st, t, sessions = {}, 0, {}
        if st.get('key') == key and now - t < cfg['dedupe_seconds']: return False
        if woken and now - sessions.get(session, -1e12) < cfg['wake_quiet_seconds']: return False
        sessions = {k:v for k,v in sessions.items() if now-v < 86400}; sessions[session] = now
        f.seek(0); f.truncate(); json.dump({'key':key,'t':now,'sessions':sessions}, f); f.flush()
    return True

def detached():
    return {'creationflags': subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt' else {'start_new_session': True}
def speak(spoken, cfg, raw=False):
    state().mkdir(parents=True, exist_ok=True)
    if os.environ.get('READBACK_DRY_RUN') == '1':
        with (state() / 'dry.log').open('a') as f: f.write(spoken + '\n')
        return
    (state() / 'last.txt').write_text(spoken)
    subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '_worker'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **detached())
def player_cmd(path, platform=sys.platform, which=shutil.which):
    if platform == 'darwin': return ['afplay', str(path)]
    if platform.startswith('linux'):
        for name in ('paplay', 'aplay', 'ffplay'):
            if which(name): return [name] + (['-nodisp','-autoexit','-loglevel','quiet'] if name == 'ffplay' else []) + [str(path)]
        log('engine', '', 'no audio player')
    return None

def release(name, pid):
    # A pid left on file after exit can be recycled by an unrelated process; stop would then kill it.
    try:
        if (state() / name).read_text() == str(pid): (state() / name).unlink()
    except OSError: pass

def killpid(name):
    try:
        pid = int((state() / name).read_text())
        if pid != os.getpid(): os.kill(pid, signal.SIGTERM)
    except (OSError, ValueError): pass

def play(path):
    if sys.platform == 'win32':
        import winsound
        (state() / 'player.pid').write_text(str(os.getpid())); winsound.PlaySound(str(path), winsound.SND_FILENAME); release('player.pid', os.getpid())
    else:
        cmd = player_cmd(path)
        if cmd:
            p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            (state() / 'player.pid').write_text(str(p.pid)); p.wait(); release('player.pid', p.pid)

def worker():
    cfg = load_config(); s = state(); s.mkdir(parents=True, exist_ok=True)
    (s / 'worker.pid').write_text(str(os.getpid()))
    py = Path(cfg['home']) / ('venv/Scripts/python.exe' if os.name == 'nt' else 'venv/bin/python')
    wav = s / ('render-' + str(os.getpid()) + '.wav')
    try:
        with (s / 'last.txt').open('rb') as f:
            p = subprocess.Popen([str(py), str(Path(cfg['home']) / 'core/say.py'), cfg['voice'], str(wav), str(cfg['speed'])], stdin=f, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            (s / 'render.pid').write_text(str(p.pid)); p.wait()
            (s / 'render.pid').unlink(missing_ok=True)
        if p.returncode or not wav.exists(): raise RuntimeError('render failed')
        wav.replace(s / 'last.wav')
        # Render before the chime so it immediately precedes speech.
        killpid('player.pid')
        if sys.platform == 'darwin' and cfg['chime']: subprocess.run(['afplay', '/System/Library/Sounds/Tink.aiff'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        play(s / 'last.wav'); log('worker', '', 'played')
    except Exception:
        log('worker', '', 'render failed')
        if sys.platform == 'darwin':
            killpid('player.pid'); p = subprocess.Popen(['say', '-f', str(s / 'last.txt')]); (s / 'player.pid').write_text(str(p.pid)); p.wait(); release('player.pid', p.pid)
    finally:
        wav.unlink(missing_ok=True)
        try:
            if (s / 'worker.pid').read_text() == str(os.getpid()): (s / 'worker.pid').unlink()
        except OSError: pass

def main():
    args = sys.argv[1:]; cmd = args.pop(0) if args else 'status'; cfg = load_config(); s = state()
    if cmd == '_worker': worker(); return
    if cmd == 'speak':
        text = sys.stdin.read(); spoken = text.strip() if '--raw' in args else extract(text, cfg)
        if spoken: speak(spoken, cfg); log('cli', '', 'spoken'); print('Speaking.')
        else: print('Nothing to speak.')
    elif cmd in ('on','off'):
        cfg['enabled'] = cmd == 'on'; save_config(cfg); print('Auto-speak: ' + cmd)
    elif cmd == 'status':
        try: last = (s/'fires.log').read_text().splitlines()[-1]
        except (OSError, IndexError): last = 'none'
        print(f"Auto-speak: {'on' if cfg['enabled'] else 'off'}; voice: {cfg['voice']}; speed: {cfg['speed']}; last: {last}")
    elif cmd == 'stop': killpid('render.pid'); killpid('worker.pid'); killpid('player.pid'); print('Stopped.')
    elif cmd == 'again':
        if not (s/'last.wav').exists(): print('Nothing spoken yet.')
        else:
            subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '_replay'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **detached()); print('Replaying.')
    elif cmd == '_replay': killpid('player.pid'); play(s/'last.wav')
    elif cmd == 'voices':
        py = Path(cfg['home']) / ('venv/Scripts/python.exe' if os.name == 'nt' else 'venv/bin/python')
        subprocess.run([str(py), str(Path(cfg['home'])/'core/say.py'), '--list'], check=True)
    elif cmd in ('voice','speed','set'):
        key = args.pop(0) if cmd == 'set' and args else cmd
        if key not in DEFAULTS: raise ValueError('Unknown setting')
        if args:
            default = DEFAULTS[key]; value = args[0]
            if isinstance(default, bool):
                if value.lower() not in ('true','false','on','off'): raise ValueError('Expected true or false')
                value = value.lower() in ('true','on')
            elif isinstance(default, list):
                value = json.loads(value)
                if not isinstance(value, list) or not all(isinstance(x,str) for x in value): raise ValueError('Expected string array')
            else: value = type(default)(value)
            if key == 'speed' and not 0.5 <= value <= 2.0: raise ValueError('Speed must be 0.5–2.0')
            cfg[key] = value; save_config(cfg)
        print(f'{key}: {cfg[key]}')
    else: raise ValueError('Unknown command')

if __name__ == '__main__':
    try: main()
    except Exception as exc: print(str(exc), file=sys.stderr); sys.exit(1)
