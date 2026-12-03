import math
import threading
import time

import rclpy
from rclpy.node import Node
from rclpy.executors import SingleThreadedExecutor
from rclpy.signals import SignalHandlerOptions
from rclpy.time import Time
from geometry_msgs.msg import PoseStamped, Twist
from lifecycle_msgs.srv import GetState
from vision_msgs.msg import Detection2DArray
from tf2_ros import Buffer, TransformListener
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult


FX = 381.0
CX = 320.0
KUP_ONU = 0.23
BASLANGIC = (-2.4, -1.4, 0.0)

# Hiz ayarlari
ITME_HIZI = 0.22
ITME_KAZANC = 2.2
ITME_MAX_DONME = 0.6
YAKLAS_HIZI = 0.15
GERI_MESAFE = 0.3
GERI_HIZI = 0.2
HIZLI_DONME = 1.0
NAV2_ERKEN_BITIR = 0.12

GOREVLER = [
    {
        'renk': 'green',
        'kup': (-1.6, 0.0),
        'gecis': [],
        'bekleme': (-2.25, 0.0, 0.0),
        'itme_yolu': [(0.90, -0.06), (2.35, 0.0)],
    },
    {
        'renk': 'red',
        'kup': (-1.6, 1.2),
        'gecis': [(0.9, -0.4), (-0.35, 0.0), (-2.25, 0.45)],
        'bekleme': (-2.25, 1.2, 0.0),
        'itme_yolu': [(-1.0, 0.85), (-0.65, 0.05), (0.9, -0.3),
                      (1.6, -0.2), (2.35, 1.2)],
    },
    {
        'renk': 'blue',
        'kup': (-1.6, -1.2),
        'gecis': [(0.9, -0.4), (-0.35, -0.1), (-2.25, -0.5)],
        'bekleme': (-2.25, -1.2, 0.0),
        'itme_yolu': [(-1.0, -0.85), (-0.65, 0.0), (0.9, -0.4),
                      (1.6, -0.6), (2.35, -1.2)],
    },
]


def aci_duzelt(aci):
    return math.atan2(math.sin(aci), math.cos(aci))


def sinirla(deger, en_buyuk):
    return max(-en_buyuk, min(en_buyuk, deger))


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


