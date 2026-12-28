"""Keep the local model in a child process, independent of the CAD worker."""
import json,subprocess,threading,re
from pathlib import Path

ROOT=Path(__file__).resolve().parent
NODE=ROOT.parent.parent/'work/llm/node_modules/node-win-x64/bin/node.exe'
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

def generation_messages(d, script_rule):
    task=d['prompt'].strip()
    if not task or len(task)>1200:
        raise ValueError("请输入 1 到 1200 字的要求")
    system=script_rule+"""
Use the request to derive geometry from scratch. Reason about the profile, feature positions and topology.
Do not substitute an easier shape or omit requested features. Use millimeters.
Put numeric parameters on separate lines. Use the appropriate mathematical equations for curved profiles.
CadQuery conventions: circle takes radius, hole takes diameter. Use a closed wire before extruding.
To distribute geometry use a loop or polarArray. Return a complete executable script without markdown.
"""
    system+="""Prefer simple exact Workplane operations. API reference:
.polygon(nSides, diameter) uses the vertex circle diameter.
.circle(radius), .rect(width,height), .box(length,width,height), .extrude(distance)
.faces(">Z").workplane().hole(diameter) drills through from the top.
.pushPoints([(x,y), ...]) places features at XY tuples.
.polarArray(radius,0,360,count) creates equally spaced locations.
Use numeric scalar variables. Never multiply tuples by floats. Use math.radians for degrees.
Return raw code only. Do not use .val(), print, show or exports."""
    sections=[]
    if d.get('edit'):
        src=d.get('code','')
        if not src.strip():raise ValueError('需要提供待修改脚本')
        if len(src)>4200:raise ValueError('当前脚本过长，请简化后重试，避免模型丢失特征。')
        sections.extend(['当前脚本',src,'请保留未涉及的尺寸和特征，返回修改后的完整代码。'])
    if d.get('error'):
        sections.extend(['上次生成的脚本',d.get('failed','')[:4200],'CadQuery 报错',d['error'][:400],
                         '修复错误并保留原始需求，返回完整代码。'])
    sections.extend(['用户要求',task])
    return system,'\n'.join(sections)


def extract_script(raw):
    text=raw.split('</think>')[-1].strip()
    match=re.search(r"```(?:python|py)?\s*\n(.*?)```",text,re.I|re.S)
    return match[1].strip() if match else text


def local_ai(d, script_rule):
    system,prompt=generation_messages(d,script_rule)
    return {'code':extract_script(infer(system,prompt)), 'source':'Qwen3'}
