import cadquery as cq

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
)
