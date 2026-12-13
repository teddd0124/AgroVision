import sqlite3
conn = sqlite3.connect("agrivision.db")
c = conn.cursor()
c.execute("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT)")
c.execute("""CREATE TABLE IF NOT EXISTS analysis_history 
             (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT, username TEXT, crop TEXT, 
              status TEXT, confidence REAL, health REAL, moisture TEXT, ph REAL, advice TEXT, image_path TEXT)""")
c.execute("INSERT OR IGNORE INTO users VALUES ('admin', '1234', 'admin')")
conn.commit()
conn.close()
print("✅ agrivision.db created with image_path column")