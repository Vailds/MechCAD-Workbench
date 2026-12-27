import cadquery as cq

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
)
