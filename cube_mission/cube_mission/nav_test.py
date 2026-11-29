import math

import rclpy
from rclpy.signals import SignalHandlerOptions
from geometry_msgs.msg import PoseStamped
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult


def poz_olustur(nav, x, y, yaw_derece):
    poz = PoseStamped()
    poz.header.frame_id = 'map'
    poz.header.stamp = nav.get_clock().now().to_msg()
    poz.pose.position.x = x
    poz.pose.position.y = y
    yaw = math.radians(yaw_derece)
    poz.pose.orientation.z = math.sin(yaw / 2.0)
    poz.pose.orientation.w = math.cos(yaw / 2.0)
    return poz


def main(args=None):
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)
    nav = BasicNavigator()

    nav.setInitialPose(poz_olustur(nav, -2.4, -1.4, 0.0))
    nav.waitUntilNav2Active()

    hedef = poz_olustur(nav, -2.25, 0.0, 0.0)
    nav.get_logger().info('Yesil kup bekleme noktasina gidiliyor: (-2.25, 0.00)')
    nav.goToPose(hedef)

    try:
        while not nav.isTaskComplete():
            geri_bildirim = nav.getFeedback()
            if geri_bildirim:
                nav.get_logger().info(
                    f'Kalan mesafe: {geri_bildirim.distance_remaining:.2f} m',
                    throttle_duration_sec=1.0)
    except KeyboardInterrupt:
        nav.get_logger().warn('Ctrl+C: gorev iptal ediliyor')
        nav.cancelTask()

    sonuc = nav.getResult()
    if sonuc == TaskResult.SUCCEEDED:
        nav.get_logger().info('Hedefe varildi!')
    elif sonuc == TaskResult.CANCELED:
        nav.get_logger().warn('Gorev iptal edildi.')
    else:
        nav.get_logger().error('Hedefe gidilemedi!')

    nav.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
