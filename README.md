# CSE412 / BYM412 – Otonom Nesne İtme

Gazebo'da diferansiyel sürüşlü bir robot, sahayı SLAM Toolbox ile haritalar, kayıtlı haritada Nav2 + AMCL ile konumlanır,
kamerayla kırmızı/yeşil/mavi küpleri bulur ve her küpü aynı renkteki hedef bölgesine iter.

**Sonuç:** Üç küp de tam otonom teslim ediliyor; görev ~140 s (simülasyon saati) sürüyor, şartname sınırı 480 s.
Birleşik `main` ile yapılan tüm tam koşularda 3/3 küp hedef merkezine ≤ 5 cm uzaklıkta bitti.

## Yazılım sürümleri

| Bileşen | Sürüm |
|---|---|
| İşletim sistemi | Ubuntu 24.04 (yerel kurulum ve Windows üzerinde WSL2 ile denendi) |
| ROS 2 | Jazzy |
| Simülatör | Gazebo Harmonic (ros_gz) |

## Takım ve görev dağılımı

| Üye | Paket | Sorumluluk |
|---|---|---|
| Mehmet | `cube_description`, `cube_gazebo` | Robot modeli (URDF/Xacro), sensörler, U itici, arena dünyası, Gazebo–ROS köprüsü, klavye kontrolü |
| Kerem | `cube_navigation` | SLAM Toolbox ile haritalama, kayıtlı harita, AMCL, Nav2 yapılandırması |
| Ahmet | `cube_mission` | Kamera ile küp algılama (HSV), görev durum makinesi, küp itme, tek komutla başlatma |

## Paket yapısı

```
cse412-cube-pusher/
├── cube_description/        # Robot modeli
│   └── urdf/                #   cube_robot.urdf.xacro, properties, lidar, camera, gazebo_plugins
├── cube_gazebo/             # Dünya ve simülasyon
│   ├── worlds/arena.sdf     #   6x4 m saha, iç duvarlar, küpler, hedef bölgeleri
│   ├── launch/simulation.launch.py
│   ├── config/bridge.yaml   #   Gazebo <-> ROS topic köprüsü
│   └── scripts/keyboard_teleop.py
├── cube_navigation/         # SLAM ve Nav2
│   ├── config/slam_params.yaml, nav2_params.yaml
│   ├── launch/slam.launch.py, navigation.launch.py
│   └── maps/arena_v2.pgm/.yaml   # görevde kullanılan kayıtlı harita
└── cube_mission/            # Algılama ve görev
    ├── cube_mission/cube_detector.py   # HSV ile küp algılama
    ├── cube_mission/mission.py         # görev durum makinesi
    ├── cube_mission/odom_printer.py, drive_1m.py, nav_test.py   # test/öğrenme düğümleri
    └── launch/bringup.launch.py        # simülasyon + Nav2 + algılayıcı
```

## Kurulum ve derleme

Ön koşul: ROS 2 Jazzy Desktop ve `ros-dev-tools` kurulu olmalıdır. Makinede rosdep daha önce başlatılmadıysa bir kez
`sudo rosdep init` çalıştırın. WSL kullanılıyorsa komutlar Ubuntu terminalinde çalıştırılır.

```bash
mkdir -p ~/cube_ws/src && cd ~/cube_ws/src
git clone https://github.com/cse412-cube-pusher/cse412-cube-pusher.git
cd ~/cube_ws
source /opt/ros/jazzy/setup.bash
rosdep update
rosdep install --from-paths src --ignore-src --rosdistro jazzy -y
colcon build --symlink-install
source install/setup.bash
```

rosdep; SLAM Toolbox, Nav2 (`nav2_bringup`, `nav2_simple_commander`), `vision_msgs`, `cv_bridge`, OpenCV ve
ros_gz paketlerini kurar. Her yeni terminalde önce `source ~/cube_ws/install/setup.bash` çalıştırın.

## Çalıştırma

### 1) Otonom görev (resmî koşu)

Birinci terminal: simülasyon, 8 s sonra Nav2 (harita + AMCL) ve küp algılayıcı başlar.

```bash
ros2 launch cube_mission bringup.launch.py
```

Terminalde `Managed nodes are active` görününce (yaklaşık 30–40 s) robot konumlanmış ve hazırdır.
Bu hazırlık, şartnameye göre görev süresine dâhil değildir.

İkinci terminal: görevi başlatır. Bu andan sonra robot tamamen otonomdur.

```bash
ros2 run cube_mission mission --ros-args -p use_sim_time:=true
```

