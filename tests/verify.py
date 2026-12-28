"""后端级验证：默认解释器兼容性、尺寸/孔数核对、错误行号、超时与重启路径。
用法：python tests/verify.py
不依赖浏览器，可在本机直接运行。
"""
import math, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import cadquery as cq
import server

def main():
 passed=0;failed=0
 def check(name,fn):
    nonlocal passed,failed
    try:
        fn();passed+=1;print('  OK · '+name)
    except Exception as e:
        failed+=1;print('FAIL · '+name+' -> '+str(e))
 def expect_error(name,src,words):
    def run():
        try:server.model(cq,src)
        except ValueError as e:
            msg=str(e)
            for w in words:
                assert w in msg,f'消息缺少“{w}”：{msg}'
            return
        raise AssertionError('应当报错但构建成功')
    check(name,run)

 print('== 1. 尺寸与实体核对 ==')
 def t_box():
    s=server.model(cq,"result = cq.Workplane('XY').box(42, 27, 8)")
    bb=s.BoundingBox()
    assert abs(bb.xlen-42)<1e-6 and abs(bb.ylen-27)<1e-6 and abs(bb.zlen-8)<1e-6
 check('长方体包围盒 42×27×8',t_box)
 def t_cyl():
    s=server.model(cq,"result = cq.Workplane('XY').circle(25).extrude(60)")
    bb=s.BoundingBox()
    assert abs(bb.xlen-50)<1e-6 and abs(bb.zlen-60)<1e-6
 check('圆柱包围盒 Ø50×60',t_cyl)
 def t_holes():
    src=("L=100\nW=80\nH=10\nd=10\nn=4\n"
         "result = cq.Workplane('XY').box(L,W,H).faces('>Z').workplane()"
         ".rarray(60,40,2,2).hole(d)")
    s=server.model(cq,src)
    expected=100*80*10-4*math.pi*(10/2)**2*10
    assert abs(s.Volume()-expected)<1.0,f'体积 {s.Volume()} 预期 {expected}'
    assert len(s.Solids())==1
 check('4 孔板：孔数与体积核对',t_holes)
 def t_multi():
    src=("result = cq.Workplane('XY').pushPoints([(0,0),(10,0),(20,0)])"
         ".circle(2).extrude(3)")
    s=server.model(cq,src)
    assert len(s.Solids())==3 and s.isValid()
 check('分离多实体：3 个实体',t_multi)

 print('== 2. 新补齐的 Python 语法 ==')
 new_syntax={
 '增量赋值':"x=10\nx+=5\nx-=2\nresult=cq.Workplane('XY').box(x,5,5)",
 'while 循环':"i=0\nt=0\nwhile i<5:\n t+=i\n i+=1\nresult=cq.Workplane('XY').box(t+5,5,5)",
 '列表推导式':"v=[i*4 for i in range(5)]\nresult=cq.Workplane('XY').pushPoints([(a,0) for a in v]).circle(1).extrude(2)",
 '带条件推导':"g=[(x,y) for x in range(3) for y in range(3) if x!=y]\nresult=cq.Workplane('XY').pushPoints(g).circle(0.4).extrude(1)",
 'def 函数':"def f(n):\n return n+2\nresult=cq.Workplane('XY').box(f(10),5,5)",
 'lambda 回调':"result=cq.Workplane('XY').pushPoints([(0,0),(10,0)]).eachpoint(lambda loc: cq.Workplane().circle(2).val().located(loc)).extrude(3)",
 'from math import':"from math import pi,sin\na=sin(pi/2)\nresult=cq.Workplane('XY').box(10,5+a,5)",
 '切片':"v=[1,2,3,4,5]\np=v[1:3]\nresult=cq.Workplane('XY').pushPoints([(b*5,0) for b in p]).circle(1).extrude(2)",
 '布尔条件':"a=3\nif a>0 and a<5:\n result=cq.Workplane('XY').box(10,5,5)\nelse:\n result=cq.Workplane('XY').box(1,1,1)",
 '取模与整除':"x=7%3\ny=7//3\nresult=cq.Workplane('XY').box(x+y,5,5)",
 '成员判断':"v=[1,2,3]\nif 2 in v and 4 not in v:\n result=cq.Workplane('XY').box(5,5,5)",
 'offset2D':"result=cq.Workplane().polygon(5,10).offset2D(1,'arc').extrude(2)",
 'rotateAboutCenter':"result=cq.Workplane('XY').box(4,2,2).rotateAboutCenter((0,0,1),45)",
 'cq.Plane.XY':"result=cq.Workplane(cq.Plane.XY()).box(4,4,2)",
 }
 for name,src in new_syntax.items():check(name,lambda s=src:server.model(cq,s))

 print('== 3. 错误定位与参数提示 ==')
 expect_error('语法错误带行号',"a=1\nresult=cq.Workplane('XY').box(a,2,2)(",['第 2 行'])
 expect_error('未定义变量',"result=cq.Workplane('XY').box(unknown,2,2)",['变量未定义'])
 expect_error('危险导入被拦截','import os\nresult=cq.Workplane("XY").box(1,1,1)',['仅允许'])
 expect_error('无限循环被预算拦截',"while True:\n pass\nresult=1",['计算量超出限制'])
 expect_error('负尺寸友好提示',"result=cq.Workplane('XY').box(5,3,-1)",['零或负数'])
 expect_error('过大孔零实体提示',"result=cq.Workplane('XY').box(5,5,2).faces('>Z').workplane().hole(10)",['没有输出实体'])
 expect_error('大圆角内核提示',"result=cq.Workplane('XY').box(5,5,2).edges('|Z').fillet(10)",['几何内核'])

 print('== 4. examples 零件脚本与参数级报错 ==')
 EX=ROOT/'examples'
 def t_all_examples():
    files=sorted(EX.glob('*.py'))
    assert len(files)==10,f'期望 10 个示例，实际 {len(files)}'
    for f in files:
        s=server.model(cq,f.read_text(encoding='utf-8'))
        assert s.isValid(),f.name+' 实体无效'
 check('10 个示例脚本全部构建成功',t_all_examples)
 def t_flange_param():
    src=(EX/'法兰盘.py').read_text(encoding='utf-8').replace('inner_d = 42','inner_d = 140')
    try:server.model(cq,src)
    except ValueError as e:
        assert '凸台' in str(e) or 'inner_d' in str(e),str(e)
        assert '第 ' in str(e)
        return
    raise AssertionError('法兰盘 inner_d=140 应报错')
 check('法兰盘内孔过大：报错指向参数',t_flange_param)
 def t_gear_bore():
    src=(EX/'渐开线齿轮.py').read_text(encoding='utf-8').replace('bore = 12','bore = 999')
    try:server.model(cq,src)
    except ValueError as e:
        assert 'bore' in str(e) or '孔' in str(e),str(e)
        return
    raise AssertionError('齿轮 bore=999 应报错')
 check('齿轮中心孔过大：报错指向 bore',t_gear_bore)

 print('== 5. 可信 CQGI 路径 ==')
 def t_cqgi():
    src='import cadquery as cq\nresult=cq.Workplane("XY").box(10,8,6)'
    s=server.build_cqgi(cq,src)
    assert s.isValid() and abs(s.Volume()-480)<1e-6
 check('CQGI 自动补 show_object 并构建',t_cqgi)
 def t_cqgi_show():
    src=('import cadquery as cq\npart=cq.Workplane("XY").box(3,3,3)\n'
         'show_object(part)')
    s=server.build_cqgi(cq,src)
    assert s.isValid()
 check('CQGI 识别 show_object',t_cqgi_show)

 print('== 6. 超时、进程重启与 run() 路径 ==')
 def t_run_basic():
    d=server.run("result=cq.Workplane('XY').box(15,10,8)",'build')
    assert 'error' not in d and d['size']==[15,10,8],d
 check('run() 正常返回尺寸与统计',t_run_basic)
 def t_timeout():
    assert server.proc is not None and server.proc.is_alive()
    class FakeConn:
        def send(self,obj):pass
        def poll(self,timeout):return False
        def recv(self):raise EOFError
        def close(self):pass
    server.conn=FakeConn()
    try:
        server.run("result=cq.Workplane('XY').box(1,1,1)",'build')
    except ValueError as e:
        assert '40 秒' in str(e),str(e)
    else:raise AssertionError('应触发超时错误')
    d=server.run("result=cq.Workplane('XY').box(5,5,5)",'build')
    assert 'error' not in d and d['size']==[5,5,5],d
 check('超时停止并自动重启计算进程',t_timeout)
 def t_restart():
    server.proc.terminate();server.proc.join()
    d=server.run("result=cq.Workplane('XY').box(25,10,8)",'build')
    assert d['size']==[25,10,8],d
 check('worker 终止后自动重建',t_restart)

 print('')
 print(f'结果：{passed} 通过，{failed} 失败')
 return 1 if failed else 0

if __name__=='__main__':
 sys.exit(main())
