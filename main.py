# rescue map emergency  resource locator
import tkinter as tk
from tkinter import messagebox
import webbrowser
import urllib.parse
import urllib.request
import json
import threading
import time
import queue
import os
import sqlite3
import re
import hashlib
import hmac
import secrets
from pathlib import Path
from tkinter import simpledialog

# ==================================================
# MAIN WINDOW
# ==================================================

root = tk.Tk() 
root.title("Rescue Map — Emergency Resource Locator")
root.geometry("1120x740")
root.minsize(940, 650)
root.configure(bg="#07131E")

DATABASE_NAME = str(Path(__file__).resolve().with_name("rescue_map_final.db"))
admin_authenticated = False

def hash_password(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600000).hex()
    return f"pbkdf2_sha256${salt}${digest}"

def verify_password(password, stored):
    if not stored.startswith("pbkdf2_sha256$"):
        return hmac.compare_digest(password.encode(), stored.encode())
    try:
        _, salt, digest = stored.split("$")
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600000).hex()
        return hmac.compare_digest(actual, digest)
    except ValueError:
        return False


# ==================================================
# VIBRANT MULTI-COLOR PALETTE
# ==================================================

COLORS = {
    "bg": "#07131E",             # Deep midnight background
    "sidebar": "#0B1D2E",        # Sidebar & topbar surface
    "panel": "#0F263B",          # Main workspace panel
    "card": "#14314B",           # Elevated card
    "card_hover": "#1A3E5E",
    "border": "#21496B",         # Crisp border
    "primary": "#0EA5E9",        # Sky Blue primary
    "primary_hover": "#0284C7",
    "emerald": "#10B981",        # Emerald Green
    "emerald_hover": "#059669",
    "crimson": "#F43F5E",        # Crimson Red (Hospitals / Danger)
    "crimson_hover": "#E11D48",
    "orange": "#F97316",         # Vibrant Orange (Fire Service)
    "orange_hover": "#EA580C",
    "royal": "#3B82F6",          # Royal Blue (Police)
    "royal_hover": "#2563EB",
    "purple": "#8B5CF6",         # Violet accent
    "secondary": "#1E3F5C",
    "secondary_hover": "#285378",
    "text": "#F8FAFC",
    "muted": "#94A3B8",
    "entry_bg": "#F8FAFC",
    "entry_fg": "#0F172A",
    "accent": "#FBBF24"
}

CATEGORY_THEMES = {
    "Hospitals":      {"bg": "#3B1222", "fg": "#FB7185", "btn": "#F43F5E", "hover": "#E11D48", "icon": "🏥"},
    "Police Station": {"bg": "#11264A", "fg": "#60A5FA", "btn": "#3B82F6", "hover": "#2563EB", "icon": "🚓"},
    "Fire Service":   {"bg": "#3D1D0D", "fg": "#FB923C", "btn": "#F97316", "hover": "#EA580C", "icon": "🚒"},
    "Medical Stores": {"bg": "#0C3328", "fg": "#34D399", "btn": "#10B981", "hover": "#059669", "icon": "💊"},
}

# ==================================================
# DATABASE SETUP
# ==================================================

from database import create_database, get_resources

try:
    create_database()
except (sqlite3.Error, RuntimeError) as exc:
    messagebox.showerror("Database setup", str(exc))
    root.destroy()
    raise SystemExit(1)

# ==================================================
# CUSTOM VECTOR GRAPHICS (CANVAS ART)
# ==================================================

def draw_radar_graphic(canvas):
    """Draws an animated GPS Radar & Emergency Map Pin graphic."""
    w, h = 420, 260
    cx, cy = w // 2, h // 2

    # Grid lines
    for x in range(20, w, 40):
        canvas.create_line(x, 10, x, h - 10, fill="#102940", width=1)
    for y in range(20, h, 40):
        canvas.create_line(10, y, w - 10, y, fill="#102940", width=1)

    # Radar concentric rings
    canvas.create_oval(cx - 105, cy - 105, cx + 105, cy + 105, outline="#183D5E", width=2, dash=(4, 4))
    canvas.create_oval(cx - 72, cy - 72, cx + 72, cy + 72, outline="#1E4E78", width=2)
    canvas.create_oval(cx - 40, cy - 40, cx + 40, cy + 40, outline="#0EA5E9", width=2)

    # Animated pulse ring
    pulse_ring = canvas.create_oval(cx - 25, cy - 25, cx + 25, cy + 25, outline="#10B981", width=2)

    # Satellite category nodes around radar
    nodes = [
        (cx - 95, cy - 55, "#F43F5E", "+"),   # Hospital
        (cx + 95, cy - 55, "#3B82F6", "★"),   # Police
        (cx - 95, cy + 55, "#F97316", "▲"),   # Fire
        (cx + 95, cy + 55, "#10B981", "Rx"),  # Medical
    ]
    for nx, ny, col, sym in nodes:
        canvas.create_line(cx, cy, nx, ny, fill="#1E496E", width=1, dash=(3, 3))
        canvas.create_oval(nx - 18, ny - 18, nx + 18, ny + 18, fill=col, outline="#F8FAFC", width=2)
        canvas.create_text(nx, ny, text=sym, fill="white", font=("Segoe UI", 10, "bold"))

    # Central Location Pin
    canvas.create_polygon(cx - 16, cy - 8, cx + 16, cy - 8, cx, cy + 22, fill="#F43F5E", outline="#F43F5E")
    canvas.create_oval(cx - 18, cy - 26, cx + 18, cy + 10, fill="#F43F5E", outline="white", width=2)
    canvas.create_oval(cx - 7, cy - 15, cx + 7, cy - 1, fill="white", outline="")

    # Smooth pulse animation loop
    state = {"r": 25}
    def animate_pulse():
        if canvas.winfo_exists():
            state["r"] += 2
            if state["r"] > 105:
                state["r"] = 25
            r = state["r"]
            canvas.coords(pulse_ring, cx - r, cy - r, cx + r, cy + r)
            canvas.after(45, animate_pulse)

    animate_pulse()

def draw_shield_graphic(canvas, accent="#8B5CF6"):
    """Draws a crisp Security Shield & Lock vector graphic."""
    cx, cy = 170, 95
    # Outer glow circle
    canvas.create_oval(cx - 75, cy - 75, cx + 75, cy + 75, fill="#10273D", outline="#1F476B", width=2)
    # Shield polygon
    shield_pts = [
        cx, cy - 52,
        cx + 44, cy - 34,
        cx + 38, cy + 16,
        cx, cy + 54,
        cx - 38, cy + 16,
        cx - 44, cy - 34
    ]
    canvas.create_polygon(shield_pts, fill=accent, outline="white", width=2, smooth=False)
    # Lock body inside shield
    canvas.create_arc(cx - 12, cy - 22, cx + 12, cy + 2, start=0, extent=180, style="arc", outline="white", width=3)
    canvas.create_rectangle(cx - 15, cy - 10, cx + 15, cy + 16, fill="#0B1D2E", outline="white", width=2)
    canvas.create_oval(cx - 3, cy - 1, cx + 3, cy + 5, fill="white", outline="")

def draw_compass_banner(canvas):
    """Draws a sleek Navigation & Map Route graphic for the Search Dashboard."""
    w, h = 260, 120
    cx, cy = 130, 60

    # Route path lines
    canvas.create_line(25, 95, 85, 45, 165, 75, 235, 25, fill="#10B981", width=3, smooth=True)
    # Waypoint dots
    for px, py, col in [(25, 95, "#0EA5E9"), (85, 45, "#F59E0B"), (165, 75, "#3B82F6")]:
        canvas.create_oval(px - 6, py - 6, px + 6, py + 6, fill=col, outline="white", width=2)

    # Destination Pin
    dx, dy = 235, 25
    canvas.create_polygon(dx - 9, dy - 2, dx + 9, dy - 2, dx, dy + 14, fill="#F43F5E")
    canvas.create_oval(dx - 10, dy - 12, dx + 10, dy + 6, fill="#F43F5E", outline="white", width=2)
    canvas.create_oval(dx - 3, dy - 6, dx + 3, dy, fill="white", outline="")

# ==================================================
# UI HELPERS & COMPONENT BUILDERS
# ==================================================

def add_hover_effect(button, normal_bg, hover_bg):
    button.bind("<Enter>", lambda e: button.config(bg=hover_bg))
    button.bind("<Leave>", lambda e: button.config(bg=normal_bg))

