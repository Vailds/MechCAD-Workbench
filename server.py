import ast, base64, gzip, hashlib, math, os, sys, json, time, threading, tempfile, multiprocessing as mp
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.request import Request,urlopen
from urllib.parse import urlsplit
from urllib.error import HTTPError
import mimetypes, webbrowser, operator
from local_ai import local_ai

ROOT=Path(__file__).resolve().parent/'static'
PORT=int(os.getenv('MECH_PORT') or os.getenv('PORT') or '8876')
HOST=f'127.0.0.1:{PORT}'
CLOUD=os.getenv('MECH_CLOUD')=='1'
PUBLIC_HOST=(os.getenv('MECH_PUBLIC_HOST') or os.getenv('RAILWAY_PUBLIC_DOMAIN') or
             os.getenv('RENDER_EXTERNAL_HOSTNAME') or '').strip().lower()
TRUSTED_PYTHON=not (PUBLIC_HOST or CLOUD) and '--trusted-python' in sys.argv
PUBLIC_BUILD_SLOTS=threading.BoundedSemaphore(3)
PUBLIC_AI_SLOT=threading.BoundedSemaphore(1)
CDN_ASSETS={
    'three.module.min.js':'three@0.166.1/build/three.module.min.js',
    'codemirror.js':'codemirror@5.65.16/lib/codemirror.js',
    'codemirror.css':'codemirror@5.65.16/lib/codemirror.css',
    'python.js':'codemirror@5.65.16/mode/python/python.js',
    'lucide.min.js':'lucide@0.468.0/dist/umd/lucide.min.js',
}
METHODS="""box cylinder sphere wedge workplane transformed center move moveTo line lineTo hLine vLine hLineTo vLineTo threePointArc radiusArc sagittaArc polyline close rect circle ellipse polygon slot2D pushPoints polarArray rarray extrude revolve loft sweep twistExtrude cutThruAll cutBlind hole cboreHole cskHole faces edges vertices wires solids end fillet chamfer shell cut union intersect translate rotate mirror mirrorX mirrorY add split""".split()
OPS={ast.Add:lambda a,b:a+b,ast.Sub:lambda a,b:a-b,ast.Mult:lambda a,b:a*b,ast.Div:lambda a,b:a/b}
MATH={name:getattr(math,name) for name in ('pi','tau','sin','cos','tan','atan','atan2','sqrt','radians','hypot')}
COMPARISONS={ast.Lt:operator.lt, ast.LtE:operator.le, ast.Gt:operator.gt,
             ast.GtE:operator.ge, ast.Eq:operator.eq, ast.NotEq:operator.ne}
