import cadquery as cq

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

result = base.union(wall)
