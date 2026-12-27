"""Takeoff and landing: which frames of a flight video show the drone on its platform or straight above it, still
facing the way it was parked (down the row), before it turns to a tree.

Height alone does not tell them: fruit is also picked at the platform's level and below. So the drone must first be seen
on the platform, when the video starts, ends, or (after a stop to fix something) in between; from there the frames count
until it turns or moves away. A video that never shows it there, as most middle segments, has none.
"""
import math

ON_PLATFORM_Z = 0.25  # metres: a video starts or ends on the platform when the drone is lower than this (it reads 0.1)
AWAY = 0.5  # metres sideways from the platform where the drone has left it
TURNED = 20  # degrees from its parked heading where the drone has turned to a tree
# In between, the drone is parked when it is where it started or ended, this close, for so many frames in a row:
SAME_PLACE, SAME_Z, SAME_HEADING, PARKED_FRAMES = 0.15, 0.05, 5, 30  # metres, metres, degrees, frames (1 s)


def frames(poses):
    """The numbers of the takeoff and landing frames, from every frame's pose (dataio/poses.py)."""
    known = [i for i, p in enumerate(poses) if p]
    if not known:
        return set()
    parked = [i for i in (known[0], known[-1]) if abs(poses[i][2]) < ON_PLATFORM_Z]
    found = set()
    for i in [*parked, *(m for p in parked for m in parked_again(poses, poses[p]))]:
        if i not in found:
            found |= around(poses, i)
    return found


def around(poses, i):
    """The frames before and after frame i, where the drone is parked, until it turns or moves away; frames without a
    pose go with their neighbours."""
    found = {i}
    for step in (1, -1):
        n = i + step
        while 0 <= n < len(poses) and (poses[n] is None or near(poses[n], poses[i], AWAY, TURNED)):
            found.add(n)
            n += step
    return found


def parked_again(poses, platform):
    """One frame of each time the drone stood on the platform (its pose there) long enough to be parked."""
    run, found = 0, []
    for i, p in enumerate(poses):
        still = p and near(p, platform, SAME_PLACE, SAME_HEADING) and abs(p[2] - platform[2]) < SAME_Z
        run = run + 1 if still else 0
        if run == PARKED_FRAMES:
            found.append(i)
    return found


def near(p, q, metres, degrees):
    """Whether two poses are this close sideways and in heading."""
    return math.dist(p[:2], q[:2]) <= metres and abs((p[3] - q[3] + 180) % 360 - 180) <= degrees
