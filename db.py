import psycopg2
import json
import os

DB_CONFIG = {
    "dbname": "phonebook",
    "user": "postgres",
    "password": "your_password", 
    "host": "localhost",
    "port": 5432
}

def connect():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = True
    return conn

def show_paginated_contacts():
    page, limit = 0, 5
    while True:
        try:
            conn = connect()
            cur = conn.cursor()
            cur.execute("""
                SELECT c.name, c.email, g.name 
                FROM contacts c 
                LEFT JOIN groups g ON c.group_id = g.id 
                ORDER BY c.name LIMIT %s OFFSET %s
            """, (limit, page * limit))
            rows = cur.fetchall()
            print(f"\n--- Page {page + 1} ---")
            if not rows: print("No contacts found.")
            for r in rows:
                print(f"Name: {r[0]:<15} | Email: {r[1]:<20} | Group: {r[2]}")
            
            cmd = input("\n[n] Next, [p] Prev, [q] Quit: ").lower()
            if cmd == 'n' and len(rows) == limit: page += 1
            elif cmd == 'p' and page > 0: page -= 1
            elif cmd == 'q': break
            conn.close()
        except Exception as e: print(f"Error: {e}"); break

def search():
    q = input("Search query (name/email/phone): ")
    conn = connect()
    cur = conn.cursor()
    cur.execute("SELECT * FROM search_contacts_extended(%s)", (q,))
    rows = cur.fetchall()
    print(f"\n--- Results for '{q}' ---")
    if not rows: print("No matches.")
    for r in rows:
        print(f"Name: {r[0]} | Email: {r[1]} | Phone: {r[2] or 'N/A'} | Group: {r[3]}")
    conn.close()

def export_json():
    conn = connect()
    cur = conn.cursor()
    cur.execute("""
        SELECT c.name, c.email, c.birthday, g.name,
               array_agg(json_build_object('phone', ph.phone, 'type', ph.type)) FILTER (WHERE ph.phone IS NOT NULL)
        FROM contacts c
        LEFT JOIN groups g ON c.group_id = g.id
        LEFT JOIN phones ph ON c.id = ph.contact_id
        GROUP BY c.id, g.name
    """)
    data = [{"name": r[0], "email": r[1], "birthday": str(r[2]), "group": r[3], "phones": r[4] or []} for r in cur.fetchall()]
    with open("contacts_export.json", "w") as f:
        json.dump(data, f, indent=4)
    print("Exported to contacts_export.json")
    conn.close()

def import_json():
    filename = input("Enter JSON filename: ")
    if not os.path.exists(filename): return print("File not found.")
    with open(filename, "r") as f:
        data = json.load(f)
    conn = connect()
    cur = conn.cursor()
    for item in data:
        cur.execute("INSERT INTO contacts (name, email, birthday) VALUES (%s, %s, %s) ON CONFLICT (name) DO NOTHING RETURNING id",
                    (item['name'], item.get('email'), item.get('birthday')))
        res = cur.fetchone()
        if res:
            c_id = res[0]
            if item.get('group'): cur.execute("CALL move_to_group(%s, %s)", (item['name'], item['group']))
            for p in item.get('phones', []):
                cur.execute("INSERT INTO phones (contact_id, phone, type) VALUES (%s, %s, %s)", (c_id, p['phone'], p.get('type', 'mobile')))
    print("Import finished.")
    conn.close()

def menu():
    while True:
        print("\n=== PhoneBook TSIS 1 ===")
        print("1. View (Pagination) | 2. Search | 3. Export JSON | 4. Import JSON")
        print("5. Add Phone/Contact | 6. Add Full Contact | 0. Exit")
        ch = input("Select: ")
        if ch == '1': show_paginated_contacts()
        elif ch == '2': search()
        elif ch == '3': export_json()
        elif ch == '4': import_json()
        elif ch == '5':
            n, p, t = input("Name: "), input("Phone: "), input("Type (home/work/mobile): ")
            conn = connect(); cur = conn.cursor()
            cur.execute("CALL add_phone(%s, %s, %s)", (n, p, t)); conn.close()
            print("Added!")
        elif ch == '6':
            n, e, g = input("Name: "), input("Email: "), input("Group: ")
            conn = connect(); cur = conn.cursor()
            cur.execute("INSERT INTO contacts (name, email) VALUES (%s, %s) ON CONFLICT DO NOTHING", (n, e))
            cur.execute("CALL move_to_group(%s, %s)", (n, g)); conn.close()
            print("Contact created!")
        elif ch == '0': break

if __name__ == "__main__":
    menu()