import cadquery as cq

outer_d = 60
assert outer_d > 0, "直径必须大于零"
result = cq.Workplane("XY").sphere(outer_d / 2)