Görev düğümü her küp için `GIT (Nav2) → HIZALA → YAKLAS → IT → GERI CEKIL` adımlarını çalıştırır ve sonunda
`DURUM: BITIS. Sim. suresi: ... s` yazar. Her küp için adım süreleri `SURELER` satırında görülür.

Küplerin gerçek konumunu kontrol etmek için (üçüncü terminal):

```bash
for c in green red blue; do echo "$c:"; gz model -m cube_$c -p 2>/dev/null | tail -2 | head -1; done
```

Hedef bölgeleri (2.35, 1.2) kırmızı, (2.35, 0) yeşil, (2.35, −1.2) mavi merkezli 0.6 × 0.6 m karelerdir.

Arayüzsüz çalıştırma (süre ölçümü ve yavaş bilgisayarlar için; sunum ve videoda arayüz açık kullanılır):

```bash
ros2 launch cube_mission bringup.launch.py gui:=false
```

Algılama sonucunu görmek için: `ros2 run rqt_image_view rqt_image_view` ve `/cube_detector/debug_image`.

### 2) Haritalama (SLAM Toolbox)

Görevde repodaki hazır harita (`cube_navigation/maps/arena_v2`) kullanılır. Haritayı yeniden çıkarmak için:

```bash
# Terminal 1: simülasyon
ros2 launch cube_gazebo simulation.launch.py
# Terminal 2: SLAM Toolbox (online_async)
ros2 launch cube_navigation slam.launch.py
# Terminal 3: RViz + klavye ile yavaşça (~0.15 m/s) tüm duvarların yanından dolaşın
rviz2 -d "$(ros2 pkg prefix cube_gazebo)/share/cube_gazebo/config/lidar.rviz" --ros-args -p use_sim_time:=true &
ros2 run cube_gazebo keyboard_teleop.py
# Tur bitince haritayı kaydedin
ros2 run nav2_map_server map_saver_cli -f ~/cube_ws/src/cse412-cube-pusher/cube_navigation/maps/arena_yeni
```

Not: SLAM haritanın sıfırını robotun başladığı noktaya koyar. Hedefler şartname koordinatlarıyla verildiği için
kaydedilen `.yaml` dosyasındaki `origin`, başlangıç pozu (−2.4, −1.4) kadar kaydırılmalıdır (bkz. `arena_v2.yaml`).

### 3) Navigasyon (Nav2 + AMCL)

```bash
# Terminal 1
ros2 launch cube_gazebo simulation.launch.py
# Terminal 2: kayıtlı harita, AMCL (başlangıç pozu parametreyle verilir) ve Nav2
ros2 launch cube_navigation navigation.launch.py
# Terminal 3: RViz; "Nav2 Goal" ile haritada hedef verilebilir
rviz2 -d /opt/ros/jazzy/share/nav2_bringup/rviz/nav2_default_view.rviz --ros-args -p use_sim_time:=true
```

Kodla hedef gönderme örneği: `ros2 run cube_mission nav_test --ros-args -p use_sim_time:=true`.

### 4) Simülasyon ve manuel sürüş

```bash
ros2 launch cube_gazebo simulation.launch.py          # arayüzsüz: gui:=false
ros2 run cube_gazebo keyboard_teleop.py               # ikinci terminalde
```

Klavye: W/S veya yukarı/aşağı ok ileri/geri, A/D veya sol/sağ ok yerinde dönüş, Boşluk dur, Q çıkış.
Otonom görev veya Nav2 çalışırken klavye kontrolünü kapatın (ikisi aynı anda `/cmd_vel` göndermemelidir).

## ROS arayüzleri

| Arayüz | Tip | Yayınlayan → Kullanan |
|---|---|---|
| /cmd_vel | geometry_msgs/msg/Twist | Nav2 veya görev düğümü → Gazebo DiffDrive |
| /odom | nav_msgs/msg/Odometry | Gazebo → AMCL, Nav2 |
| /scan | sensor_msgs/msg/LaserScan | Gazebo LiDAR → SLAM Toolbox, AMCL, costmap |
| /camera/image_raw | sensor_msgs/msg/Image | Gazebo kamera → cube_detector |
| /camera/camera_info | sensor_msgs/msg/CameraInfo | Gazebo kamera → cube_detector |
| /map | nav_msgs/msg/OccupancyGrid | SLAM Toolbox (haritalama) / map_server (görev) |
| /cube_detections | vision_msgs/msg/Detection2DArray | cube_detector → mission |
| /cube_detector/debug_image | sensor_msgs/msg/Image | cube_detector → rqt_image_view |
| navigate_to_pose, navigate_through_poses | nav2_msgs action | mission (BasicNavigator) → Nav2 |
| /clock | rosgraph_msgs/msg/Clock | Gazebo → tüm düğümler (`use_sim_time: true`) |

