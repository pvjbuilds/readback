import os, subprocess, sys
from pathlib import Path
root=Path(__file__).resolve().parent
failed=False
for test in sorted(root.glob('test_*.py')):
    env=os.environ.copy(); env['READBACK_DRY_RUN']='1'
    result=subprocess.run([sys.executable,str(test)],env=env,capture_output=True,text=True)
    print(('FAIL ' if result.returncode else 'ok ')+test.name, flush=True)
    if result.returncode: print(result.stdout+result.stderr); failed=True
sys.exit(1 if failed else 0)
