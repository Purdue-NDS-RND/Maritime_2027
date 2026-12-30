"""Host ROS process. Shares only a local directory with the FastAPI container."""

import argparse
from pathlib import Path

import rclpy

from shared.link.ros import Receiver


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default="log/runs", type=Path)
    parser.add_argument("--domain", default=42, type=int)
    args = parser.parse_args()
    rclpy.init(args=[], domain_id=args.domain)
    node = rclpy.create_node("maritime_gcs_receiver")
    try:
        Receiver(args.root, node)
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
