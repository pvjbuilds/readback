import json, os, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'core'))
import readback as r
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'cfg'; assert r.load_config(p)==r.DEFAULTS
    p.write_text('{'); assert r.load_config(p)==r.DEFAULTS
    p.write_text(json.dumps({'enabled':'yes','voice':'test','extra':7})); c=r.load_config(p)
    assert c['enabled'] is False and c['voice']=='test' and 'extra' not in c
    c['min_chars']=0
    text='446 MB freed today\n```\nignored code words\n```\n<oai-mem-citation>ignored words here</oai-mem-citation>\n::codex-ignored words here\n| table | row |\nVisit https://example.com now please 😀\nUse /readback for next steps'
    assert r.extract(text,c)=='446 MB freed today.\nUse slash readback for next steps.'
    assert r.extract('One meaningful line',c)=='One meaningful line.'
    c['min_chars']=120; assert r.extract('Too short here',c)==''
    # skip_lines: a status line the user only wants to see, matched on the raw reply.
    c['min_chars']=0; c['skip_lines']=[r'^STATUS: ']
    assert r.extract('STATUS: 25% used this week\nThe build passed cleanly today\nNothing needs your call now',c)=='The build passed cleanly today.\nNothing needs your call now.'
    p.write_text(json.dumps({'skip_lines':'notalist'})); assert r.load_config(p)['skip_lines']==[]
    p.write_text(json.dumps({'skip_lines':['ok',5]})); assert r.load_config(p)['skip_lines']==[]
    p.write_text(json.dumps({'skip_lines':['(']})); assert r.extract('( broken pattern line here\nSecond real line here',{**r.load_config(p),'min_chars':0})!=''
    assert r.player_cmd('a','darwin')==['afplay','a']
    assert r.player_cmd('a','linux',lambda x: x=='aplay')==['aplay','a']
    os.environ['READBACK_HOME']=d; assert r.player_cmd('a','linux',lambda x: None) is None
    assert r.player_cmd('a','win32') is None
# After playback the player pid file is gone, so a later stop can't kill a recycled pid.
with tempfile.TemporaryDirectory() as d:
    os.environ['READBACK_HOME']=d; r.state().mkdir(parents=True)
    real=r.player_cmd; r.player_cmd=lambda path, *a, **k: [sys.executable, '-c', 'pass']
    try:
        if sys.platform != 'win32': r.play(Path(d)/'x.wav'); assert not (r.state()/'player.pid').exists()
    finally: r.player_cmd=real
# min_chars boundary: exactly min_chars speaks, one less stays silent.
c=dict(r.DEFAULTS); s='Word '*23+'Words'  # 120 chars after strip
assert len(s)==120 and r.extract(s, c) != '' and r.extract(s[:119], c) == ''
