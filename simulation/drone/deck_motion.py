"""Drive the recovery deck's horizontal prismatic joint in simulation time."""

import math
from threading import Event

from gz.msgs10.double_pb2 import Double
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.transport13 import Node


POSE_TOPIC = "/world/iris_competition/pose/info"
DECK_TOPIC = "/iris/deck/drift_velocity"
EXCURSION_M = 1.10
PERIOD_S = 28.0


def main():
    node = Node()
    command = node.advertise(DECK_TOPIC, Double)
    started = None
    next_update = 0.0

    def move_deck(message):
        nonlocal started, next_update
        stamp = message.header.stamp
        now = stamp.sec + stamp.nsec / 1e9
        if started is None:
            # Keep the deck at home until the Iris is clear of it.
            if not any(pose.name == "iris" and pose.position.z > 1.4 for pose in message.pose):
                return
            started = now
            print(f"Deck started drifting at {now:.2f} s of simulation time")
        if now < next_update:
            return
        deck = next((pose for pose in message.pose if pose.name == "takeoff_platform"), None)
        if deck is None:
            return
        next_update = now + 0.05
        frequency = math.tau / PERIOD_S
        phase = frequency * (now - started)
        east = EXCURSION_M * (1 - math.cos(phase)) / 2
        velocity = EXCURSION_M * frequency * math.sin(phase) / 2
        # Track the curve without stopping between updates. Trim integration
        # error using the simulated deck position.
        velocity += east - deck.position.x
        command.publish(Double(data=max(-0.20, min(0.20, velocity))))

    if not node.subscribe(Pose_V, POSE_TOPIC, move_deck):
        raise RuntimeError(f"Could not subscribe to {POSE_TOPIC}")
    Event().wait()


if __name__ == "__main__":
    main()
