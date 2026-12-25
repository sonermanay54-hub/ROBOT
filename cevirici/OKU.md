# cevirici/: tek kurallar.json, birçok robot

    pip install numpy pyyaml
    python -m robot_cevirici --liste
    python -m robot_cevirici --kurallar ../cekirdek/ornekler/fuar.json --hedef nav2 --yerlesim 0 0 0 --harita harita.yaml --cikis cikti
    python -m robot_cevirici --kurallar k.json --hedef vda5050 --yerlesim 0 0 0 --harita harita.yaml --factsheet factsheet.json --cikis cikti
    python -m robot_cevirici --kurallar k.json --hedef rmf --yerlesim 0 0 0 --yol nav_graph.yaml --cikis cikti
    python -m robot_cevirici --kurallar k.json --hedef valetudo --iki-nokta 0 0 1500 2000  10 8 2500 1200 --mevcut get_cevabi.json --cikis cikti

- Her çeviri `KAYIPLAR.txt` yazar: dosyadaki her kural için taşındı, zayıfladı ya da KAYBOLDU.
- Çıkış kodu: 0 her kural taşındı, 3 zayıflayan ya da kaybolan var, 2 çeviri yapılmadı.
- `--iki-nokta`: mekandaki iki noktanın robot haritasındaki yeri (süpürgede cm). Aradaki uzunluk 15 cm'den çok saparsa reddeder.
- Program yalnız dosya üretir. Robota ya da ağa hiçbir şey göndermez.

## Denemeler

    cd testler
    python -m pytest test_cevirici.py        # 214 deneme (ayrıca: jsonschema, bosdyn-api)
    python nav2_gercek.py                    # ROS 2 Jazzy + Nav2 kurulu ortamda
    python rmf_gercek.py                     # rmf_fleet_adapter_python kurulu ortamda

Son ikisi RoboStack ile kuruldu: conda kanalları `robostack-jazzy` ve `conda-forge`, paketler `ros-jazzy-nav2-*` (1.3.13)
ve `ros-jazzy-rmf-fleet-adapter-python` (2.7.2). İkisi ayrı ortam ister.

Sonuç ve marka tablosu: SONUC.md. Kaynak notları: belgeler/.