SCRIPT_RULE="""Return only CadQuery Python code, with import cadquery as cq and final solid assigned to result.
Use named dimensions in mm. Supported: simple assignments, lists, tuples, indexing, + - * /,
for i in range(...) loops, list.append(), import math, math.pi, math.sin/cos/tan/atan/atan2/sqrt/radians.
Use cq.Workplane("XY") chains. No functions, comprehensions or other imports.
For a closed XY outline use cq.Workplane("XY").polyline(points).close().extrude(thickness).
Use .faces(">Z").workplane().hole(diameter) for a center hole.
When editing a model, preserve dimensions and features that the request does not change."""
def model(cq,src,check_involute=False):
    env={}
    displayed=[]
    last_model=None
    cq_names={'cq','cadquery'}
    def expr(x):
        if isinstance(x,ast.Constant) and isinstance(x.value,(int,float,str,bool,type(None))):return x.value
        if isinstance(x,ast.Name) and x.id in env:return env[x.id]
        if isinstance(x,ast.Tuple):return tuple(expr(i) for i in x.elts)
        if isinstance(x,ast.List):return [expr(i) for i in x.elts]
        if isinstance(x,ast.Attribute) and isinstance(x.value,ast.Name) and x.value.id=='math' and x.attr in ('pi','tau'):
            return MATH[x.attr]
        if isinstance(x,ast.Subscript):
            seq=expr(x.value)
            if isinstance(seq,(list,tuple)):return seq[expr(x.slice)]
        if isinstance(x,ast.UnaryOp) and isinstance(x.op,ast.USub):return -expr(x.operand)
        if isinstance(x,ast.Compare):
            left=expr(x.left)
            for op,right_node in zip(x.ops,x.comparators):
                right=expr(right_node)
                if not isinstance(left,(float,int)) or not isinstance(right,(float,int)):
                    raise ValueError('只支持比较数值')
                if not COMPARISONS[type(op)](left,right):return False
                left=right
            return True
        if isinstance(x,ast.Call) and isinstance(x.func,ast.Name):
            functions={'min':min,'max':max,'round':round,'abs':abs,'int':int}
            args=[expr(i) for i in x.args]
            if x.func.id in functions and args and all(isinstance(a,(float,int)) for a in args):
                return functions[x.func.id](*args)
        if isinstance(x,ast.BinOp) and (type(x.op) in OPS or isinstance(x.op,ast.Pow)):
            a,b=expr(x.left),expr(x.right)
            if all(isinstance(v,(float,int)) for v in (a,b)):
                if isinstance(x.op,ast.Pow):
                    if abs(b)>12:raise ValueError('指数超出限制')
                    v=a**b
                else:v=OPS[type(x.op)](a,b)
                if isinstance(v,(float,int)) and abs(v)<1e9:return v
        if isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute):
            obj=x.func.value
            name=x.func.attr
            if isinstance(obj,ast.Name) and obj.id in cq_names and name=='Workplane':fn=cq.Workplane
            elif isinstance(obj,ast.Name) and obj.id=='math' and callable(MATH.get(name)):fn=MATH[name]
            else:
                wp=expr(obj)
                if isinstance(wp,list) and name=='append' and len(wp)<20000:fn=wp.append
                elif isinstance(wp,cq.Workplane) and name in METHODS:fn=getattr(wp,name)
                else:raise ValueError('不支持的方法 '+name)
            args=[expr(i) for i in x.args]
            kw={i.arg:expr(i.value) for i in x.keywords if i.arg}
            if name in ('polarArray','rarray'):
                counts=[args[3] if len(args)>3 else kw.get('count')] if name=='polarArray' else [
                    args[index] if len(args)>index else kw.get(key)
                    for index,key in ((2,'xCount'),(3,'yCount'))]
                if any(type(n) is not int or n<=0 for n in counts) or math.prod(counts)>500:
                    raise ValueError('阵列数量必须是正整数，最多 500 个')
            return fn(*args,**kw)
        raise ValueError('请使用数值、变量、四则运算和 CadQuery 链式调用')
    budget=120000
    def execute(body):
        nonlocal budget,last_model
        for st in body:
            budget-=1
            if budget<0:raise ValueError('脚本计算量超出限制')
            if isinstance(st,ast.Import) and all(i.name in ('cadquery','math') for i in st.names):
                cq_names.update(i.asname or i.name for i in st.names if i.name=='cadquery')
                continue
            if isinstance(st,ast.If) and isinstance(st.test,ast.Compare):
                execute(st.body if expr(st.test) else st.orelse)
                continue
            if isinstance(st,ast.For) and isinstance(st.target,ast.Name) and not st.orelse:
                iterator=st.iter
                if (isinstance(iterator,ast.Call) and isinstance(iterator.func,ast.Name)
                    and iterator.func.id=='range' and not iterator.keywords):
                    values=range(*(expr(arg) for arg in iterator.args))
                    if len(values)>5000:raise ValueError('循环次数过多')
                    for value in values:
                        env[st.target.id]=value
                        execute(st.body)
                    continue
            try:
                if isinstance(st,ast.Assert):
                    if not expr(st.test):
                        raise ValueError(expr(st.msg) if st.msg else '尺寸条件不满足')
                    continue
                if isinstance(st,ast.Expr):
                    if isinstance(st.value,ast.Call) and getattr(st.value.func,'id','')=='show_object':
                        displayed.append(expr(st.value.args[0]))
                        continue
                    value=expr(st.value)
                elif isinstance(st,ast.Assign) and len(st.targets)==1:
                    target=st.targets[0]
                    value=expr(st.value)
                    if isinstance(target,ast.Name):env[target.id]=value
                    elif (isinstance(target,ast.Tuple) and isinstance(value,(tuple,list))
                          and len(target.elts)==len(value) and all(isinstance(t,ast.Name) for t in target.elts)):
                        env.update((t.id,v) for t,v in zip(target.elts,value))
                    else:raise ValueError('赋值两侧数量或变量名有误')
                else:raise ValueError('此语句需要完整 Python 模式，请用 Start-Trusted.cmd 打开可信脚本')
                if isinstance(value,cq.Workplane):last_model=value
            except Exception as e:raise ValueError(f'第 {st.lineno} 行 · {str(e)[:240]}') from e
    try:tree=ast.parse(src)
    except SyntaxError as exc:
        raise ValueError(f'第 {exc.lineno} 行 · 语法错误，检查括号、缩进与标点（{exc.msg}）') from exc
    execute(tree.body)
    shape=collect_solids(cq,displayed or [env.get('result',last_model)])
    if check_involute:
        teeth=env.get('teeth')
        module=env.get('module')
        pressure=env.get('pressure')
        if type(teeth) is not int or teeth<3 or not all(isinstance(x,(int,float)) and x>0 for x in (module,pressure)):
            raise ValueError('齿形校验需要脚本定义 teeth、module 和 pressure 三个数值变量')
        pitch_radius=module*teeth/2
        alpha=math.radians(pressure)
        base_radius=pitch_radius*math.cos(alpha)
        tip_radius=pitch_radius+module
        tooth_pitch=math.tau/teeth
        base_angle=tooth_pitch/4+math.tan(alpha)-alpha
        tolerance=module*1e-4
        tips=set()
        flanks=set()
        for vertex in shape.Vertices():
            x,y,_=vertex.toTuple()
            radius=math.hypot(x,y)
            angle=math.atan2(y,x)
            tooth_index=round(angle/tooth_pitch)%teeth
            offset=math.remainder(angle,tooth_pitch)
            if abs(radius-tip_radius)<tolerance:tips.add(tooth_index)
            if base_radius+tolerance<radius<tip_radius-tolerance:
                t=math.sqrt((radius/base_radius)**2-1)
                if abs(abs(offset)-(base_angle-t+math.atan(t)))<1e-4:
                    flanks.add((tooth_index,offset>0))
        if len(tips)!=teeth or len(flanks)!=2*teeth:
            raise ValueError(f'齿形校验失败：预期 {teeth} 齿，检测到 {len(tips)} 个到达齿顶圆的齿位、{len(flanks)} 侧渐开线。检查两侧采样循环是否都在齿数循环内。')
    return shape

