"""Local design review, dimensional dependencies and assembly script generation."""
import ast
import json
import keyword
import math
import operator
import re
from textwrap import indent

PLAN_RULE="""Act as a mechanical design engineer. Respond in Chinese with one JSON object only. No code.
If a critical design choice changes the structure, ask one short question in {"question":"..."}.
Otherwise give a complete plan using this JSON schema (example values are illustrative):
{"title":"名称","summary":"工作原理和待核实事项",
"inputs":[{"id":"diameter","label":"轴径","value":16,"given":true},{"id":"gap","label":"直径间隙","value":0.3,"given":false}],
"derived":[{"id":"bore","label":"配合孔径","expr":"diameter + gap"}],
"parts":[{"name":"零件名称","shape":"几何特征与朝向，用变量表示尺寸","fit":"配合说明","params":["diameter"],"center":["0","0","0"],"size":["diameter","diameter","diameter"]}]}
All inputs are in mm. given=true only for explicit user dimensions. Propose sensible editable dimensions otherwise.
Use unique short lowercase ASCII identifiers. Derived expressions use earlier ids, numbers and + - * / parentheses only.
Use linked expressions for matching features, clearances, wall thickness and axial lengths. Never duplicate a shared input.
One entry per physical component (1 to 8), even if identical. Fuse features of a single piece into one part.
For every part list the exact ids required by its geometry in params. State the axis explicitly. center is the XYZ
bounding box center in world coordinates, size is the expected XYZ bounding box extents. Each is three expression strings.
Dimension the parts completely. For coaxial parts align centers on the common axis. Keep clearance for moving parts.
Retain existing choices and dimensions unless the user requests a change. Do not claim engineering certification."""

OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}

def expression(raw,values):
    text=str(raw).strip()
    if not 0<len(text)<=100:raise ValueError('公式长度不正确')
    try:tree=ast.parse(text,mode='eval')
    except SyntaxError:raise ValueError('公式格式不正确：'+text) from None
    def calc(node):
        if isinstance(node,ast.Name) and node.id in values:return values[node.id]
        if isinstance(node,ast.Constant) and type(node.value) in (float,int):return node.value
        if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.USub,ast.UAdd)):
            return (-1 if isinstance(node.op,ast.USub) else 1)*calc(node.operand)
        if isinstance(node,ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](calc(node.left),calc(node.right))
        raise ValueError('公式只能使用前面定义的参数和四则运算：'+text)
    try:value=calc(tree.body)
    except (OverflowError,ZeroDivisionError):raise ValueError('计算超出范围或除数为零：'+text) from None
    if not math.isfinite(value) or abs(value)>1000000:raise ValueError('计算结果超出范围：'+text)
    return value

def evaluate(plan):
    values={}
    if not 1<=len(plan['inputs'])<=32 or len(plan['derived'])>40 or not 1<=len(plan['parts'])<=8:
        raise ValueError('方案支持 1–8 个零件、1–32 个输入尺寸和最多 40 个联动尺寸。')
    for group in ('inputs','derived'):
        for param in plan[group]:
            name=param['id']
            if not re.fullmatch('[a-z][a-z0-9_]{0,35}',name) or keyword.iskeyword(name) or name in values or name in ('cq','math','result'):
                raise ValueError('参数名重复或无效：'+name)
            if group=='inputs':
                if type(param['value']) not in (float,int):raise ValueError('请填写数值：'+name)
                values[name]=expression(param['value'],{})
            else:values[name]=expression(param['expr'],values)
    dimensions=[]
    for part in plan['parts']:
        if not isinstance(part['shape'],str) or not isinstance(part['name'],str):raise ValueError('请给出零件名称和几何要求。')
        if not part['params'] or any(k not in values for k in part['params']):
            raise ValueError(part['name']+' 引用了未定义的尺寸。')
        if len(part['center'])!=3 or len(part['size'])!=3:raise ValueError('请提供 XYZ 三个方向的尺寸和位置。')
        size=[expression(x,values) for x in part['size']]
        if min(size)<=0:raise ValueError(part['name']+' 外形尺寸必须大于零。')
        dimensions.append(dict(size=size,center=[expression(x,values) for x in part['center']]))
    return dict(values=values,dimensions=dimensions)

