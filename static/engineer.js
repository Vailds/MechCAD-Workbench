const $=id=>document.getElementById(id)
const format=v=>String(+v.toFixed(4))
function element(parent,tag,text){
 const node=document.createElement(tag)
 if(text!==undefined)node.textContent=text
 parent.append(node)
 return node
}

export function designReview({post,cm,replace,show,clearProposal,selectTarget,getAuth,configure,providerName}){
 let active=false,busy=false,plan=null,history=[],scripts=[],preview=null,serial=0
 const status=$('designStatus'),box=$('designSummary'),prompt=$('prompt')
 const confirm=$('confirmPlan'),apply=$('useDesign')
 const original=prompt.placeholder
 function say(text){
   status.textContent=text
   if(active)$('chat').scrollTop=$('chat').scrollHeight
 }
 function setMode(open){
   if(busy)return
   active=open
   if(open)selectTarget('')
   $('engineering').hidden=!open
   $('directChat').hidden=open
   $('editLabel').hidden=$('gearLabel').hidden=open
   $('directMode').setAttribute('aria-pressed',String(!open))
   $('designMode').setAttribute('aria-pressed',String(open))
   $('send').textContent=open?(plan?'修改方案':'生成方案'):'生成脚本'
   prompt.placeholder=open?'描述用途、尺寸和装配关系，或回答上面的问题…':original
   $('provider').textContent=open?'DeepSeek Flash':providerName()
   prompt.focus()
 }
 $('directMode').onclick=()=>setMode(false)
 $('designMode').onclick=()=>setMode(true)
 $('designExample').onclick=()=>{
   prompt.value='设计一个固定轴、轴套和滚轮的装配体。轴径 16、轴长 60，滚轮外径 60、宽 24，轴套与滚轮两端齐平并随轮转动。沿 Z 轴同轴居中，其他尺寸请给建议值。'
   prompt.focus()
 }
 function lock(value){
   busy=value
   for(const id of ['send','provider','flashSettings','resetDesign','designExample','directMode','designMode','confirmPlan','assemble'])$(id).disabled=value
   prompt.disabled=value
   box.inert=value
 }
 function reset(){
   serial++
   plan=preview=null
   history=[];scripts=[]
   box.replaceChildren()
   apply.hidden=confirm.hidden=$('resetDesign').hidden=true
   $('designExample').hidden=false
   prompt.value=''
   setMode(true)
   say('')
 }
 $('resetDesign').onclick=reset
 function paint(info){
   box.replaceChildren()
   element(box,'strong',plan.title)
   element(box,'p',plan.summary)
   element(box,'h3','输入尺寸 · mm')
   for(const p of plan.inputs){
     const row=element(box,'label')
     element(row,'span',p.label+' · '+p.id)
     const input=element(row,'input')
     input.type='number';input.step='any';input.value=p.value
     input.name=p.id
     const source=element(row,'small',p.given===true?'指定':'建议')
     input.oninput=()=>{
       p.value=Number.isFinite(input.valueAsNumber)?input.valueAsNumber:null
       p.given=true
       source.textContent='修改'
       recalculate()
     }
   }
   if(plan.derived.length)element(box,'h3','联动尺寸 · mm')
   for(const p of plan.derived){
     const line=element(box,'p',p.label+' · '+p.id+' = '+p.expr)
     element(line,'b').dataset.linked=p.id
   }
   element(box,'h3','零件和装配关系')
   for(const [i,p] of plan.parts.entries()){
     const card=element(box,'article')
     element(card,'strong',(i+1)+' · '+p.name)
     element(card,'p',p.shape)
     element(card,'p',p.fit)
     element(card,'small').dataset.dim=i
     element(card,'small','关联：'+p.params.join('、'))
     element(card,'small','定位公式：('+p.center.join(', ')+')')
     const detail=element(card,'details')
     detail.hidden=!scripts[i]
     element(detail,'summary','查看零件脚本')
     element(detail,'pre',scripts[i]||'')
   }
   update(info)
   confirm.hidden=false
   confirm.textContent='确认方案并建模'
 }
 function update(info){
   for(const b of box.querySelectorAll('[data-linked]'))b.textContent=' → '+format(info.values[b.dataset.linked])
   for(const s of box.querySelectorAll('[data-dim]')){
     const d=info.dimensions[s.dataset.dim]
     s.textContent='外形 '+d.size.map(format).join(' × ')+' mm · 中心 ('+d.center.map(format).join(', ')+')'
   }
 }
 async function recalculate(){
   const rev=++serial
   preview=null
   apply.hidden=true
   confirm.disabled=true
   say('核对联动尺寸…')
   try{
     const info=await post('evaluate',{plan})
     if(rev!==serial)return
     update(info)
     confirm.disabled=false
     if(scripts.length===plan.parts.length)confirm.textContent='确认尺寸并在本机重算'
     say('已更新尺寸和装配位置。确认后再重建模型。')
   }catch(e){if(rev===serial)say(e.message)}
 }
 async function requestPlan(){
   if(busy||$('send').disabled)return
   const text=prompt.value.trim()
   if(!text){say('请先写出需求或修改意见。');return}
   if(!getAuth()){configure();return}
   serial++
   lock(true)
   say('DeepSeek Flash 正在分析需求…')
   try{
     const response=await post('design',{stage:'plan',...getAuth(),prompt:text,history,plan})
     prompt.value=''
     apply.hidden=true
     preview=null
     $('resetDesign').hidden=false
     $('designExample').hidden=true
     if(response.question){
       history.push({request:text,question:response.question})
       confirm.hidden=true
       say(response.question)
       return
     }
     plan=response.plan
     history=[];scripts=[]
     paint(response)
     $('send').textContent='修改方案'
     say('请核对建议值，或在下方提出修改。确认后预计调用 '+plan.parts.length+' 次 Flash。')
   }catch(e){say(e.message)}
   finally{lock(false);if(active)prompt.focus()}
 }
 confirm.onclick=async()=>{
   if(busy||!plan)return
   if(prompt.value.trim()){say('有尚未提交的修改，请先点「修改方案」或清空输入框。');return}
   if(plan.parts.some((_,i)=>!scripts[i])&&!getAuth()){configure();return}
   lock(true)
   preview=null
   apply.hidden=true
   const originalCode=cm.getValue()
   try{
     const info=await post('evaluate',{plan})
     let result,code
     for(let i=0;i<plan.parts.length;i++){
       const part=plan.parts[i]
       say('零件 '+(i+1)+' / '+plan.parts.length+' · '+part.name+' · '+(scripts[i]?'本机重算':'正在生成'))
       if(!scripts[i]){
         const response=await post('design',{stage:'part',...getAuth(),plan,index:i,repair:part.repair||''})
         scripts[i]=response.code
         delete part.repair
       }
       const detail=box.querySelectorAll('article details')[i]
       detail.hidden=false
       detail.querySelector('pre').textContent=scripts[i]
       try{
         code=(await post('compose',{plan,scripts:scripts.slice(0,i+1)})).code
         result=await post('build',{code,preview:true})
         if(!result.extents||result.count!==i+1)throw Error('请输出独立的实体。')
         const actual=result.extents[i]
         if(actual.some((v,k)=>Math.abs(v-info.dimensions[i].size[k])>0.02)){
           throw Error('实际尺寸 '+actual.map(format).join(' × ')+' mm，和方案不符。')
         }
       }catch(e){
         if(!e.offline){
           part.repair=scripts[i].slice(0,3000)+'\nError: '+e.message
           scripts[i]=''
         }
         throw Error(part.name+'：'+e.message)
       }
     }
     const conflicts=result.conflicts.map(([a,b,v])=>plan.parts[a].name+' 与 '+plan.parts[b].name+' 重叠 '+v+' mm³')
     preview={result,code,originalCode,conflicts}
     say(conflicts.length?'检测到干涉：'+conflicts.join('；'):'已通过外形尺寸检查，未发现体积干涉。请核对内部特征及配合。')
     apply.hidden=false
     apply.textContent=conflicts.length?'带干涉载入检查':'应用到工作台'
     confirm.textContent='本机重新检查'
   }catch(e){say(e.message);confirm.textContent='确认并继续 · 还需 '+plan.parts.filter((_,i)=>!scripts[i]).length+' 次调用'}
   finally{lock(false)}
 }
 apply.onclick=()=>{
   if(!preview)return
   if(cm.getValue()!==preview.originalCode){say('工作台脚本已变化，请重新检查再应用。');return}
   clearProposal()
   replace(preview.code,plan.title||'工程师装配')
   show(preview.result,preview.code,true)
   apply.hidden=true
   say(preview.conflicts.length?'已载入检查，仍有干涉：'+preview.conflicts.join('；'):'已应用。修改上面的输入尺寸，再确认重算即可联动更新。')
 }
 return {setMode,plan:requestPlan,get active(){return active}}
}
