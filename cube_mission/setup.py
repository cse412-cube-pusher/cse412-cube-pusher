from setuptools import find_packages, setup
import os
from glob import glob

package_name = 'cube_mission'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='ahmet',
    maintainer_email='ahmet@todo.todo',
    description='TODO: Package description',
    license='TODO: License declaration',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
		'odom_printer = cube_mission.odom_printer:main',
                'drive_1m = cube_mission.drive_1m:main',
		'cube_detector = cube_mission.cube_detector:main',
                'nav_test = cube_mission.nav_test:main',
                'mission = cube_mission.mission:main',
        ],
    },
)
