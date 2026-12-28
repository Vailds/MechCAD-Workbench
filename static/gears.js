const parameters = [
  ['teeth','齿数',24,/齿数|teeth|\bz/i],
  ['module','法向模数 (mm)',2,/模数|module|\bm/i],
  ['pressure','法向压力角 (°)',20,/压力角/i],
  ['thickness','齿宽 (mm)',16,/齿宽|厚度|厚/],
  ['bore','中心孔径 (mm)',0,/中心孔直径|中心孔径|中心孔|内径|轴孔|孔径/],
  ['helix','螺旋角 (°)',15,/螺旋角|螺旋升角|倾角/]
]

export function gearDialog({modal,post,cm,replace,show,dlg},prompt=''){
  const original=cm.getValue()
  const text=prompt.normalize('NFKC')
  const $=id=>document.getElementById(id)
  const editing=prompt&&$('editPart').checked&&original.includes('# 标准外齿轮')
  modal('齿轮设计 · 渐开线外齿轮',`
    <p id="gearNote"></p>
    <label>齿向<select id="hand"><option value="0">直齿</option><option value="1">右旋斜齿</option><option value="-1">左旋斜齿</option></select></label>
    <div id="gearInputs"></div>
    <p id="gearSummary"></p>
    <p>标准全齿高，零变位。齿根简化，供设计预览。未指定的尺寸请在生成前核对。</p>
    <button class="primary" id="makeGear">校验并载入脚本</button>`)
  $('gearNote').textContent=prompt?'使用参数化齿轮库。请确认识别的数值，关闭后可勾选模型自由编写。':'输入齿轮尺寸，生成后可在左侧调整参数。'
  const controls={}
  for(const [key,label,fallback,pattern] of parameters){
    const match=text.match(new RegExp('(?:'+pattern.source+')\\s*[为是改到成设=：:约]*\\s*(-?\\d+(?:\\.\\d+)?)','i'))
    const alt=key==='teeth'?text.match(/(\d+)\s*个?齿(?!数|宽|厚)/):null
    const field=document.createElement('label')
    const input=document.createElement('input')
    input.type='number'
    input.id='gear_'+key
    input.step=key==='teeth'?'1':'any'
    const old=editing?original.match(new RegExp('^'+key+' *= *(-?[0-9.]+)','m'))?.[1]:undefined
    input.value=match?.[1]??alt?.[1]??old??fallback
    field.append(label,input)
    $('gearInputs').append(field)
    controls[key]=input
  }
  const existingAngle=controls.helix.valueAsNumber
  $('hand').value=/直齿/.test(text)?'0':/左旋|左斜/.test(text)?'-1':/右旋/.test(text)?'1':
    (editing&&existingAngle<0)?'-1':/斜齿|螺旋|helical/i.test(text)||(editing&&existingAngle>0)?'1':'0'
  controls.helix.value=Math.abs(controls.helix.valueAsNumber)
  function dimensions(){
    const values={}
    for(const [k,input] of Object.entries(controls))values[k]=input.valueAsNumber
    values.helix*=Number($('hand').value)
    return values
  }
  function update(){
    controls.helix.parentElement.hidden=$('hand').value==='0'
    if(controls.helix.parentElement.hidden)controls.helix.value=15
    const g=dimensions()
    const d=g.module*g.teeth/Math.cos(g.helix*Math.PI/180)
    const twist=g.thickness*Math.tan(g.helix*Math.PI/180)*360/(Math.PI*d)
    $('gearSummary').textContent='分度圆 Ø'+d.toFixed(2)+' · 齿顶圆 Ø'+(d+2*g.module).toFixed(2)+' mm · 扭转 '+twist.toFixed(2)+'°'
  }
  $('gearInputs').oninput=update
  $('hand').onchange=update
  update()
  if(/内齿|锥齿|伞齿|人字齿|变位|蜗轮|键槽|齿条|螺栓孔|减重孔/.test(text)){
    $('gearNote').textContent='当前标准外齿轮工具无法覆盖全部要求。请关闭后选择模型自由编写。'
    $('makeGear').disabled=true
  }
  $('makeGear').onclick=async()=>{
    const button=$('makeGear'),note=$('gearNote')
    button.disabled=true
    try{
      const g=dimensions()
      if(!Object.values(g).every(Number.isFinite)||!Number.isInteger(g.teeth))throw Error('请填写完整参数，齿数须为整数。')
      if($('hand').value!=='0'&&controls.helix.valueAsNumber<=0)throw Error('斜齿轮请输入正的螺旋角，旋向由下拉框选择。')
      note.textContent='正在构建并检查两个端面的齿形…'
      const response=await fetch('/gear.py')
      if(!response.ok)throw Error('无法读取齿轮脚本')
      let code=await response.text()
      for(const [name,v] of Object.entries(g)){
        code=code.replace(new RegExp('^'+name+' = .+$','m'),name+' = '+v)
      }
      const data=await post('involute',{code})
      if(!dlg.open||!button.isConnected||original!==cm.getValue())return
      const title=g.teeth+' 齿 · '+$('hand').selectedOptions[0].textContent
      dlg.close()
      replace(code,title)
      show(data,code,true)
      $('status').textContent='齿轮库 · 两端各 '+g.teeth+' 齿已校验'
      $('editPart').checked=true
      $('prompt').value=''
    }catch(e){note.textContent=e.message}
    finally{button.disabled=false}
  }
}
