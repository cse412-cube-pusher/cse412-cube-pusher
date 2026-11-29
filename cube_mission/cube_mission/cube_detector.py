import math

import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from cv_bridge import CvBridge
from sensor_msgs.msg import Image, CameraInfo
from vision_msgs.msg import Detection2D, Detection2DArray, ObjectHypothesisWithPose


RENK_ARALIKLARI = {
    'red': [((0, 120, 50), (10, 255, 255)),
            ((170, 120, 50), (180, 255, 255))],
    'green': [((40, 120, 50), (80, 255, 255))],
    'blue': [((100, 120, 50), (130, 255, 255))],
}

CIZIM_RENKLERI = {'red': (0, 0, 255), 'green': (0, 255, 0), 'blue': (255, 0, 0)}

KUP_BOYU = 0.18
MIN_ALAN = 150


class CubeDetector(Node):

    def __init__(self):
        super().__init__('cube_detector')
        self.bridge = CvBridge()
        self.fx = 381.0
        self.cx = 320.0
        self.kernel = np.ones((5, 5), np.uint8)

        self.create_subscription(
            Image, '/camera/image_raw', self.goruntu_callback, 10)
        self.create_subscription(
            CameraInfo, '/camera/camera_info', self.info_callback, 10)
        self.det_pub = self.create_publisher(
            Detection2DArray, '/cube_detections', 10)
        self.debug_pub = self.create_publisher(
            Image, '/cube_detector/debug_image', 10)

        self.get_logger().info('cube_detector basladi')

    def info_callback(self, msg):
        self.fx = msg.k[0]
        self.cx = msg.k[2]

    def goruntu_callback(self, msg):
        bgr = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)

        dizi = Detection2DArray()
        dizi.header = msg.header
        ozet = []

        for renk, araliklar in RENK_ARALIKLARI.items():
            maske = np.zeros(hsv.shape[:2], dtype=np.uint8)
            for alt, ust in araliklar:
                parca = cv2.inRange(hsv, np.array(alt), np.array(ust))
                maske = cv2.bitwise_or(maske, parca)
            maske = cv2.morphologyEx(maske, cv2.MORPH_OPEN, self.kernel)

            konturlar, _ = cv2.findContours(
                maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if not konturlar:
                continue
            en_buyuk = max(konturlar, key=cv2.contourArea)
            if cv2.contourArea(en_buyuk) < MIN_ALAN:
                continue

            x, y, w, h = cv2.boundingRect(en_buyuk)
            merkez_u = x + w / 2.0
            merkez_v = y + h / 2.0

            aci = -math.atan((merkez_u - self.cx) / self.fx)
            mesafe = self.fx * KUP_BOYU / h

            det = Detection2D()
            det.header = msg.header
            det.id = renk
            det.bbox.center.position.x = merkez_u
            det.bbox.center.position.y = merkez_v
            det.bbox.size_x = float(w)
            det.bbox.size_y = float(h)
            hipotez = ObjectHypothesisWithPose()
            hipotez.hypothesis.class_id = renk
            hipotez.hypothesis.score = 1.0
            det.results.append(hipotez)
            dizi.detections.append(det)

            aci_derece = math.degrees(aci)
            ozet.append(f'{renk}: aci={aci_derece:+.1f} derece  mesafe~{mesafe:.2f} m')

            cizim = CIZIM_RENKLERI[renk]
            cv2.rectangle(bgr, (x, y), (x + w, y + h), cizim, 2)
            cv2.putText(bgr, f'{renk} {aci_derece:+.0f}', (x, max(y - 5, 15)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, cizim, 2)

        self.det_pub.publish(dizi)
        self.debug_pub.publish(self.bridge.cv2_to_imgmsg(bgr, encoding='bgr8'))

        if ozet:
            self.get_logger().info(' | '.join(ozet), throttle_duration_sec=1.0)


def main(args=None):
    rclpy.init(args=args)
    node = CubeDetector()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