def messages(d):
    if d['stage']=='plan':
        prompt=d['prompt'].strip()
        if not 0<len(prompt)<=1000:raise ValueError('请输入设计需求或修改要求。')
        return PLAN_RULE,json.dumps({'requirement':prompt,'history':d.get('history',[]),
                                    'currentPlan':d.get('plan')},ensure_ascii=False)
    plan=d['plan']
    info=evaluate(plan)
    i=d['index']
    part=plan['parts'][i]
    inputs={k:info['values'][k] for k in part['params']}
    rule="""Write executable CadQuery code for just ONE solid in a larger assembly. No markdown.
Start with import cadquery as cq. The given dimensions are Python variables already defined.
Use all these exact identifiers directly without assigning them or hardcoding their values.
Assign a single Workplane to result. Do not build other components. No Assembly, show_object, exports or constraints.
Placement is automatic; model in the specified orientation, without the assembly offset.
Use .circle(d/2) for diameter d, .circle(d/2).circle(bore/2).extrude(length) for a tube.
Allowed imports: cadquery and math. Use .faces(">Z").workplane().hole(d) for a through hole.
Prefer simple exact solids, with unions for attached features and cuts for holes."""
    return rule,json.dumps(dict(name=part['name'],shape=part['shape'],parameters=inputs,
                                expectedSize=info['dimensions'][i]['size'],repair=d.get('repair','')[:3500]),ensure_ascii=False)

def part_function(part,index,code):
    tree=ast.parse(code)
    names=set(part['params'])
    used={n.id for n in ast.walk(tree) if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Load)}
    for n in ast.walk(tree):
        if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store) and n.id in names:
            raise ValueError('零件脚本不能覆盖联动参数 '+n.id)
        if isinstance(n,ast.Name) and n.id in ('show','show_object','display'):
            raise ValueError('零件脚本请只输出 result')
        if isinstance(n,ast.Attribute) and n.attr=='Assembly':raise ValueError('请只生成当前零件')
    if names-used:raise ValueError('请在几何运算中使用参数：'+', '.join(sorted(names-used)))
    return (f'def make_{index}('+', '.join(part['params'])+'):\n'+indent(code.strip(),'    ')+
            '\n    assert result.solids().size() == 1, "每个零件只能包含一个实体"\n    return result.solids().val()')

def compose(plan,scripts):
    evaluate(plan)
    if not 1<=len(scripts)<=len(plan['parts']):raise ValueError('请核对零件数量。')
    lines=['import cadquery as cq','import math','']
    for p in plan['inputs']:lines.append(f"{p['id']} = {p['value']}")
    for p in plan['derived']:lines.append(f"{p['id']} = {ast.unparse(ast.parse(str(p['expr']).strip(),mode='eval'))}")
    lines.append('')
    for i,code in enumerate(scripts):
        part=plan['parts'][i]
        name='piece_'+str(i)
        lines.extend([part_function(part,i,code),name+' = make_'+str(i)+'('+', '.join(part['params'])+')'])
        lines.append(f'bb = {name}.BoundingBox()')
        shifts=[f"({ast.unparse(ast.parse(str(expr).strip(),mode='eval'))}) - (bb.{axis}min + bb.{axis}max)/2"
                for axis,expr in zip('xyz',part['center'])]
        lines.append(f"{name} = {name}.translate(("+', '.join(shifts)+'))\n')
    lines.append('result = cq.Assembly(name="engineer")')
    for i in range(len(scripts)):
        lines.append(f'result.add(piece_{i}, name="part_{i+1}")')
    return '\n'.join(lines)+'\n'
