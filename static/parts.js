export const parts={
'组合体 · 双筋轴承支座':`import cadquery as cq

# 底板、立板、轴承座和两块三角筋，合并为一个实体
base_l = 110
base_w = 76
base_t = 10
plate_t = 12
axis_h = 52
seat_d = 48
seat_w = 32
bore_d = 26
rib_t = 6
mount_d = 8

base = cq.Workplane("XY").box(base_l, base_w, base_t, centered=(True, True, False))
base = base.faces(">Z").workplane().rect(base_l-20, base_w-20, forConstruction=True).vertices().hole(mount_d)
plate = cq.Workplane("XY").box(seat_d, plate_t, axis_h, centered=(True, True, False))
seat = cq.Workplane("XZ").center(0, axis_h).circle(seat_d/2).extrude(seat_w/2, both=True)
result = base.union(plate).union(seat)
for side in [-1, 1]:
    outline = [(0, base_t), (base_w/2-4, base_t), (0, axis_h)]
    rib = cq.Workplane("YZ").polyline(outline).close().extrude(rib_t)
    result = result.union(rib.translate((side*seat_d/3-rib_t/2, 0, 0)))
hole = cq.Workplane("XZ").center(0, axis_h).circle(bore_d/2).extrude(base_w, both=True)
result = result.cut(hole)`,
'装配体 · 滚轮与轴套':`import cadquery as cq

# 五个独立零件。轴向间距为 0 时装配，调大可查看各零件
shaft_d = 16
shaft_l = 64
wheel_d = 56
wheel_w = 24
sleeve_d = 24
washer_t = 3
clearance = 0.2
spacing = 0

def ring(outer, inner, width):
    return cq.Workplane("XY").circle(outer/2).circle(inner/2).extrude(width)

shaft = cq.Workplane("XY").circle(shaft_d/2).extrude(shaft_l)
shaft = shaft.translate((0, 0, -shaft_l/2))
sleeve = ring(sleeve_d, shaft_d+clearance, wheel_w)
wheel = ring(wheel_d, sleeve_d+clearance, wheel_w)
washer = ring(sleeve_d+8, shaft_d+clearance, washer_t)
result = cq.Assembly(name="roller")
result.add(shaft, name="shaft")
result.add(sleeve.translate((0, 0, -wheel_w/2 + spacing)), name="sleeve")
result.add(wheel.translate((0, 0, -wheel_w/2 + 2*spacing)), name="wheel")
result.add(washer.translate((0, 0, -wheel_w/2-washer_t-clearance-spacing)), name="lower_washer")
result.add(washer.translate((0, 0, wheel_w/2+clearance+3*spacing)), name="upper_washer")`,
'法兰盘':`import cadquery as cq

# 法兰盘参数 (mm)
outer_d = 120
inner_d = 42
height = 18
hub_d = 68
hub_h = 14
bolt_pcd = 94
hole_d = 9
hole_count = 8
counter_d = 15
counter_depth = 5
bevel = 1

import math
assert 0 < inner_d < hub_d - 4 * bevel, "凸台壁厚不足，请减小内孔或倒角"
assert 0 < bevel < min(height / 2, hub_h), "倒角过大或高度不足"
assert 0 < hole_d < counter_d, "沉孔直径必须大于通孔直径"
assert 0 < counter_depth < height, "沉孔深度必须小于底板厚度"
assert hub_d + counter_d < bolt_pcd < outer_d - counter_d - 2 * bevel, "沉孔与凸台或外缘相交，请调整分布圆或外径"
assert 2 <= hole_count <= 500, "孔数应为 2 至 500 的整数"
assert counter_d < bolt_pcd * math.sin(math.pi / hole_count), "相邻沉孔重叠，请减小孔数或孔径"

# 创建法兰基体
base = (
    cq.Workplane("XY")
    .circle(outer_d / 2)
    .extrude(height)
    .edges().chamfer(bevel)
)

# 顶部凸台与中心孔
body = (
    base.faces(">Z").workplane()
    .circle(hub_d / 2)
    .extrude(hub_h)
    .faces(">Z").workplane()
    .hole(inner_d)
    .faces(">Z").edges()
    .chamfer(bevel)
)

# 环形沉孔阵列
result = (
    body.faces(">Z")
    .workplane(offset=-hub_h)
    .polarArray(bolt_pcd / 2,
                0, 360, hole_count)
    .cboreHole(hole_d, counter_d, counter_depth)
)`,
'阶梯轴':`import cadquery as cq

# 轴径与长度 (mm)
shaft_d = 32
middle_d = 56
length = 150
end_len = 40
bevel = 1
shoulder_bevel = 1.5

assert 0 < bevel < min(shaft_d / 2, end_len), "轴端倒角超过轴半径或轴端长度"
assert 0 < shoulder_bevel < (middle_d - shaft_d) / 2, "中段直径需要大于轴径并留出倒角"
assert 2 * (end_len + shoulder_bevel) < length, "总长不足，请缩短两侧轴端"

# 轴体
axis = (
    cq.Workplane("YZ")
    .circle(shaft_d / 2)
    .extrude(length)
    .edges().chamfer(bevel)
)

# 中间轴肩
shoulder = (
    cq.Workplane("YZ")
    .workplane(offset=end_len)
    .circle(middle_d / 2)
    .extrude(length - 2 * end_len)
    .edges().chamfer(shoulder_bevel)
)

result = axis.union(shoulder)`,
'L 型支架':`import cadquery as cq

# 支架尺寸 (mm)
length = 90
width = 64
height = 72
thickness = 10
hole_d = 10
spacing_x = 42
spacing_y = 38
wall_hole = 28

assert 0 < thickness < min(height, length), "板厚超过限值"
assert 0 < hole_d < min(spacing_x, spacing_y), "孔径必须小于孔距"
assert spacing_x + hole_d + 2 * thickness < length, "安装孔靠近立板，请减小纵向孔距"
assert spacing_y + hole_d < width, "安装孔超出底板宽度"
assert 0 < wall_hole < min(width, height - 2 * thickness), "立板孔过大或板高不足"

base = (
    cq.Workplane("XY")
    .box(length, width, thickness)
    .faces(">Z").workplane()
    .rect(spacing_x, spacing_y, forConstruction=True)
    .vertices().hole(hole_d)
)
wall = (
    cq.Workplane("XY")
    .box(thickness, width, height)
    .faces(">X").workplane()
    .hole(wall_hole)
    .translate((
        (thickness - length) / 2,
        0, (height - thickness) / 2
    ))
)

result = base.union(wall)`,
'轴套':`import cadquery as cq

outer_d = 60
inner_d = 40
height = 80
bevel = 1

assert 0 < inner_d < outer_d, "内径必须小于外径"
assert 0 < bevel < min((outer_d - inner_d) / 4, height / 2), "倒角太大，请减小倒角或增加壁厚"

result = (
    cq.Workplane("XY")
    .circle(outer_d / 2)
    .circle(inner_d / 2)
    .extrude(height)
    .edges("%Circle").chamfer(bevel)
)`,
'安装板':`import cadquery as cq

length = 120
width = 80
height = 15
hole_d = 10
corner = 8
margin = 12

assert height > 0, "板厚必须大于零"
assert 0 < corner <= margin, "圆角半径应在孔边距以内"
assert 0 < hole_d < 2 * margin, "孔径超过允许边距"
assert 2 * margin + hole_d < min(length, width), "板面太小，孔位重叠"

result = (
    cq.Workplane("XY")
    .box(length, width, height)
    .edges("|Z").fillet(corner)
    .faces(">Z").workplane()
    .rect(length - 2 * margin, width - 2 * margin,
          forConstruction=True)
    .vertices().hole(hole_d)
)`,
'圆柱':`import cadquery as cq

outer_d = 50
height = 80

assert min(outer_d, height) > 0, "直径和高度必须大于零"

result = (
    cq.Workplane("XY")
    .circle(outer_d / 2)
    .extrude(height)
)`}
export const labels={outer_d:'外径',inner_d:'内径',height:'高度|厚度|厚|高',hub_d:'凸台直径',hub_h:'凸台高度',bolt_pcd:'分布圆直径|孔距圆直径',hole_d:'孔径|孔直径',hole_count:'孔数|孔数量',length:'总长|长度|长',width:'宽度|宽',thickness:'厚度|厚',shaft_d:'轴径',middle_d:'中间直径',end_len:'轴端长度'}
parts['轴毂']=`import cadquery as cq

# 轴毂 · 示例尺寸 (mm)
outer_d = 80
inner_d = 30
length = 50
key_w = 8
key_depth = 3.3
bevel = 1

assert 0 < inner_d < outer_d, "请检查轴孔和外径"
assert 0 < bevel < min((outer_d - inner_d) / 4, length / 2), "请减小倒角或增加壁厚"
assert 0 < key_w < inner_d, "键槽宽度需要小于轴孔直径"
assert key_depth > 0, "键槽深度必须大于零"
assert key_w ** 2 + (inner_d + 2 * key_depth) ** 2 < (outer_d - 2 * bevel) ** 2, "键槽将切穿外壁，请减小槽深或槽宽"

# 轮毂主体与轴孔
hub = (
    cq.Workplane("XY")
    .circle(outer_d / 2)
    .circle(inner_d / 2)
    .extrude(length)
    .edges("%Circle")
    .chamfer(bevel)
)

# 内孔贯通键槽
slot = (
    cq.Workplane("XY")
    .box(key_w, inner_d / 2 + key_depth,
         length + 2)
    .translate((0,
        inner_d / 4 + key_depth / 2,
        length / 2))
)
result = hub.cut(slot)`
parts['长方体']=`import cadquery as cq

length = 80
width = 60
height = 30
assert min(length, width, height) > 0, "长宽高必须大于零"
result = cq.Workplane("XY").box(
    length, width, height
)`
parts['球体']=`import cadquery as cq

outer_d = 60
assert outer_d > 0, "直径必须大于零"
result = cq.Workplane("XY").sphere(outer_d / 2)`
Object.assign(labels,{key_w:'键槽宽度|键槽宽|键宽',key_depth:'键槽深度|键槽深|键深',bevel:'倒角'})

