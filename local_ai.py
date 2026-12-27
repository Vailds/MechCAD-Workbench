"""Keep the local model in a child process, independent of the CAD worker."""
import json,subprocess,threading,re
from pathlib import Path

ROOT=Path(__file__).resolve().parent
NODE=ROOT.parents[1]/'work/llm/node_modules/node-win-x64/bin/node.exe'
lock=threading.Lock()
proc=None

def infer(system,prompt):
    global proc
    with lock:
        if not NODE.exists():raise ValueError('本机推理组件缺失，请保留 work/llm 目录')
        if not proc or proc.poll() is not None:
            proc=subprocess.Popen([NODE,ROOT/'inference.mjs'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                encoding='utf-8',creationflags=subprocess.CREATE_NO_WINDOW)
        timer=threading.Timer(150,proc.kill)
        timer.daemon=True
        timer.start()
        try:
            proc.stdin.write(json.dumps(dict(system=system,prompt=prompt))+'\n')
            proc.stdin.flush()
            for line in proc.stdout:
                if line.startswith('RESULT '):
                    response=json.loads(line[7:])
                    if 'error' in response:raise ValueError(response['error'])
                    return response['text'].strip()
            raise ValueError('本地模型超时或退出，请重试')
        finally:timer.cancel()

def local_ai(d, script_rule):
    prompt=d['prompt'].strip()[:1200]
    system=script_rule+'\nUse reasonable sample dimensions if the user gives none.'
    if re.search(r'渐开线|involute',prompt,re.I):
        system=script_rule
        prompt="""Write a Python script for this involute spur gear request: """+prompt+"""
Defaults: teeth=24, module=2, pressure=20 degrees, thickness=8, bore=12.
Algorithm:
1. Import math and cadquery as cq. Define dimensions, then rp=module*teeth/2,
rb=rp*math.cos(alpha), ra=rp+module, rf=rp-1.25*module,
h=math.pi/(2*teeth)+math.tan(alpha)-alpha, tm=math.sqrt((ra/rb)*(ra/rb)-1).
2. Set points=[] before the loop. For i in range(teeth), compute c=2*math.pi*i/teeth.
Append root point using radius rf, angle c-h.
3. Inside the same tooth loop: for j in range(13), set t=tm*j/12,
r=rb*math.sqrt(1+t*t), a=c-h+t-math.atan(t). Append (r*math.cos(a),r*math.sin(a)).
4. Still inside tooth loop: for j in range(12,-1,-1), calculate the same t and r,
a=c+h-t+math.atan(t), append the XY point. Then append root point at angle c+h.
5. Outside all loops: result=cq.Workplane("XY").polyline(points).close().extrude(thickness).
Then result=result.faces(">Z").workplane().hole(bore).
Return raw Python starting with import cadquery as cq. No explanations or markdown.
"""
    if re.search(r'^(把|将|给|修改|调整|增加|去掉)|当前|这个|已有|刚才',prompt):
        prompt='已有代码：\n'+d.get('code','')[:3300]+'\n返回完整修改后的代码：'+prompt
    if d.get('error'):
        prompt+='\n修复这段代码并返回完整脚本：\n'+d.get('failed','')[:3300]+'\n报错：'+d['error'][:350]
    s=infer(system,prompt)
    s=s.split('</think>')[-1].strip()
    if '```' in s:s=s.split('```')[1].removeprefix('python').removeprefix('py').strip()
    return {'code':s}

