from playwright.sync_api import sync_playwright
import re,sys
with sync_playwright() as pw:
    b=pw.chromium.launch(channel="msedge",headless=True,args=["--no-proxy-server","--enable-unsafe-swiftshader"])
    p=b.new_page(viewport={"width":1440,"height":900})
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('requestfailed',lambda r:print(r.url,r.failure,flush=True))
    p.goto('http://127.0.0.1:'+sys.argv[1]+'/')
    cm=p.locator('.CodeMirror')
    print(p.title(),errors,flush=True)
    cm.wait_for(timeout=5000)
    def wait():
        p.wait_for_function("document.querySelector('#status').textContent.includes('成功') || !document.querySelector('#error').hidden",timeout=55000)
        if p.is_visible('#error'):raise Exception(p.inner_text('#error'))
        return p.inner_text('#stats')
    def edit(code):
        cm.evaluate('(editor,src)=>editor.CodeMirror.setValue(src)',code)
    p.click('#starter')
    assert '60 × 36 × 12' in wait()
    p.click('#new')
    assert p.is_visible('#emptyView')
    basic='import cadquery as cq\na,b,c = 42,27,8\npart = cq.Workplane("XY").box(a,b,c)'
    edit(basic)
    assert '42 × 27 × 8' in wait()
    edit(basic+'(')
    p.wait_for_selector('#error:visible')
    assert '第 3 行' in p.inner_text('#error')
    assert '42 × 27 × 8' in p.inner_text('#stats')
    failed=[]
    def hiccup(route):
        failed.append(True)
        route.abort()
    p.route('**/build',hiccup,times=1)
    edit(basic.replace('42','49'))
    assert '49 × 27 × 8' in wait() and len(failed)==1
    p.route('**/build',hiccup,times=3)
    edit(basic.replace('42','50'))
    p.wait_for_selector('#error:visible')
    assert 'Start.cmd' in p.inner_text('#error')
    assert '49 × 27 × 8' in p.inner_text('#stats')
    p.click('#run')
    assert '50 × 27 × 8' in wait()
    for w in range(60,72):
        edit(basic.replace('42',str(w)))
    assert '71 × 27 × 8' in wait()
    p.click('#templates')
    p.locator('#content .item').first.click()
    wait()
    p.click('#params')
    p.locator('[name=inner_d]').fill('140')
    p.wait_for_selector('#error:visible')
    assert '凸台' in p.inner_text('#error')
    p.locator('[name=inner_d]').fill('44')
    wait()
    p.click('#script')
    print('New part, script errors, recovery, quick edits, invalid sizes: OK',flush=True)
    p.click('#templates')
    names=p.locator('#content .item').all_inner_texts()
    p.click('#close')
    for n,name in enumerate(names):
        p.click('#templates')
        p.locator('#content .item').nth(n).click()
        first=wait()
        p.click('#params')
        inputs=p.locator('#fields input')
        for i in range(inputs.count()):
            inp=inputs.nth(i)
            label=inp.locator('..').inner_text().split('·')[-1].strip()
            v=float(inp.input_value())
            inp.fill(str(int(v)+1 if label in ('teeth','hole_count','arc_samples','flank_samples') else round(v*1.05,4)))
            wait()
            inp.fill(str(int(v) if v.is_integer() else v))
            wait()
        print(name,inputs.count(),first,flush=True)
        p.click('#script')
    for i in range(3):
        p.click('#export')
        with p.expect_download(timeout=55000) as download:
            p.locator('#content .item').nth(i).click()
        print(download.value.suggested_filename,download.value.path().stat().st_size,flush=True)
    assert not errors,errors
    b.close()

