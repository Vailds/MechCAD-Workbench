import cadquery as cq

length = 80
width = 60
height = 30
assert min(length, width, height) > 0, "长宽高必须大于零"
result = cq.Workplane("XY").box(
    length, width, height
)
