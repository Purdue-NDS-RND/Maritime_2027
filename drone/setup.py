from setuptools import find_packages, setup
from glob import glob

setup(
    name="maritime_perception", version="0.1.0", python_requires=">=3.10",
    packages=find_packages(),
    package_data={"maritime_perception": ["schemas/*.json", "config/*.json", "config/*.yaml"],
                  "perception_synthetic": ["scenarios/*.json"]},
    install_requires=[line.strip() for line in open("requirements.txt") if line.strip()],
    data_files=[("share/ament_index/resource_index/packages", ["resource/maritime_perception"]),
                ("share/maritime_perception", ["package.xml"]),
                ("share/maritime_perception/launch", glob("launch/*.launch.py")),
                ("share/maritime_perception/config", glob("maritime_perception/config/*"))],
    entry_points={"console_scripts": ["perception_replay=maritime_perception.replay:main",
                                      "perception_ros=maritime_perception.adapters.ros_node:main",
                                      "perception_imu=maritime_perception.adapters.imu_listener:main",
                                      "image_grabber=maritime_perception.adapters.image_grabber:main",
                                      "perception_async_test=maritime_perception.async_test:main",
                                      "perception_diagnostics=maritime_perception.diagnostic_dashboard:main",
                                      "perception_bag_audit=maritime_perception.adapters.rosbag_audit:main",
                                      "perception_mavros_pose=maritime_perception.adapters.mavros_pose:main",
                                      "perception_source_check=maritime_perception.adapters.hardware_source_check:main"]},
    maintainer="Maritime", maintainer_email="maintainer@example.com",
    description="Input-independent aerial object geolocation and uncertainty",
    license="Proprietary",
)
