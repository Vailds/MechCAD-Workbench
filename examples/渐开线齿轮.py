import cadquery as cq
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
result = result.faces(">Z").workplane().hole(bore)
