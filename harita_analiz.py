import os
import psycopg2
import folium
from folium.plugins import HeatMap, MarkerCluster


# --------------------------------------------------
# 1. VERITABANI AYARLARI
# --------------------------------------------------

DB_PASSWORD = os.getenv("DB_PASSWORD")

if not DB_PASSWORD:
    raise ValueError(
        "DB_PASSWORD ortam degiskeni tanimlanmamis!"
    )

DB_CONFIG = {
    "host": "localhost",
    "database": "gocmen_sagligi_db",
    "user": "postgres",
    "password": DB_PASSWORD,
    "port": "5432"
}

LAT_MIN, LAT_MAX = 35.8, 42.2
LON_MIN, LON_MAX = 25.6, 44.9


# --------------------------------------------------
# 2. ANA FONKSIYON
# --------------------------------------------------

def main():
    connection = None

    try:
        print("Veritabanina baglaniliyor...")
        connection = psycopg2.connect(**DB_CONFIG)
        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                border_name,
                ST_Y(geom) AS latitude,
                ST_X(geom) AS longitude
            FROM locations
            WHERE geom IS NOT NULL;
        """)

        rows = cursor.fetchall()

        if not rows:
            print("HATA: Konum verisi bulunamadi.")
            return

        print(f"Toplam {len(rows)} konum okundu.")

        bolgeler = {}
        hatali_koordinat = 0

        for border_name, latitude, longitude in rows:
            if latitude is None or longitude is None:
                hatali_koordinat += 1
                continue

            if not (LAT_MIN <= latitude <= LAT_MAX and LON_MIN <= longitude <= LON_MAX):
                hatali_koordinat += 1
                continue

            bolge_adi = border_name.strip() if border_name else "Bilinmeyen"
            bolgeler.setdefault(bolge_adi, []).append([latitude, longitude])

        tum_koordinatlar = [
            koordinat
            for liste in bolgeler.values()
            for koordinat in liste
        ]

        if not tum_koordinatlar:
            print("HATA: Gecerli koordinat bulunamadi.")
            return

        # --------------------------------------------------
        # 3. HARITA OLUSTURMA
        # --------------------------------------------------

        print("Harita hazirlaniyor...")

        ortalama_enlem = sum(n[0] for n in tum_koordinatlar) / len(tum_koordinatlar)
        ortalama_boylam = sum(n[1] for n in tum_koordinatlar) / len(tum_koordinatlar)

        harita = folium.Map(
            location=[ortalama_enlem, ortalama_boylam],
            zoom_start=6,
            tiles="OpenStreetMap",
            prefer_canvas=True
        )

        # --------------------------------------------------
        # 4. GENEL ISI HARITASI
        # --------------------------------------------------

        print("Isi haritasi olusturuluyor...")

        heatmap = folium.FeatureGroup(name="Genel Gocmen Yogunlugu")

        # Dikdortgen blok olusumunu azaltmak icin daha dar radius ve blur
        HeatMap(
            tum_koordinatlar,
            radius=10,
            blur=12,
            min_opacity=0.35,
            max_zoom=10
        ).add_to(heatmap)

        heatmap.add_to(harita)

        # --------------------------------------------------
        # 5. BOLGE BAZLI ISI HARITALARI
        # --------------------------------------------------

        for bolge, koordinatlar in bolgeler.items():
            bolge_katmani = folium.FeatureGroup(
                name=f"{bolge} Yogunlugu",
                show=False
            )

            HeatMap(
                koordinatlar,
                radius=10,
                blur=12,
                min_opacity=0.35,
                max_zoom=10
            ).add_to(bolge_katmani)

            bolge_katmani.add_to(harita)

        # --------------------------------------------------
        # 6. KONUM ISARETCILERI
        # --------------------------------------------------

        marker_katmani = folium.FeatureGroup(
            name="Konum Noktalari",
            show=False
        )

        marker_cluster = MarkerCluster()

        for bolge, koordinatlar in bolgeler.items():
            for latitude, longitude in koordinatlar:
                folium.CircleMarker(
                    location=[latitude, longitude],
                    radius=2,
                    color="blue",
                    fill=True,
                    fill_opacity=0.5,
                    popup=bolge
                ).add_to(marker_cluster)

        marker_cluster.add_to(marker_katmani)
        marker_katmani.add_to(harita)

        folium.LayerControl(collapsed=False).add_to(harita)

        # --------------------------------------------------
        # 7. HARITAYI KAYDET
        # --------------------------------------------------

        dosya_adi = "gocmen_isi_haritasi.html"
        harita.save(dosya_adi)

        print("\nHARITA BASARIYLA OLUSTURULDU!")
        print("--------------------------------")
        for bolge, koordinatlar in bolgeler.items():
            print(f"{bolge}: {len(koordinatlar)} konum")
        print("--------------------------------")
        print(f"Gecerli toplam konum: {len(tum_koordinatlar)}")
        print(f"Atlanan hatali/sinir disi konum: {hatali_koordinat}")
        print(f"Dosya: {dosya_adi}")

        cursor.close()

    except Exception as error:
        print("\nHATA OLUSTU:")
        print(error)

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    main()