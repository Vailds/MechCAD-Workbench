const el=id=>document.getElementById(id)
const modes={center:'中心对齐',start:'起始端齐平',end:'末端齐平',stack:'端面相接'}
const key='mechAssemblyPair'
const sample={
 A:'生成一根实心圆轴，直径 16 mm，长度 60 mm，沿 Z 轴拉伸。',
 B:'生成一个轴套，外径 32 mm，内径 17 mm，长 24 mm。用同一草图两个同心圆拉伸，沿 Z 轴通孔。'
}

// Check simple cylindrical descriptions against the actual B-rep, not the generated text.
export function checkRoundPart(prompt,data){
 if(!/实心圆轴|实心圆柱|轴套|套筒/.test(prompt)||/倒角|圆角|键槽|台阶|锥|螺纹|横孔|盲孔|法兰|凸|凹|切口|开槽|阵列|英寸|厘米/.test(prompt))return
 const get=pattern=>Number(prompt.match(pattern)?.[1])
 const diameter=get(/(?:外径|直径)\s*(?:为|=|：)?\s*(\d+(?:\.\d+)?)/)
 const length=get(/长(?:度)?\s*(?:为|=|：)?\s*(\d+(?:\.\d+)?)/)
 const bore=/套/.test(prompt)?get(/内径\s*(?:为|=|：)?\s*(\d+(?:\.\d+)?)/):0
 if(!(diameter>bore&&bore>=0&&length>0))return
 const dims=[diameter,diameter,length]
 const axis=prompt.match(/沿\s*([xyz])\s*轴/i)?.[1]?.toLowerCase()
 const measured=[...data.size]
 if(axis){
   dims[2]=diameter
   dims['xyz'.indexOf(axis)]=length
 }else{
   dims.sort((a,b)=>a-b)
   measured.sort((a,b)=>a-b)
 }
 const expected=Math.PI*(diameter**2-bore**2)*length/4
 if(dims.some((v,i)=>Math.abs(v-measured[i])>0.01)||Math.abs(data.volume-expected)>expected*0.0001){
   throw Error('尺寸或体积不符。预期外形 '+dims.join(' × ')+' mm，实际 '+measured.map(v=>+v.toFixed(2)).join(' × ')+' mm。请使用同心圆一次拉伸，核对直径和通孔。')
 }
}

// Scope each script separately so both parts can use the same parameter names.
function component(id,code){
 const lines=code.trim().split('\n').map(line=>'    '+line).join('\n')
 return `def build_${id}():
${lines}
    return result.solids().val()
`
}

export function pairScript(a,b,axis,mode,gap,fuse){
 const coords=['x','y','z'].map(c=>{
   const mid=p=>`(bounds_${p}.${c}min + bounds_${p}.${c}max) / 2`
   if(c===axis && mode!=='center'){
     const edge=mode==='start'?'min':'max'
     return `bounds_a.${c}${edge} - bounds_b.${c}${mode==='end'?'max':'min'} + offset`
   }
   return mid('a')+' - '+mid('b')+(c===axis?' + offset':'')
 })
 const output=fuse?'result = part_a.fuse(part_b).clean()':`result = cq.Assembly(name="pair")
result.add(part_a, name="part_A")
result.add(part_b, name="part_B")`
 return `import cadquery as cq

# 沿 ${axis.toUpperCase()} 轴 · ${modes[mode]} · 正值向正方向移动 B（mm）
offset = ${gap}

${component('a',a)}
${component('b',b)}
part_a = build_a()
part_b = build_b()
bounds_a = part_a.BoundingBox()
bounds_b = part_b.BoundingBox()
part_b = part_b.translate((
    ${coords.join(',\n    ')}
))
${output}
`
}

