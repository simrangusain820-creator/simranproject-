import sqlite3
from pathlib import Path

DB = Path(__file__).with_name('rescue_map_final.db')
# Published map positions; not field-verified entrances.
RESOURCES = [
    ('Shri Mahant Indiresh Hospital', 'Hospitals', 'Dehradun', 30.304785, 78.0209032),
    ('CMI Hospital', 'Hospitals', 'Dehradun', 30.316791, 78.043762),
    ('AIIMS Rishikesh', 'Hospitals', 'Rishikesh', 30.07799, 78.28403),
    # https://mapcarta.com/N1697822631
    ('Dalanwala Police Station', 'Police Stations', 'Dehradun', 30.32506, 78.05404),
    # https://mapcarta.com/W891175139
    ('Haldwani Fire Station', 'Fire Stations', 'Haldwani', 29.19485, 79.515),
    # https://mapcarta.com/N5880453525
    ('Adarsh Medical Store', 'Medical Stores', 'Dehradun', 30.34793, 78.06726),
    # https://mapcarta.com/N2387032790
    ('Medi Shoppe', 'Medical Stores', 'Dehradun', 30.33881, 78.01979),
    # https://www.latlong.net/poi/government-doon-hospital-383498
    ('Government Doon Hospital', 'Hospitals', 'Dehradun', 30.3196005, 78.0422984),
    # https://dehradun.nic.in/public-utility/coronation-hospital-dehradun/ ; https://aqar22-23.uttaranchaluniversity.ac.in/data/Criterion%207/7.1.11/Activity%20Reports/26_HEALTH%20EDUCATION.pdf
    ('Coronation District Hospital', 'Hospitals', 'Dehradun', 30.320782, 78.057315),
    # https://mapcarta.com/N6956686342
    ('Government Mela Hospital', 'Hospitals', 'Haridwar', 29.95141, 78.15782),
    # https://mapcarta.com/N6953071775
    ('Ganga Valley Hospital', 'Hospitals', 'Haridwar', 29.92438, 78.13727),
    # https://mapcarta.com/N7485849759
    ('Bhatt Hospital', 'Hospitals', 'Haldwani', 29.22224, 79.52981),
    # https://mapcarta.com/N7486360464
    ('Om Hospital', 'Hospitals', 'Rudrapur', 28.98053, 79.39958),
    # https://mapcarta.com/N6951332936
    ('Atul Hospital', 'Hospitals', 'Rudrapur', 28.98116, 79.39764),
    # https://mapcarta.com/N6953301807
    ('L.D. Bhatt Govt Hospital', 'Hospitals', 'Kashipur', 29.21888, 78.96383),
    # https://mapcarta.com/N6953276765
    ('Sood Hospital', 'Hospitals', 'Kashipur', 29.20481, 78.94992),
    # https://mapcarta.com/N6327434932
    ('Police Station Jakhan', 'Police Stations', 'Dehradun', 30.36313, 78.06831),
    # https://mapcarta.com/W330695034
    ('Garhi Cantt Police Station', 'Police Stations', 'Dehradun', 30.35259, 78.02441),
    # https://mapcarta.com/W1194323859
    ('Fire Station Rudrapur', 'Fire Stations', 'Rudrapur', 28.97546, 79.39088),
    # https://mapcarta.com/N11360326566
    ('Medi Centre Hospital', 'Hospitals', 'Haldwani', 29.19645, 79.52942),
    # https://mapcarta.com/N14096119701
    ('Police Post, Tanda Ujjain', 'Police Stations', 'Kashipur', 29.20155, 78.95868),
    # https://mapcarta.com/N11086011448
    ('Reporting Police Station Bazar', 'Police Stations', 'Rudrapur', 28.97592, 79.39134),
    # https://mapcarta.com/N8172650776
    ('Bhanu Medicos', 'Medical Stores', 'Haldwani', 29.20544, 79.4922),
    # https://mapcarta.com/N6950595614
    ('Chamunda Hospital', 'Hospitals', 'Kashipur', 29.22231, 78.9661),
    # https://mapcarta.com/W743357867
    ('Nirmal Ashram Hospital', 'Hospitals', 'Rishikesh', 30.10444, 78.30327),
    # https://mapcarta.com/N6951884828
    ('Devbhoomi Hospital', 'Hospitals', 'Haridwar', 29.93168, 78.13516),
    # https://mapcarta.com/W742849500
    ('Puri Sanjivani Hospital', 'Hospitals', 'Rishikesh', 30.11432, 78.29254),
    # https://mapcarta.com/N1718155221
    ('Haldwani Kotwali', 'Police Stations', 'Haldwani', 29.21761, 79.52932),
    # https://mapcarta.com/N11070580710
    ('The Medicity', 'Hospitals', 'Rudrapur', 28.96032, 79.41728),
    # https://mapcarta.com/32708282
    ('Gurukul Pharmacy (mapped building)', 'Medical Stores', 'Haridwar', 29.92211, 78.13054),
    # https://mapcarta.com/N4462139194
    ('Police station, Tapovan (near Rishikesh)', 'Police Stations', 'Rishikesh', 30.12818, 78.32253),
]



def create_database():
    conn = sqlite3.connect(DB)
    cursor = conn.cursor()
    existing = {r[0] for r in cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if existing - {"user", "emergency_resources"}:
        conn.close()
        raise RuntimeError("Use a new project folder without the old rescue_map_final.db. Back up the old database first.")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS emergency_resources (
            resource_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            location TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user (
            user_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user' CHECK(role IN ('user', 'admin'))
        )
    """)

    columns = {r[1] for r in cursor.execute("PRAGMA table_info(emergency_resources)")}
    for column in ("latitude", "longitude"):
        if column not in columns:
            cursor.execute(f"ALTER TABLE emergency_resources ADD COLUMN {column} REAL")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_resources_category_location ON emergency_resources(category, location COLLATE NOCASE)")
    if cursor.execute("PRAGMA user_version").fetchone()[0] == 0:
        for name, category, city, lat, lon in RESOURCES:
            category = {'Police Stations': 'Police Station', 'Fire Stations': 'Fire Service'}.get(category, category)
            # No invented facility phone numbers or street addresses.
            row = cursor.execute("SELECT resource_id FROM emergency_resources WHERE name=? COLLATE NOCASE AND location=? COLLATE NOCASE", (name, city)).fetchone()
            if row:
                cursor.execute("UPDATE emergency_resources SET latitude=COALESCE(latitude,?), longitude=COALESCE(longitude,?) WHERE resource_id=?", (lat,lon,row[0]))
            else:
                cursor.execute("INSERT INTO emergency_resources(name,category,location,phone,address,latitude,longitude) VALUES(?,?,?,?,?,?,?)", (name,category,city,'Not verified',city+', Uttarakhand',lat,lon))
        cursor.execute("PRAGMA user_version = 1")
    conn.commit()
    conn.close()


def get_resources():
    with sqlite3.connect(DB) as conn:
        return conn.execute("SELECT resource_id,name,category,location,phone,address,latitude,longitude FROM emergency_resources ORDER BY location,name").fetchall()

if __name__ == '__main__':
    create_database()
    print(f'{len(get_resources())} resources available')
