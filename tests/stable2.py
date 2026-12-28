"""浏览器级稳定性测试：快速连续输入、多参数同改、非法尺寸、断连恢复、过期请求保护。
用法：python tests/stable2.py 8876
"""
from playwright.sync_api import sync_playwright
import sys

with sync_playwright() as pw:
    b=pw.chromium.launch(channel="msedge",headless=True,
                         args=["--no-proxy-server","--enable-unsafe-swiftshader"])
    p=b.new_page(viewport={"width":1440,"height":900})
    page_errors=[]
    p.on('pageerror',lambda e:page_errors.append(str(e)))
    p.goto('http://127.0.0.1:'+sys.argv[1]+'/')
    cm=p.locator('.CodeMirror')
    cm.wait_for(timeout=5000)

    def wait():
        p.wait_for_function(
            "document.querySelector('#status').textContent.includes('成功') || !document.querySelector('#error').hidden",
            timeout=55000)
        if p.is_visible('#error'):raise Exception(p.inner_text('#error'))
        return p.inner_text('#stats')
    def edit(code):
        cm.evaluate('(editor,src)=>editor.CodeMirror.setValue(src)',code)
    base='import cadquery as cq\na,b,c = 42,27,8\npart = cq.Workplane("XY").box(a,b,c)'

    print('1) 连续快速修改 20 次，只允许最后一次生效',flush=True)
    edit(base)
    wait()
    for w in range(42,62):
        edit(base.replace('42',str(w)))
    stats=wait()
    assert '61 × 27 × 8' in stats,stats
    print('   OK',stats,flush=True)

    print('2) 三个参数同时修改，最终模型全部生效',flush=True)
    p.click('#templates')
    p.locator('#content .item').first.click()  # 法兰盘
    first=wait()
    p.click('#params')
    p.locator('[name=outer_d]').fill('130')
    p.locator('[name=height]').fill('24')
    p.locator('[name=hole_count]').fill('10')
    stats=wait()
    # 外径 130；Z 向 = height 24 + hub_h 14 = 38
    assert '130 × 130 × 38' in stats,stats
    # 孔数变化应改变体积，且不能等于初始体积
    assert '195.85' not in stats,stats
    print('   OK',stats,flush=True)
    p.click('#script')

    print('3) 非法尺寸报错并保留上次模型，随后可恢复',flush=True)
    good=("import cadquery as cq\n"
          "result = cq.Workplane('XY').box(50,40,10).faces('>Z').workplane().hole(10)")
    edit(good);wait()
    edit(good.replace('hole(10)','hole(999)'))
    p.wait_for_selector('#error:visible')
    msg=p.inner_text('#error')
    assert '没有输出实体' in msg and '重新运行' in msg,msg
    assert '50 × 40 × 10' in p.inner_text('#stats')
    edit(good)
    wait()
    print('   OK 恢复成功',flush=True)

    print('4) 薄壁/参数断言指明具体参数',flush=True)
    p.click('#templates')
    p.locator('#content .item').first.click()
    wait()
    p.click('#params')
    p.locator('[name=inner_d]').fill('140')
    p.wait_for_selector('#error:visible')
    msg=p.inner_text('#error')
    assert '凸台' in msg and 'inner_d' not in msg or '凸台' in msg,msg
    print('   OK',p.locator('#errorText').inner_text()[:80],flush=True)
    p.locator('[name=inner_d]').fill('42')
    wait()
    p.click('#script')

    print('5) 超重脚本失败时保留上次模型（预算拦截）',flush=True)
    heavy=("import cadquery as cq\n"
           "i=0\nwhile True:\n i+=1\n"
           "result=cq.Workplane('XY').box(10,10,10)")
    edit(heavy)
    p.wait_for_selector('#error:visible')
    msg=p.inner_text('#error')
    assert '计算量超出限制' in msg,msg
    assert '120 × 120 × 32' in p.inner_text('#stats')
    edit(base.replace('42','45'))
    wait()
    print('   OK',flush=True)

    print('6) 持续断连显示离线面板，点按钮实际恢复',flush=True)
    aborted=[]
    p.route('**/build',lambda route:(aborted.append(1),route.abort()))
    edit(base.replace('42','48'))
    p.wait_for_selector('#error:visible')
    msg=p.inner_text('#error')
    assert 'Start.cmd' in msg and '重新连接并运行' in msg,msg
    assert p.is_visible('#retryRun')
    assert '45 × 27 × 8' in p.inner_text('#stats')  # 上次模型保留
    p.unroute('**/build')
    p.click('#retryRun')
    stats=wait()
    assert '48 × 27 × 8' in stats,stats
    print('   OK 重连恢复',stats,flush=True)

    assert not page_errors,page_errors
    print('ALL STABLE2 OK · 无页面脚本错误',flush=True)
    b.close()
