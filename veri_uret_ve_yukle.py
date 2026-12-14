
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

# Koordinat sirasi: enlem, boylam
sinir_kapilari = {
    "Öncüpınar (Kilis)": (36.82, 37.11),
    "Cilvegözü (Hatay)": (36.00, 36.52),
    "Akçakale (Şanlıurfa)": (36.71, 38.95),
    "Yayladağı (Hatay)": (35.99, 36.08)
}


# ==========================================
# 3. MEVCUT KONUM VERILERINI DUZELTME
# ==========================================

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
        # 4. KOORDINATLARI SINIR KAPISINA GORE AYARLA
        # ==========================================

        for location_id, border_name in rows:

            if border_name not in sinir_kapilari:
                bilinmeyen += 1
                continue

            # Secilen sinir kapisinin merkez koordinatlari
            base_lat, base_lon = sinir_kapilari[border_name]

            # Merkezin cevresinde kucuk rastgele farklilik
            latitude = base_lat + random.uniform(-0.01, 0.01)
            longitude = base_lon + random.uniform(-0.01, 0.01)

            # PostGIS nokta geometrisini guncelle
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

            bolge_sayilari[border_name] = (
                bolge_sayilari.get(border_name, 0) + 1
            )

        # ==========================================
        # 5. DEGISIKLIKLERI KAYDET
        # ==========================================

        connection.commit()

        print("\nKOORDINAT DUZELTME ISLEMI TAMAMLANDI")
        print("------------------------------------")

        for bolge, sayi in bolge_sayilari.items():
            print(f"{bolge}: {sayi} konum")

        print("------------------------------------")
        print(f"Duzeltilen kayit: {duzeltilen}")
        print(f"Taninmayan sinir kapisi: {bilinmeyen}")
        print("Eski hasta ve saglik kayitlari korunmustur.")
        print("Yeni hasta kaydi olusturulmamistir.")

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
