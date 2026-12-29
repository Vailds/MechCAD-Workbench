import {view,display,clearView} from './view.js'
import {gearDialog} from './gears.js'
import {parts,labels} from './parts.js'
import {assemblyDialog,checkRoundPart} from './assembly.js'
import {designReview} from './engineer.js'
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
 $('retryRun').hidden=true
 $('emptyView').hidden=false
 $('export').disabled=true
 $('status').textContent='等待脚本'
}
function error(e){
 $('emptyView').hidden=true
 $('errorText').textContent=(e.message||e)+(last?'（视图保留上次成功结果）':'')
 $('retryLabel').textContent=e.offline?'重新连接并运行':'重新运行'
 $('retryRun').hidden=false;icons()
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
     if(path==='build'&&!body.preview&&body.code!==cm.getValue())return {stale:true}
     $('status').textContent='正在重连 · '+(attempt+1)+'/2'
     await new Promise(resolve=>setTimeout(resolve,500*(attempt+1)))
     if(path==='build'&&!body.preview&&body.code!==cm.getValue())return {stale:true}
   }finally{clearTimeout(timeout)}
 }
}
function show(d,code,reset){
 display(d,reset||!last);last=code;$('busy').hidden=$('error').hidden=true;$('retryRun').hidden=true
 $('emptyView').hidden=true
 $('stats').hidden=false
 $('export').disabled=false
 $('status').textContent='构建成功  ·  '+d.ms+' ms'
 if(d.conflicts)$('status').textContent=d.conflicts.length?'装配干涉 · '+d.conflicts.length+' 对零件重叠':'装配检查 · 无体积干涉'
 if(d.overlap!==undefined){
   $('status').textContent=d.overlap>1e-6?'装配干涉 · 重叠 '+Number(d.overlap.toPrecision(5))+' mm³':'装配检查 · 无体积干涉'
 }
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
 try{
  const d=await post(trusted?'python-build':'build',{code})
  if(v===version&&d){
   if(d.stale){
    $('busy').hidden=true
    $('status').textContent=last?'已保留上次成功结果 · 等待下一次修改':'请求已过期'
   }else show(d,code,reset)
  }
 }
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
on('retryRun',()=>build())
for(const n of ['undo','redo'])on(n,()=>{cm[n]();if(!$('fields').hidden)fields()})
function fields(){
 const box=$('fields');box.replaceChildren()
 let component=''
 cm.getValue().split('\n').forEach((line,i)=>{
 if(/^\S/.test(line))component=line.match(/^def build_([ab])\(\):$/)?.[1]?.toUpperCase()||''
 const m=(component?line.replace(/^    /,''):line).match(/^([a-zA-Z_]\w*)\s*=\s*(-?\d+\.?\d*(?:[eE][+-]?\d+)?)\s*(?:#.*)?$/)
 if(!m)return
 const l=document.createElement('label'),input=document.createElement('input')
 const whole=['hole_count','teeth','flank_samples','arc_samples'].includes(m[1])
 const unit=whole?'':['pressure','helix'].includes(m[1])?' °':labels[m[1]]?' mm':''
 l.textContent=(labels[m[1]]?.split('|')[0]||'参数')+unit+' · '+m[1]
 if(component)l.textContent='零件 '+component+' · '+l.textContent
 if(m[1]==='offset'&&!component&&cm.getValue().includes('def build_b():'))l.textContent='轴向偏移 mm · offset'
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
on('gears',()=>gearDialog({modal,post,cm,replace,show,dlg}))
let targetPart=''
function selectTarget(id){
 if(id)design.setMode(false)
 targetPart=id
 $('partTarget').hidden=!id
 $('targetLabel').textContent=id?'独立生成零件 '+id:''
 $('editPart').disabled=Boolean(id)
 if(id)$('editPart').checked=false
}
on('exitTarget',()=>selectTarget(''))
on('assemble',()=>assemblyDialog({modal,post,cm,replace,show,dlg,current,setPanel,clearProposal,trusted,selectTarget}))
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
let proposal=null
function setPanel(open){
 $('right').hidden=!open
 $('openChat').setAttribute('aria-expanded',String(open))
 if(open)$('prompt').focus()
}
on('openChat',()=>setPanel($('right').hidden))
on('collapse',()=>setPanel(false))
on('assemblyExample',()=>$('assemble').click())
on('example',()=>{
 $('prompt').value=$('example').textContent
 $('editPart').checked=false
 $('prompt').focus()
})
function chatLine(message,user=false){
 $('welcome').hidden=true
 const line=document.createElement('div')
 if(user)line.className='user'
 line.textContent=message
 $('messages').append(line)
 $('chat').scrollTop=$('chat').scrollHeight
 return line
}
function clearProposal(){
 proposal=null
 $('proposal').hidden=true
 $('review').textContent=''
}
on('discard',clearProposal)
on('applyCode',()=>{
 if(!proposal)return
 if(proposal.original!==cm.getValue()||proposal.revision!==cm.changeGeneration()){
   chatLine('当前脚本有新改动，请重新生成以保留修改。')
   clearProposal()
   return
 }
 const {code,data,edit,part}=proposal
 clearProposal()
 replace(code,part?'零件 '+part:edit?current:'AI 建模项目')
 show(data,code,true)
 $('editPart').checked=true
 chatLine('已应用。点击左侧「参数」调整尺寸，或用撤销恢复旧脚本。')
 if(innerWidth<=880)setPanel(false)
 if(part){
   selectTarget('')
   $('assemble').click()
   $('save'+part).focus()
 }
})
function recordScript(code,caption){
 const details=document.createElement('details')
 const summary=document.createElement('summary')
 const source=document.createElement('pre')
 summary.textContent=caption
 source.textContent=code
 details.append(summary,source)
 $('messages').append(details)
}
const presets={
 local:{url:'',model:'',label:'本机 Qwen3'},
 flash:{url:'https://api.deepseek.com',model:'deepseek-flash',label:'DeepSeek Flash'},
 pro:{url:'https://api.deepseek.com',model:'deepseek-v4-pro',label:'DeepSeek V4 Pro'},
 qwen:{url:'https://dashscope.aliyuncs.com/compatible-mode/v1',model:'qwen3.7-plus',label:'千问 3.7 Plus · 北京'},
 custom:{url:'',model:'',label:'自定义兼容接口'}
}
let provider={path:'local',preset:'local',url:'',model:'',key:''}
let flashVault='disabled'
function vaultStatus(state){
 flashVault=state||'disabled'
 $('flashSettings').textContent=state==='saved'?'密钥已保存 · 管理':'配置 DeepSeek Flash 密钥'
}
function flashAuth(){
 if(provider.preset==='flash'&&provider.key)return {key:provider.key}
 return flashVault==='saved'?{savedFlash:true}:null
}
function chooseModel(flash=false){
 modal('选择代码生成模型',`<label>模型来源<select id="source"></select></label>
 <p id="modelHint"></p>
 <section id="cloudInputs">
 <label>接口根地址<input id="endpoint"></label>
 <label>模型名称<input id="modelId"></label>
 <label>API Key<input id="secret" type="password" autocomplete="off" spellcheck="false"></label>
 <section id="flashStorage" hidden>
 <p id="keyInfo" role="status"></p>
 <label id="persistLabel"><input id="persistFlash" type="checkbox" checked> 保存到当前用户的 Windows 凭据管理器</label>
 <button id="removeFlash" hidden>删除本机密钥</button>
 </section>
 <label><input id="repairAI" type="checkbox" checked> 构建报错时允许再请求一次修复</label>
 <p>点击生成后，描述、勾选的脚本和修复信息会发送至所选服务并按量计费。未保存的密钥仅在本页有效。</p>
 </section><p id="configError" role="alert"></p>
 <button id="acceptModel" class="primary">应用设置</button>`)
 const source=$('source')
 for(const [id,v] of Object.entries(presets)){
   if(id!=='local'||hasLocalModel)source.add(new Option(v.label,id))
 }
 source.disabled=flash
 source.value=flash?'flash':provider.preset
 function storageControls(){
   const saved=flashVault==='saved',available=flashVault==='empty'||saved
   $('flashStorage').hidden=source.value!=='flash'||flashVault==='disabled'
   $('keyInfo').textContent=saved?'已保存 · 留空使用本机密钥，填入新密钥可更换。':
     available?'仅供本机 DeepSeek Flash 使用，保存时不发起计费请求。':'当前无法连接 Windows 凭据管理器，可临时使用。'
   $('secret').placeholder=source.value==='flash'&&saved?'已保存 · 留空即可使用':'粘贴 API Key'
   $('persistLabel').hidden=!available
   $('removeFlash').hidden=!saved
 }
 function saving(value){
   for(const id of ['acceptModel','removeFlash','secret','close','persistFlash'])$(id).disabled=value
   source.disabled=value||flash
 }
 function choose(){
   const id=source.value,selected=presets[id]
   const saved=id===provider.preset
   $('cloudInputs').hidden=id==='local'
   $('endpoint').value=saved?provider.url:selected.url
   $('modelId').value=saved?provider.model:selected.model
   $('endpoint').readOnly=$('modelId').readOnly=id!=='custom'
   $('secret').value=saved?provider.key:''
   storageControls()
   $('repairAI').checked=provider.repair!==false
   $('modelHint').textContent=id==='local'?'脚本由本机 Qwen3 编写。':id==='pro'?'适合复杂特征，启用思考，单次输出上限 8192 tokens。':id==='flash'?'快速试形，关闭思考，单次输出上限 4096 tokens。':'请使用对应平台的 API 密钥。'
   $('configError').textContent=''
 }
 source.onchange=choose
 $('endpoint').oninput=()=>{$('secret').value=''}
 dlg.onclose=()=>{$('secret')?.remove();dlg.onclose=null}
 choose()
 on('removeFlash',async()=>{
   if(!window.confirm('从本机删除已保存的 DeepSeek Flash 密钥？删除后需重新填写才能调用。'))return
   saving(true)
   try{
     vaultStatus((await post('flash-key',{action:'delete'})).flashVault)
     if(provider.preset==='flash')provider.key=''
     $('secret').value=''
     storageControls()
     $('configError').textContent=flashVault==='empty'?'已从 Windows 凭据管理器删除。':'无法确认删除结果，请检查 Windows 凭据管理器。'
   }catch(e){$('configError').textContent=e.message}
   finally{saving(false)}
 })
 on('acceptModel',async()=>{
   const preset=source.value,url=$('endpoint').value.trim(),model=$('modelId').value.trim()
   const path=preset==='local'?'local':'ai'
   let key=$('secret').value.trim()
   if(path==='ai'&&(!url||!model||(!key&&preset!=='custom'&&!(preset==='flash'&&flashVault==='saved')))){
     $('configError').textContent='请填写接口、模型和对应的 API Key。'
     return
   }
   if(preset==='flash'&&key&&!$('flashStorage').hidden&&!$('persistLabel').hidden&&$('persistFlash').checked){
     saving(true)
     try{
       vaultStatus((await post('flash-key',{action:'save',key})).flashVault)
       if(flashVault!=='saved')throw Error('无法确认保存结果，请检查 Windows 凭据管理器。')
       key=''
       $('secret').value=''
     }catch(e){$('configError').textContent=e.message;return}
     finally{saving(false)}
   }
   provider={path,preset,url,model,key,repair:$('repairAI').checked}
   $('provider').textContent=design.active?'DeepSeek Flash':preset==='custom'?model:presets[preset].label
   dlg.close()
 })
}
on('provider',()=>chooseModel(design.active))
on('flashSettings',()=>chooseModel(true))
const design=designReview({post,cm,replace,show,clearProposal,selectTarget,
 providerName:()=>provider.preset==='custom'?provider.model:presets[provider.preset].label,
 getAuth:flashAuth,configure:()=>chooseModel(true)})
async function generate(refine=false){
 if(design.active)return design.plan()
 const prompt=$('prompt').value.trim()
 if(!prompt||$('send').disabled)return
 const part=refine===true?proposal?.part:targetPart
 if(!part&&/齿轮|齿数|模数|\bgear\b/i.test(prompt)&&!$('freeGear').checked){
   gearDialog({modal,post,cm,replace,show,dlg},prompt)
   return
 }
 const original=cm.getValue(),edit=$('editPart').checked
 const draft=refine===true?proposal?.code:null
 const revision=cm.changeGeneration()
 if(edit&&!original.trim()&&!draft){chatLine('请先写入脚本，或取消勾选「修改当前脚本」。');return}
 if(trusted)return
 clearProposal()
 $('send').disabled=true
 $('provider').disabled=true
 $('prompt').value=''
 chatLine(prompt,true)
 const path=provider.path
 const name=path==='local'?'本机 Qwen3':provider.model
 const reply=chatLine(name+' 正在编写 CadQuery 脚本…')
 const request={prompt,edit:Boolean(draft)||edit,code:draft||(edit?original:''),singlePart:Boolean(part)}
 if(path==='ai'&&!provider.key&&provider.preset!=='custom'&&!(provider.preset==='flash'&&flashVault==='saved')){
   $('prompt').value=prompt
   $('send').disabled=$('provider').disabled=false
   reply.textContent='请先配置模型，再点击生成脚本。'
   chooseModel()
   return
 }
 if(path==='ai')Object.assign(request,provider)
 if(path==='flash'&&!$('accessCode').hidden)request.accessCode=$('accessCode').value
 if(provider.preset==='flash'&&!provider.key)request.savedFlash=true
 try{
   let generated,data
   let tokensIn=0,tokensOut=0,calls=0
   for(let attempt=1;attempt<=2;attempt++){
     generated=await post(path,request)
     if(path==='flash')$('quotaInfo').textContent='今日剩余 '+generated.remaining+' 次 · 北京时间零点重置'
     if(generated.usage){
       tokensIn+=generated.usage.input
       tokensOut+=generated.usage.output
       calls++
       reply.dataset.usage='本轮共 '+calls+' 次调用 · 输入 '+tokensIn+' / 输出 '+tokensOut+' tokens'
     }
     if(!generated.code?.trim())throw Error('模型没有返回代码。')
     recordScript(generated.code,name+' · 第 '+attempt+' 次生成的源码')
     reply.textContent='正在运行模型生成的代码…'
     try{
       data=await post('build',{code:generated.code,preview:true})
       if(!data?.count)throw Error('没有生成有效实体。')
       if(part&&!draft)checkRoundPart(prompt,data)
       if(part&&(data.count!==1||!/^result\s*=(?!=)/m.test(generated.code)||/\b(?:show_object|show)\s*\(|\bcq\.Assembly\s*\(/.test(generated.code))){
         throw Error('当前步骤只需要一个实体，请用 result = cq.Workplane(...) 输出一个零件。')
       }
       if(!part&&data.count===1&&/保持独立|各自独立|独立零件|不要合并|separate parts/i.test(prompt)){
         throw Error('只生成了一个实体。请分别创建零件并用 cq.Assembly().add() 装配，保留多个实体。')
       }
       break
     }catch(e){
       if(path==='flash'||e.offline||attempt===2||(path==='ai'&&!provider.repair))throw e
       chatLine('构建错误 · '+e.message)
       request.failed=generated.code
       request.error=e.message
       reply.textContent=name+' 正在根据报错修改脚本…'
     }
   }
   proposal={original,revision,code:generated.code,data,edit,part}
   reply.textContent=name+' 的脚本构建出 '+data.count+' 个实体。请核对尺寸和特征，构建通过仅说明几何实体有效。'
   $('dimensions').textContent='外形 '+data.size.map(n=>+n.toFixed(2)).join(' × ')+' mm · '+(data.volume/1000).toFixed(2)+' cm³'
   $('review').textContent=generated.code
   $('proposal').hidden=false
 }catch(e){
   reply.textContent=e.message+' 当前脚本已保留。'
   if(!$('prompt').value)$('prompt').value=prompt
 }finally{
   if(reply.dataset.usage)chatLine(reply.dataset.usage)
   $('provider').disabled=path==='flash'
   $('send').disabled=false
   $('chat').scrollTop=$('chat').scrollHeight
 }
}
on('refine',()=>{
 if(!$('prompt').value.trim()){chatLine('在下方写出修改要求，再点击「修改这版草稿」。');$('prompt').focus();return}
 generate(true)
})
on('send',()=>generate())
$('prompt').onkeydown=e=>{
 if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();generate()}
}
icons();blankView()
let hasLocalModel=true
fetch('/workspace-config').then(r=>r.ok?r.json():{}).then(config=>{
 hasLocalModel=config.localModel!==false
 if(!hasLocalModel&&provider.path==='local'&&!config.cloudFlash){
   provider={path:'ai',preset:'flash',...presets.flash,key:'',repair:true}
   $('provider').textContent=presets.flash.label
 }
 vaultStatus(config.flashVault)
 $('designTabs').hidden=$('assemble').hidden=Boolean(config.publicPreview||config.cloudFlash||config.trustedPython)
 if(config.publicPreview||config.cloudFlash){
   $('assemblyExample').hidden=true
   for(const [name,src] of Object.entries(parts))if(src.includes('cq.Assembly('))delete parts[name]
 }
 trusted=Boolean(config.trustedPython)
 if(config.cloudFlash&&config.aiAvailable){
   provider={path:'flash',model:'DeepSeek Flash'}
   $('provider').textContent=provider.model
   $('provider').title='网站提供的模型'
   $('provider').onclick=null
   $('provider').disabled=true
   $('accessCode').hidden=!config.needsCode
   $('quotaInfo').hidden=false
   $('quotaInfo').textContent=(config.needsCode?'每个邀请码':'每个公网 IP')+'每天 '+config.dailyLimit+' 次 · 北京时间零点重置'
   $('welcome').querySelector('p').textContent='描述和勾选修改的脚本将发送给 DeepSeek。每次生成占用 1 次额度，预览后可自行决定是否应用。'
 }
 $('openChat').hidden=trusted||!config.aiAvailable||(config.publicPreview&&!config.cloudFlash)
 if(trusted){
   $('runtime').textContent='CadQuery · 本机完整 Python'
   $('auto').checked=false
 }
}).catch(()=>{})



