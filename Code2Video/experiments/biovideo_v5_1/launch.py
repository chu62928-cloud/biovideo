"""Launch one configured experiment without putting credentials on the command line."""
import os,sys,subprocess
from pathlib import Path
for line in Path('/autodl-tmp/code2biovideo/.env').read_text().splitlines():
    if '=' in line and not line.startswith('#'):
        k,v=line.split('=',1)
        os.environ[k]=v
os.environ.update(DEEPSEEK_THINKING='disabled',QWEN_MODEL='qwen3.8-27b',BIOVIDEO_WEB_ENGINE='v5.1')
E=Path(__file__).resolve().parent
R=E.parents[1]
os.environ['PATH']=str(Path(sys.executable).parent)+':'+os.environ['PATH']
target='web_demo.py' if sys.argv[1:2]==['--web'] else 'generate_biology_video.py'
subprocess.run([sys.executable,str(R/target),*(['--engine','v5.1'] if target!='web_demo.py' else []),*sys.argv[2 if target=='web_demo.py' else 1:]],check=True)