def make_entry(parent, width=32, show="", font=("Segoe UI", 11)):
    return tk.Entry(
        parent, width=width, font=font, show=show,
        bg=COLORS["entry_bg"], fg=COLORS["entry_fg"],
        insertbackground=COLORS["entry_fg"], relief="flat",
        highlightthickness=2, highlightbackground=COLORS["border"],
        highlightcolor=COLORS["primary"]
    )

def make_button(parent, text, command, bg=COLORS["primary"], hover=COLORS["primary_hover"], width=None, font=("Segoe UI", 10, "bold"), pady=9, padx=16, anchor="center"):
    btn = tk.Button(
        parent, text=text, command=command,
        bg=bg, fg="white", activebackground=hover, activeforeground="white",
        font=font, relief="flat", bd=0, cursor="hand2",
        pady=pady, padx=padx, anchor=anchor
    )
    if width:
        btn.config(width=width)
    add_hover_effect(btn, bg, hover)
    return btn

def build_topbar(parent, title, subtitle="", back_cmd=None, back_text="← Back", accent_color=COLORS["primary"]):
    bar = tk.Frame(parent, bg=COLORS["sidebar"], height=64, highlightbackground=COLORS["border"], highlightthickness=1)
    bar.pack(fill="x", side="top")
    bar.pack_propagate(False)

    tk.Frame(bar, bg=accent_color, width=6).pack(side="left", fill="y")

    left_box = tk.Frame(bar, bg=COLORS["sidebar"])
    left_box.pack(side="left", padx=20)

    tk.Label(
        left_box, text="RESCUE MAP",
        font=("Segoe UI", 14, "bold"), bg=COLORS["sidebar"], fg=accent_color
    ).pack(side="left")

    tk.Label(
        left_box, text=f"   /   {title}",
        font=("Segoe UI", 13, "bold"), bg=COLORS["sidebar"], fg=COLORS["text"]
    ).pack(side="left")

    if subtitle:
        tk.Label(
            left_box, text=f"   •   {subtitle}",
            font=("Segoe UI", 10), bg=COLORS["sidebar"], fg=COLORS["muted"]
        ).pack(side="left")

    if back_cmd:
        make_button(
            bar, back_text, back_cmd,
            bg=COLORS["secondary"], hover=COLORS["secondary_hover"],
            font=("Segoe UI", 10, "bold"), pady=6, padx=16
        ).pack(side="right", padx=24)

    return bar

def build_admin_sidebar(parent, active_tab):
    side = tk.Frame(parent, bg=COLORS["sidebar"], width=250, highlightbackground=COLORS["border"], highlightthickness=1)
    side.pack(side="left", fill="y")
    side.pack_propagate(False)

    tk.Label(
        side, text="ADMIN CONSOLE",
        font=("Segoe UI", 12, "bold"), bg=COLORS["sidebar"], fg=COLORS["purple"]
    ).pack(anchor="w", padx=22, pady=(24, 4))

    tk.Label(
        side, text="Resource Management",
        font=("Segoe UI", 9), bg=COLORS["sidebar"], fg=COLORS["muted"]
    ).pack(anchor="w", padx=22, pady=(0, 20))

    tk.Frame(side, bg=COLORS["border"], height=1).pack(fill="x", padx=18, pady=(0, 16))

    nav_items = [
        ("overview", "📊   Console Home",       back_to_admin_dashboard, COLORS["primary"]),
        ("add",      "➕   Add New Resource",   open_add_resource,       COLORS["emerald"]),
        ("view",     "📋   View All Directory", open_view_resource,      COLORS["royal"]),
        ("edit",     "✏️   Update Resource",    open_edit_resource,      COLORS["orange"]),
        ("delete",   "🗑️   Delete Resource",    open_delete_resource,    COLORS["crimson"]),
    ]

    for key, label, cmd, color in nav_items:
        is_active = (key == active_tab)
        bg_col = color if is_active else COLORS["sidebar"]
        hov_col = color if is_active else COLORS["card"]
        btn = make_button(
            side, label, cmd,
            bg=bg_col, hover=hov_col,
            font=("Segoe UI", 10, "bold"), pady=11, padx=18, anchor="w"
        )
        btn.pack(fill="x", padx=14, pady=4)

    make_button(
        side, "🚪   Logout Admin", admin_logout,
        bg=COLORS["crimson"], hover=COLORS["crimson_hover"],
        font=("Segoe UI", 10, "bold"), pady=10, padx=18
    ).pack(side="bottom", fill="x", padx=14, pady=20)

def copy_to_clipboard(phone_number, btn_widget):
    root.clipboard_clear()
    root.clipboard_append(phone_number)
    original_text = btn_widget.cget("text")
    btn_widget.config(text="✓ Copied!", bg=COLORS["emerald"])
    root.after(1600, lambda: btn_widget.config(text=original_text, bg=COLORS["secondary"]))

# ==================================================
# SCROLLING SUPPORT
# ==================================================

def enable_mousewheel(canvas):
    def on_mousewheel(event):
        canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", on_mousewheel))
    canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

# ==================================================
# FRAMES
# ==================================================

home_frame = tk.Frame(root, bg=COLORS["bg"])
login_frame = tk.Frame(root, bg=COLORS["bg"])
user_frame = tk.Frame(root, bg=COLORS["bg"])
dashboard_frame = tk.Frame(root, bg=COLORS["bg"])
results_frame = tk.Frame(root, bg=COLORS["bg"])

admin_password_frame = tk.Frame(root, bg=COLORS["bg"])
admin_dashboard_frame = tk.Frame(root, bg=COLORS["bg"])

add_resource_frame = tk.Frame(root, bg=COLORS["bg"])
view_resource_frame = tk.Frame(root, bg=COLORS["bg"])
edit_resource_frame = tk.Frame(root, bg=COLORS["bg"])
delete_resource_frame = tk.Frame(root, bg=COLORS["bg"])

all_frames = (
    home_frame, login_frame, user_frame, dashboard_frame, results_frame,
    admin_password_frame, admin_dashboard_frame, add_resource_frame,
    view_resource_frame, edit_resource_frame, delete_resource_frame
)

def show_frame(target_frame, focus_widget=None):
    for f in all_frames:
        f.pack_forget()
    target_frame.pack(fill="both", expand=True)
    if focus_widget:
        focus_widget.focus_set()

# ==================================================
# NAVIGATION FUNCTIONS
# ==================================================

def open_login():
    show_frame(login_frame)

def open_user_signin():
    show_frame(user_frame, username_entry)

def open_dashboard():
    show_frame(dashboard_frame, location_entry)

def back_to_home():
    show_frame(home_frame)

def back_to_login():
    show_frame(login_frame)

def back_to_signin():
    show_frame(user_frame, username_entry)

def back_to_dashboard():
    show_frame(dashboard_frame, location_entry)

# ==================================================
# PASSWORD SHOW / HIDE
# ==================================================

def toggle_user_password():
    if password_entry.cget("show") == "*":
        password_entry.config(show="")
        user_eye_btn.config(text="Hide")
    else:
        password_entry.config(show="*")
        user_eye_btn.config(text="Show")

def toggle_admin_password():
    if admin_password_entry.cget("show") == "*":
        admin_password_entry.config(show="")
        admin_eye_btn.config(text="Hide")
    else:
        admin_password_entry.config(show="*")
        admin_eye_btn.config(text="Show")

# ==================================================
# ADMIN LOGIN & NAVIGATION
# ==================================================

def open_admin_password():
    admin_password_entry.delete(0, tk.END)
    admin_password_entry.config(show="*")
    admin_eye_btn.config(text="Show")
    show_frame(admin_password_frame, admin_password_entry)

def check_admin_password(event=None):
    global admin_authenticated
    password = admin_password_entry.get()
    with sqlite3.connect(DATABASE_NAME) as conn:
        row = conn.execute("SELECT password_hash FROM user WHERE role='admin' AND email='admin@rescuemap.invalid'").fetchone()
        if row is None:
            if len(password) < 8:
                messagebox.showwarning("First-time setup", "Create an admin password of at least 8 characters.")
                return
            if simpledialog.askstring("Confirm admin setup", "Re-enter your new password", show="*", parent=root) != password:
                messagebox.showerror("Setup failed", "Passwords do not match.")
                return
            conn.execute("INSERT INTO user(name,email,password_hash,role) VALUES (?, ?, ?, 'admin')", ("Administrator", "admin@rescuemap.invalid", hash_password(password)))
        elif not verify_password(password, row[0]):
            messagebox.showerror("Authentication Failed", "Incorrect admin password.")
            return
    admin_authenticated = True
    admin_password_entry.delete(0, tk.END)
    show_frame(admin_dashboard_frame)

