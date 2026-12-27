import cadquery as cq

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

result = axis.union(shoulder)
