import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    gazebo_dir = get_package_share_directory('cube_gazebo')
    nav_dir = get_package_share_directory('cube_navigation')

    gui_arg = DeclareLaunchArgument(
        'gui', default_value='true', choices=['true', 'false'],
        description='Gazebo arayuzunu ac (false: sadece sunucu)')

    simulasyon = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(gazebo_dir, 'launch', 'simulation.launch.py')),
        launch_arguments={'gui': LaunchConfiguration('gui')}.items())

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
        gui_arg,
        simulasyon,
        TimerAction(period=8.0, actions=[navigasyon, algilayici]),
    ])
