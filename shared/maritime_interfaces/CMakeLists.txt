cmake_minimum_required(VERSION 3.8)
project(maritime_interfaces)
find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/SurveyObject.msg"
  "msg/SurveySnapshot.msg"
  "msg/LinkSample.msg")
ament_export_dependencies(rosidl_default_runtime)
ament_package()
