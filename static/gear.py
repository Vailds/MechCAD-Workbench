# 标准外齿轮 · mm · 正角右旋，负角左旋，0 为直齿
import cadquery as cq
import math

teeth = 24
module = 2
pressure = 20
thickness = 16
bore = 12
helix = 15

assert 12 <= teeth <= 160 and int(teeth) == teeth, "齿数须是 12 到 160 的整数"
assert 0 < module <= 100 and thickness > 0, "请检查法向模数和齿宽"
assert 14 <= pressure <= 25, "法向压力角须为 14 至 25 度"
assert -45 <= helix <= 45, "螺旋角绝对值过大"
beta = math.radians(helix)
alpha = math.atan(math.tan(math.radians(pressure)) / math.cos(beta))
pitch_r = teeth * module / (2 * math.cos(beta))
base_r = pitch_r * math.cos(alpha)
tip_r = pitch_r + module
root_r = pitch_r - 1.25 * module
assert 0 <= bore < 2 * root_r, "中心孔过大"
pitch = 2 * math.pi / teeth
half = pitch / 4 + math.tan(alpha) - alpha
start_t = math.sqrt(max(0, (root_r / base_r)**2 - 1))
end_t = math.sqrt((tip_r / base_r)**2 - 1)
root_angle = half - start_t + math.atan(start_t)
tip_angle = half - end_t + math.atan(end_t)
assert tip_angle > 0, "请调整齿数和压力角"
twist = math.degrees(thickness * math.tan(beta) / pitch_r)
assert abs(twist) < 90, "扭转过大，请减少齿宽或螺旋角"

def xy(r, a):
    return (r * math.cos(a), r * math.sin(a))

def flank(t, c, sign):
    r = base_r * math.sqrt(1 + t*t)
    angle = c + sign * (half - t + math.atan(t))
    return xy(r, angle)

profile = cq.Workplane("XY").moveTo(*xy(root_r, -root_angle))
for i in range(teeth):
    c = i * pitch
    if root_r < base_r:
        profile = profile.lineTo(*xy(base_r, c - root_angle))
    left = [flank(start_t + (end_t - start_t) * j / 8, c, -1) for j in range(1,9)]
    profile = profile.spline(left, includeCurrent=True)
    profile = profile.threePointArc(xy(tip_r, c), xy(tip_r, c + tip_angle))
    right = [flank(start_t + (end_t - start_t) * j / 8, c, 1) for j in range(7,-1,-1)]
    profile = profile.spline(right, includeCurrent=True)
    if root_r < base_r:
        profile = profile.lineTo(*xy(root_r, c + root_angle))
    profile = profile.threePointArc(xy(root_r, c + pitch/2), xy(root_r, c + pitch - root_angle))

profile = profile.close()
if helix == 0:
    result = profile.extrude(thickness)
else:
    result = profile.twistExtrude(thickness, twist)
if bore > 0:
    result = result.faces(">Z").workplane().hole(bore)
