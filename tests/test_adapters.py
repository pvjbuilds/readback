import json, os, subprocess, sys, tempfile, time
from pathlib import Path
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
    base=Path(d); env=os.environ.copy(); env.update(HOME=d, READBACK_HOME=str(base/'rb'), CODEX_HOME=str(base/'codex'))
    home=base/'rb'; home.mkdir(); text='First meaningful result was completed successfully. ' + 'More useful detail follows. '*6 + '\nThe final next step is ready.'
    transcript=base/'transcript'; transcript.write_text(json.dumps({'type':'user','origin':{'kind':'human'},'message':{'content':'go'}})+'\n'+json.dumps({'type':'assistant','message':{'content':[{'type':'text','text':text}]}}))
    cfg={'enabled':True}; (home/'config.json').write_text(json.dumps(cfg))
    payload={'transcript_path':str(transcript),'session_id':'s'}
    def run(name, arg, stdin=None): return subprocess.run([sys.executable,str(root/'adapters'/name)]+arg,input=stdin,text=True,env=env,check=True)
    run('claude_code_stop.py',[],json.dumps(payload)); log=home/'state/dry.log'; assert 'First meaningful' in log.read_text() and 'final next step' in log.read_text()
    old=log.read_text(); cfg['enabled']=False; (home/'config.json').write_text(json.dumps(cfg)); run('claude_code_stop.py',[],json.dumps(payload)); assert log.read_text()==old
    cfg['enabled']=True; (home/'config.json').write_text(json.dumps(cfg)); payload['stop_hook_active']=True; run('claude_code_stop.py',[],json.dumps(payload)); assert log.read_text()==old
    forward=base/'forward.py'; output=base/'forwarded'; forward.write_text('import sys\nfrom pathlib import Path\np=Path('+repr(str(output))+')\nwith p.open("a") as f: f.write(sys.argv[1]+"\\n")\n')
    cfg['codex_forward_notify']=[sys.executable,str(forward)]; (home/'config.json').write_text(json.dumps(cfg))
    msg={'type':'other'}; raw=json.dumps(msg); run('codex_notify.py',[raw]);
    for _ in range(100):
        if output.exists(): break
        time.sleep(.01)
    assert raw in output.read_text() and log.read_text()==old
    msg={'type':'agent-turn-complete','thread-id':'t','turn-id':'1','last-assistant-message':text+' Additional distinct words.'}; raw=json.dumps(msg)
    run('codex_notify.py',[raw]); run('codex_notify.py',[raw]); assert log.read_text().count('First meaningful')==2
# The same Codex turn notified twice is spoken once, even when text dedupe is off.
with tempfile.TemporaryDirectory() as d:
    base=Path(d); env=os.environ.copy(); env.update(HOME=d, READBACK_HOME=str(base/'rb'), CODEX_HOME=str(base/'codex'))
    (base/'rb').mkdir(); (base/'rb/config.json').write_text(json.dumps({'enabled':True,'dedupe_seconds':0}))
    msg=json.dumps({'type':'agent-turn-complete','thread-id':'t2','turn-id':'9','last-assistant-message':'Only once please. '*12})
    for _ in range(2): subprocess.run([sys.executable,str(root/'adapters/codex_notify.py'),msg],env=env,check=True)
    assert len((base/'rb/state/dry.log').read_text().splitlines())==1