def collect_solids(cq, objects):
    solids=[]
    for obj in objects:
        if isinstance(obj,cq.Workplane):
            solids.extend(obj.solids().vals())
        elif isinstance(obj,cq.Shape):
            solids.extend(obj.Solids())
        elif isinstance(obj,cq.Assembly):
            solids.extend(obj.toCompound().Solids())
    if not solids:
        raise ValueError('没有输出实体。请用 show_object(模型) 或将实体赋给 result。')
    shape=cq.Compound.makeCompound(solids)
    if not shape.isValid():
        raise ValueError('实体无效，请检查特征尺寸')
    return shape

def build_cqgi(cq,src):
    from cadquery import cqgi

    tree=ast.parse(src)
    has_output=any(
        isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='show_object'
        for node in ast.walk(tree)
    )
    if not has_output:
        src+='\nif "result" in globals():\n    show_object(result)\n'
    result=cqgi.parse(src).build()
    if not result.success:
        raise result.exception
    return collect_solids(cq,[output.shape for output in result.results])

def worker(pipe):
    import cadquery as cq
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    prev=shape=None
    while True:
        src,kind=pipe.recv()
        try:
            start=time.perf_counter()
            use_cqgi=kind.startswith('python-')
            kind=kind.removeprefix('python-')
            if (src,use_cqgi)!=prev or kind=='involute':
                shape=build_cqgi(cq,src) if use_cqgi else model(cq,src,check_involute=kind=='involute')
                prev=(src,use_cqgi)
            if kind in ('step','stl'):
                with tempfile.TemporaryDirectory() as tmp:
                    p=Path(tmp)/('part.'+kind)
                    cq.exporters.export(shape,str(p))
                    data=p.read_bytes()
            else:
                box=Bnd_Box()
                BRepBndLib.AddOptimal_s(shape.wrapped,box,False,False)
                x,y,z,X,Y,Z=box.Get()
                vs,ts=shape.tessellate(0.05,0.09)
                def pt(p):return [round(v,5) for v in p.toTuple()]
                lines=[]
                for e in shape.Edges():
                    if e.Length()<1e-6:continue
                    n=2 if e.geomType()=='LINE' else 100
                    lines.append([pt(p) for p in e.positions([i/(n-1) for i in range(n)])])
                data=dict(points=[pt(p) for p in vs],faces=ts,lines=lines,size=[X-x,Y-y,Z-z],volume=shape.Volume(),area=shape.Area(),count=len(shape.Solids()),ms=round((time.perf_counter()-start)*1000))
            pipe.send(data)
        except Exception as e:pipe.send(dict(error=str(e)[:350]))
