import hashlib, json, os, subprocess, sys, tempfile, shutil
from pathlib import Path
source_root=Path(__file__).resolve().parents[1]; names=['kokoro-v1.0.onnx','voices-v1.0.bin']
with tempfile.TemporaryDirectory() as d:
    base=Path(d); root=base/'repo'; root.mkdir(); shutil.copy(source_root/'install.py',root/'install.py'); shutil.copytree(source_root/'core',root/'core'); shutil.copytree(source_root/'integrations',root/'integrations'); shutil.copytree(source_root/'skill',root/'skill'); source=base/'source'; source.mkdir(); (base/'.claude').mkdir(); (base/'.codex').mkdir()
    for n in names: (source/n).write_bytes(n.encode())
    hashes={n:hashlib.sha256((source/n).read_bytes()).hexdigest() for n in names}
    env=os.environ.copy(); env.update(HOME=d,READBACK_HOME=str(base/'statehome'),CODEX_HOME=str(base/'.codex'),READBACK_SKIP_VENV='1',READBACK_MODELS_FROM=str(source),READBACK_TEST_HASHES=json.dumps(hashes))
    settings=base/'.claude/settings.json'; settings.write_text(json.dumps({'hooks':{'Stop':[{'hooks':[{'type':'command','command':'other'}]}]},'other':1}))
    config=base/'.codex/config.toml'; config.write_text('[profile]\nkey = 1\n')
    def run(*a): return subprocess.run([sys.executable,str(root/'install.py'),*a],env=env,text=True,capture_output=True)
    try:
        for _ in range(2):
            p=run('install','--agents','claude,codex','--no-sound'); assert p.returncode==0,p.stderr
        data=json.loads(settings.read_text()); assert data['other']==1 and len(data['hooks']['Stop'])==2
        assert (base/'.claude/settings.json.readback-bak').exists()
        assert config.read_text().index('notify =') < config.read_text().index('[profile]')
        assert run('uninstall').returncode==0
        assert len(json.loads(settings.read_text())['hooks']['Stop'])==1 and 'notify =' not in config.read_text()
        config.write_text('notify = ["foreign"]\n[profile]\n'); p=run('install','--agents','codex','--no-sound'); assert p.returncode==0 and 'manual step needed' in p.stdout and 'foreign' in config.read_text()
        run('uninstall'); assert 'foreign' in config.read_text()
        hashes[names[0]]='bad'; env['READBACK_TEST_HASHES']=json.dumps(hashes)
        p=run('install','--agents','none','--no-sound'); assert p.returncode==1 and not (root/'models'/names[0]).exists()
    finally:
        for n in names: (root/'models'/n).unlink(missing_ok=True)
