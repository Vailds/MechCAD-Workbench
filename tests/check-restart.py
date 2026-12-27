import sys
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
import server

if __name__=='__main__':
    code='result = cq.Workplane("XY").box(15,10,8)'
    assert server.run(code,'build')['size']==[15,10,8]
    server.proc.terminate()
    server.proc.join()
    assert server.run(code.replace('15','25'),'build')['size']==[25,10,8]
    print('Worker restart OK')
