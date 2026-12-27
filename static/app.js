import {view,display,clearView} from './view.js'
import {parts,labels} from './parts.js'
const $=id=>document.getElementById(id),on=(id,fn)=>$(id).onclick=fn,icons=()=>lucide.createIcons(),store=localStorage
const untitled='未命名项目'
let timer,version=0,last='',current=untitled,trusted=false
const cm=CodeMirror($('code'),{value:'',lineNumbers:true,mode:'python',indentUnit:4,extraKeys:{'Ctrl-Enter':()=>build(),'Ctrl-S':()=>onSave(),'Tab':c=>c.replaceSelection('    ')}})
function saveDraft(){
 const code=cm.getValue()
 if(code.trim()){store.mechCode=code;store.mechTitle=current}
}
function blankView(){
 if(last)clearView()
 last=''
 $('busy').hidden=$('error').hidden=$('stats').hidden=true
 $('emptyView').hidden=false
 $('export').disabled=true
 $('status').textContent='等待脚本'
}
function error(e){
 $('emptyView').hidden=true
 $('error').textContent=(e.message||e)+(last?'（视图保留上次成功结果）':'')
 $('error').hidden=false
 $('status').textContent=e.offline?'连接中断 · 点击运行重试':'未更新 · 请检查输入'
 $('busy').hidden=true
}
async function post(path,body){
 const json=JSON.stringify(body)
 const canRetry=['build','step','stl'].includes(path)
 for(let attempt=0; ;attempt++){
   const abort=new AbortController()
   const timeout=setTimeout(()=>abort.abort(),canRetry?55000:180000)
   try{
     const r=await fetch('/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:json,signal:abort.signal})
     if([429,502,503,504].includes(r.status)&&canRetry)throw new TypeError('服务繁忙')
     if(r.headers.get('content-type')?.includes('json')){
       const d=await r.json()
       if(d.error||!r.ok)throw Error(d.error||'请求失败 '+r.status)
       return d
     }
     if(!r.ok)throw Error('请求失败 '+r.status)
     if(path.endsWith('build'))throw Error('建模地址已失效，请从 Start.cmd 打开本机工作台。')
     return await r.blob()
   }catch(e){
     if(e.name==='AbortError')throw Error('等待计算超时，尝试减少特征数量后重新运行。')
     if(!(e instanceof TypeError))throw e
     if(!canRetry||attempt>=2){
       const problem=Error('暂时连不上建模服务。请打开 Start.cmd，恢复后点运行。')
       problem.offline=true
       throw problem
     }
     if(path==='build'&&body.code!==cm.getValue())return
     $('status').textContent='正在重连 · '+(attempt+1)+'/2'
     await new Promise(resolve=>setTimeout(resolve,500*(attempt+1)))
     if(path==='build'&&body.code!==cm.getValue())return
   }finally{clearTimeout(timeout)}
 }
}
function show(d,code,reset){
 display(d,reset||!last);last=code;$('busy').hidden=$('error').hidden=true
 $('emptyView').hidden=true
 $('stats').hidden=false
 $('export').disabled=false
 $('status').textContent='构建成功  ·  '+d.ms+' ms'
 $('stats').textContent=d.count+' 个实体     '+d.size.map(v=>+v.toFixed(2)).join(' × ')+' mm     体积 '+(d.volume/1000).toFixed(2)+' cm³'
 $('stats').title='表面积 '+d.area.toFixed(2)+' mm²'
}
let running=false,queued=false
on('starter',()=>{
 $('script').click()
 replace('import cadquery as cq\n\nlength = 60\nwidth = 36\nheight = 12\n\nresult = (\n    cq.Workplane("XY")\n    .box(length, width, height)\n)\n',untitled)
 cm.setSelection({line:2,ch:9},{line:2,ch:11})
 cm.focus()
 build(true)
})
async function build(reset=false){
 clearTimeout(timer)
 const code=cm.getValue()
 if(!code.trim()){blankView();return}
 if(running){queued={reset};return}
 running=true
 const v=++version
 $('busy').hidden=$('error').hidden=true;$('status').textContent='构建中…'
 setTimeout(()=>{if(v===version&&$('status').textContent==='构建中…')$('busy').hidden=false},450)
 try{const d=await post(trusted?'python-build':'build',{code});if(v===version&&d)show(d,code,reset)}
 catch(e){if(v===version)error(e)}
 finally{running=false;if(queued){const next=queued;queued=false;build(next.reset)}}
}
function replace(src,name){
 if(!$('fields').hidden)$('script').click()

 if(name)current=name
 cm.replaceRange(src,{line:0,ch:0},{line:cm.lastLine(),ch:cm.getLine(cm.lastLine()).length},'part')
 cm.scrollTo(0,0);$('title').textContent=current;clearTimeout(timer)
 if(!$('fields').hidden)fields()
}
cm.on('change',()=>{
 version++;clearTimeout(timer);queued=false;saveDraft()
 if(!cm.getValue().trim()){blankView();return}
 $('emptyView').hidden=true
 $('export').disabled=false
 $('busy').hidden=$('error').hidden=true;$('status').textContent=$('auto').checked?'实时更新中…':'待运行'
 if($('auto').checked)timer=setTimeout(()=>build(),135)
})
on('auto',()=>{clearTimeout(timer);if($('auto').checked)build()})
on('run',()=>build())
for(const n of ['undo','redo'])on(n,()=>{cm[n]();if(!$('fields').hidden)fields()})
function fields(){
 const box=$('fields');box.replaceChildren()
 cm.getValue().split('\n').forEach((line,i)=>{
 const m=line.match(/^([a-zA-Z_]\w*)\s*=\s*(-?\d+\.?\d*(?:[eE][+-]?\d+)?)\s*(?:#.*)?$/)
 if(!m)return
 const l=document.createElement('label'),input=document.createElement('input')
 const whole=['hole_count','teeth','flank_samples','arc_samples'].includes(m[1])
 const unit=whole?'':m[1]==='pressure'?' °':labels[m[1]]?' mm':''
 l.textContent=(labels[m[1]]?.split('|')[0]||'参数')+unit+' · '+m[1]
 input.type='number';input.step=whole?'1':'any';input.value=m[2]
 input.name=m[1]
 input.oninput=()=>{
   if(!input.value)return
   const value=Number(input.value)
   const line=cm.getLine(i)
   cm.replaceRange(line.replace(/(=\s*)-?[\d.]+(?:[eE][+-]?\d+)?/,(_,s)=>s+value),{line:i,ch:0},{line:i,ch:line.length})
 }
 input.onblur=()=>{if(!input.value)input.value=cm.getLine(i).split('=')[1].split('#')[0].trim()}
 l.append(input);box.append(l)
 })
 if(!box.childElementCount)box.textContent='在脚本中添加数值参数，如 width = 80'
}
for(const n of ['params','script'])on(n,()=>{
 $('code').hidden=n==='params';$('fields').hidden=n==='script'
 for(const id of ['params','script'])$(id).classList.toggle('active',id===n)
 n==='params'?fields():cm.refresh()
})
const dlg=$('dialog'),content=$('content')
function modal(title,html=''){$('heading').textContent=title;content.innerHTML=html;if(!dlg.open)dlg.showModal();icons()}
function item(name,icon,fn){
 const b=document.createElement('button');b.className='item';b.innerHTML='<i data-lucide="'+icon+'"></i>';b.append(name)
 b.onclick=()=>{dlg.close();fn()};content.append(b);icons()
}
on('close',()=>dlg.close())
dlg.onclick=e=>{if(e.target===dlg)dlg.close()}
on('templates',()=>{
 modal('零件库','<p>载入参数化示例，替换当前脚本。可撤销。</p>')
 for(const [name,code] of Object.entries(parts))item(name,'box',()=>{replace(code,name);build(true)})
})
on('views',()=>{
 modal('视图方向')
 for(const n of ['等轴测','俯视图','正视图','右视图','仰视图'])item(n,'axis-3d',()=>view(n))
})
on('expand',()=>{document.body.classList.toggle('full');cm.refresh()})
addEventListener('keydown',e=>{if(e.key==='Escape'){document.body.classList.remove('full');cm.refresh()}})
function openFile(){
 const fileInput=document.createElement('input');fileInput.type='file';fileInput.accept='.py,.txt'
 fileInput.onchange=async()=>{
   const file=fileInput.files[0]
   if(!file)return
   replace(await file.text(),file.name.replace(/\.(py|txt)$/i,''))
   if(!trusted)build(true)
 }
 fileInput.click()
}
on('open',openFile)
on('new',()=>{
 saveDraft()
 replace('',untitled)
 blankView()
 $('script').click()
 cm.focus()
})
function onSave(){
 if(!cm.getValue().trim())return
 modal('保存脚本','<label for="rename">项目名称</label><input id="rename" maxlength="50">')
 $('rename').value=current
 item('保存命名快照','save',()=>{
 current=$('rename').value.trim()||current
 $('title').textContent=current
 saveDraft()
 const list=JSON.parse(store.projects||'[]')
 list.unshift([current,cm.getValue()]);store.projects=JSON.stringify(list.slice(0,30))
 })
}
on('project',()=>{
 modal('项目管理')
 if(cm.getValue().trim())item('保存脚本','save',onSave)
 const draft=store.mechCode
 if(draft&&draft!==cm.getValue())item('恢复上次草稿','history',()=>{replace(draft,store.mechTitle||untitled);if(!trusted)build(true)})
 for(const [name,src] of JSON.parse(store.projects||'[]'))item(name,'history',()=>{replace(src,name);if(!trusted)build(true)})
 item('打开 .py 脚本','folder-open',openFile)
})
on('export',()=>{
 modal('导出当前脚本或实体')
 for(const [type,desc] of [['step','STEP · 精确实体'],['stl','STL · 三角网格'],['py','Python · 建模脚本']])item(desc,'download',async()=>{
 try{
 const code=cm.getValue()
 const blob=type==='py'?new Blob([code]):await post(trusted?'python-'+type:type,{code})
 const a=document.createElement('a');a.download=current+'.'+type;a.href=URL.createObjectURL(blob);a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
 }catch(e){error(e)}
 })
})
icons();blankView()
fetch('/workspace-config').then(r=>r.ok?r.json():{}).then(config=>{
 trusted=Boolean(config.trustedPython)
 if(trusted){
   $('runtime').textContent='CadQuery · 本机完整 Python'
   $('auto').checked=false
 }
}).catch(()=>{})