TF ağacı: `map → odom → base_footprint → base_link → lidar_link / camera_link → camera_optical_frame`.
`map → odom` haritalamada SLAM Toolbox, görevde AMCL tarafından yayınlanır; `odom → base_footprint` Gazebo DiffDrive'dan gelir.

## Robot ve sensörler

- Diferansiyel sürüş: iki tahrikli tekerlek (çap 0.10 m, aralık 0.30 m) ve pasif arka destek; şasi 0.40 × 0.30 × 0.20 m.
- Hız sınırları 0.8 m/s ve 1.5 rad/s; DiffDrive ivme sınırları 0.5 m/s² ve 1.0 rad/s².
- LiDAR: zeminden 0.25 m (küplerin üstü), 360°, 360 örnek, 10 Hz, 0.12–12 m.
- RGB kamera: 640×480, 15 Hz, yatay görüş 80°, 0.2 rad aşağı eğik.
- Sabit ve pasif U itici: iç açıklık 0.22 m, dış genişlik 0.26 m, kol uzunluğu 0.12 m, yükseklik 0.14 m.
  Hareketli eklem veya kavrama yoktur.
- `base_footprint` sürüş tekerleklerinin ortasında, zemin seviyesindedir; spawn koordinatı (−2.4, −1.4) aks merkezidir.
- Nav2 footprint (aks merkezine göre): `[[0.26, 0.165], [0.26, -0.165], [-0.28, -0.165], [-0.28, 0.165]]`.
- Sensör hızları simülasyon zamanına göredir; gerçek zamanlı performans bilgisayara bağlıdır.
  Sahne gölgeleri performans için kapatılmıştır.

Ayrıntılı ölçümler (aks referansı düzeltmesi, tekerlek temas modeli, odometri doğruluğu) teknik rapordadır.

## Sonuçlar

| Ölçüt | Değer |
|---|---|
| Teslim | 3/3 küp; birleşik `main` ile 6 koşunun 6'sında |
| Teslim doğruluğu (Gazebo) | küp merkezi hedef merkezine ≤ 5 cm (tolerans ±30 cm) |
| Görev süresi (sim saati) | ~140 s |
| Gerçek süre | ~146 s (RTF ≈ 0.96 olan makinede), ~4.7 dk (WSL, arayüz açık), ~3.6 dk (WSL, arayüzsüz) |
| AMCL konum hatası | ortalama 2.8 cm (dört köşe ölçümü) |

## Sorun giderme

- **Gazebo'da eski robot/dünya görünüyor veya robot hiç çıkmıyor:** arka planda eski bir Gazebo süreci kalmıştır.
  Tüm terminalleri kapatın; WSL'de PowerShell'den `wsl --shutdown` çalıştırıp yeniden başlayın.
- **Gazebo "Reset" sonrası robot kayboldu:** Reset spawn edilen robotu siler; simülasyonu yeniden başlatın.
- **Robot komut bitince durmuyor:** DiffDrive son `/cmd_vel` komutunu uygulamaya devam eder;
  `ros2 topic pub --times 3 /cmd_vel geometry_msgs/msg/Twist "{}"` ile durdurun.
- **Görev yavaş / gerçek süre uzun:** Gazebo sağ altındaki gerçek zaman yüzdesine bakın; `gui:=false` ve RViz'i
  kapatmak hızı artırır. Görev süresi simülasyon saatiyle ölçülür ve bilgisayardan bağımsızdır.
- **`/scan` veya kamera topic'leri yok:** kodu derleyip simülasyonu yeniden açın. RViz'de görüntü/scan için
  Reliability Policy: Best Effort kullanın.
- **WSLg penceresi görünmüyor:** açık işleri kapatıp PowerShell'de `wsl --shutdown`, sonra Ubuntu'yu yeniden açın.

## Kaynaklar

- ROS 2 Jazzy dokümantasyonu: https://docs.ros.org/en/jazzy/
- Gazebo Harmonic ve ros_gz: https://gazebosim.org/docs/harmonic/ , https://github.com/gazebosim/ros_gz
- SLAM Toolbox: https://github.com/SteveMacenski/slam_toolbox
- Nav2 (AMCL, Regulated Pure Pursuit, Simple Commander): https://docs.nav2.org/
- OpenCV (HSV eşikleme, kontur): https://docs.opencv.org/4.x/
- vision_msgs: https://github.com/ros-perception/vision_msgs