Object.assign(labels,{
 counter_d:'沉孔直径',counter_depth:'沉孔深度',shoulder_bevel:'轴肩倒角',
 spacing_x:'横向孔距',spacing_y:'纵向孔距',wall_hole:'立板孔径',corner:'圆角半径',margin:'孔中心边距',
 teeth:'齿数',module:'模数',pressure:'压力角',bore:'中心孔径',flank_samples:'单侧采样数',arc_samples:'圆弧分段数'
})
parts['渐开线齿轮']=`import cadquery as cq
import math

teeth = 24
module = 2
pressure = 20
thickness = 8
bore = 12
flank_samples = 6
arc_samples = 2

assert 18 <= teeth <= 38, "此示例支持 18 到 38 齿"
assert 0 < module < 100, "请检查模数"
assert 15 <= pressure <= 22, "此示例压力角范围为 15 到 22 度"
assert 0 < bore < module * (teeth - 2.5), "孔径须小于齿根圆直径"
assert thickness > 0, "齿宽必须大于零"
assert 3 <= flank_samples <= 15, "每侧采样数范围为 3 至 15"
assert 2 <= arc_samples <= 6, "圆弧分段数范围为 2 至 6"
alpha = math.radians(pressure)
pitch_radius = module * teeth / 2
base_radius = pitch_radius * math.cos(alpha)
tip_radius = pitch_radius + module
root_radius = pitch_radius - 1.25 * module
assert root_radius < base_radius, "齿根超出基圆，请减少齿数或压力角"
tooth_pitch = math.tau / teeth
base_half_angle = tooth_pitch / 4 + math.tan(alpha) - alpha
end_t = math.sqrt((tip_radius / base_radius)**2 - 1)
tip_half_angle = base_half_angle - end_t + math.atan(end_t)

points = []
for tooth in range(teeth):
    center = tooth * tooth_pitch
    angle = center - base_half_angle
    points.append((root_radius * math.cos(angle), root_radius * math.sin(angle)))

    for sample in range(flank_samples + 1):
        t = end_t * sample / flank_samples
        radius = base_radius * math.sqrt(1 + t*t)
        angle = center - base_half_angle + t - math.atan(t)
        points.append((radius * math.cos(angle), radius * math.sin(angle)))

    for sample in range(1, arc_samples):
        angle = center - tip_half_angle + 2 * tip_half_angle * sample / arc_samples
        points.append((tip_radius * math.cos(angle), tip_radius * math.sin(angle)))

    for sample in range(flank_samples, -1, -1):
        t = end_t * sample / flank_samples
        radius = base_radius * math.sqrt(1 + t*t)
        angle = center + base_half_angle - t + math.atan(t)
        points.append((radius * math.cos(angle), radius * math.sin(angle)))

    angle = center + base_half_angle
    points.append((root_radius * math.cos(angle), root_radius * math.sin(angle)))
    for sample in range(1, arc_samples):
        angle = center + base_half_angle + (tooth_pitch - 2 * base_half_angle) * sample / arc_samples
        points.append((root_radius * math.cos(angle), root_radius * math.sin(angle)))

result = cq.Workplane("XY").polyline(points).close().extrude(thickness)
result = result.faces(">Z").workplane().hole(bore)`
Object.assign(labels,{od:'外径',id_d:'内径'})
Object.assign(labels,{base_l:'底板长',base_w:'底板宽',base_t:'底板厚',plate_t:'立板厚',axis_h:'轴线高度',seat_d:'座外径',seat_w:'座宽',bore_d:'孔径',rib_t:'筋厚',mount_d:'安装孔径',shaft_d:'轴径',shaft_l:'轴长',wheel_d:'滚轮外径',wheel_w:'滚轮宽度',sleeve_d:'轴套外径',washer_t:'垫圈厚度',clearance:'配合间隙',spacing:'轴向分解间距'})
Object.assign(labels,{helix:'螺旋角',thickness:'厚度',bore:'中心孔径'})