class Gorev(Node):

    def __init__(self):
        super().__init__('mission')
        self.cmd_pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.create_subscription(
            Detection2DArray, '/cube_detections', self.algilama_callback, 10)
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.gorulen = {}

    def algilama_callback(self, msg):
        for det in msg.detections:
            self.gorulen[det.id] = (det.bbox.center.position.x, time.monotonic())

    def kup_acisi(self, renk):
        if renk not in self.gorulen:
            return None
        u, zaman = self.gorulen[renk]
        if time.monotonic() - zaman > 0.5:
            return None
        return -math.atan((u - CX) / FX)

    def konum(self):
        try:
            t = self.tf_buffer.lookup_transform('map', 'base_link', Time())
        except Exception:
            return None
        x = t.transform.translation.x
        y = t.transform.translation.y
        q = t.transform.rotation
        yaw = aci_duzelt(2.0 * math.atan2(q.z, q.w))
        return x, y, yaw

    def hiz_gonder(self, ileri, donme):
        komut = Twist()
        komut.linear.x = float(ileri)
        komut.angular.z = float(donme)
        self.cmd_pub.publish(komut)

    def dur(self):
        self.hiz_gonder(0.0, 0.0)

    def yone_don(self, hx, hy, tolerans_derece=12.0, zaman_asimi=20.0):
        baslangic = time.monotonic()
        while time.monotonic() - baslangic < zaman_asimi:
            poz = self.konum()
            if poz is None:
                time.sleep(0.05)
                continue
            x, y, yaw = poz
            hata = aci_duzelt(math.atan2(hy - y, hx - x) - yaw)
            if abs(hata) < math.radians(tolerans_derece):
                self.dur()
                return True
            self.hiz_gonder(0.0, sinirla(1.5 * hata, HIZLI_DONME))
            time.sleep(0.05)
        self.dur()
        return False

    def hizala(self, renk, zaman_asimi=40.0):
        self.get_logger().info(f'DURUM: HIZALA ({renk})')
        baslangic = time.monotonic()
        iyi_sayac = 0
        while time.monotonic() - baslangic < zaman_asimi:
            aci = self.kup_acisi(renk)
            if aci is None:
                iyi_sayac = 0
                self.hiz_gonder(0.0, 0.15)
            elif abs(aci) < math.radians(1.5):
                self.dur()
                iyi_sayac += 1
                if iyi_sayac >= 3:
                    self.get_logger().info(
                        f'Hizalandi, aci={math.degrees(aci):+.1f} derece')
                    return True
            else:
                iyi_sayac = 0
                donme = sinirla(1.0 * aci, 0.3)
                if abs(donme) < 0.05:
                    donme = math.copysign(0.05, donme)
                self.hiz_gonder(0.0, donme)
            time.sleep(0.05)
        self.dur()
        self.get_logger().error('HIZALA zaman asimi!')
        return False

    def yaklas(self, gorev, zaman_asimi=60.0):
        self.get_logger().info('DURUM: YAKLAS')
        kx, ky = gorev['kup']
        baslangic = time.monotonic()
        while time.monotonic() - baslangic < zaman_asimi:
            poz = self.konum()
            if poz is None:
                time.sleep(0.05)
                continue
            x, y, _ = poz
            mesafe = math.hypot(kx - x, ky - y)
            if mesafe <= KUP_ONU + 0.02:
                self.dur()
                self.get_logger().info(f'Kup U iticinin icinde (mesafe {mesafe:.2f} m)')
                return True
            aci = self.kup_acisi(gorev['renk'])
            donme = 0.0 if aci is None else sinirla(1.0 * aci, 0.3)
            self.hiz_gonder(YAKLAS_HIZI, donme)
            time.sleep(0.05)
        self.dur()
        self.get_logger().error('YAKLAS zaman asimi!')
        return False

    def it(self, gorev, zaman_asimi=150.0):
        self.get_logger().info('DURUM: IT')
        yol = gorev['itme_yolu']
        sira = 0
        baslangic = time.monotonic()
        while time.monotonic() - baslangic < zaman_asimi:
            poz = self.konum()
            if poz is None:
                time.sleep(0.05)
                continue
            x, y, yaw = poz
            px = x + KUP_ONU * math.cos(yaw)
            py = y + KUP_ONU * math.sin(yaw)

            hx, hy = yol[sira]
            dx = hx - px
            dy = hy - py
            mesafe = math.hypot(dx, dy)
            ileri_bilesen = dx * math.cos(yaw) + dy * math.sin(yaw)

            if mesafe < 0.04 or (ileri_bilesen < 0.0 and mesafe < 0.25):
                sira += 1
                if sira == len(yol):
                    self.dur()
                    self.get_logger().info(f'Kup teslim edildi: ({px:.2f}, {py:.2f})')
                    return True
                self.get_logger().info(f'Ara nokta gecildi, sonraki: {yol[sira]}')
                continue

            yon_hatasi = aci_duzelt(math.atan2(dy, dx) - yaw)
            hiz = ITME_HIZI
            if sira == len(yol) - 1:
                hiz = max(0.05, min(ITME_HIZI, 0.8 * mesafe))
            donme = sinirla(ITME_KAZANC * yon_hatasi, ITME_MAX_DONME)
            self.hiz_gonder(hiz, donme)
            self.get_logger().info(
                f'kup=({px:.2f}, {py:.2f})  hedef=({hx:.2f}, {hy:.2f})  kalan={mesafe:.2f} m',
                throttle_duration_sec=1.0)
            time.sleep(0.05)
        self.dur()
        self.get_logger().error('IT zaman asimi!')
        return False

    def geri_cekil(self, mesafe=GERI_MESAFE, zaman_asimi=30.0):
        self.get_logger().info('DURUM: GERI CEKIL')
        bas = None
        baslangic = time.monotonic()
        while time.monotonic() - baslangic < zaman_asimi:
            poz = self.konum()
            if poz is None:
                time.sleep(0.05)
                continue
            if bas is None:
                bas = poz
            gidilen = math.hypot(poz[0] - bas[0], poz[1] - bas[1])
            if gidilen >= mesafe:
                self.dur()
                return True
            self.hiz_gonder(-GERI_HIZI, 0.0)
            time.sleep(0.05)
        self.dur()
        return False


def nav2_hazir_bekle(nav, dugum_adi):
    istemci = nav.create_client(GetState, f'{dugum_adi}/get_state')
    while True:
        if istemci.wait_for_service(timeout_sec=1.0):
            gelecek = istemci.call_async(GetState.Request())
            rclpy.spin_until_future_complete(nav, gelecek, timeout_sec=2.0)
            sonuc = gelecek.result() if gelecek.done() else None
            if sonuc is not None and sonuc.current_state.label == 'active':
                nav.destroy_client(istemci)
                return
        nav.get_logger().info(f'{dugum_adi} bekleniyor...')
        time.sleep(1.0)


