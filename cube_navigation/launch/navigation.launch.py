import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource


def generate_launch_description():
    nav_dir = get_package_share_directory('cube_navigation')
    nav2_dir = get_package_share_directory('nav2_bringup')

    map_file = os.path.join(nav_dir, 'maps', 'arena_v2.yaml')
    nav2_params = os.path.join(nav_dir, 'config', 'nav2_params.yaml')

    nav2 = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(nav2_dir, 'launch', 'bringup_launch.py')
        ),
        launch_arguments={
            'map': map_file,
            'params_file': nav2_params,
            'use_sim_time': 'true',
            'slam': 'False',
            'autostart': 'true',
        }.items(),
    )

    return LaunchDescription([nav2])
