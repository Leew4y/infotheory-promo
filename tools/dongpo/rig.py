"""Su Shi's figure for the 3D film: the measurements both anim.py (outside Blender) and bl_film.py (inside) use, and
the small vector maths for placing his arms. Plain Python (no numpy, no bpy), so both sides import the same numbers.

Frames, as Blender composes them: root = translate(x, y, 0) . rotZ(yaw); upper body = root . translate(0, 0, hip)
. rotX(lean); head = upper . translate(0, 0, NECK) . rotXYZ(head). He faces -y (the camera); "side +1" is the arm on
the +x side of the screen. Arms are not parented: their three points (shoulder, elbow, hand) are worked out here with
a two-bone solve and the sleeve pieces placed on them.
"""
import math

SEAT = (0.0, -1.25)            # where he sits (x, y), behind the desk
STAND = (0.95, -0.95)          # where he stands to lift a string: behind the desk's right end, near the post
HIP_SEAT, HIP_STAND = 0.54, 0.74
NECK = 0.56                    # hip -> neck pivot
HEAD_C = 0.16                  # neck pivot -> centre of the head
HR = 0.165                     # head radius
SHOULDER = (0.17, -0.02, 0.48)  # in the upper body's frame, x mirrored per side
UPPER, FORE = 0.25, 0.27       # shoulder -> elbow, elbow -> centre of the hand
FORK_LEN = 1.70                # the picture fork: crotch to butt


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def mul(a, k):
    return tuple(x * k for x in a)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def norm(a):
    n = math.sqrt(dot(a, a))
    return tuple(x / n for x in a) if n > 1e-9 else (0.0, 0.0, 1.0)


def length(a):
    return math.sqrt(dot(a, a))


def lerp(a, b, k):
    """Numbers, or tuples of numbers or of tuples (element by element)."""
    if isinstance(a, (int, float)):
        return a + (b - a) * k
    return tuple(lerp(x, y, k) for x, y in zip(a, b))


def rot_x(v, a):
    c, s = math.cos(a), math.sin(a)
    return (v[0], c * v[1] - s * v[2], s * v[1] + c * v[2])


def rot_z(v, a):
    c, s = math.cos(a), math.sin(a)
    return (c * v[0] - s * v[1], s * v[0] + c * v[1], v[2])


def body_point(root, yaw, hip, lean, local):
    """World position of a point given in the upper body's frame."""
    return add((root[0], root[1], 0.0), rot_z(add((0.0, 0.0, hip), rot_x(local, lean)), yaw))


def shoulder(root, yaw, hip, lean, side):
    return body_point(root, yaw, hip, lean, (side * SHOULDER[0], SHOULDER[1], SHOULDER[2]))


def head_centre(root, yaw, hip, lean):
    return body_point(root, yaw, hip, lean, (0.0, 0.0, NECK + HEAD_C))


def ik(s, t, pole):
    """Two-bone solve: shoulder s, hand target t (pulled in to reach if too far), elbow bent towards pole.
    Returns (elbow, hand)."""
    d = sub(t, s)
    dist = length(d)
    reach = UPPER + FORE - 1e-4
    if dist > reach:
        t = add(s, mul(d, reach / dist))
        d = sub(t, s)
        dist = reach
    dist = max(dist, abs(UPPER - FORE) + 1e-3)
    u = norm(d)
    a = (UPPER ** 2 - FORE ** 2 + dist ** 2) / (2 * dist)
    h = math.sqrt(max(UPPER ** 2 - a ** 2, 0.0))
    p = sub(pole, s)
    w = norm(sub(p, mul(u, dot(p, u))))
    return add(add(s, mul(u, a)), mul(w, h)), t
