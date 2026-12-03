import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():
    gazebo_dir = get_package_share_directory('cube_gazebo')
    nav_dir = get_package_share_directory('cube_navigation')

    simulasyon = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(gazebo_dir, 'launch', 'simulation.launch.py')))

    navigasyon = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(nav_dir, 'launch', 'navigation.launch.py')))

    algilayici = Node(
        package='cube_mission',
        executable='cube_detector',
        parameters=[{'use_sim_time': True}],
        output='screen',
    )

    return LaunchDescription([
        simulasyon,
        TimerAction(period=8.0, actions=[navigasyon, algilayici]),
    ])
