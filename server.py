import ast, base64, gzip, hashlib, math, os, sys, json, time, threading, tempfile, multiprocessing as mp
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.request import Request,urlopen,build_opener,HTTPRedirectHandler
from urllib.parse import urlsplit
from urllib.error import HTTPError
import mimetypes, webbrowser, operator


ROOT=Path(__file__).resolve().parent/'static'
PORT=int(os.getenv('MECH_PORT') or os.getenv('PORT') or '8896')
HOST=f'127.0.0.1:{PORT}'
CLOUD=os.getenv('MECH_CLOUD')=='1'
from local_ai import local_ai, local_available, generation_messages, extract_script
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address, ip_network
PUBLIC_HOST=(os.getenv('MECH_PUBLIC_HOST') or os.getenv('RAILWAY_PUBLIC_DOMAIN') or
             os.getenv('RENDER_EXTERNAL_HOSTNAME') or '').strip().lower()
TRUSTED_PYTHON=not (PUBLIC_HOST or CLOUD) and '--trusted-python' in sys.argv
VAULT_ENABLED=sys.platform=='win32' and not (CLOUD or PUBLIC_HOST or TRUSTED_PYTHON)
if not (CLOUD or PUBLIC_HOST or TRUSTED_PYTHON):
    import engineer
if VAULT_ENABLED:
    import flash_vault

def flash_status():
    if not VAULT_ENABLED:return 'disabled'
    try:return 'saved' if flash_vault.read() else 'empty'
    except ValueError:return 'unavailable'

class NoCredentialRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None

PUBLIC_BUILD_SLOTS=threading.BoundedSemaphore(3)
PUBLIC_AI_SLOT=threading.BoundedSemaphore(1)
FLASH_KEY=os.environ.pop('DEEPSEEK_API_KEY','').strip() if CLOUD else ''
AI_CODES={hashlib.sha256(s.strip().encode()).digest() for s in
          os.environ.pop('AI_ACCESS_CODES','').split(',') if s.strip()} if CLOUD else set()
DAILY=int(os.getenv('AI_DAILY_LIMIT','10')) if CLOUD else 0
SITE_DAILY=int(os.getenv('AI_SITE_DAILY_LIMIT','50')) if CLOUD else 0
BEIJING=timezone(timedelta(hours=8))

class DailyQuota:
    def __init__(self):
        self.day=None
        self.counts={}
        self.total=0
        self.lock=threading.Lock()

    def reserve(self,identity):
        with self.lock:
            today=datetime.now(BEIJING).date()
            if self.day!=today:
                self.day=today
                self.counts.clear()
                self.total=0
            used=self.counts.get(identity,0)
            if used>=DAILY:raise ValueError('今日个人调用次数已用完，北京时间零点重置。')
            if self.total>=SITE_DAILY:raise ValueError('全站今日 AI 次数已用完，北京时间零点重置。')
            self.total+=1
            self.counts[identity]=used+1
            return DAILY-used-1

quota=DailyQuota()

def visitor(headers,code):
    if AI_CODES:
        digest=hashlib.sha256(code.strip().encode()).digest()
        if digest not in AI_CODES:raise ValueError('请检查个人邀请码。')
        return digest
    # Render appends the client address. Ignore any earlier client-supplied values.
    try:address=ip_address(headers.get('X-Forwarded-For','').split(',')[-1].strip())
    except ValueError:raise ValueError('无法确认访客地址，请联系管理员。') from None
    if address.version==6:
        address=address.ipv4_mapped or ip_network((address,64),strict=False).network_address
    return hashlib.sha256(address.packed).digest()
CDN_ASSETS={
    'three.module.min.js':'three@0.166.1/build/three.module.min.js',
    'codemirror.js':'codemirror@5.65.16/lib/codemirror.js',
    'codemirror.css':'codemirror@5.65.16/lib/codemirror.css',
    'python.js':'codemirror@5.65.16/mode/python/python.js',
    'lucide.min.js':'lucide@0.468.0/dist/umd/lucide.min.js',
}
METHODS="""box cylinder sphere wedge workplane transformed center move moveTo line lineTo hLine vLine hLineTo vLineTo threePointArc radiusArc sagittaArc spline polyline close rect circle ellipse polygon slot2D pushPoints polarArray rarray extrude revolve loft sweep twistExtrude cutThruAll cutBlind hole cboreHole cskHole faces edges vertices wires solids end fillet chamfer shell cut union intersect translate rotate mirror mirrorX mirrorY add split rotateAboutCenter offset2D toPending all val vals first size clean combine located text eachpoint each""".split()
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,
     ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod,ast.Pow:operator.pow}
MATH_NAMES=('pi','tau','e','sin','cos','tan','asin','acos','atan','atan2','sqrt','radians',
            'degrees','hypot','ceil','floor','exp','log','log10','fmod','pow','sinh','cosh',
            'tanh','asinh','acosh','atanh','copysign','trunc')