lock=threading.Lock()
proc=None
def run(src,kind):
    global proc,conn
    with lock:
        if not proc or not proc.is_alive():
            if proc:
                conn.close()
                proc.join()
            conn,child=mp.Pipe()
            proc=mp.Process(target=worker,args=(child,),daemon=True)
            proc.start()
            child.close()
        try:
            conn.send((src,kind))
            if not conn.poll(40):
                proc.kill()
                proc.join()
                raise ValueError('建模超过 40 秒，已停止。请减少阵列数或曲线采样数。')
            return conn.recv()
        except (EOFError,OSError) as exc:
            if proc.is_alive():proc.kill()
            proc.join()
            raise ValueError('几何计算进程意外退出。请修改尺寸或重新运行，工作台会自动重启计算进程。') from exc

def ai(d):
    url=d['url'].strip().rstrip('/')
    u=urlsplit(url)
    if u.scheme!='https' and not (u.scheme=='http' and u.hostname in ('localhost','127.0.0.1')):raise ValueError('请使用 HTTPS 或本机接口')
    key=d.get('key','').strip() or (os.getenv('OPENAI_API_KEY','') if url=='https://api.openai.com/v1' else '')
    headers={'Content-Type':'application/json'}
    if key:headers['Authorization']='Bearer '+key
    rule=SCRIPT_RULE+'\nAllowed Workplane methods: '+' '.join(METHODS)
    body=dict(model=d['model'],messages=[dict(role='system',content=rule),dict(role='user',content='当前代码\n'+d['code']+'\n要求\n'+d['prompt'])])
    try:
        with urlopen(Request(url+'/chat/completions',json.dumps(body).encode(),headers),timeout=90) as r:
            s=json.load(r)['choices'][0]['message']['content'].strip()
    except HTTPError as e:raise ValueError(f'模型服务返回 {e.code}，请检查接口地址、密钥和模型名称')
    if '```' in s:s=s.split('```')[1].removeprefix('python').removeprefix('py').strip()
    return dict(code=s)

def public_index(source):
    index=source.decode('utf-8-sig')
    for filename,package_path in CDN_ASSETS.items():
        url='https://cdn.jsdelivr.net/npm/'+package_path
        digest=base64.b64encode(hashlib.sha384((ROOT/filename).read_bytes()).digest()).decode('ascii')
        integrity='sha384-'+digest
        if filename=='three.module.min.js':
            mapping=json.dumps({'imports':{'three':url},'integrity':{url:integrity}})
            index=index.replace('{"imports":{"three":"./three.module.min.js"}}',mapping)
        else:
            attribute='href' if filename.endswith('.css') else 'src'
            index=index.replace(f'{attribute}="{filename}"',f'{attribute}="{url}" integrity="{integrity}" crossorigin="anonymous"')
    return index.encode('utf-8')

