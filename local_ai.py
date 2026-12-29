"""Keep the local model in a child process, independent of the CAD worker."""
import json,subprocess,threading,re,os
from pathlib import Path

ROOT=Path(__file__).resolve().parent
LLM=Path(os.environ.get('MECH_LLM_DIR') or ROOT/'llm').resolve()
NODE=LLM/'node_modules/node-win-x64/bin/node.exe'
def local_available():
    return all(path.is_file() for path in (NODE,LLM/'model.gguf',LLM/'node_modules/node-llama-cpp/dist/index.js'))
lock=threading.Lock()
proc=None

def infer(system,prompt):
    global proc
    with lock:
        if not local_available():raise ValueError('缺少可选的本机模型。请切换至 DeepSeek Flash 或按 README 配置 llm。')
        if not proc or proc.poll() is not None:
            proc=subprocess.Popen([NODE,ROOT/'inference.mjs',str(LLM)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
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
    if d.get('singlePart'):
        system="""Write only short executable CadQuery code for ONE part. No comments, no markdown.
Start with import cadquery as cq. Define numeric variables in mm. Assign the final Workplane to result.
Use the fewest operations possible. For an extrusion along Z start on XY. Circle takes radius.
Use exactly one sketch and one extrusion for a circular shaft or tube. Do not add extra geometry.
Example: a hollow round part, outside diameter 40, inside diameter 20, length 12:
import cadquery as cq
outer_d = 40
inner_d = 20
length = 12
result = cq.Workplane("XY").circle(outer_d/2).circle(inner_d/2).extrude(length)
For a solid round part omit the inner circle. Use the requested shape and dimensions."""
    elif re.search(r'装配|组装|独立零件|分体|套在|assembly|assemble',task,re.I) or 'cq.Assembly(' in d.get('code',''):
        system+="""\nGenerate separate components. A cylinder on Z is made by .circle(d/2).extrude(length), never rect.
A through bore can use two circles on the same plane before extrusion. For centered parts translate by -length/2 on Z.
Example of assembly syntax only, choose geometry and dimensions from the actual request:
import cadquery as cq
base = cq.Workplane("XY").box(80, 60, 8)
cap = cq.Workplane("XY").circle(12).extrude(15).translate((0, 0, 4))
result = cq.Assembly(name="unit")
result.add(base, name="base")
result.add(cap, name="cap")
"""
        sections.append('装配要求：为每件独立建模，逐一用 result.add 添加到 cq.Assembly，禁止 union 合并不同零件。')
    sections.extend(['用户要求',task])
    return system,'\n'.join(sections)


def extract_script(raw):
    text=raw.split('</think>')[-1].strip()
    match=re.search(r"```(?:python|py)?\s*\n(.*?)```",text,re.I|re.S)
    return match[1].strip() if match else text


def local_ai(d, script_rule):
    system,prompt=generation_messages(d,script_rule)
    return {'code':extract_script(infer(system,prompt)), 'source':'Qwen3'}