def back_from_admin():
    show_frame(login_frame)

def admin_logout():
    global admin_authenticated
    admin_authenticated = False
    show_frame(login_frame)

def open_add_resource():
    show_frame(add_resource_frame, add_name_entry)

def open_view_resource():
    show_frame(view_resource_frame)
    show_all_resources()

def open_edit_resource():
    show_frame(edit_resource_frame, edit_id_entry)

def open_delete_resource():
    show_frame(delete_resource_frame, delete_id_entry)

def back_to_admin_dashboard():
    show_frame(admin_dashboard_frame)

# ==================================================
# DATABASE CRUD OPERATIONS
# ==================================================

def add_resource(event=None):
    if not admin_authenticated:
        messagebox.showerror("Access denied", "Admin authentication required.")
        return
    name = add_name_entry.get().strip()
    category = add_category_var.get()
    location = add_location_entry.get().strip()
    phone = add_phone_entry.get().strip()
    address = add_address_entry.get().strip()

    if not name or not location or not phone or not address:
        messagebox.showwarning("Validation Error", "Please complete all required fields.")
        return

    if category not in CATEGORY_THEMES or not re.fullmatch(r"\+?[0-9 ()-]{3,22}", phone) or not 3 <= len(re.sub(r"\D", "", phone)) <= 15:
        messagebox.showwarning("Validation Error", "Enter a valid category and phone number (3–15 digits).")
        return

    try:
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO emergency_resources (name, category, location, phone, address) VALUES (?, ?, ?, ?, ?)",
            (name, category, location, phone, address)
        )
        conn.commit()
        conn.close()
        messagebox.showinfo("Success", f"'{name}' added under {category}!")
        add_name_entry.delete(0, tk.END)
        add_location_entry.delete(0, tk.END)
        add_phone_entry.delete(0, tk.END)
        add_address_entry.delete(0, tk.END)
        add_name_entry.focus_set()
    except sqlite3.Error as error:
        messagebox.showerror("Database Error", str(error))

def show_all_resources():
    if not admin_authenticated:
        messagebox.showerror("Access denied", "Admin authentication required.")
        return
    for widget in resource_list_frame.winfo_children():
        widget.destroy()

    try:
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT resource_id, name, category, location, phone, address FROM emergency_resources ORDER BY resource_id DESC")
        resources = cursor.fetchall()
        conn.close()

        if len(resources) == 0:
            tk.Label(
                resource_list_frame,
                text="No emergency resources saved in your database yet.",
                bg=COLORS["bg"], fg=COLORS["muted"], font=("Segoe UI", 13)
            ).pack(pady=60)
        else:
            for item in resources:
                cat = item[2]
                theme = CATEGORY_THEMES.get(cat, {"bg": COLORS["card"], "fg": COLORS["primary"], "btn": COLORS["primary"], "icon": "📍"})

                card = tk.Frame(resource_list_frame, bg=COLORS["card"], highlightbackground=COLORS["border"], highlightthickness=1)
                card.pack(fill="x", padx=24, pady=6)

                tk.Frame(card, bg=theme["btn"], width=6).pack(side="left", fill="y")

                body = tk.Frame(card, bg=COLORS["card"])
                body.pack(side="left", fill="both", expand=True, padx=16, pady=12)

                top_row = tk.Frame(body, bg=COLORS["card"])
                top_row.pack(fill="x", pady=(0, 4))

                tk.Label(
                    top_row, text=f"#{item[0]}  {item[1]}",
                    font=("Segoe UI", 13, "bold"), bg=COLORS["card"], fg=COLORS["text"]
                ).pack(side="left")

                tk.Label(
                    top_row, text=f"  {theme['icon']} {cat.upper()}  ",
                    font=("Segoe UI", 9, "bold"), bg=theme["bg"], fg=theme["fg"],
                    pady=2, padx=8
                ).pack(side="right")

                tk.Label(
                    body, text=f"📍 Location: {item[3]}    |    📞 Phone: {item[4]}    |    Address: {item[5]}",
                    font=("Segoe UI", 10), bg=COLORS["card"], fg=COLORS["muted"]
                ).pack(anchor="w")

    except sqlite3.Error as error:
        messagebox.showerror("Database Error", str(error))

def load_resource_for_edit(event=None):
    if not admin_authenticated:
        messagebox.showerror("Access denied", "Admin authentication required.")
        return
    resource_id = edit_id_entry.get().strip()
    if not resource_id:
        messagebox.showwarning("Input Required", "Please enter a Resource ID.")
        return

    try:
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT name, category, location, phone, address FROM emergency_resources WHERE resource_id = ?", (resource_id,))
        resource = cursor.fetchone()
        conn.close()

        if resource is None:
            messagebox.showerror("Not Found", f"No resource found with ID #{resource_id}.")
        else:
            edit_name_entry.delete(0, tk.END)
            edit_name_entry.insert(0, resource[0])
            edit_category_var.set(resource[1])
            edit_location_entry.delete(0, tk.END)
            edit_location_entry.insert(0, resource[2])
            edit_phone_entry.delete(0, tk.END)
            edit_phone_entry.insert(0, resource[3])
            edit_address_entry.delete(0, tk.END)
            edit_address_entry.insert(0, resource[4])
    except sqlite3.Error as error:
        messagebox.showerror("Database Error", str(error))

def update_resource():
    if not admin_authenticated:
        messagebox.showerror("Access denied", "Admin authentication required.")
        return
    resource_id = edit_id_entry.get().strip()
    name = edit_name_entry.get().strip()
    category = edit_category_var.get()
    location = edit_location_entry.get().strip()
    phone = edit_phone_entry.get().strip()
    address = edit_address_entry.get().strip()

    if not resource_id or not name or not location or not phone or not address:
        messagebox.showwarning("Validation Error", "Please complete all fields.")
        return

    if category not in CATEGORY_THEMES or not re.fullmatch(r"\+?[0-9 ()-]{3,22}", phone) or not 3 <= len(re.sub(r"\D", "", phone)) <= 15:
        messagebox.showwarning("Validation Error", "Enter a valid category and phone number (3–15 digits).")
        return

    try:
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE emergency_resources SET name = ?, category = ?, location = ?, phone = ?, address = ?, latitude = NULL, longitude = NULL WHERE resource_id = ?",
            (name, category, location, phone, address, resource_id)
        )
        if cursor.rowcount == 0:
            messagebox.showerror("Error", "Resource ID not found.")
        else:
            conn.commit()
            messagebox.showinfo("Updated", "Resource details updated successfully!")
        conn.close()
    except sqlite3.Error as error:
        messagebox.showerror("Database Error", str(error))

def delete_resource(event=None):
    if not admin_authenticated:
        messagebox.showerror("Access denied", "Admin authentication required.")
        return
    resource_id = delete_id_entry.get().strip()
    if not resource_id:
        messagebox.showwarning("Input Required", "Please enter a Resource ID.")
        return

    if messagebox.askyesno("Confirm Deletion", f"Permanently delete Resource ID #{resource_id}?"):
        try:
            conn = sqlite3.connect(DATABASE_NAME)
            cursor = conn.cursor()
            cursor.execute("DELETE FROM emergency_resources WHERE resource_id = ?", (resource_id,))
            if cursor.rowcount == 0:
                messagebox.showerror("Not Found", "Resource ID not found.")
            else:
                conn.commit()
                messagebox.showinfo("Deleted", "Resource permanently deleted.")
                delete_id_entry.delete(0, tk.END)
            conn.close()
        except sqlite3.Error as error:
            messagebox.showerror("Database Error", str(error))

# ==================================================
# USER LOGIN & SEARCH (EXACT LOCATION MATCH)
# ==================================================