class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        if PUBLIC_HOST:
            self.connection.settimeout(10)

    def request_origin(self):
        host=self.headers.get('Host','').lower()
        if PUBLIC_HOST and host==PUBLIC_HOST:
            return 'https://'+PUBLIC_HOST
        if not (PUBLIC_HOST or CLOUD) and host==HOST:
            return 'http://'+HOST
        return None

    def reply(self,data,typ='application/json',status=200):
        if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False).encode()
        compressed=False
        if PUBLIC_HOST and len(data)>1024:
            formats=[part.strip().lower() for part in self.headers.get('Accept-Encoding','').split(',')]
            if 'gzip' in formats:
                data=gzip.compress(data,compresslevel=4,mtime=0)
                compressed=True
        self.send_response(status)
        self.send_header('Content-Type',typ)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','public, max-age=120' if PUBLIC_HOST and self.command=='GET' and typ in ('text/javascript','text/css') else 'no-store')
        self.send_header('Vary','Accept-Encoding')
        if compressed:self.send_header('Content-Encoding','gzip')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Frame-Options','DENY')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path=='/healthz':return self.reply({'ok':True})
        if not self.request_origin():return self.send_error(403)
        if self.path=='/workspace-config':
            return self.reply({'trustedPython':TRUSTED_PYTHON,'publicPreview':bool(PUBLIC_HOST),'aiAvailable':not CLOUD})
        name=urlsplit(self.path).path[1:] or 'index.html'
        p=ROOT/name
        if p.resolve().parent!=ROOT or not p.is_file():return self.send_error(404)
        data=p.read_bytes()
        if PUBLIC_HOST and name=='index.html':data=public_index(data)
        self.reply(data,'text/javascript' if name.endswith('.js') else mimetypes.guess_type(name)[0] or 'text/plain')
    def do_POST(self):
        origin=self.request_origin()
        if not origin or self.headers.get('Origin')!=origin or self.headers.get_content_type()!='application/json':
            return self.send_error(403)
        if PUBLIC_HOST and self.path not in ('/local','/build','/stl','/step','/involute'):
            return self.send_error(404)
        if CLOUD and self.path=='/local':
            return self.reply({'error':'云端 AI 服务尚未配置，脚本建模可正常使用。'},status=503)
        slot=None
        if PUBLIC_HOST:
            slot=PUBLIC_AI_SLOT if self.path=='/local' else PUBLIC_BUILD_SLOTS
            if not slot.acquire(blocking=False):
                return self.reply({'error':'当前有其他建模任务，请稍后重试。'},status=429)
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<=100000:raise ValueError('请求大小超出限制')
            d=json.loads(self.rfile.read(n))
            if self.path=='/local':res=local_ai(d,SCRIPT_RULE)
            elif self.path=='/ai':res=ai(d)
            elif self.path in ('/build','/stl','/step','/involute'):res=run(d['code'],self.path[1:])
            elif TRUSTED_PYTHON and self.path in ('/python-build','/python-stl','/python-step'):res=run(d['code'],self.path[1:])
            else:return self.send_error(404)
            self.reply(res,'application/octet-stream' if isinstance(res,bytes) else 'application/json')
        except (BrokenPipeError,ConnectionResetError):
            pass
        except Exception as e:
            self.reply(dict(error=str(e)[:300] or '建模进程已退出，请重试'))
        finally:
            if slot is not None:slot.release()
if __name__=='__main__':
    bind='0.0.0.0' if CLOUD else '127.0.0.1'
    try:server=ThreadingHTTPServer((bind,PORT),Handler)
    except OSError:
        if '--open' in sys.argv:webbrowser.open('http://'+HOST)
        raise
    print('http://'+HOST,flush=True)
    if '--open' in sys.argv:webbrowser.open('http://'+HOST)
    server.serve_forever()

