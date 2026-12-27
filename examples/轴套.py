import cadquery as cq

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
)