MATH={name:getattr(math,name) for name in MATH_NAMES if hasattr(math,name)}
BUILTIN_FUNCS={'min':min,'max':max,'round':round,'abs':abs,'int':int,'float':float,'bool':bool,
                'len':len,'sum':sum,'range':range,'tuple':tuple,'list':list,'str':str,'set':set,
                'dict':dict,'sorted':sorted,'any':any,'all':all,'reversed':reversed,
                'enumerate':enumerate,'zip':zip,'print':print,'isinstance':isinstance}
CQ_ATTRS=frozenset(('Workplane','Plane','Vector','Location','Solid','Assembly','Compound','Color','Shape'))
if CLOUD:
    CQ_ATTRS=frozenset(('Workplane',))
    METHODS=set(METHODS)-{'each','eachpoint','text'}
COMPARISONS={ast.Lt:operator.lt, ast.LtE:operator.le, ast.Gt:operator.gt,
             ast.GtE:operator.ge, ast.Eq:operator.eq, ast.NotEq:operator.ne}
SCRIPT_RULE="""Return only CadQuery Python code, with import cadquery as cq and final model assigned to result.
For a single piece (including stepped or ribbed parts), fuse overlapping features using .union() and remove material using .cut().
For an assembly of separate components, create each part independently, position with .translate((x,y,z)) or .rotate(), then use
result = cq.Assembly(name="assembly")
result.add(part, name="part_1")
Add every component once with a unique name. Keep bores and shafts aligned with clearance. Do not fuse moving parts.
Use explicit positions, not constraints. Do not call show_object on intermediate parts.
Use named dimensions in mm. Supported: simple assignments, lists, tuples, indexing, slicing, + - * / // % **,
for i in range(...) loops, while loops, list comprehensions, def functions, lambdas, import math,
math.pi, math.sin/cos/tan/asin/acos/atan/atan2/sqrt/radians/degrees/ceil/floor/exp/log.
Use cq.Workplane("XY") chains. No classes, try/except, with, open or other imports.
For a closed XY outline use cq.Workplane("XY").polyline(points).close().extrude(thickness).
Use .faces(">Z").workplane().hole(diameter) for a center hole.
When editing a model, preserve dimensions and features that the request does not change."""

def friendly(msg):
    msg=str(msg)
    if not msg.strip():
        return '几何计算失败且内核未给出原因，请检查该语句中的尺寸是否为零、负数或超出实体范围'
    low=msg.lower()
    hints=[]
    if 'brep_api' in low or 'not done' in low or 'command not done' in low:
        hints.append('几何内核拒绝该特征，常见原因是孔径/圆角/倒角超过实体尺寸、壁厚不足或特征相交，请对照参数逐项检查')
    elif 'cut' in low and 'failed' in low:
        hints.append('切除失败，请检查刀具尺寸是否超出实体、孔位是否重叠')
    elif 'null' in low or 'no wire' in low:
        hints.append('轮廓为空或未闭合，请检查草图点与 close()')
    if hints:return f'{msg} · 提示：{hints[0]}'
    return msg

def describe(exc):
    msg=str(exc)
    if not msg.strip():
        name=type(exc).__name__
        if name=='Standard_DomainError':
            msg='参数超出允许范围，例如尺寸为零或负数、长度或角度不合法'
        else:
            msg=f'几何内核异常 {name}，请检查该语句的尺寸输入'
    return friendly(msg)

