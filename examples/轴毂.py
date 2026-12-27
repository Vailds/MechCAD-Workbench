import cadquery as cq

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
result = hub.cut(slot)
