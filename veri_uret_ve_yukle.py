import os
import random
import psycopg2

# ==========================================
# 1. VERITABANI BAGLANTISI
# ==========================================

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

# ==========================================
# 2. SINIR KAPILARININ KOORDINATLARI
# ==========================================

# Koordinat sirasi: (enlem, boylam)
SINIR_KAPILARI = {
    "Öncüpınar (Kilis)": (36.82, 37.11),
    "Cilvegözü (Hatay)": (36.00, 36.52),
    "Akçakale (Şanlıurfa)": (36.71, 38.95),
    "Yayladağı (Hatay)": (35.99, 36.08)
}

# Turkiye icin kabaca gecerli koordinat araligi (hatali/kaymis noktalari yakalamak icin)
LAT_MIN, LAT_MAX = 35.8, 42.2
LON_MIN, LON_MAX = 25.6, 44.9


def main():
    connection = None
    cursor = None

    try:
        print("Veritabanina baglaniliyor...")
        connection = psycopg2.connect(**DB_CONFIG)
        cursor = connection.cursor()

        print("Mevcut konum kayitlari okunuyor...")
        cursor.execute("""
            SELECT location_id, border_name
            FROM locations
            WHERE border_name IS NOT NULL;
        """)
        rows = cursor.fetchall()

        if not rows:
            print("Konum kaydi bulunamadi.")
            return

        print(f"Toplam {len(rows)} konum kaydi bulundu.")

        duzeltilen = 0
        bilinmeyen = 0
        bolge_sayilari = {}

        # ==========================================
        # 3. KOORDINATLARI SINIR KAPISINA GORE AYARLA
        # ==========================================
        for location_id, border_name in rows:
            border_key = border_name.strip() if border_name else ""

            if border_key not in SINIR_KAPILARI:
                bilinmeyen += 1
                continue

            base_lat, base_lon = SINIR_KAPILARI[border_key]

            # Merkezin cevresinde dogal dagilim (dikdortgen blok yerine kucuk sapma)
            latitude = round(base_lat + random.gauss(0, 0.008), 6)
            longitude = round(base_lon + random.gauss(0, 0.008), 6)

            # Sinir disi koordinat olusmasini engelle
            latitude = max(LAT_MIN, min(LAT_MAX, latitude))
            longitude = max(LON_MIN, min(LON_MAX, longitude))

            cursor.execute("""
                UPDATE locations
                SET geom = ST_SetSRID(
                    ST_MakePoint(%s, %s),
                    4326
                )
                WHERE location_id = %s;
            """, (
                longitude,
                latitude,
                location_id
            ))

            duzeltilen += 1
            bolge_sayilari[border_key] = bolge_sayilari.get(border_key, 0) + 1

        # ==========================================
        # 4. DEGISIKLIKLERI KAYDET
        # ==========================================
        connection.commit()

        print("\nKOORDINAT DUZELTME ISLEMI TAMAMLANDI")
        print("------------------------------------")
        for bolge, sayi in bolge_sayilari.items():
            print(f"{bolge}: {sayi} konum")
        print("------------------------------------")
        print(f"Duzeltilen kayit: {duzeltilen}")
        print(f"Taninmayan sinir kapisi: {bilinmeyen}")

    except Exception as error:
        if connection:
            connection.rollback()
        print("\nHATA OLUSTU:")
        print(error)

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


if __name__ == "__main__":
    main()