def model(cq,src,check_involute=False,with_assembly=False):
    displayed=[]
    last_model=None
    cq_aliases={'cq','cadquery'}
    class Scope:
        __slots__=('parent','data')
        def __init__(self,parent=None,data=None):
            self.parent=parent;self.data=data or {}
        def lookup(self,name):
            node=self
            while node is not None:
                if name in node.data:return node.data[name]
                node=node.parent
            raise KeyError(name)
        def defined(self,name):
            node=self
            while node is not None:
                if name in node.data:return True
                node=node.parent
            return False
        def assign(self,name,value):
            self.data[name]=value
    class ReturnFlow(Exception):
        def __init__(self,value):self.value=value
    class BreakFlow(Exception):pass
    class ContinueFlow(Exception):pass

    budget=120000
    def tick():
        nonlocal budget
        budget-=1
        if budget<0:raise ValueError('脚本计算量超出限制，请减少循环或采样数量')

    def truthy(value):
        return bool(value)

    def unpack_target(target,value,scope):
        if isinstance(target,ast.Name):
            scope.assign(target.id,value)
        elif isinstance(target,(ast.Tuple,ast.List)):
            items=list(value)
            if len(items)!=len(target.elts):raise ValueError('解包数量不一致')
            for sub,val in zip(target.elts,items):unpack_target(sub,val,scope)
        elif isinstance(target,ast.Subscript):
            seq=eval_expr(target.value,scope)
            seq[eval_slice(target.slice,scope)]=value
        elif isinstance(target,ast.Attribute):
            obj=eval_attr(target,scope)
            setattr(obj,target.attr,value)
        else:raise ValueError('不支持的赋值目标')

    def eval_slice(node,scope):
        if isinstance(node,ast.Slice):
            lower=None if node.lower is None else eval_expr(node.lower,scope)
            upper=None if node.upper is None else eval_expr(node.upper,scope)
            step=None if node.step is None else eval_expr(node.step,scope)
            return slice(lower,upper,step)
        if isinstance(node,ast.Tuple):
            return tuple(eval_slice(n,scope) for n in node.elts)
        return eval_expr(node,scope)

    def call_args(node,scope):
        args=[]
        for a in node.args:
            if isinstance(a,ast.Starred):args.extend(eval_expr(a.value,scope))
            else:args.append(eval_expr(a,scope))
        kwargs={}
        for k in node.keywords:
            if k.arg is None:kwargs.update(eval_expr(k.value,scope))
            else:kwargs[k.arg]=eval_expr(k.value,scope)
        return args,kwargs

    class RestrictedFunction:
        def __init__(self,node,closure):
            self.node=node;self.closure=closure
            spec=node.args
            self.names=[a.arg for a in spec.args]
            self.vararg=spec.vararg.arg if spec.vararg else None
            self.kwarg=spec.kwarg.arg if spec.kwarg else None
            offset=len(self.names)-len(spec.defaults)
            self.defaults=[]
            for i,d in enumerate(spec.defaults):
                self.defaults.append((offset+i,eval_expr(d,closure)))
            self.is_lambda=isinstance(node,ast.Lambda)
        def __call__(self,*fargs,**fkwargs):
            local=Scope(self.closure)
            fkwargs=dict(fkwargs)
            for i,name in enumerate(self.names):
                if i<len(fargs):
                    local.assign(name,fargs[i])
                elif name in fkwargs:
                    local.assign(name,fkwargs.pop(name))
                else:
                    found=None
                    for idx,val in self.defaults:
                        if idx==i:found=val
                    if found is None:raise TypeError(f'调用缺少参数 {name}')
                    local.assign(name,found)
            if len(fargs)>len(self.names):
                if not self.vararg:raise TypeError('位置参数过多')
                local.assign(self.vararg,tuple(fargs[len(self.names):]))
            if fkwargs:
                if not self.kwarg:raise TypeError('未知关键字参数 '+next(iter(fkwargs)))
                local.assign(self.kwarg,fkwargs)
            try:
                if self.is_lambda:return eval_expr(self.node.body,local)
                exec_body(self.node.body,local)
            except ReturnFlow as flow:return flow.value
            return None

    def eval_attr(node,scope):
        owner=node.value
        if isinstance(owner,ast.Name) and owner.id in cq_aliases:
            if node.attr not in CQ_ATTRS:raise ValueError('cadquery 未开放的属性 '+node.attr)
            return getattr(cq,node.attr)
        if isinstance(owner,ast.Name) and owner.id=='math':
            if node.attr not in MATH:raise ValueError('不支持的 math.'+node.attr)
            return MATH[node.attr]
        value=eval_expr(owner,scope)
        if isinstance(value,cq.BoundBox) and node.attr in ('xmin','xmax','ymin','ymax','zmin','zmax','xlen','ylen','zlen'):
            return getattr(value,node.attr)
        return value

    def eval_comprehension(node,scope):
        work=Scope(scope)
        results=[]
        def run_gens(idx):
            gen=node.generators[idx]
            iterable=eval_expr(gen.iter,work)
            for value in iterable:
                unpack_target(gen.target,value,work)
                if all(truthy(eval_expr(cond,work)) for cond in gen.ifs):
                    if idx+1<len(node.generators):run_gens(idx+1)
                    else:
                        if isinstance(node,ast.DictComp):
                            results.append((eval_expr(node.key,work),eval_expr(node.value,work)))
                        else:results.append(eval_expr(node.elt,work))
        run_gens(0)
        if isinstance(node,ast.ListComp):return results
        if isinstance(node,ast.SetComp):return set(results)
        if isinstance(node,ast.DictComp):return dict(results)
        return iter(results)

    def eval_expr(x,scope):
        if isinstance(x,ast.Constant):
            if isinstance(x.value,(int,float,str,bool,type(None))):return x.value
            raise ValueError('不支持的字面量')
        if isinstance(x,ast.Name):
            try:return scope.lookup(x.id)
            except KeyError:raise ValueError('变量未定义：'+x.id)
        if isinstance(x,(ast.Tuple,ast.List)):
            vals=[]
            for elt in x.elts:
                if isinstance(elt,ast.Starred):vals.extend(eval_expr(elt.value,scope))
                else:vals.append(eval_expr(elt,scope))
            return tuple(vals) if isinstance(x,ast.Tuple) else vals
        if isinstance(x,ast.Dict):
            out={}
            for k,v in zip(x.keys,x.values):
                if k is None:out.update(eval_expr(v,scope))
                else:out[eval_expr(k,scope)]=eval_expr(v,scope)
            return out
        if isinstance(x,ast.Set):return {eval_expr(i,scope) for i in x.elts}
        if isinstance(x,ast.Lambda):return RestrictedFunction(x,scope)
        if isinstance(x,(ast.ListComp,ast.SetComp,ast.DictComp,ast.GeneratorExp)):
            return eval_comprehension(x,scope)
        if isinstance(x,ast.Attribute):return eval_attr(x,scope)
        if isinstance(x,ast.UnaryOp):
            value=eval_expr(x.operand,scope)
            if isinstance(x.op,ast.USub):return -value
            if isinstance(x.op,ast.UAdd):return +value
            if isinstance(x.op,ast.Not):return not truthy(value)
            if isinstance(x.op,ast.Invert):
                if isinstance(value,int):return ~value
                raise ValueError('按位取反只支持整数')
            raise ValueError('不支持的运算')
        if isinstance(x,ast.BoolOp):
            result=None
            for node in x.values:
                result=eval_expr(node,scope)
                if isinstance(x.op,ast.And) and not truthy(result):return result
                if isinstance(x.op,ast.Or) and truthy(result):return result
            return result
        if isinstance(x,ast.BinOp) and type(x.op) in OPS:
            a=eval_expr(x.left,scope);b=eval_expr(x.right,scope)
            if isinstance(x.op,ast.Pow):
                if isinstance(a,(int,float)) and isinstance(b,(int,float)):
                    if abs(b)>12:raise ValueError('指数超出限制')
                    v=a**b
                else:raise ValueError('乘方只支持数值')
            elif isinstance(x.op,(ast.Mult,ast.FloorDiv,ast.Mod)) and isinstance(a,(list,tuple,str)) and isinstance(b,int) and isinstance(x.op,ast.Mult):
                if len(a)*max(b,0)>200000:raise ValueError('序列重复后过长')
                v=a*b
            elif isinstance(x.op,ast.Add) and isinstance(a,(list,tuple,str)) and isinstance(b,type(a)):
                if len(a)+len(b)>200000:raise ValueError('序列拼接后过长')
                v=a+b
            elif isinstance(a,(int,float)) and isinstance(b,(int,float)):
                if isinstance(x.op,(ast.Mod,ast.FloorDiv)) and b==0:raise ValueError('除数不能为零')
                v=OPS[type(x.op)](a,b)
            else:raise ValueError('该运算要求两侧都是数值，或同类型序列的拼接')
            if isinstance(v,(int,float)) and not math.isfinite(v):raise ValueError('计算结果不是有限数值')
            if isinstance(v,(int,float)) and abs(v)>=1e9:raise ValueError('数值超出限制')
            return v
        if isinstance(x,ast.Compare):
            left=eval_expr(x.left,scope)
            for op,right_node in zip(x.ops,x.comparators):
                right=eval_expr(right_node,scope)
                if type(op) in (ast.In,ast.NotIn):
                    test=left in right
                    if type(op) is ast.NotIn:test=not test
                elif type(op) in (ast.Is,ast.IsNot):
                    test=left is right
                    if type(op) is ast.IsNot:test=not test
                else:
                    if not isinstance(left,(int,float)) or not isinstance(right,(int,float)):
                        raise ValueError('比较运算只支持数值')
                    test=COMPARISONS[type(op)](left,right)
                if not test:return False
                left=right
            return True
        if isinstance(x,ast.IfExp):
            return eval_expr(x.body if truthy(eval_expr(x.test,scope)) else x.orelse,scope)
        if isinstance(x,ast.Subscript):
            seq=eval_expr(x.value,scope)
            return seq[eval_slice(x.slice,scope)]
        if isinstance(x,ast.Call):
            args,kwargs=call_args(x,scope)
            if isinstance(x.func,ast.Name):
                name=x.func.id
                if name in ('show_object','show'):
                    displayed.append(args[0]);return args[0]
                if name in BUILTIN_FUNCS:
                    return BUILTIN_FUNCS[name](*args,**kwargs)
                try:fn=scope.lookup(name)
                except KeyError:raise ValueError('未知函数：'+name)
                if CLOUD and not isinstance(fn,RestrictedFunction):
                    raise ValueError('云端仅支持脚本内定义的函数')
                return fn(*args,**kwargs)
            if isinstance(x.func,ast.Attribute):
                attr=x.func.attr
                owner=x.func.value
                if isinstance(owner,ast.Name) and owner.id in cq_aliases:
                    if attr not in CQ_ATTRS:raise ValueError('cadquery 未开放的属性 '+attr)
                    return getattr(cq,attr)(*args,**kwargs)
                if isinstance(owner,ast.Name) and owner.id=='math':
                    if attr not in MATH:raise ValueError('不支持的 math.'+attr)
                    return MATH[attr](*args,**kwargs)
                obj=eval_expr(owner,scope)
                if isinstance(obj,cq.Workplane):
                    if attr not in METHODS:raise ValueError('不支持的 Workplane 方法 '+attr)
                    fn=getattr(obj,attr)
                elif isinstance(obj,list) and attr=='append' and len(obj)<20000:
                    fn=obj.append
                else:
                    if CLOUD:raise ValueError('云端不支持此对象方法')
                    fn=getattr(obj,attr)
                if attr in ('polarArray','rarray'):
                    counts=[args[3] if len(args)>3 else kwargs.get('count')] if attr=='polarArray' else [
                        args[index] if len(args)>index else kwargs.get(key)
                        for index,key in ((2,'xCount'),(3,'yCount'))]
                    if any(type(n) is not int or n<=0 for n in counts) or math.prod(counts)>500:
                        raise ValueError('阵列数量必须是正整数，最多 500 个')
                return fn(*args,**kwargs)
            raise ValueError('不支持的调用形式')
        raise ValueError('请使用数值、变量、运算表达式和 CadQuery 链式调用')

    def aug_apply(st,scope):
        op=type(st.op)
        if op not in OPS:raise ValueError('不支持的增量赋值')
        if isinstance(st.target,ast.Name):
            try:left=scope.lookup(st.target.id)
            except KeyError:raise ValueError('变量未定义：'+st.target.id)
            right=eval_expr(st.value,scope)
            scope.assign(st.target.id,OPS[op](left,right))
        elif isinstance(st.target,ast.Subscript):
            seq=eval_expr(st.target.value,scope);key=eval_slice(st.target.slice,scope)
            seq[key]=OPS[op](seq[key],eval_expr(st.value,scope))
        elif isinstance(st.target,ast.Attribute):
            obj=eval_attr(st.target,scope)
            setattr(obj,st.target.attr,OPS[op](getattr(obj,st.target.attr),eval_expr(st.value,scope)))
        else:raise ValueError('不支持的增量赋值目标')

    def exec_body(body,scope):
        nonlocal last_model
        for st in body:
            tick()
            try:
                if isinstance(st,ast.Import):
                    for item in st.names:
                        if item.name not in ('cadquery','math'):
                            raise ValueError('仅允许 import cadquery 或 import math')
                        if item.name=='cadquery':cq_aliases.add(item.asname or item.name)
                    continue
                if isinstance(st,ast.ImportFrom):
                    names=[i.name for i in st.names]
                    if st.module=='math' and all(n in MATH for n in names):
                        for n in names:scope.assign(n,MATH[n])
                    elif st.module=='cadquery' and all(n in CQ_ATTRS for n in names):
                        for n in names:scope.assign(n,getattr(cq,n))
                    elif st.module=='cadquery.vis' and all(n in ('show','show_object') for n in names):
                        for n in names:scope.assign(n,lambda *a,**k:(displayed.append(a[0]),a[0])[-1])
                    else:raise ValueError('from 导入仅支持 math 函数、cadquery 基础类或 cadquery.vis 的 show')
                    continue
                if isinstance(st,ast.FunctionDef):
                    scope.assign(st.name,RestrictedFunction(st,scope));continue
                if isinstance(st,(ast.AsyncFunctionDef,ast.ClassDef,ast.Try,ast.With,ast.AsyncWith,
                                  ast.Raise,ast.Global,ast.Nonlocal,ast.Delete)):
                    raise ValueError('该语句需要完整 Python 模式，请用 Start-Trusted.cmd 打开可信脚本')
                if isinstance(st,ast.Pass):continue
                if isinstance(st,ast.If):
                    branch=st.body if truthy(eval_expr(st.test,scope)) else st.orelse
                    exec_body(branch,scope);continue
                if isinstance(st,ast.For):
                    iterable=eval_expr(st.iter,scope)
                    if isinstance(iterable,range) and len(iterable)>5000:raise ValueError('循环次数过多')
                    broke=False
                    for value in iterable:
                        unpack_target(st.target,value,scope)
                        try:exec_body(st.body,scope)
                        except BreakFlow:broke=True;break
                        except ContinueFlow:continue
                    if not broke and st.orelse:exec_body(st.orelse,scope)
                    continue
                if isinstance(st,ast.While):
                    broke=False
                    while truthy(eval_expr(st.test,scope)):
                        tick()
                        try:exec_body(st.body,scope)
                        except BreakFlow:broke=True;break
                        except ContinueFlow:continue
                    if not broke and st.orelse:exec_body(st.orelse,scope)
                    continue
                if isinstance(st,ast.Break):raise BreakFlow()
                if isinstance(st,ast.Continue):raise ContinueFlow()
                if isinstance(st,ast.Return):raise ReturnFlow(None if st.value is None else eval_expr(st.value,scope))
                if isinstance(st,ast.Assert):
                    if not truthy(eval_expr(st.test,scope)):
                        raise ValueError(eval_expr(st.msg,scope) if st.msg else '尺寸条件不满足')
                    continue
                if isinstance(st,ast.Expr):
                    value=eval_expr(st.value,scope)
                elif isinstance(st,ast.Assign):
                    value=eval_expr(st.value,scope)
                    for target in st.targets:unpack_target(target,value,scope)
                elif isinstance(st,ast.AnnAssign):
                    if st.value is None:continue
                    unpack_target(st.target,eval_expr(st.value,scope),scope)
                elif isinstance(st,ast.AugAssign):
                    aug_apply(st,scope);continue
                else:raise ValueError('此语句需要完整 Python 模式，请用 Start-Trusted.cmd 打开可信脚本')
                if isinstance(value,cq.Workplane):last_model=value
            except (BreakFlow,ContinueFlow,ReturnFlow):
                raise
            except Exception as e:
                raise ValueError(f'第 {st.lineno} 行 · {describe(e)[:260]}') from e

    try:tree=ast.parse(src)
    except SyntaxError as exc:
        raise ValueError(f'第 {exc.lineno} 行 · 语法错误，检查括号、缩进与标点（{exc.msg}）') from exc
    if CLOUD:
        for node in ast.walk(tree):
            if isinstance(node,ast.Attribute) and (node.attr.startswith('_') or not isinstance(node.ctx,ast.Load)):
                raise ValueError('云端禁止访问内部属性或修改对象属性')
            if isinstance(node,ast.AugAssign) and not isinstance(node.target,ast.Name):
                raise ValueError('云端仅支持变量增量赋值')
    root=Scope()
    try:exec_body(tree.body,root)
    except ReturnFlow:raise ValueError('return 必须在函数内')
    except (BreakFlow,ContinueFlow):raise ValueError('break/continue 必须在循环内')
    if displayed:
        candidates=displayed
    elif root.defined('result'):
        candidates=[root.lookup('result')]
    else:
        candidates=[last_model]
    try:shape=collect_solids(cq,candidates)
    except Exception as e:raise ValueError(friendly(str(e))) from e
    if check_involute:
        teeth=root.lookup('teeth') if root.defined('teeth') else None
        module=root.lookup('module') if root.defined('module') else None
        pressure=root.lookup('pressure') if root.defined('pressure') else None
        if type(teeth) is not int or teeth<3 or not all(isinstance(x,(int,float)) and x>0 for x in (module,pressure)):
            raise ValueError('齿形校验需要脚本定义 teeth、module 和 pressure 三个数值变量')
        helix=root.lookup('helix') if root.defined('helix') else 0
        width=root.lookup('thickness')
        beta=math.radians(helix)
        pitch_radius=module*teeth/(2*math.cos(beta))
        alpha=math.atan(math.tan(math.radians(pressure))/math.cos(beta))
        base_radius=pitch_radius*math.cos(alpha)
        tip_radius=pitch_radius+module
        tooth_pitch=math.tau/teeth
        base_angle=tooth_pitch/4+math.tan(alpha)-alpha
        tolerance=module*1e-4
        tips=set()
        flanks=set()
        for vertex in shape.Vertices():
            x,y,z=vertex.toTuple()
            if min(abs(z),abs(z-width))>tolerance:continue
            radius=math.hypot(x,y)
            angle=math.atan2(y,x)-z*math.tan(beta)/pitch_radius
            index=round(angle/tooth_pitch)%teeth
            offset=math.remainder(angle,tooth_pitch)
            side=z>width/2
            if abs(radius-tip_radius)<tolerance:
                tips.add((index,side))
            if base_radius-tolerance<=radius<=tip_radius+tolerance:
                t=math.sqrt(max(0,(radius/base_radius)**2-1))
                if abs(abs(offset)-(base_angle-t+math.atan(t)))<1e-4:
                    flanks.add((index,side,offset>0))
        if len(tips)!=2*teeth or len(flanks)!=4*teeth:
            raise ValueError(f'齿形校验失败，请检查两端齿位、螺旋方向和渐开线。检测到 {len(tips)} 个端面齿位，预期 {2*teeth}。')
    if with_assembly:
        assembly=candidates[0] if len(candidates)==1 and isinstance(candidates[0],cq.Assembly) else None
        return shape,assembly
    return shape