def gecis_pozlari(nav, gorev):
    noktalar = gorev['gecis']
    bx, by, byaw = gorev['bekleme']
    pozlar = []
    for i, (gx, gy) in enumerate(noktalar):
        if i + 1 < len(noktalar):
            sx, sy = noktalar[i + 1]
        else:
            sx, sy = bx, by
        yon = math.degrees(math.atan2(sy - gy, sx - gx))
        pozlar.append(poz_olustur(nav, gx, gy, yon))
    pozlar.append(poz_olustur(nav, bx, by, byaw))
    return pozlar


def sim_saniye(dugum):
    return dugum.get_clock().now().nanoseconds / 1e9


def gorevi_yap(nav, dugum, gorev):
    renk = gorev['renk']
    dugum.get_logger().info(f'========== {renk} kup basliyor ==========')
    sureler = []
    t = sim_saniye(dugum)

    def adim_bitti(ad):
        nonlocal t
        simdi = sim_saniye(dugum)
        sureler.append(f'{ad}={simdi - t:.1f}')
        t = simdi

    dugum.get_logger().info('DURUM: GIT (Nav2)')
    bx, by, _ = gorev['bekleme']
    ilk_nokta = gorev['gecis'][0] if gorev['gecis'] else (bx, by)
    dugum.yone_don(*ilk_nokta)

    pozlar = gecis_pozlari(nav, gorev)
    if len(pozlar) == 1:
        nav.goToPose(pozlar[0])
    else:
        nav.goThroughPoses(pozlar)
    erken_bitti = False
    while not nav.isTaskComplete():
        poz = dugum.konum()
        if poz is not None and math.hypot(bx - poz[0], by - poz[1]) < NAV2_ERKEN_BITIR:
            nav.cancelTask()
            erken_bitti = True
            break
    if not erken_bitti and nav.getResult() != TaskResult.SUCCEEDED:
        dugum.get_logger().error('Nav2 bekleme noktasina gidemedi!')
        return False
    dugum.dur()
    adim_bitti('GIT')

    dugum.yone_don(*gorev['kup'], tolerans_derece=8.0)
    if not dugum.hizala(renk):
        return False
    adim_bitti('HIZALA')
    if not dugum.yaklas(gorev):
        return False
    adim_bitti('YAKLAS')
    if not dugum.it(gorev):
        return False
    adim_bitti('IT')
    dugum.geri_cekil()
    adim_bitti('GERI')
    dugum.get_logger().info(f'SURELER ({renk}, sim s): ' + '  '.join(sureler))
    return True


def main(args=None):
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)

    dugum = Gorev()
    yurutucu = SingleThreadedExecutor()
    yurutucu.add_node(dugum)
    threading.Thread(target=yurutucu.spin, daemon=True).start()

    nav = BasicNavigator()

    try:
        dugum.get_logger().info('DURUM: BASLAT')
        nav.setInitialPose(poz_olustur(nav, *BASLANGIC))
        nav2_hazir_bekle(nav, 'amcl')
        nav._waitForInitialPose()
        nav2_hazir_bekle(nav, 'bt_navigator')
        dugum.get_logger().info('Nav2 hazir')
        while dugum.get_clock().now().nanoseconds == 0:
            time.sleep(0.1)

        sure_bas = dugum.get_clock().now()
        for gorev in GOREVLER:
            if gorevi_yap(nav, dugum, gorev):
                dugum.get_logger().info(f'{gorev["renk"]} kup TAMAM')
            else:
                dugum.get_logger().error(f'{gorev["renk"]} kup BASARISIZ')
            gecen = (dugum.get_clock().now() - sure_bas).nanoseconds / 1e9
            dugum.get_logger().info(f'Gecen sim. suresi: {gecen:.1f} s')

        sure = (dugum.get_clock().now() - sure_bas).nanoseconds / 1e9
        dugum.get_logger().info(f'DURUM: BITIS. Sim. suresi: {sure:.1f} s')
    except KeyboardInterrupt:
        dugum.get_logger().warn('Ctrl+C: gorev durduruluyor')
        nav.cancelTask()

    dugum.dur()
    time.sleep(0.2)
    yurutucu.shutdown()
    dugum.destroy_node()
    nav.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
