import cadquery as cq

outer_d = 50
height = 80

assert min(outer_d, height) > 0, "直径和高度必须大于零"

result = (
    cq.Workplane("XY")
    .circle(outer_d / 2)
    .extrude(height)
)