def user_signin(event=None):
    username = username_entry.get().strip()
    email = email_entry.get().strip()
    password = password_entry.get()

    if not username or not email or not password:
        messagebox.showwarning("Validation Error", "Please fill in all fields.")
        return

    email = email.lower()
    if email == "admin@rescuemap.invalid":
        messagebox.showwarning("Reserved account", "Use the admin portal instead.")
        return
    # Validate email address
    if not re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", email):
        messagebox.showerror("Invalid Email", "Please enter a valid email address.")
        email_entry.focus_set()
        return

    try:
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT name, password_hash FROM user WHERE email = ? AND role = 'user'", (email,))
        result = cursor.fetchone()

        if result is None:
            if len(password) < 8:
                conn.close()
                messagebox.showwarning("Weak password", "Use at least 8 characters.")
                return
            cursor.execute("INSERT INTO user (name, email, password_hash) VALUES (?, ?, ?)", (username, email, hash_password(password)))
            conn.commit()
            conn.close()
            welcome_label.config(text=f"👋 Welcome, {username}")
            messagebox.showinfo("Welcome", f"Account created for {username}!")
            open_dashboard()
        else:
            db_name, stored_password = result[0], result[1]
            if verify_password(password, stored_password):
                if not stored_password.startswith("pbkdf2_sha256$"):
                    cursor.execute("UPDATE user SET password_hash=? WHERE email=?", (hash_password(password), email))
                    conn.commit()
                conn.close()
                welcome_label.config(text=f"👋 Welcome back, {db_name}")
                open_dashboard()
            else:
                conn.close()
                messagebox.showerror("Authentication Failed", "Invalid password!")
                password_entry.delete(0, tk.END)
                password_entry.focus_set()
    except sqlite3.Error as error:
        messagebox.showerror("Database Error", str(error))

# Mapping service: Nominatim geocoding + OpenStreetMap / OSRM directions.
_geo_cache = {}
_geo_lock = threading.Lock()
_last_request = 0.0

def geocode(query):
    global _last_request
    with _geo_lock:
        key = query.casefold().strip()
        if key in _geo_cache:
            return _geo_cache[key]
        time.sleep(max(0, 1.1 - (time.monotonic() - _last_request)))
        url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({
            "q": query, "format": "jsonv2", "limit": 1, "countrycodes": "in"})
        request = urllib.request.Request(url, headers={"User-Agent": "RescueMapStudentDesktop/2.0 (interactive educational project)"})
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                data = json.load(response)
        finally:
            _last_request = time.monotonic()
        result = (float(data[0]["lat"]), float(data[0]["lon"]), data[0]["display_name"]) if data else None
        _geo_cache[key] = result
        return result

def launch_map(url):
    # Windows default-browser fallback; link remains manually copyable.
    try:
        if webbrowser.open(url, new=2):
            return
    except (OSError, webbrowser.Error):
        pass
    try:
        if os.name == "nt":
            os.startfile(url)
            return
    except OSError:
        pass
    root.clipboard_clear()
    root.clipboard_append(url)
    messagebox.showwarning("Browser unavailable", "Link copied. Paste it into Chrome or Edge.\n\n" + url)

# Search opens the integrated directory screen within the same Tk window.
def search_emergency(event=None):
    open_results_page(location_entry.get().strip(), service_var.get())

# ==================================================
# 1. HOME PAGE (SPLIT HERO + ANIMATED RADAR GRAPHIC)
# ==================================================

home_main = tk.Frame(home_frame, bg=COLORS["bg"])
home_main.pack(fill="both", expand=True, padx=45, pady=40)

hero_left = tk.Frame(home_main, bg=COLORS["bg"])
hero_left.pack(side="left", fill="both", expand=True, padx=(0, 30))

tk.Label(hero_left, text="●  EMERGENCY RESOURCE DIRECTORY", font=("Segoe UI", 10, "bold"), bg=COLORS["bg"], fg=COLORS["emerald"]).pack(anchor="w", pady=(35, 10))
tk.Label(hero_left, text="RESCUE MAP", font=("Segoe UI", 42, "bold"), bg=COLORS["bg"], fg=COLORS["text"]).pack(anchor="w")
tk.Label(hero_left, text="Find Help, Save Lives", font=("Segoe UI", 20, "bold"), bg=COLORS["bg"], fg=COLORS["primary"]).pack(anchor="w", pady=(0, 16))

tk.Label(
    hero_left,
    text="Quickly locate Hospitals, Police Stations, Fire Services, and Medical Stores by location with direct phone numbers and in-app GIS mapping and distance search.",
    font=("Segoe UI", 12), bg=COLORS["bg"], fg=COLORS["muted"], wraplength=440, justify="left"
).pack(anchor="w", pady=(0, 32))

make_button(
    hero_left, "🚀  Get Started  →", open_login,
    bg=COLORS["primary"], hover=COLORS["primary_hover"],
    font=("Segoe UI", 13, "bold"), pady=14, padx=28
).pack(anchor="w")

# Right Column: Custom Radar Canvas + Category Strip
hero_right = tk.Frame(home_main, bg=COLORS["bg"])
hero_right.pack(side="right", fill="both", expand=True)

radar_card = tk.Frame(hero_right, bg=COLORS["panel"], padx=16, pady=16, highlightbackground=COLORS["border"], highlightthickness=1)
radar_card.pack(pady=(20, 16))

radar_canvas = tk.Canvas(radar_card, width=420, height=260, bg="#081726", highlightthickness=0)
radar_canvas.pack()
draw_radar_graphic(radar_canvas)

# 2x2 Category Badges below radar
badge_grid = tk.Frame(hero_right, bg=COLORS["bg"])
badge_grid.pack()

tiles_data = [
    ("Hospitals",      0, 0),
    ("Police Station", 0, 1),
    ("Fire Service",   1, 0),
    ("Medical Stores", 1, 1),
]

for cat_name, r, c in tiles_data:
    t = CATEGORY_THEMES[cat_name]
    tile = tk.Frame(badge_grid, bg=COLORS["card"], width=216, height=58, highlightbackground=t["btn"], highlightthickness=1)
    tile.grid(row=r, column=c, padx=8, pady=6)
    tile.pack_propagate(False)

    tk.Frame(tile, bg=t["btn"], width=5).pack(side="left", fill="y")
    tk.Label(tile, text=f"  {t['icon']}  {cat_name}", font=("Segoe UI", 11, "bold"), bg=COLORS["card"], fg=COLORS["text"]).pack(side="left", padx=8)

# ==================================================
# 2. ROLE SELECTION PAGE (FULL-WIDTH 2-COLUMN CARDS)
# ==================================================

build_topbar(login_frame, "Portal Access", "Select your account type", back_cmd=back_to_home, back_text="← Home")

role_container = tk.Frame(login_frame, bg=COLORS["bg"])
role_container.pack(fill="both", expand=True, padx=60, pady=45)

tk.Label(role_container, text="How would you like to continue?", font=("Segoe UI", 24, "bold"), bg=COLORS["bg"], fg=COLORS["text"]).pack(anchor="w")
tk.Label(role_container, text="Choose between the Citizen Emergency Finder or the Administrator Management Console.", font=("Segoe UI", 11), bg=COLORS["bg"], fg=COLORS["muted"]).pack(anchor="w", pady=(4, 30))

cards_row = tk.Frame(role_container, bg=COLORS["bg"])
cards_row.pack(fill="both", expand=True)

# User Portal Card
user_role_card = tk.Frame(cards_row, bg=COLORS["card"], highlightbackground=COLORS["emerald"], highlightthickness=2)
user_role_card.pack(side="left", fill="both", expand=True, padx=(0, 18))

tk.Frame(user_role_card, bg=COLORS["emerald"], height=8).pack(fill="x")
tk.Label(user_role_card, text="👤", font=("Segoe UI", 36), bg=COLORS["card"], fg=COLORS["emerald"]).pack(anchor="w", padx=30, pady=(28, 8))
tk.Label(user_role_card, text="Citizen / User Portal", font=("Segoe UI", 19, "bold"), bg=COLORS["card"], fg=COLORS["text"]).pack(anchor="w", padx=30)
tk.Label(
    user_role_card,
    text="Search nearby hospitals, police stations, fire services, and medical stores by location. View contact numbers and in-app GIS mapping and distance search.",
    font=("Segoe UI", 11), bg=COLORS["card"], fg=COLORS["muted"], wraplength=380, justify="left"
).pack(anchor="w", padx=30, pady=(10, 28))

make_button(
    user_role_card, "Continue as User  →", open_user_signin,
    bg=COLORS["emerald"], hover=COLORS["emerald_hover"],
    font=("Segoe UI", 12, "bold"), pady=12, padx=24
).pack(anchor="w", padx=30)

# Admin Portal Card
admin_role_card = tk.Frame(cards_row, bg=COLORS["card"], highlightbackground=COLORS["purple"], highlightthickness=2)
admin_role_card.pack(side="right", fill="both", expand=True, padx=(18, 0))

