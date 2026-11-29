import math

import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry


class OdomPrinter(Node):

    def __init__(self):
        super().__init__('odom_printer')
        self.subscription = self.create_subscription(
            Odometry,
            '/odom',
            self.odom_callback,
            10)
        self.get_logger().info('odom_printer basladi, /odom dinleniyor...')

    def odom_callback(self, msg):
        x = msg.pose.pose.position.x
        y = msg.pose.pose.position.y
        q = msg.pose.pose.orientation
        yaw = 2.0 * math.atan2(q.z, q.w)
        yaw = math.atan2(math.sin(yaw), math.cos(yaw))
        yaw_derece = math.degrees(yaw)
        self.get_logger().info(
            f'x={x:.2f} m   y={y:.2f} m   yaw={yaw_derece:.1f} derece',
            throttle_duration_sec=0.5)


def main(args=None):
    rclpy.init(args=args)
    node = OdomPrinter()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
