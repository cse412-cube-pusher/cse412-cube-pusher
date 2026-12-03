import math

import rclpy
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist


class Drive1m(Node):

    def __init__(self):
        super().__init__('drive_1m')

        self.declare_parameter('mesafe', 1.0)
        self.hedef_mesafe = self.get_parameter('mesafe').value

        self.tolerans = 0.01
        self.kp = 0.8
        self.max_hiz = 0.2
        self.min_hiz = 0.03

        self.baslangic_x = None
        self.baslangic_y = None
        self.x = None
        self.y = None
        self.bitti = False

        self.odom_sub = self.create_subscription(
            Odometry, '/odom', self.odom_callback, 10)
        self.cmd_pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.timer = self.create_timer(0.1, self.kontrol_dongusu)

        self.get_logger().info(
            f'drive_1m basladi, hedef {self.hedef_mesafe:.2f} m. Odom bekleniyor...')

    def odom_callback(self, msg):
        self.x = msg.pose.pose.position.x
        self.y = msg.pose.pose.position.y
        if self.baslangic_x is None:
            self.baslangic_x = self.x
            self.baslangic_y = self.y
            self.get_logger().info(
                f'Baslangic noktasi: x={self.x:.2f} y={self.y:.2f}')

    def kontrol_dongusu(self):
        if self.bitti or self.baslangic_x is None:
            return

        gidilen = math.hypot(self.x - self.baslangic_x,
                             self.y - self.baslangic_y)
        kalan = self.hedef_mesafe - gidilen

        komut = Twist()

        if kalan <= self.tolerans:
            self.cmd_pub.publish(komut)
            self.bitti = True
            self.get_logger().info(
                f'Hedefe varildi! Gidilen: {gidilen:.3f} m. Ctrl+C ile cikabilirsin.')
            return

        hiz = self.kp * kalan
        hiz = min(hiz, self.max_hiz)
        hiz = max(hiz, self.min_hiz)

        komut.linear.x = hiz
        self.cmd_pub.publish(komut)
        self.get_logger().info(
            f'gidilen={gidilen:.3f} m  kalan={kalan:.3f} m  hiz={hiz:.2f} m/s',
            throttle_duration_sec=0.5)

    def durdur(self):
        self.cmd_pub.publish(Twist())


def main(args=None):
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)
    node = Drive1m()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.durdur()
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