tk.Frame(admin_role_card, bg=COLORS["purple"], height=8).pack(fill="x")
tk.Label(admin_role_card, text="🛡️", font=("Segoe UI", 36), bg=COLORS["card"], fg=COLORS["purple"]).pack(anchor="w", padx=30, pady=(28, 8))
tk.Label(admin_role_card, text="Administrator Console", font=("Segoe UI", 19, "bold"), bg=COLORS["card"], fg=COLORS["text"]).pack(anchor="w", padx=30)
tk.Label(
    admin_role_card,
    text="Authorized portal to add new emergency resources, update contact numbers and addresses, and maintain your directory.",
    font=("Segoe UI", 11), bg=COLORS["card"], fg=COLORS["muted"], wraplength=380, justify="left"
).pack(anchor="w", padx=30, pady=(10, 28))

make_button(
    admin_role_card, "Continue as Admin  →", open_admin_password,
    bg=COLORS["purple"], hover="#7C3AED",
    font=("Segoe UI", 12, "bold"), pady=12, padx=24
).pack(anchor="w", padx=30)

# ==================================================
# 3. USER SIGN IN PAGE (SPLIT SCREEN + GRAPHIC)
# ==================================================

build_topbar(user_frame, "User Authentication", "Sign in or create an account", back_cmd=back_to_login, accent_color=COLORS["emerald"])

user_split = tk.Frame(user_frame, bg=COLORS["bg"])
user_split.pack(fill="both", expand=True, padx=50, pady=35)

u_left = tk.Frame(user_split, bg=COLORS["card"], padx=35, pady=28, highlightbackground=COLORS["border"], highlightthickness=1)
u_left.pack(side="left", fill="both", expand=True, padx=(0, 20))

u_shield_canvas = tk.Canvas(u_left, width=340, height=185, bg=COLORS["card"], highlightthickness=0)
u_shield_canvas.pack(pady=(5, 10))
draw_shield_graphic(u_shield_canvas, accent=COLORS["emerald"])

tk.Label(u_left, text="CITIZEN ACCESS", font=("Segoe UI", 10, "bold"), bg=COLORS["card"], fg=COLORS["emerald"]).pack(anchor="w")
tk.Label(u_left, text="Quick Access to Emergency Services", font=("Segoe UI", 19, "bold"), bg=COLORS["card"], fg=COLORS["text"], wraplength=360, justify="left").pack(anchor="w", pady=(4, 12))
tk.Label(u_left, text="✓  Instant account creation for new users\n✓  In-app GIS route planning\n✓  Copy emergency phone numbers easily", font=("Segoe UI", 11), bg=COLORS["card"], fg=COLORS["muted"], justify="left").pack(anchor="w")

u_right = tk.Frame(user_split, bg=COLORS["panel"], padx=40, pady=35, highlightbackground=COLORS["border"], highlightthickness=1)
u_right.pack(side="right", fill="both", expand=True, padx=(20, 0))