export function assemblyDialog({modal,post,cm,replace,show,dlg,current,setPanel,clearProposal,trusted,selectTarget}){
 if(trusted){modal('分步装配','<p>请用普通本机模式打开分步装配。</p>');return}
 const pair=JSON.parse(localStorage.getItem(key)||'{}')
 modal('分步装配',`<section id="pair">
 <p>分别运行并确认两个单实体脚本，再把当前工作台的结果存入 A 或 B。两个零件可以使用同名参数。</p>
 <div id="slots"></div>
 <div class="pairChoices">
 <label>对齐轴<select id="pairAxis"><option value="z">Z 轴</option><option value="x">X 轴</option><option value="y">Y 轴</option></select></label>
 <label>沿轴定位<select id="pairMode">${Object.entries(modes).map(([v,n])=>'<option value="'+v+'">'+n+'</option>').join('')}</select></label>
 </div>
 <label>轴向偏移（mm）<input id="pairGap" type="number" step="any" value="0"></label>
 <label><input id="pairFuse" type="checkbox">合并为一个实体</label>
 <p>按外形包围盒中心对齐，适合轴线已平行的零件。正偏移沿所选轴正向移动 B。应用后可撤销。</p>
 <div id="pairInfo" role="status"></div>
 <button class="primary" id="pairBuild">检查并装配</button></section>`)
 const info=el('pairInfo')
 function refresh(){
   el('pairBuild').disabled=!pair.A||!pair.B
   for(const id of ['A','B']){
     const part=pair[id]
     el('desc'+id).textContent=part?part.name+' · '+part.size.map(n=>+n.toFixed(2)).join(' × ')+' mm':'等待载入'
     el('load'+id).disabled=!part
     el('save'+id).textContent=part?'替换 '+id:'存为 '+id
   }
 }
 for(const id of ['A','B']){
   const row=document.createElement('div')
   row.className='pairSlot'
   row.innerHTML=`<strong>零件 ${id}</strong><span id="desc${id}"></span>
   <div><button id="save${id}"></button><button id="load${id}">载入编辑</button><button id="ask${id}">AI 生成 ${id}</button></div>`
   el('slots').append(row)
   el('save'+id).onclick=async()=>{
     const code=cm.getValue()
     if(!/^result\s*=(?!=)/m.test(code)||/\b(?:show_object|show)\s*\(|\bcq\.Assembly\s*\(/.test(code)){
       info.textContent='请用 result = cq.Workplane(...) 输出一个零件，移除 show_object 和装配语句。'
       return
     }
     const save=el('save'+id)
     save.disabled=true
     info.textContent='正在检查零件 '+id+'…'
     try{
       const data=await post('build',{code,preview:true})
       if(data.count!==1)throw Error('每个位置只接受一个独立实体。')
       if(!dlg.open||!row.isConnected||code!==cm.getValue())return
       const part={code,size:data.size,name:current}
       localStorage.setItem(key,JSON.stringify({...pair,[id]:part}))
       pair[id]=part
       refresh()
       info.textContent='已保存 '+id+'。'+(pair.A&&pair.B?'请选择装配位置。':'请继续生成另一个零件。')
     }catch(e){info.textContent=e.message}
     finally{save.disabled=false}
   }
   el('load'+id).onclick=()=>{
     dlg.close()
     selectTarget('')
     clearProposal()
     replace(pair[id].code,pair[id].name)
     el('run').click()
   }
   el('ask'+id).onclick=()=>{
     dlg.close()
     clearProposal()
     setPanel(true)
     selectTarget(id)
     el('prompt').value=sample[id]
     el('prompt').select()
   }
 }
 refresh()
 el('pairBuild').onclick=async()=>{
   const gap=el('pairGap').valueAsNumber
   if(!Number.isFinite(gap)){info.textContent='请填写轴向偏移。';return}
   const fuse=el('pairFuse').checked
   const code=pairScript(pair.A.code,pair.B.code,el('pairAxis').value,el('pairMode').value,gap,fuse)
   const original=cm.getValue()
   const panel=el('pair')
   panel.inert=true
   info.textContent='正在检查实体和干涉…'
   try{
     const data=await post('build',{code,preview:true})
     if(!dlg.open||!panel.isConnected||original!==cm.getValue())return
     if(data.count!==(fuse?1:2))throw Error('合并需要两件有共同接触面或重叠体积，请调整偏移量。')
     dlg.close()
     selectTarget('')
     clearProposal()
     replace(code,fuse?'组合体 A + B':'装配体 A + B')
     show(data,code,true)
   }catch(e){info.textContent=e.message}
   finally{panel.inert=false}
 }
}