def collect_solids(cq, objects):
    solids=[]
    for obj in objects:
        if obj is None:continue
        if isinstance(obj,(list,tuple,dict)):
            members=obj.values() if isinstance(obj,dict) else obj
            solids.extend(collect_solids(cq,members).Solids())
        elif isinstance(obj,cq.Workplane):
            solids.extend(obj.solids().vals())
        elif isinstance(obj,cq.Shape):
            solids.extend(obj.Solids())
        elif isinstance(obj,cq.Assembly):
            solids.extend(obj.toCompound().Solids())
    if not solids:
        raise ValueError('没有输出实体：模型可能被过大的孔或切除完全移除。请检查孔径/切除尺寸，或用 show_object(模型)、result 输出结果。')
    shape=cq.Compound.makeCompound(solids)
    if not shape.isValid():
        raise ValueError('实体无效，常见原因是特征仅点接触、壁厚不足或尺寸为零，请检查特征尺寸')
    return shape

def build_cqgi(cq,src):
    from cadquery import cqgi

    tree=ast.parse(src)
    has_output=any(
        isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id in ('show_object','show')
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
    prev=shape=assembly=None
    while True:
        src,kind=pipe.recv()
        try:
            start=time.perf_counter()
            use_cqgi=kind.startswith('python-')
            kind=kind.removeprefix('python-')
            if (src,use_cqgi)!=prev or kind=='involute':
                if use_cqgi:
                    shape,assembly=build_cqgi(cq,src),None
                else:
                    shape,assembly=model(cq,src,check_involute=kind=='involute',with_assembly=True)
                prev=(src,use_cqgi)
            if kind in ('step','stl'):
                with tempfile.TemporaryDirectory() as tmp:
                    p=Path(tmp)/('part.'+kind)
                    if kind=='step' and assembly is not None:
                        assembly.export(str(p))
                    else:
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
                if assembly is not None and assembly.name=='pair' and len(assembly.children)==2:
                    solids=shape.Solids()
                    if len(solids)==2:
                        data['overlap']=solids[0].intersect(solids[1]).Volume()
                if assembly is not None and assembly.name=='engineer' and 1<=len(assembly.children)<=8:
                    solids=shape.Solids()
                    if len(solids)!=len(assembly.children):raise ValueError('请检查重复的装配零件。')
                    data['conflicts']=[]
                    data['extents']=[]
                    for i,solid in enumerate(solids):
                        bounds=Bnd_Box()
                        BRepBndLib.AddOptimal_s(solid.wrapped,bounds,False,False)
                        a,b,c,A,B,C=bounds.Get()
                        data['extents'].append([A-a,B-b,C-c])
                        for j,other in enumerate(solids[:i]):
                            volume=solid.intersect(other).Volume()
                            if volume>1e-6:data['conflicts'].append([j,i,round(volume,5)])
            pipe.send(data)
        except Exception as e:pipe.send(dict(error=describe(e)[:350]))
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

def ai(d,messages=None,*,design=False):
    if design:
        d={**d,'url':'https://api.deepseek.com','model':'deepseek-flash'}
    url=d['url'].strip().rstrip('/')
    u=urlsplit(url)
    if u.scheme!='https' and not (u.scheme=='http' and u.hostname in ('localhost','127.0.0.1')):raise ValueError('请使用 HTTPS 或本机接口')
    key=d.get('key','').strip() or (os.getenv('OPENAI_API_KEY','') if url=='https://api.openai.com/v1' else '')
    use_saved=d.get('savedFlash') is True
    if use_saved:
        if not VAULT_ENABLED or url!='https://api.deepseek.com' or d['model']!='deepseek-flash':
            raise ValueError('已保存的密钥仅供本机 DeepSeek Flash 使用。')
        key=flash_vault.read()
        if not key:raise ValueError('本机密钥已删除，请重新配置 DeepSeek Flash。')
    headers={'Content-Type':'application/json'}
    if key:headers['Authorization']='Bearer '+key
    if design and not key:raise ValueError('请在模型设置中填写 DeepSeek API Key。')
    rule,prompt=engineer.messages(d) if design else (messages or generation_messages(d,SCRIPT_RULE))
    body=dict(model=d['model'],messages=[dict(role='system',content=rule),dict(role='user',content=prompt)])
    if design and d['stage']=='plan':body['response_format']={'type':'json_object'}
    if url=='https://api.deepseek.com' and d['model'] in ('deepseek-flash','deepseek-v4-pro'):
        pro=d['model']=='deepseek-v4-pro'
        body['thinking']={'type':'enabled' if pro else 'disabled'}
        body['max_tokens']=8192 if pro else 4096
    try:
        send=build_opener(NoCredentialRedirect).open if use_saved else urlopen
        with send(Request(url+'/chat/completions',json.dumps(body).encode(),headers),timeout=155) as r:
            response=json.load(r)
    except HTTPError as e:
        reason={401:'密钥无效，请检查 API Key',402:'服务余额不足',429:'请求频率或额度受限'}.get(e.code,'请检查接口地址和模型名称')
        raise ValueError(f'模型服务返回 {e.code}，{reason}') from e
    choice=response['choices'][0]
    if choice.get('finish_reason')=='length':
        raise ValueError('本次输出达到长度上限，脚本可能不完整，请拆分任务。')
    content=choice['message'].get('content') or ''
    if design and d['stage']=='plan':
        try:
            plan=json.loads(content)
            if plan.get('question'):return {'question':str(plan['question'])[:600]}
            return {'plan':plan,**engineer.evaluate(plan)}
        except (ValueError,KeyError,TypeError,AttributeError) as e:
            raise ValueError('方案格式或尺寸有误，请补充要求后重新生成。'+str(e)[:120]) from None
    script=extract_script(content)
    result={'code':script,'source':d['model']}
    usage=response.get('usage') or {}
    if 'prompt_tokens' in usage and 'completion_tokens' in usage:
        result['usage']={'input':usage['prompt_tokens'],'output':usage['completion_tokens']}
    return result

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
    def flash(self,d):
        if not FLASH_KEY:return self.reply({'error':'管理员尚未启用 AI 建模。'},status=503)
        try:
            if not isinstance(d,dict) or any(not isinstance(d.get(k,''),str) for k in ('prompt','code','accessCode')):
                raise ValueError('请输入建模要求。')
            # Only accept CAD input. Never forward provider settings from the browser.
            messages=generation_messages(dict(prompt=d.get('prompt',''),edit=d.get('edit') is True,
                                               code=d.get('code','')),SCRIPT_RULE)
            identity=visitor(self.headers,d.get('accessCode',''))
        except ValueError as exc:
            return self.reply({'error':str(exc)},status=400)
        if not PUBLIC_AI_SLOT.acquire(blocking=False):
            return self.reply({'error':'AI 正在处理其他请求，请稍后再试。'},status=429)
        try:
            try:remaining=quota.reserve(identity)
            except ValueError as exc:return self.reply({'error':str(exc)},status=429)
            try:
                result=ai(dict(url='https://api.deepseek.com',model='deepseek-flash',key=FLASH_KEY),messages)
            except Exception as exc:
                status=exc.__cause__.code if isinstance(exc.__cause__,HTTPError) else None
                result={'error':{401:'请管理员检查 DeepSeek 密钥',402:'DeepSeek 余额不足',
                                 429:'DeepSeek 暂时限流'}.get(status,'生成失败，请稍后重试')+f'。今日个人剩余 {remaining} 次。'}
            return self.reply(dict(result,remaining=remaining))
        finally:
            PUBLIC_AI_SLOT.release()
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
            return self.reply({'trustedPython':TRUSTED_PYTHON,'publicPreview':bool(PUBLIC_HOST),
                               'aiAvailable':bool(FLASH_KEY) if CLOUD else not PUBLIC_HOST,
                               'cloudFlash':CLOUD,'dailyLimit':DAILY,'needsCode':bool(AI_CODES),'flashVault':flash_status(),
                               'localModel':not (CLOUD or PUBLIC_HOST) and local_available()})
        name=urlsplit(self.path).path[1:] or 'index.html'
        p=ROOT/name
        if p.resolve().parent!=ROOT or not p.is_file():return self.send_error(404)
        data=p.read_bytes()
        if PUBLIC_HOST and not CLOUD and name=='index.html':data=public_index(data)
        self.reply(data,'text/javascript' if name.endswith('.js') else mimetypes.guess_type(name)[0] or 'text/plain')
    def do_POST(self):
        origin=self.request_origin()
        if not origin or self.headers.get('Origin')!=origin or self.headers.get_content_type()!='application/json':
            return self.send_error(403)
        if CLOUD and self.path=='/flash':
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=32000:raise ValueError()
                data=json.loads(self.rfile.read(n))
            except ValueError:return self.reply({'error':'请求格式错误或过长'},status=400)
            return self.flash(data)
        if (PUBLIC_HOST or CLOUD) and self.path not in ('/local','/build','/stl','/step','/involute'):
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
            if self.path=='/flash-key' and VAULT_ENABLED:
                if d.get('action')=='save':
                    flash_vault.save(d.get('key',''))
                elif d.get('action')=='delete':
                    flash_vault.delete()
                else:raise ValueError('仅支持保存或删除密钥。')
                return self.reply({'flashVault':flash_status()})
            if self.path in ('/design','/evaluate','/compose') and not (CLOUD or PUBLIC_HOST or TRUSTED_PYTHON):
                if self.path=='/evaluate':res=engineer.evaluate(d['plan'])
                elif self.path=='/compose':res={'code':engineer.compose(d['plan'],d['scripts'])}
                elif d.get('stage') in ('plan','part'):res=ai(d,design=True)
                else:raise ValueError('请先生成设计方案。')
            elif self.path=='/local':res=local_ai(d,SCRIPT_RULE)
            elif self.path=='/ai':res=ai(d)
            elif self.path in ('/build','/stl','/step','/involute'):res=run(d['code'],self.path[1:])
            elif TRUSTED_PYTHON and self.path in ('/python-build','/python-stl','/python-step'):res=run(d['code'],self.path[1:])
            else:return self.send_error(404)
            self.reply(res,'application/octet-stream' if isinstance(res,bytes) else 'application/json')
        except (BrokenPipeError,ConnectionResetError):
            pass
        except Exception as e:
            self.reply(dict(error=friendly(str(e))[:300] or '建模进程已退出，请重试'))
        finally:
            if slot is not None:slot.release()
if __name__=='__main__':
    if CLOUD:mp.set_start_method('spawn')
    bind='0.0.0.0' if CLOUD else '127.0.0.1'
    try:server=ThreadingHTTPServer((bind,PORT),Handler)
    except OSError:
        if '--open' in sys.argv:webbrowser.open('http://'+HOST)
        raise
    print('http://'+HOST,flush=True)
    if '--open' in sys.argv:webbrowser.open('http://'+HOST)
    server.serve_forever()