tk.Label(u_right, text="Sign In / Create Account", font=("Segoe UI", 18, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w", pady=(0, 18))

tk.Label(u_right, text="Full Name", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
username_entry = make_entry(u_right, width=38)
username_entry.pack(fill="x", pady=(4, 12))

tk.Label(u_right, text="Email Address", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
email_entry = make_entry(u_right, width=38)
email_entry.pack(fill="x", pady=(4, 12))

tk.Label(u_right, text="Password", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
user_pass_frame = tk.Frame(u_right, bg=COLORS["panel"])
user_pass_frame.pack(fill="x", pady=(4, 22))

password_entry = make_entry(user_pass_frame, width=30, show="*")
password_entry.pack(side="left", fill="x", expand=True)
password_entry.bind("<Return>", user_signin)

user_eye_btn = make_button(
    user_pass_frame, "Show", toggle_user_password,
    bg=COLORS["secondary"], hover=COLORS["secondary_hover"],
    width=7, font=("Segoe UI", 9, "bold"), pady=4, padx=6
)
user_eye_btn.pack(side="left", padx=(8, 0))

make_button(u_right, "Sign In to Emergency Locator  →", user_signin, bg=COLORS["emerald"], hover=COLORS["emerald_hover"], font=("Segoe UI", 11, "bold"), pady=11).pack(fill="x")

# ==================================================
# 4. ADMIN PASSWORD PAGE (SPLIT SCREEN + SHIELD GRAPHIC)
# ==================================================

build_topbar(admin_password_frame, "Admin Security", "Protected Console", back_cmd=back_from_admin, accent_color=COLORS["purple"])

admin_split = tk.Frame(admin_password_frame, bg=COLORS["bg"])
admin_split.pack(fill="both", expand=True, padx=50, pady=40)

a_left = tk.Frame(admin_split, bg=COLORS["card"], padx=35, pady=30, highlightbackground=COLORS["border"], highlightthickness=1)
a_left.pack(side="left", fill="both", expand=True, padx=(0, 20))

a_shield_canvas = tk.Canvas(a_left, width=340, height=185, bg=COLORS["card"], highlightthickness=0)
a_shield_canvas.pack(pady=(5, 10))
draw_shield_graphic(a_shield_canvas, accent=COLORS["purple"])

tk.Label(a_left, text="RESTRICTED ACCESS", font=("Segoe UI", 10, "bold"), bg=COLORS["card"], fg=COLORS["purple"]).pack(anchor="w")
tk.Label(a_left, text="Administrator Control Center", font=("Segoe UI", 20, "bold"), bg=COLORS["card"], fg=COLORS["text"], wraplength=360, justify="left").pack(anchor="w", pady=(6, 12))
tk.Label(a_left, text="Add, view, edit, and delete emergency service records in your local SQLite database.", font=("Segoe UI", 11), bg=COLORS["card"], fg=COLORS["muted"], wraplength=360, justify="left").pack(anchor="w")

a_right = tk.Frame(admin_split, bg=COLORS["panel"], padx=40, pady=45, highlightbackground=COLORS["border"], highlightthickness=1)
a_right.pack(side="right", fill="both", expand=True, padx=(20, 0))

tk.Label(a_right, text="Verify Admin Passcode", font=("Segoe UI", 18, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w", pady=(0, 8))
tk.Label(a_right, text="First use: create an admin password (8+ characters). Later: enter your saved password.", font=("Segoe UI", 10), bg=COLORS["panel"], fg=COLORS["muted"]).pack(anchor="w", pady=(0, 22))

tk.Label(a_right, text="Admin Password", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
admin_pass_frame = tk.Frame(a_right, bg=COLORS["panel"])
admin_pass_frame.pack(fill="x", pady=(4, 24))

admin_password_entry = make_entry(admin_pass_frame, width=30, show="*")
admin_password_entry.pack(side="left", fill="x", expand=True)
admin_password_entry.bind("<Return>", check_admin_password)

admin_eye_btn = make_button(
    admin_pass_frame, "Show", toggle_admin_password,
    bg=COLORS["secondary"], hover=COLORS["secondary_hover"],
    width=7, font=("Segoe UI", 9, "bold"), pady=4, padx=6
)
admin_eye_btn.pack(side="left", padx=(8, 0))

make_button(a_right, "Unlock Admin Console  →", check_admin_password, bg=COLORS["purple"], hover="#7C3AED", font=("Segoe UI", 11, "bold"), pady=11).pack(fill="x")

# ==================================================
# 5. ADMIN DASHBOARD (SIDEBAR + ACTION CARDS)
# ==================================================

build_topbar(admin_dashboard_frame, "Admin Console", "Management Workspace", back_cmd=admin_logout, back_text="Logout", accent_color=COLORS["purple"])
build_admin_sidebar(admin_dashboard_frame, "overview")

admin_work = tk.Frame(admin_dashboard_frame, bg=COLORS["bg"], padx=35, pady=30)
admin_work.pack(side="right", fill="both", expand=True)

tk.Label(admin_work, text="Emergency Directory Controls", font=("Segoe UI", 22, "bold"), bg=COLORS["bg"], fg=COLORS["text"]).pack(anchor="w")
tk.Label(admin_work, text="Select an action below or use the sidebar to manage records.", font=("Segoe UI", 11), bg=COLORS["bg"], fg=COLORS["muted"]).pack(anchor="w", pady=(4, 24))

admin_grid = tk.Frame(admin_work, bg=COLORS["bg"])
admin_grid.pack(fill="both", expand=True)
admin_grid.columnconfigure(0, weight=1)
admin_grid.columnconfigure(1, weight=1)

admin_actions = [
    ("➕  Add Emergency Resource", "Register a new hospital, police station, fire service, or medical store.", open_add_resource, COLORS["emerald"], COLORS["emerald_hover"], 0, 0),
    ("📋  View All Resources",     "Browse all records currently stored in the SQLite database.",           open_view_resource, COLORS["royal"],   COLORS["royal_hover"],   0, 1),
    ("✏️  Edit Resource",          "Load any existing record by ID to update phone, address, or category.",  open_edit_resource, COLORS["orange"],  COLORS["orange_hover"],  1, 0),
    ("🗑️  Delete Resource",        "Permanently remove an outdated or duplicate resource using its ID.",     open_delete_resource, COLORS["crimson"], COLORS["crimson_hover"], 1, 1),
]

for title_txt, desc_txt, cmd, col, hov, r, c in admin_actions:
    acard = tk.Frame(admin_grid, bg=COLORS["panel"], padx=24, pady=22, highlightbackground=col, highlightthickness=1)
    acard.grid(row=r, column=c, padx=10, pady=10, sticky="nsew")

    tk.Label(acard, text=title_txt, font=("Segoe UI", 14, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
    tk.Label(acard, text=desc_txt, font=("Segoe UI", 10), bg=COLORS["panel"], fg=COLORS["muted"], wraplength=300, justify="left").pack(anchor="w", pady=(6, 16))
    make_button(acard, "Open Tool  →", cmd, bg=col, hover=hov, font=("Segoe UI", 10, "bold"), pady=7, padx=16).pack(anchor="w")

# ==================================================
# 6. ADD RESOURCE PAGE
# ==================================================

build_topbar(add_resource_frame, "Admin Console", "Add New Resource", back_cmd=back_to_admin_dashboard, back_text="← Console", accent_color=COLORS["emerald"])
build_admin_sidebar(add_resource_frame, "add")

add_work = tk.Frame(add_resource_frame, bg=COLORS["bg"], padx=40, pady=28)
add_work.pack(side="right", fill="both", expand=True)

add_form_panel = tk.Frame(add_work, bg=COLORS["panel"], padx=35, pady=28, highlightbackground=COLORS["border"], highlightthickness=1)
add_form_panel.pack(fill="both", expand=True)

tk.Label(add_form_panel, text="Register New Emergency Resource", font=("Segoe UI", 18, "bold"), bg=COLORS["panel"], fg=COLORS["emerald"]).pack(anchor="w", pady=(0, 16))

tk.Label(add_form_panel, text="Organization / Facility Name", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
add_name_entry = make_entry(add_form_panel, width=50)
add_name_entry.pack(fill="x", pady=(4, 12))

tk.Label(add_form_panel, text="Service Category", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
add_category_var = tk.StringVar(value="Hospitals")
add_cat_menu = tk.OptionMenu(add_form_panel, add_category_var, "Hospitals", "Police Station", "Fire Service", "Medical Stores")
add_cat_menu.config(bg=COLORS["secondary"], fg="white", activebackground=COLORS["primary"], activeforeground="white", font=("Segoe UI", 10, "bold"), relief="flat", bd=0, anchor="w")
add_cat_menu.pack(fill="x", pady=(4, 12))

tk.Label(add_form_panel, text="Location / Area", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
add_location_entry = make_entry(add_form_panel, width=50)
add_location_entry.pack(fill="x", pady=(4, 12))

tk.Label(add_form_panel, text="Emergency Contact Number", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
add_phone_entry = make_entry(add_form_panel, width=50)
add_phone_entry.pack(fill="x", pady=(4, 12))

tk.Label(add_form_panel, text="Full Address", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
add_address_entry = make_entry(add_form_panel, width=50)
add_address_entry.pack(fill="x", pady=(4, 20))
add_address_entry.bind("<Return>", add_resource)

make_button(add_form_panel, "✓  Save Resource", add_resource, bg=COLORS["emerald"], hover=COLORS["emerald_hover"], font=("Segoe UI", 11, "bold"), pady=11).pack(anchor="w")

# ==================================================
# 7. VIEW RESOURCES PAGE
# ==================================================

build_topbar(view_resource_frame, "Admin Console", "All Directory Records", back_cmd=back_to_admin_dashboard, back_text="← Console", accent_color=COLORS["royal"])
build_admin_sidebar(view_resource_frame, "view")

view_container = tk.Frame(view_resource_frame, bg=COLORS["bg"])
view_container.pack(side="right", fill="both", expand=True, pady=12)

resource_canvas = tk.Canvas(view_container, bg=COLORS["bg"], highlightthickness=0)
resource_canvas.pack(side="left", fill="both", expand=True)

scrollbar = tk.Scrollbar(view_container, orient="vertical", command=resource_canvas.yview, bg=COLORS["secondary"], troughcolor=COLORS["bg"], activebackground=COLORS["primary"], bd=0, highlightthickness=0)
scrollbar.pack(side="right", fill="y")
resource_canvas.configure(yscrollcommand=scrollbar.set)
enable_mousewheel(resource_canvas)

resource_list_frame = tk.Frame(resource_canvas, bg=COLORS["bg"])
canvas_window = resource_canvas.create_window((0, 0), window=resource_list_frame, anchor="nw")

resource_list_frame.bind("<Configure>", lambda e: resource_canvas.configure(scrollregion=resource_canvas.bbox("all")))
resource_canvas.bind("<Configure>", lambda e: resource_canvas.itemconfig(canvas_window, width=e.width))

# ==================================================
# 8. EDIT RESOURCE PAGE
# ==================================================

build_topbar(edit_resource_frame, "Admin Console", "Update Resource", back_cmd=back_to_admin_dashboard, back_text="← Console", accent_color=COLORS["orange"])
build_admin_sidebar(edit_resource_frame, "edit")

edit_work = tk.Frame(edit_resource_frame, bg=COLORS["bg"], padx=40, pady=24)
edit_work.pack(side="right", fill="both", expand=True)

edit_panel = tk.Frame(edit_work, bg=COLORS["panel"], padx=35, pady=24, highlightbackground=COLORS["border"], highlightthickness=1)
edit_panel.pack(fill="both", expand=True)

tk.Label(edit_panel, text="Modify Existing Resource", font=("Segoe UI", 18, "bold"), bg=COLORS["panel"], fg=COLORS["orange"]).pack(anchor="w", pady=(0, 12))

id_search_frame = tk.Frame(edit_panel, bg=COLORS["panel"])
id_search_frame.pack(fill="x", pady=(0, 14))

tk.Label(id_search_frame, text="Enter Resource ID:", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(side="left")
edit_id_entry = make_entry(id_search_frame, width=16)
edit_id_entry.pack(side="left", padx=12)
edit_id_entry.bind("<Return>", load_resource_for_edit)

make_button(id_search_frame, "Load Resource", load_resource_for_edit, bg=COLORS["orange"], hover=COLORS["orange_hover"], font=("Segoe UI", 10, "bold"), pady=5, padx=16).pack(side="left")

tk.Label(edit_panel, text="Facility Name", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
edit_name_entry = make_entry(edit_panel, width=50)
edit_name_entry.pack(fill="x", pady=(3, 10))

tk.Label(edit_panel, text="Category", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
edit_category_var = tk.StringVar(value="Hospitals")
edit_cat_menu = tk.OptionMenu(edit_panel, edit_category_var, "Hospitals", "Police Station", "Fire Service", "Medical Stores")
edit_cat_menu.config(bg=COLORS["secondary"], fg="white", activebackground=COLORS["primary"], activeforeground="white", font=("Segoe UI", 10, "bold"), relief="flat", bd=0, anchor="w")
edit_cat_menu.pack(fill="x", pady=(3, 10))

tk.Label(edit_panel, text="Location / Area", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
edit_location_entry = make_entry(edit_panel, width=50)
edit_location_entry.pack(fill="x", pady=(3, 10))

tk.Label(edit_panel, text="Phone Number", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
edit_phone_entry = make_entry(edit_panel, width=50)
edit_phone_entry.pack(fill="x", pady=(3, 10))

tk.Label(edit_panel, text="Full Address", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
edit_address_entry = make_entry(edit_panel, width=50)
edit_address_entry.pack(fill="x", pady=(3, 16))

make_button(edit_panel, "✓  Update Resource", update_resource, bg=COLORS["emerald"], hover=COLORS["emerald_hover"], font=("Segoe UI", 11, "bold"), pady=10, padx=22).pack(anchor="w")

# ==================================================
# 9. DELETE RESOURCE PAGE
# ==================================================

build_topbar(delete_resource_frame, "Admin Console", "Remove Resource", back_cmd=back_to_admin_dashboard, back_text="← Console", accent_color=COLORS["crimson"])
build_admin_sidebar(delete_resource_frame, "delete")

del_work = tk.Frame(delete_resource_frame, bg=COLORS["bg"], padx=40, pady=40)
del_work.pack(side="right", fill="both", expand=True)

del_panel = tk.Frame(del_work, bg=COLORS["panel"], padx=38, pady=35, highlightbackground=COLORS["crimson"], highlightthickness=1)
del_panel.pack(fill="x")

tk.Label(del_panel, text="⚠️  Delete Resource Record", font=("Segoe UI", 20, "bold"), bg=COLORS["panel"], fg=COLORS["crimson"]).pack(anchor="w")
tk.Label(del_panel, text="Enter the Resource ID you want to permanently delete from the database.", font=("Segoe UI", 11), bg=COLORS["panel"], fg=COLORS["muted"]).pack(anchor="w", pady=(6, 22))

tk.Label(del_panel, text="Resource ID", font=("Segoe UI", 10, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w")
delete_id_entry = make_entry(del_panel, width=30)
delete_id_entry.pack(anchor="w", pady=(4, 22))
delete_id_entry.bind("<Return>", delete_resource)

make_button(del_panel, "🗑️  Delete Resource", delete_resource, bg=COLORS["crimson"], hover=COLORS["crimson_hover"], font=("Segoe UI", 11, "bold"), pady=11, padx=24).pack(anchor="w")

# ==================================================
# 10. USER SEARCH DASHBOARD PAGE (FULL-WIDTH + ROUTE GRAPHIC)
# ==================================================

build_topbar(dashboard_frame, "Emergency Locator", "Search nearby services", back_cmd=back_to_signin, back_text="Sign Out", accent_color=COLORS["emerald"])

dash_body = tk.Frame(dashboard_frame, bg=COLORS["bg"], padx=45, pady=28)
dash_body.pack(fill="both", expand=True)

# Top Header Row with Compass Route Graphic
dash_header_row = tk.Frame(dash_body, bg=COLORS["bg"])
dash_header_row.pack(fill="x", pady=(0, 20))

header_text_col = tk.Frame(dash_header_row, bg=COLORS["bg"])
header_text_col.pack(side="left", fill="both", expand=True)

welcome_label = tk.Label(header_text_col, text="👋 Welcome to Rescue Map", font=("Segoe UI", 12, "bold"), bg=COLORS["bg"], fg=COLORS["emerald"])
welcome_label.pack(anchor="w", pady=(10, 2))

tk.Label(header_text_col, text="Find Emergency Services Near You", font=("Segoe UI", 24, "bold"), bg=COLORS["bg"], fg=COLORS["text"]).pack(anchor="w")
tk.Label(header_text_col, text="Choose a service and city, then select a resource for current-location directions.", font=("Segoe UI", 11), bg=COLORS["bg"], fg=COLORS["muted"]).pack(anchor="w", pady=(4, 0))

compass_card = tk.Frame(dash_header_row, bg=COLORS["panel"], padx=8, pady=6, highlightbackground=COLORS["border"], highlightthickness=1)
compass_card.pack(side="right")

compass_canvas = tk.Canvas(compass_card, width=260, height=110, bg=COLORS["panel"], highlightthickness=0)
compass_canvas.pack()
draw_compass_banner(compass_canvas)

# Main Full-Width Search Workspace
search_panel = tk.Frame(dash_body, bg=COLORS["panel"], padx=35, pady=32, highlightbackground=COLORS["border"], highlightthickness=1)
search_panel.pack(fill="both", expand=True)

tk.Label(search_panel, text="Step 1: Choose Required Service", font=("Segoe UI", 12, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w", pady=(0, 12))

service_var = tk.StringVar(value="Hospitals")
quick_cat_frame = tk.Frame(search_panel, bg=COLORS["panel"])
quick_cat_frame.pack(fill="x", pady=(0, 26))

cat_buttons = {}

def select_category(cat_name):
    service_var.set(cat_name)
    for name, btn in cat_buttons.items():
        t = CATEGORY_THEMES[name]
        if name == cat_name:
            btn.config(bg=t["btn"], fg="white")
            add_hover_effect(btn, t["btn"], t["hover"])
        else:
            btn.config(bg=COLORS["card"], fg=t["fg"])
            add_hover_effect(btn, COLORS["card"], COLORS["card_hover"])

for cat_val in ("Hospitals", "Police Station", "Fire Service", "Medical Stores"):
    t = CATEGORY_THEMES[cat_val]
    b = make_button(
        quick_cat_frame, f"{t['icon']}   {cat_val}",
        command=lambda c=cat_val: select_category(c),
        bg=COLORS["card"], hover=COLORS["card_hover"],
        font=("Segoe UI", 11, "bold"), pady=13, padx=18
    )
    b.pack(side="left", fill="x", expand=True, padx=6)
    cat_buttons[cat_val] = b

select_category("Hospitals")

tk.Label(search_panel, text="Step 2: Enter City / Area (optional)", font=("Segoe UI", 12, "bold"), bg=COLORS["panel"], fg=COLORS["text"]).pack(anchor="w", pady=(0, 8))

search_bar_row = tk.Frame(search_panel, bg=COLORS["panel"])
search_bar_row.pack(fill="x")

location_entry = make_entry(search_bar_row, width=45, font=("Segoe UI", 13))
location_entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 14))
location_entry.bind("<Return>", search_emergency)

make_button(
    search_bar_row, "🔍   Find Help Now", search_emergency,
    bg=COLORS["emerald"], hover=COLORS["emerald_hover"],
    font=("Segoe UI", 12, "bold"), pady=11, padx=28
).pack(side="right")

# ==================================================
# START PROGRAM
# ==================================================

tk.Label(home_frame, text="Emergency in India? Call 112. Directory information may be outdated; verify before travel.", bg=COLORS["bg"], fg=COLORS["accent"], font=("Segoe UI", 10)).pack(side="bottom", pady=10)
make_button(login_frame, "Emergency search without login", open_dashboard, bg=COLORS["secondary"], hover=COLORS["secondary_hover"]).pack(side="bottom", pady=10)

from tkinter import ttk
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlencode
servers = []

def directions(lat, lon):
    # Localhost allows browser geolocation without an external location API.
    fallback = 'https://www.openstreetmap.org/directions?' + urlencode({'engine': 'fossgis_osrm_car', 'route': f';{lat},{lon}'})
    page = '''<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Rescue Map - Directions</title>
    <style>body{font:18px system-ui;max-width:540px;margin:70px auto;padding:24px}button,a{font:inherit}</style>
    <h2>Finding your current location</h2><p id="status">Allow location access in your browser to calculate the route.</p>
    <button onclick="locate()">Use my current location</button>
    <p><a id="manual">Enter starting location manually</a></p>
    <script>
    const destination = DESTINATION;
    document.getElementById('manual').href = FALLBACK;
    function locate(){
      if(!navigator.geolocation){document.getElementById('status').textContent='Location unavailable. Enter your starting location manually.';return;}
      navigator.geolocation.getCurrentPosition(p=>{
        const start=p.coords.latitude+','+p.coords.longitude;
        const url=new URL('https://www.openstreetmap.org/directions');
        url.searchParams.set('engine','fossgis_osrm_car');
        url.searchParams.set('route',start+';'+destination);
        window.location.replace(url.href);
      },()=>{document.getElementById('status').textContent='Location unavailable or permission denied. Use the manual starting location link below.';},
      {enableHighAccuracy:true,timeout:15000,maximumAge:0});
    }
    locate();
    </script></html>'''.replace('DESTINATION', json.dumps(f'{lat},{lon}')).replace('FALLBACK', json.dumps(fallback))
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != '/':
                self.send_error(404); return
            body = page.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def log_message(self, *args):
            pass
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    servers.append(server)
    Thread(target=server.serve_forever, daemon=True).start()
    if not webbrowser.open(f'http://127.0.0.1:{server.server_port}/'):
        launch_map(f'http://127.0.0.1:{server.server_port}/')



def parse_coordinates(text):
    lat, lon = map(float, text.split(','))
    if not (-85 <= lat <= 85 and -180 <= lon <= 180):
        raise ValueError('Coordinates outside supported map range')
    return lat, lon


def background(window, task, done, failed):
    result = queue.Queue()
    def worker():
        try: result.put((True, task()))
        except Exception as exc: result.put((False, str(exc)))
    def poll():
        try: ok, value = result.get_nowait()
        except queue.Empty:
            window.after(100, poll)
            return
        (done if ok else failed)(value)
    threading.Thread(target=worker, daemon=True).start()
    window.after(100, poll)


def coordinate_manager():
    if not admin_authenticated: return
    w = tk.Toplevel(root)
    w.title('GIS - Manage resource coordinates')
    w.geometry('860x500')
    tree = ttk.Treeview(w, columns=('id','name','area','lat','lon'), show='headings')
    for key, width in zip(('id','name','area','lat','lon'), (55,250,160,130,130)):
        tree.heading(key,text=key.upper()); tree.column(key,width=width)
    tree.pack(fill='both',expand=True,padx=12,pady=12)
    def refresh():
        tree.delete(*tree.get_children())
        with sqlite3.connect(DATABASE_NAME) as db:
            for row in db.execute('SELECT resource_id,name,location,latitude,longitude FROM emergency_resources ORDER BY name'):
                tree.insert('', 'end', iid=str(row[0]), values=[x if x is not None else '' for x in row])
    def selected():
        if not admin_authenticated or not tree.selection():
            messagebox.showwarning('Select resource','Select a resource while logged in as admin.',parent=w); return None
        return int(tree.selection()[0])
    def save(rid, point):
        if not admin_authenticated: return
        with sqlite3.connect(DATABASE_NAME) as db:
            db.execute('UPDATE emergency_resources SET latitude=?,longitude=? WHERE resource_id=?', (*point,rid))
        refresh()
    def manual():
        rid=selected()
        if rid is None: return
        value=simpledialog.askstring('Coordinates','Enter verified latitude, longitude:',parent=w)
        if value is None: return
        try: save(rid,parse_coordinates(value))
        except ValueError: messagebox.showerror('Invalid coordinates','Enter valid latitude, longitude.',parent=w)
    def lookup():
        rid=selected()
        if rid is None: return
        with sqlite3.connect(DATABASE_NAME) as db:
            row=db.execute('SELECT name,address,location FROM emergency_resources WHERE resource_id=?',(rid,)).fetchone()
        if not row: return
        query=', '.join(dict.fromkeys((*row,'India')))
        if not messagebox.askyesno('Geocode','Send this resource address to Nominatim?',parent=w): return
        lookup_btn.config(state='disabled')
        def complete(result):
            lookup_btn.config(state='normal')
            if not result: messagebox.showwarning('No match','Enter coordinates manually.',parent=w); return
            if messagebox.askyesno('Verify match',f'{result[2]}\n{result[0]}, {result[1]}\nSave only if this is the correct facility.',parent=w):
                with sqlite3.connect(DATABASE_NAME) as db:
                    current=db.execute('SELECT name,address,location FROM emergency_resources WHERE resource_id=?',(rid,)).fetchone()
                if current==row: save(rid,result[:2])
        def fail(error):
            lookup_btn.config(state='normal'); messagebox.showerror('Geocoding failed',error,parent=w)
        background(w,lambda:geocode(query),complete,fail)
    tk.Label(w,text='Select a record. Verify its coordinates before saving. Address edits clear old coordinates.').pack(pady=5)
    tk.Button(w,text='Enter coordinates manually',command=manual).pack(side='left',padx=12,pady=12)
    lookup_btn=tk.Button(w,text='Find coordinates by address',command=lookup); lookup_btn.pack(side='left',padx=12)
    refresh()



def open_results_page(location='', service='All categories'):
    for widget in results_frame.winfo_children():
        widget.destroy()
    show_frame(results_frame)
    build_topbar(results_frame, 'Emergency Resource Directory', back_cmd=back_to_dashboard, back_text='← Back to Dashboard')
    body = tk.Frame(results_frame, bg=COLORS['bg'])
    body.pack(fill='both', expand=True, padx=32, pady=22)
    tk.Label(body, text='Find a resource and get directions', font=('Segoe UI', 22, 'bold'), bg=COLORS['bg'], fg=COLORS['text']).pack(anchor='w')
    rows = get_resources()
    filters = tk.Frame(body, bg=COLORS['bg']); filters.pack(fill='x', pady=15)
    cities = ['All cities'] + sorted({r[3] for r in rows})
    city = ttk.Combobox(filters, state='readonly', values=cities, width=22)
    city.set(next((c for c in cities if c.casefold()==location.casefold()), 'All cities')); city.pack(side='left', padx=(0,12))
    categories = ['All categories'] + list(CATEGORY_THEMES)
    category = ttk.Combobox(filters, state='readonly', values=categories, width=23)
    category.set(service if service in categories else 'All categories'); category.pack(side='left', padx=(0,12))
    query = ttk.Entry(filters, width=26); query.pack(side='left')
    if location and city.get()=='All cities': query.insert(0,location)
    count = tk.Label(filters, bg=COLORS['bg'], fg=COLORS['muted']); count.pack(side='right')
    area = tk.Frame(body); area.pack(fill='both', expand=True)
    table = ttk.Treeview(area, columns=('name','category','city','map'), show='headings', selectmode='browse')
    for key, title, width in [('name','Resource name',360),('category','Category',150),('city','City',130),('map','Map location',120)]:
        table.heading(key,text=title); table.column(key,width=width,minwidth=80)
    scroll=ttk.Scrollbar(area,orient='vertical',command=table.yview); scroll.pack(side='right',fill='y'); table.configure(yscrollcommand=scroll.set); table.pack(side='left',fill='both',expand=True)
    by_id = {str(r[0]):r for r in rows}
    details = tk.StringVar(value='Select a resource to see its details.')
    tk.Label(body,textvariable=details,bg=COLORS['bg'],fg=COLORS['muted'],wraplength=950,justify='left').pack(anchor='w',pady=10)
    def refresh(event=None):
        table.delete(*table.get_children())
        details.set('Select a resource to see its details.')
        for rid,name,cat,place,phone,address,lat,lon in rows:
            if city.get() not in ('All cities',place) or category.get() not in ('All categories',cat): continue
            if query.get().strip().casefold() not in (name+' '+place+' '+address).casefold(): continue
            table.insert('', 'end', iid=str(rid), values=(name,cat,place,'Available' if lat is not None and lon is not None else 'Not set'))
        count.config(text=f'{len(table.get_children())} resources')
    def selected():
        return by_id[table.selection()[0]] if table.selection() else None
    def display(event=None):
        row=selected()
        if row: details.set(f'{row[1]} | {row[5]} | Phone: {row[4]}')
    def navigate(event=None):
        row=selected()
        if not row: messagebox.showinfo('Select resource','Select a resource first.'); return
        try:
            lat,lon=parse_coordinates(f'{row[6]},{row[7]}')
        except (ValueError,TypeError):
            messagebox.showwarning('Map location missing','Ask the administrator to verify and save the coordinates for this resource.'); return
        try: directions(lat,lon)
        except OSError as error: messagebox.showerror('Directions',str(error))
    city.bind('<<ComboboxSelected>>',refresh); category.bind('<<ComboboxSelected>>',refresh); query.bind('<KeyRelease>',refresh)
    table.bind('<<TreeviewSelect>>',display); table.bind('<Double-1>',navigate)
    make_button(body,'Get Directions from Current Location',navigate,bg=COLORS['emerald'],hover=COLORS['emerald_hover']).pack(pady=12)
    tk.Label(body,text='OpenStreetMap • Internet and browser location permission required • Emergency: 112',bg=COLORS['bg'],fg=COLORS['accent']).pack()
    refresh()

make_button(search_panel,'Browse All Cities / Get Directions',lambda:open_results_page(),bg=COLORS['primary'],hover=COLORS['primary_hover']).pack(anchor='w',pady=12)
make_button(admin_work,'Manage Map Coordinates',coordinate_manager,bg=COLORS['primary'],hover=COLORS['primary_hover']).pack(anchor='w',pady=8)

def close_app():
    for server in servers:
        server.shutdown(); server.server_close()
    root.destroy()

root.protocol('WM_DELETE_WINDOW',close_app)
show_frame(home_frame)
if __name__=='__main__':
    root.mainloop()

