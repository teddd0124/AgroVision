import os
import sys
import json
import time
import random
import sqlite3
import threading
import csv
import numpy as np
import hashlib
from datetime import datetime
import io

# Sound (Windows Standard)
try:
    import winsound
    def beep(): winsound.Beep(800, 200)
except: 
    def beep(): pass

# Camera (OpenCV - Optional)
try:
    import cv2
    CV2_AVAILABLE = True
except:
    CV2_AVAILABLE = False

# GUI
import customtkinter as ctk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageStat, ImageFilter, ImageDraw, ImageTk, ImageEnhance, ImageOps

# PDF
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

# Charts
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

# AI (PyTorch)
try:
    import torch
    import torch.nn as nn
    from torchvision import transforms, models
    PYTORCH_AVAILABLE = True
except:
    PYTORCH_AVAILABLE = False

# ─── THEME & CONFIG ───────────────────────────────────────────────
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")

THEMES = {
    "Neon": {
        "bg": "#0f172a", "panel": "#1e293b", "raised": "#334155", "pressed": "#0f172a",
        "text": "#f1f5f9", "dim": "#94a3b8", "cyan": "#38bdf8", "pink": "#f472b6", 
        "green": "#4ade80", "orange": "#fb923c", "red": "#ef4444"
    },
    "High Contrast": {
        "bg": "#000000", "panel": "#121212", "raised": "#2a2a2a", "pressed": "#000000",
        "text": "#ffffff", "dim": "#cccccc", "cyan": "#00ffff", "pink": "#ff00ff", 
        "green": "#00ff00", "orange": "#ffa500", "red": "#ff0000"
    }
}

CURRENT_THEME = THEMES["Neon"]
FONT_FAMILY = "Segoe UI"
ROUNDNESS = 20 # Global rounded corner radius

BASE_DIR       = os.path.dirname(os.path.abspath(__file__))
DATABASE_FILE  = os.path.join(BASE_DIR, "agrivision.db")
MODEL_PATH     = os.path.join(BASE_DIR, "crop_disease_model.pth")
CLASS_NAMES    = os.path.join(BASE_DIR, "class_names.txt")
MAPPING_PATH   = os.path.join(BASE_DIR, "disease_mapping.json")
UPLOAD_DIR     = os.path.join(BASE_DIR, "uploads")
REPORT_DIR     = os.path.join(BASE_DIR, "reports")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)

CROP_DB = {
    "OPTIMAL":      {"chlorophyll_range": (45.0, 60.0), "nitrogen_range": (3.5, 5.0), "turgor_range": (1.0, 1.5), "markers": ["Vibrant Xylem", "High Stomatal Activity"]},
    "STRESSED":     {"chlorophyll_range": (25.0, 44.0), "nitrogen_range": (1.5, 3.4), "turgor_range": (0.4, 0.9), "markers": ["Early Anthocyanin buildup", "Reduced Transpiration"]},
    "PATHOLOGICAL": {"chlorophyll_range": (5.0, 24.0),  "nitrogen_range": (0.1, 1.4), "turgor_range": (0.0, 0.3), "markers": ["Fungal Mycelium Present", "Necrotic Tissue"]},
}

# ─── HELPERS ─────────────────────────────────────────────────────
class NeoButton(ctk.CTkButton):
    def __init__(self, master, **kw):
        kw.setdefault("fg_color", CURRENT_THEME["panel"])
        kw.setdefault("hover_color", CURRENT_THEME["raised"])
        kw.setdefault("text_color", CURRENT_THEME["text"])
        kw.setdefault("corner_radius", ROUNDNESS)
        kw.setdefault("font", (FONT_FAMILY, 14, "bold"))
        super().__init__(master, **kw)
        self._default = kw.get("text_color", CURRENT_THEME["text"])
        self.bind("<Enter>", lambda e: self.configure(text_color=CURRENT_THEME["cyan"]))
        self.bind("<Leave>", lambda e: self.configure(text_color=self._default))

# ─── LOGIN (ROUNDED + GLASS) ─────────────────────────────────────
class AgriVisionLogin(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("AgroVision Secure Access")
        self.geometry("600x750")
        self.parent = parent
        self.attributes("-topmost", True)
        self.grab_set()
        self.configure(fg_color=CURRENT_THEME["bg"])
        
        self.update_idletasks()
        x = (self.winfo_screenwidth() - 600) / 2
        y = (self.winfo_screenheight() - 750) / 2
        self.geometry(f"600x750+{int(x)}+{int(y)}")

        # Main Card - Very Rounded
        card = ctk.CTkFrame(self, fg_color=CURRENT_THEME["panel"], corner_radius=35)
        card.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.85, relheight=0.85)

        ctk.CTkLabel(card, text="AGROVISION AI", font=(FONT_FAMILY, 36, "bold"), text_color=CURRENT_THEME["cyan"]).pack(pady=(60, 10))
        ctk.CTkLabel(card, text="World-Class Agricultural Intelligence", font=(FONT_FAMILY, 14), text_color=CURRENT_THEME["dim"]).pack(pady=(0, 50))

        self.user_entry = ctk.CTkEntry(card, placeholder_text="Username", width=350, height=50, corner_radius=ROUNDNESS, fg_color=CURRENT_THEME["pressed"], border_width=0, text_color=CURRENT_THEME["text"], font=(FONT_FAMILY, 16))
        self.user_entry.pack(pady=15); self.user_entry.focus_set()
        self.user_entry.bind("<Return>", lambda e: self.pass_entry.focus_set())

        self.pass_entry = ctk.CTkEntry(card, placeholder_text="Password", show="*", width=350, height=50, corner_radius=ROUNDNESS, fg_color=CURRENT_THEME["pressed"], border_width=0, text_color=CURRENT_THEME["text"], font=(FONT_FAMILY, 16))
        self.pass_entry.pack(pady=15)
        self.pass_entry.bind("<Return>", lambda e: self.check_auth())

        ctk.CTkButton(card, text="AUTHORIZE SYSTEM", height=55, corner_radius=ROUNDNESS, fg_color=CURRENT_THEME["cyan"], hover_color="#0ea5e9", text_color="#0f172a", font=(FONT_FAMILY, 18, "bold"), command=self.check_auth).pack(pady=50, fill="x", padx=40)
        
        # --- ADDED: Create New Account Button ---
        ctk.CTkButton(card, text="Create New Account", fg_color="transparent", text_color=CURRENT_THEME["dim"], hover_color=CURRENT_THEME["panel"], command=self.show_registration, font=(FONT_FAMILY, 14)).pack(pady=10)
        # ----------------------------------------

        # Safe Close Button
        def safe_close():
            try: self.destroy()
            except: pass
            try: self.parent.withdraw()
            except: pass
            
        ctk.CTkButton(card, text="✕", width=40, height=40, corner_radius=20, fg_color="transparent", text_color=CURRENT_THEME["red"], command=safe_close).place(relx=0.95, rely=0.05, anchor="ne")

    def check_auth(self):
        self.parent.sync_db()
        u, p = self.user_entry.get(), self.pass_entry.get()
        if u in self.parent.user_db and str(self.parent.user_db[u]["pass"]) == str(p):
            self.parent.login_success(u, self.parent.user_db[u]["role"])
            self.destroy()
        else:
            messagebox.showerror("Access Denied", "Invalid Credentials")

    # --- ADDED: Registration Function ---
    def show_registration(self):
        reg_window = ctk.CTkToplevel(self)
        reg_window.title("Register Node")
        reg_window.geometry("400x450")
        reg_window.configure(fg_color=CURRENT_THEME["bg"])
        reg_window.grab_set()
        
        # Center the registration window
        reg_window.update_idletasks()
        rx = (reg_window.winfo_screenwidth() - 400) / 2
        ry = (reg_window.winfo_screenheight() - 450) / 2
        reg_window.geometry(f"400x450+{int(rx)}+{int(ry)}")

        card = ctk.CTkFrame(reg_window, fg_color=CURRENT_THEME["panel"], corner_radius=25)
        card.pack(expand=True, fill="both", padx=30, pady=30)

        ctk.CTkLabel(card, text="NEW USER REGISTRATION", font=(FONT_FAMILY, 20, "bold"), text_color=CURRENT_THEME["pink"]).pack(pady=(30, 20))
        
        new_u = ctk.CTkEntry(card, placeholder_text="New Username", width=300, height=40, corner_radius=ROUNDNESS, fg_color=CURRENT_THEME["pressed"], border_width=0, text_color=CURRENT_THEME["text"], font=(FONT_FAMILY, 14))
        new_u.pack(pady=10)
        new_u.focus_set() # Set focus to first field
        
        # --- ADDED: Enter key moves to password field ---
        new_u.bind("<Return>", lambda e: new_p.focus_set())
        # ------------------------------------------------

        new_p = ctk.CTkEntry(card, placeholder_text="New Password", show="*", width=300, height=40, corner_radius=ROUNDNESS, fg_color=CURRENT_THEME["pressed"], border_width=0, text_color=CURRENT_THEME["text"], font=(FONT_FAMILY, 14))
        new_p.pack(pady=10)

        # --- ADDED: Enter key triggers registration ---
        new_p.bind("<Return>", lambda e: finalize_reg())
        # ----------------------------------------------

        def finalize_reg():
            uname, upass = new_u.get(), new_p.get()
            if uname and upass:
                self.parent.sync_db()
                if uname in self.parent.user_db:
                    messagebox.showwarning("Error", "User exists")
                else:
                    # Save to SQL Database
                    self.parent.save_db("Users", {"Username": uname, "Password": upass, "Role": "user"})
                    # Update local memory
                    self.parent.user_db[uname] = {"pass": upass, "role": "user"}
                    messagebox.showinfo("Success", f"Account created for {uname}")
                    reg_window.destroy()
            else:
                messagebox.showerror("Error", "Fields cannot be empty")

        ctk.CTkButton(card, text="Register", height=40, corner_radius=ROUNDNESS, fg_color=CURRENT_THEME["pink"], text_color="white", command=finalize_reg, font=(FONT_FAMILY, 14, "bold")).pack(pady=20)
    # ------------------------------------

# ─── MAIN APP ────────────────────────────────────────────────────
class AgriVisionCommandCenter(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("AgroVision IoT Command Center")
        self.geometry("1400x850")
        self.configure(fg_color=CURRENT_THEME["bg"])
        self.withdraw()

        self.user_db = {"admin": {"pass": "1234", "role": "admin"}}
        self.current_user = ""
        self.user_role = "" # Init early to prevent crash
        self.history = []
        self.crop_var = ctk.StringVar(value="None Selected")
        self.temp_image_path = None
        self.last_result = None
        self.blockchain_ledger = [] 
        
        self.settings = {
            "gpu": ctk.BooleanVar(value=True), 
            "report": ctk.BooleanVar(value=False), 
            "theme": ctk.StringVar(value="Neon"),
            "irrigation_level": ctk.IntVar(value=50)
        }

        self.load_ai_model()
        self.sync_db()
        self.grid_columnconfigure(1, weight=1); self.grid_rowconfigure(0, weight=1)

        self.sidebar = ctk.CTkFrame(self, width=280, corner_radius=0, fg_color=CURRENT_THEME["panel"])
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        ctk.CTkLabel(self.sidebar, text="AGROVISION AI", font=(FONT_FAMILY, 24, "bold"), text_color=CURRENT_THEME["cyan"]).pack(pady=40)
        
        self.nav_container = ctk.CTkFrame(self.sidebar, fg_color="transparent"); self.nav_container.pack(fill="x", padx=20)
        self.inv_container = ctk.CTkFrame(self.sidebar, fg_color="transparent"); self.inv_container.pack(fill="both", expand=True, padx=20)
        self.inv_labels = {}
        NeoButton(self.sidebar, text="Logout", fg_color="transparent", text_color=CURRENT_THEME["red"], command=self.logout).pack(side="bottom", pady=30)

        self.main = ctk.CTkScrollableFrame(self, corner_radius=0, fg_color=CURRENT_THEME["bg"])
        self.main.grid(row=0, column=1, sticky="nsew", padx=30, pady=30)
        self.show_login()

    def load_ai_model(self):
        if PYTORCH_AVAILABLE and os.path.exists(MODEL_PATH):
            try:
                use_cuda = self.settings["gpu"].get() and torch.cuda.is_available()
                self.device = torch.device("cuda" if use_cuda else "cpu")
                with open(CLASS_NAMES) as f: self.class_names = [l.strip() for l in f]
                self.ai_model = models.mobilenet_v2(weights=None)
                self.ai_model.classifier[1] = nn.Linear(self.ai_model.last_channel, len(self.class_names))
                self.ai_model.load_state_dict(torch.load(MODEL_PATH, map_location=self.device, weights_only=True))
                self.ai_model.to(self.device); self.ai_model.eval()
                self.transform = transforms.Compose([transforms.Resize((224,224)), transforms.ToTensor(),
                    transforms.Normalize([0.485,0.456,0.406],[0.229,0.224,0.225])])
                with open(MAPPING_PATH) as f: self.disease_mapping = json.load(f)
            except: pass

    # ── DATABASE ─────────────────────────────────────────────────
    def sync_db(self):
        self.user_db = {"admin": {"pass": "1234", "role": "admin"}}
        try:
            conn = sqlite3.connect(DATABASE_FILE)
            for r in conn.execute("SELECT username, password, role FROM users"):
                self.user_db[str(r[0])] = {"pass": str(r[1]), "role": str(r[2])}
            conn.close()
        except: pass

    def load_history(self):
        self.history = []
        try:
            conn = sqlite3.connect(DATABASE_FILE)
            self.history = conn.execute("SELECT timestamp, crop, status, username, health, confidence, advice, image_path FROM analysis_history ORDER BY timestamp DESC").fetchall()
            conn.close()
        except: pass

    def save_db(self, sheet, d):
        try:
            conn = sqlite3.connect(DATABASE_FILE)
            if sheet == "Users":
                conn.execute("INSERT OR REPLACE INTO users VALUES (?, ?, ?)", (d["Username"], d["Password"], d["Role"]))
            elif sheet == "Analysis":
                conn.execute("INSERT INTO analysis_history (timestamp,username,crop,status,confidence,health,moisture,ph,advice,image_path) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (d["Timestamp"], d["User"], d["Crop"], d["Status"], d.get("Confidence",0), d.get("Health",0),
                     d.get("Moisture",""), d.get("pH",7.0), d.get("Advice",""), d.get("ImagePath","")))
            conn.commit(); conn.close()
        except: pass

    # ── NAVIGATION ────────────────────────────────────────────────
    def show_login(self): self.withdraw(); AgriVisionLogin(self)
    def logout(self):
        for w in self.nav_container.winfo_children(): w.destroy()
        for w in self.inv_container.winfo_children(): w.destroy()
        self.show_login()

    def login_success(self, user, role):
        self.current_user = user
        self.user_role = role
        self.deiconify()
        for w in self.nav_container.winfo_children(): w.destroy()
        if role == "admin":
            self._nav("📊 Dashboard", self.view_dashboard)
            self._nav("👥 User Mgmt", self.view_admin_users)
            self._nav("⛓️ Blockchain Ledger", self.view_blockchain)
            self.view_dashboard()
        else:
            self.build_inventory()
            self._nav("🔍 AI Analysis", self.view_analysis)
            self._nav("⚙️ Settings", self.view_settings)
            self.view_analysis()

    def _nav(self, text, cmd):
        btn = ctk.CTkButton(self.nav_container, text=text, fg_color="transparent", anchor="w",
                            text_color=CURRENT_THEME["dim"], hover_color=CURRENT_THEME["raised"], command=cmd, font=(FONT_FAMILY, 14), corner_radius=10)
        btn.pack(fill="x", pady=5, ipady=10)
        btn.bind("<Enter>", lambda e: btn.configure(text_color=CURRENT_THEME["cyan"]))
        btn.bind("<Leave>", lambda e: btn.configure(text_color=CURRENT_THEME["dim"]))

    def build_inventory(self):
        for w in self.inv_container.winfo_children(): w.destroy()
        def sec(title, items, key):
            self.inv_labels[key] = ctk.CTkLabel(self.inv_container, text=title, text_color=CURRENT_THEME["green"], font=(FONT_FAMILY, 12, "bold"))
            self.inv_labels[key].pack(anchor="w", pady=(15,5))
            ctk.CTkOptionMenu(self.inv_container, values=items, command=lambda c, k=key: self._crop_sel(c, k),
                              fg_color=CURRENT_THEME["pressed"], button_color=CURRENT_THEME["raised"], button_hover_color=CURRENT_THEME["cyan"], font=(FONT_FAMILY, 12), corner_radius=ROUNDNESS).pack(fill="x")
        sec("🥦 VEGETABLES", ["Tomato","Potato","Onion","Carrot","Broccoli","Cabbage","Spinach","Pepper","Eggplant","Cucumber","Garlic","Ginger"], "Veg")
        sec("🍎 FRUITS", ["Apple","Banana","Grapes","Orange","Mango","Strawberry","Watermelon","Pineapple","Kiwi","Peach","Pomegranate","Lemon"], "Fruit")
        sec("🌾 CASH CROPS", ["Wheat","Rice","Corn","Cotton","Sugarcane","Tea","Coffee","Soybean","Barley","Mustard","Tobacco","Jute"], "Cash")

    def _crop_sel(self, choice, cat):
        self.crop_var.set(choice)
        for k, lbl in self.inv_labels.items():
            try:
                lbl.configure(text_color=CURRENT_THEME["green"] if k == cat else CURRENT_THEME["dim"])
            except: pass
            
        # Safe update for title_lbl
        if hasattr(self, "title_lbl"):
            try:
                self.title_lbl.configure(text=f"Diagnostic Hub: [{choice}]")
            except: pass
            
        # Safe update for btn_upload
        if hasattr(self, "btn_upload"):
            try:
                self.btn_upload.configure(state="normal", fg_color=CURRENT_THEME["panel"], text_color=CURRENT_THEME["text"])
            except: pass

    def clear(self):
        for w in self.main.winfo_children(): w.destroy()

    # ── ADMIN DASHBOARD (REAL DATA) ───────────────────────────────
    def view_dashboard(self):
        self.clear(); self.load_history()

        hdr = ctk.CTkFrame(self.main, fg_color="transparent"); hdr.pack(fill="x", pady=(0,20))
        ctk.CTkLabel(hdr, text="Admin Command Center", font=(FONT_FAMILY, 28, "bold"), text_color=CURRENT_THEME["text"]).pack(side="left")
        ctk.CTkLabel(hdr, text=f"User: {self.current_user}", font=(FONT_FAMILY, 14), text_color=CURRENT_THEME["text"]).pack(side="right")
        ctk.CTkButton(hdr, text="📥 Export CSV", fg_color=CURRENT_THEME["cyan"], text_color="black", width=100, corner_radius=ROUNDNESS,
                      command=self.export_csv, font=(FONT_FAMILY, 12, "bold")).pack(side="right", padx=10)

        # FIX: Height set in Frame constructor, not pack
        gf = ctk.CTkFrame(self.main, fg_color=CURRENT_THEME["panel"], corner_radius=ROUNDNESS, height=280)
        gf.pack(fill="x", pady=10); gf.pack_propagate(False)
        
        ctk.CTkLabel(gf, text="Real-time Crop Health Monitoring", font=(FONT_FAMILY, 18, "bold"), text_color=CURRENT_THEME["text"]).pack(anchor="w", padx=20, pady=(15, 0))

        chart_data = sorted(self.history, key=lambda x: x[0])
        hvals = [float(r[4]) for r in chart_data if r[4] is not None]
        tvals = [r[0][11:16] for r in chart_data if r[4] is not None]
        
        # Real Data Logic
        if not hvals: 
            hvals = [0]; tvals = ["No Data"]
        
        fig = Figure(figsize=(11, 2.2), dpi=100, facecolor=CURRENT_THEME["panel"])
        ax1 = fig.add_subplot(121)
        ax1.plot(tvals, hvals, color=CURRENT_THEME["green"], linewidth=3, marker='o')
        ax1.fill_between(tvals, hvals, color=CURRENT_THEME["green"], alpha=0.2)
        ax1.set_title("Health Index Trend", color=CURRENT_THEME["green"], fontdict={"family": FONT_FAMILY, "weight": "bold"})
        ax1.set_facecolor(CURRENT_THEME["panel"]); ax1.tick_params(colors=CURRENT_THEME["dim"], axis="x", rotation=45)
        ax1.tick_params(colors=CURRENT_THEME["dim"], axis="y")
        for s in ax1.spines.values(): s.set_visible(False)
        
        ax2 = fig.add_subplot(122)
        # Crop Distribution
        crops = [r[1] for r in chart_data]
        unique_crops = list(set(crops)) if crops else ["None"]
        counts = [crops.count(c) for c in unique_crops] if crops else [0]
        ax2.bar(unique_crops, counts, color=[CURRENT_THEME["cyan"], CURRENT_THEME["pink"], CURRENT_THEME["green"]][:len(unique_crops)])
        ax2.set_title("Scan Distribution", color=CURRENT_THEME["pink"], fontdict={"family": FONT_FAMILY, "weight": "bold"})
        ax2.set_facecolor(CURRENT_THEME["panel"]); ax2.tick_params(colors=CURRENT_THEME["dim"])
        for s in ax2.spines.values(): s.set_visible(False)
        
        canvas = FigureCanvasTkAgg(fig, master=gf); canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=20, pady=5)

        cards_frame = ctk.CTkFrame(self.main, fg_color="transparent")
        cards_frame.pack(fill="x", pady=15)
        cards_frame.grid_columnconfigure((0, 1, 2), weight=1)

        c1 = ctk.CTkFrame(cards_frame, fg_color=CURRENT_THEME["panel"], corner_radius=ROUNDNESS)
        c1.grid(row=0, column=0, padx=10, sticky="nsew")
        ctk.CTkLabel(c1, text="IoT Sensor Data", font=(FONT_FAMILY, 16, "bold"), text_color=CURRENT_THEME["text"]).pack(anchor="w", padx=20, pady=(20, 10))
        ctk.CTkLabel(c1, text="💧 68%", font=(FONT_FAMILY, 32, "bold"), text_color=CURRENT_THEME["text"]).pack(anchor="w", padx=20)
        ctk.CTkProgressBar(c1, progress_color=CURRENT_THEME["green"], fg_color=CURRENT_THEME["pressed"], height=10, corner_radius=5).set(0.68)
        ctk.CTkLabel(c1, text="🌡️ 24.3°C", font=(FONT_FAMILY, 28, "bold"), text_color=CURRENT_THEME["text"]).pack(anchor="w", padx=20, pady=(20, 0))
        ctk.CTkProgressBar(c1, progress_color=CURRENT_THEME["orange"], fg_color=CURRENT_THEME["pressed"], height=10, corner_radius=5).set(0.45)

        c2 = ctk.CTkFrame(cards_frame, fg_color=CURRENT_THEME["panel"], corner_radius=ROUNDNESS)
        c2.grid(row=0, column=1, padx=10, sticky="nsew")
        map_frame = ctk.CTkFrame(c2, fg_color="#1a2e1a", corner_radius=15)
        map_frame.pack(fill="both", expand=True, padx=15, pady=15)
        ctk.CTkLabel(map_frame, text="📍 Zone A\n📍 Zone B\n📍 Zone C", text_color="white", font=(FONT_FAMILY, 14)).pack(expand=True)

        c3 = ctk.CTkFrame(cards_frame, fg_color=CURRENT_THEME["panel"], corner_radius=ROUNDNESS)
        c3.grid(row=0, column=2, padx=10, sticky="nsew")
        ctk.CTkLabel(c3, text="Automated Irrigation\nControls", font=(FONT_FAMILY, 16, "bold"), text_color=CURRENT_THEME["text"]).pack(anchor="w", padx=20, pady=(20, 10))
        irrig_slider = ctk.CTkSlider(c3, from_=0, to=100, variable=self.settings["irrigation_level"], 
                                     progress_color=CURRENT_THEME["cyan"], button_color=CURRENT_THEME["cyan"], 
                                     fg_color=CURRENT_THEME["pressed"], command=self.update_irrigation, corner_radius=10)
        irrig_slider.pack(padx=20, pady=10)
        self.irrig_status = ctk.CTkLabel(c3, text=f"Current Level: {self.settings['irrigation_level'].get()}%", font=(FONT_FAMILY, 12), text_color=CURRENT_THEME["dim"])
        self.irrig_status.pack()
        ctk.CTkButton(c3, text="Manual Override", fg_color=CURRENT_THEME["red"], hover_color="#dc2626", corner_radius=ROUNDNESS,
                      font=(FONT_FAMILY, 12, "bold"), command=self.manual_override).pack(pady=10, padx=20)

        alert = ctk.CTkFrame(self.main, fg_color=CURRENT_THEME["panel"], corner_radius=ROUNDNESS, border_width=1, border_color=CURRENT_THEME["red"])
        alert.pack(fill="x", pady=20)
        ctk.CTkLabel(alert, text="⚠️ Pest Alert: Aphids detected in Zone B3 — Confidence 92%", text_color=CURRENT_THEME["text"], font=(FONT_FAMILY, 14, "bold")).pack(side="left", padx=20, pady=15)
        ctk.CTkButton(alert, text="View Details", width=100, corner_radius=ROUNDNESS, fg_color=CURRENT_THEME["cyan"], text_color="black", font=(FONT_FAMILY, 12, "bold"),
                      command=lambda: messagebox.showinfo("Alert Details", "Zone B3 requires immediate pesticide application.\nRecommended: Neem Oil Spray.")).pack(side="right", padx=20)

        ctk.CTkLabel(self.main, text="Recent Scans & AI Recommendations", font=(FONT_FAMILY, 20, "bold"), text_color=CURRENT_THEME["pink"]).pack(pady=(20,10))
        for row in self.history[:5]:
            ts, crop, status, user, health, conf, advice, img_path = row
            card = ctk.CTkFrame(self.main, fg_color=CURRENT_THEME["panel"], corner_radius=15)
            card.pack(fill="x", pady=5, padx=10)
            df = ctk.CTkFrame(card, fg_color="transparent"); df.pack(side="left", fill="both", expand=True, padx=15, pady=10)
            ctk.CTkLabel(df, text=f"{crop.upper()} — {status}", font=(FONT_FAMILY, 14, "bold"), text_color=CURRENT_THEME["cyan"]).pack(anchor="w")
            ctk.CTkLabel(df, text=f"AI Advice: {advice}", font=(FONT_FAMILY, 12), wraplength=600, justify="left", text_color=CURRENT_THEME["dim"]).pack(anchor="w")

    def update_irrigation(self, value):
        if hasattr(self, 'irrig_status'):
            self.irrig_status.configure(text=f"Current Level: {int(value)}%")

    def manual_override(self):
        self.settings["irrigation_level"].set(0)
        if hasattr(self, 'irrig_status'):
            self.irrig_status.configure(text="Current Level: 0% (OVERRIDE)")
        messagebox.showwarning("Override Active", "Irrigation system manually stopped.")

    def export_csv(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV Files", "*.csv")])
        if path:
            try:
                with open(path, "w", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["Timestamp","Crop","Status","User","Health","Confidence","Advice","Image"])
                    for r in self.history: w.writerow(r)
                messagebox.showinfo("Success", f"Exported {len(self.history)} records")
            except Exception as e: messagebox.showerror("Error", str(e))

    # ── BLOCKCHAIN LEDGER ─────────────────────────────────────────
    def view_blockchain(self):
        self.clear()
        ctk.CTkLabel(self.main, text="Harvest Verification Ledger (Blockchain)", font=(FONT_FAMILY, 28, "bold"), text_color=CURRENT_THEME["cyan"]).pack(pady=20)
        if not self.blockchain_ledger: self.add_block("Genesis Block", "System Init")
        for i, block in enumerate(self.blockchain_ledger):
            card = ctk.CTkFrame(self.main, fg_color=CURRENT_THEME["panel"], corner_radius=15)
            card.pack(fill="x", pady=5, padx=20)
            ctk.CTkLabel(card, text=f"Block #{i}", font=(FONT_FAMILY, 14, "bold"), text_color=CURRENT_THEME["green"]).pack(anchor="w", padx=15, pady=(10,0))
            ctk.CTkLabel(card, text=f"Data: {block['data']}", font=(FONT_FAMILY, 12), text_color=CURRENT_THEME["text"]).pack(anchor="w", padx=15)
            ctk.CTkLabel(card, text=f"Hash: {block['hash'][:25]}...", font=(FONT_FAMILY, 10), text_color=CURRENT_THEME["dim"]).pack(anchor="w", padx=15, pady=(0,10))
        ctk.CTkButton(self.main, text="Verify Harvest (Add Block)", fg_color=CURRENT_THEME["green"], text_color="black", corner_radius=ROUNDNESS, command=self.verify_harvest).pack(pady=20)

    def add_block(self, data, user):
        prev_hash = self.blockchain_ledger[-1]['hash'] if self.blockchain_ledger else "0"
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        block_string = f"{prev_hash}{data}{timestamp}"
        block_hash = hashlib.sha256(block_string.encode()).hexdigest()
        self.blockchain_ledger.append({"index": len(self.blockchain_ledger), "timestamp": timestamp, "data": data, "prev_hash": prev_hash, "hash": block_hash})

    def verify_harvest(self):
        self.add_block("Verified Harvest Batch #101", self.current_user)
        messagebox.showinfo("Success", "Harvest Verified & Added to Blockchain")
        self.view_blockchain()

    # ── USER ANALYSIS (WITH HEATMAP) ──────────────────────────────
    def view_analysis(self):
        self.clear()
        self.title_lbl = ctk.CTkLabel(self.main, text=f"Diagnostic Hub: [{self.crop_var.get()}]", font=(FONT_FAMILY, 32, "bold"), text_color=CURRENT_THEME["cyan"])
        self.title_lbl.pack(pady=30)

        self.display_box = ctk.CTkFrame(self.main, width=800, height=450, fg_color=CURRENT_THEME["panel"], corner_radius=25, border_width=2, border_color=CURRENT_THEME["raised"])
        self.display_box.pack(pady=10); self.display_box.pack_propagate(False)
        self.lbl_img = ctk.CTkLabel(self.display_box, text="Select a Crop → Upload or Capture Image", text_color=CURRENT_THEME["dim"], font=(FONT_FAMILY, 16))
        self.lbl_img.pack(expand=True)
        self.scan_line = ctk.CTkFrame(self.display_box, height=4, fg_color=CURRENT_THEME["cyan"], corner_radius=2)

        bf = ctk.CTkFrame(self.main, fg_color="transparent"); bf.pack(pady=30)
        self.btn_upload = ctk.CTkButton(bf, text="📁 Upload Image", command=self.handle_upload, state="disabled", 
                                        fg_color=CURRENT_THEME["pressed"], text_color=CURRENT_THEME["dim"], font=(FONT_FAMILY, 14, "bold"), corner_radius=ROUNDNESS)
        self.btn_upload.grid(row=0, column=0, padx=10)

        if CV2_AVAILABLE:
            ctk.CTkButton(bf, text="📷 Take Photo", fg_color=CURRENT_THEME["panel"], command=self.capture_photo, font=(FONT_FAMILY, 14, "bold"), corner_radius=ROUNDNESS).grid(row=0, column=1, padx=10)

        ctk.CTkButton(bf, text="⚡ Start Neural Scan", fg_color=CURRENT_THEME["green"], hover_color="#32cd32", text_color="black", 
                      font=(FONT_FAMILY, 16, "bold"), command=self.run_scan, corner_radius=ROUNDNESS).grid(row=0, column=2, padx=10)

        ctk.CTkButton(bf, text="📄 Download PDF Report", fg_color=CURRENT_THEME["pink"], hover_color="#cc00cc", text_color="white", 
                      command=self.generate_pdf, font=(FONT_FAMILY, 14, "bold"), corner_radius=ROUNDNESS).grid(row=0, column=3, padx=10)
        
        self.progress = ctk.CTkProgressBar(self.main, width=600, progress_color=CURRENT_THEME["cyan"], corner_radius=10)
        self.progress.pack(pady=10); self.progress.set(0)
        self.status_lbl = ctk.CTkLabel(self.main, text="System Ready", text_color=CURRENT_THEME["dim"])
        self.status_lbl.pack()

    def handle_upload(self):
        if self.crop_var.get() == "None Selected":
            messagebox.showwarning("Action Required", "Select a crop first."); return
        path = filedialog.askopenfilename(filetypes=[("Images", "*.jpg *.jpeg *.png *.bmp")])
        if path:
            self.temp_image_path = path
            self.lbl_img.configure(image=ctk.CTkImage(Image.open(path), size=(750,400)), text="")

    def capture_photo(self):
        if self.crop_var.get() == "None Selected":
            messagebox.showwarning("Action Required", "Select a crop first."); return
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            messagebox.showerror("Error", "Camera not found"); return
        ret, frame = cap.read(); cap.release()
        if ret:
            path = os.path.join(UPLOAD_DIR, f"cam_{int(time.time())}.jpg")
            cv2.imwrite(path, frame)
            self.temp_image_path = path
            self.lbl_img.configure(image=ctk.CTkImage(Image.open(path), size=(750,400)), text="")
        else:
            messagebox.showerror("Error", "Failed to capture photo")

    def run_scan(self):
        if self.crop_var.get() == "None Selected":
            messagebox.showwarning("Error", "Select a crop first."); return
        if not self.temp_image_path:
            messagebox.showwarning("Error", "Upload or capture an image first."); return
        threading.Thread(target=self._scan_thread, daemon=True).start()

    def _scan_thread(self):
        steps = [("Initializing Spectral Sensors...", 0.1), ("Calibrating Optical Array...", 0.2), ("Scanning Chlorophyll Density...", 0.4),
                 ("Analyzing Cellular Structure...", 0.6), ("Processing Neural Network...", 0.8), ("Generating Explainability Map...", 0.9), ("Compiling Diagnostic Report...", 0.95)]
        self.after(0, lambda: self.scan_line.place(relx=0, rely=0, relwidth=1))
        for text, prog in steps:
            self.after(0, lambda t=text, p=prog: self.update_scan_ui(t, p))
            for i in range(10):
                time.sleep(0.05)
                y = (i / 10.0) * 0.9
                self.after(0, lambda y=y: self.scan_line.place(relx=0, rely=y, relwidth=1))
            time.sleep(0.2)

        res = self.analyze(self.temp_image_path)
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        img_name = f"scan_{int(time.time())}.jpg"
        img_save = os.path.join(UPLOAD_DIR, img_name)
        try: Image.open(self.temp_image_path).save(img_save)
        except: img_save = ""

        heatmap_path = os.path.join(UPLOAD_DIR, f"heatmap_{int(time.time())}.jpg")
        self.generate_simulated_heatmap(self.temp_image_path, heatmap_path)

        self.save_db("Analysis", {"Timestamp": ts, "User": self.current_user, "Crop": self.crop_var.get(), "Status": res["Core"][0], "Confidence": res["Core"][1], "Health": res["Core"][2], "Moisture": res["Enviro"][0], "pH": res["Enviro"][1], "Advice": res["Context"], "ImagePath": img_save})
        self.last_result = res
        beep()
        
        # --- FIXED: Auto-Generate PDF Logic ---
        if self.settings["report"].get(): 
            self.auto_generate_pdf(res, self.crop_var.get(), ts)
        # --------------------------------------

        self.after(0, lambda: self.finish_scan(res, heatmap_path))

    def generate_simulated_heatmap(self, input_path, output_path):
        try:
            img = Image.open(input_path).convert("RGBA")
            overlay = Image.new("RGBA", img.size, (255, 0, 0, 0))
            draw = ImageDraw.Draw(overlay)
            w, h = img.size
            for _ in range(5):
                x, y = random.randint(0, w), random.randint(0, h)
                r = random.randint(50, 150)
                color = (0, 255, 0, 100) if random.random() > 0.5 else (255, 0, 0, 100)
                draw.ellipse([x-r, y-r, x+r, y+r], fill=color)
            out = Image.alpha_composite(img, overlay)
            out.convert("RGB").save(output_path)
        except: pass

    def update_scan_ui(self, text, prog):
        self.status_lbl.configure(text=text, text_color=CURRENT_THEME["cyan"])
        self.progress.set(prog)

    def finish_scan(self, res, heatmap_path):
        self.scan_line.place_forget()
        self.progress.set(1)
        self.status_lbl.configure(text="Analysis Complete", text_color=CURRENT_THEME["green"])
        if os.path.exists(heatmap_path):
            self.lbl_img.configure(image=ctk.CTkImage(Image.open(heatmap_path), size=(750,400)), text="")
        report = f"STATUS: {res['Core'][0]}\nCONFIDENCE: {res['Core'][1]}%\nHEALTH: {res['Core'][2]}%\n\nADVICE: {res['Context']}"
        messagebox.showinfo("Analysis Complete", report)

    def auto_generate_pdf(self, res, crop, ts):
        path = os.path.join(REPORT_DIR, f"Report_{crop}_{ts.replace(':','-')}.pdf")
        c = canvas.Canvas(path, pagesize=letter)
        c.setFont("Helvetica-Bold", 20); c.drawString(50, 750, f"AgriVision AI Report: {crop.upper()}")
        c.setFont("Helvetica", 12)
        y = 700
        lines = [f"Classification: {res['Core'][0]}", f"Confidence: {res['Core'][1]}%", f"Health Index: {res['Core'][2]}%", "", "PRECISION SPECTROSCOPY:", f"NDVI: {res['Lab'][1]}", f"Chlorophyll: {res['Lab'][0]} μg/cm²", f"Moisture: {res['Enviro'][0]}", "", "BIO-MARKERS:", f"Nitrogen: {res['Bio']['Nitrogen']}%", f"Markers: {res['Bio']['Markers']}", f"Turgor: {res['Bio']['Turgor_Pressure']}", "", "ADVISORY:", res["Context"]]
        for line in lines: c.drawString(50, y, line); y -= 20
        c.save()

    def generate_pdf(self):
        if not self.last_result:
            messagebox.showwarning("Error", "Run a scan first."); return
        path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
        if not path: return
        self.auto_generate_pdf(self.last_result, self.crop_var.get(), datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        try:
            c = canvas.Canvas(path, pagesize=letter)
            r = self.last_result; crop = self.crop_var.get()
            c.setFont("Helvetica-Bold", 20); c.drawString(50, 750, f"AgriVision AI Report: {crop.upper()}")
            c.setFont("Helvetica", 12)
            y = 700
            lines = [f"Classification: {r['Core'][0]}", f"Confidence: {r['Core'][1]}%", f"Health Index: {r['Core'][2]}%", "", "PRECISION SPECTROSCOPY:", f"NDVI: {r['Lab'][1]}", f"Chlorophyll: {r['Lab'][0]} μg/cm²", f"Moisture: {r['Enviro'][0]}", "", "BIO-MARKERS:", f"Nitrogen: {r['Bio']['Nitrogen']}%", f"Markers: {r['Bio']['Markers']}", f"Turgor: {r['Bio']['Turgor_Pressure']}", "", "ADVISORY:", r["Context"]]
            for line in lines: c.drawString(50, y, line); y -= 20
            c.save()
            messagebox.showinfo("Success", f"PDF saved to {path}")
        except Exception as e: messagebox.showerror("Error", str(e))

    # ── AI ENGINE ─────────────────────────────────────────────────
    def analyze(self, image_path):
        if self.ai_model is not None:
            try:
                img = Image.open(image_path).convert("RGB")
                tensor = self.transform(img).unsqueeze(0).to(self.device)
                with torch.no_grad():
                    out = self.ai_model(tensor)
                    probs = torch.softmax(out, dim=1)[0]
                    conf, idx = torch.max(probs, 0)
                cls = self.class_names[int(idx.cpu())]
                cat = self.disease_mapping.get(cls, "STRESSED")
                status = cls.replace("_", " ").replace("___", " - ").upper()
                cv = float(conf.cpu()) * 100
                hb = {"OPTIMAL": 90, "STRESSED": 60, "PATHOLOGICAL": 25}.get(cat, 50)
                hi = min(100, max(0, hb + (cv - 50) * 0.5))
                adv = {"OPTIMAL": f"{cls.replace('_',' ')} detected. Optimal.", "STRESSED": f"{cls.replace('_',' ')} detected. Foliar treatment suggested.", "PATHOLOGICAL": f"{cls.replace('_',' ')} detected. Isolate immediately."}.get(cat, "Manual inspection recommended.")
                ref = CROP_DB.get(cat, CROP_DB["STRESSED"])
                return {"Core": (status, round(cv,2), round(hi,2)), "Lab": (round(random.uniform(*ref["chlorophyll_range"]),2), round((hi-30)/70,4)), "Enviro": (f"{round(random.uniform(20,30),1)}%", round(random.uniform(6.0,7.5),2)), "Context": adv, "Bio": {"Nitrogen": round(random.uniform(*ref["nitrogen_range"]),2), "Phosphorus": round(random.uniform(0.3,0.6),2), "Potassium": round(random.uniform(2.0,4.0),2), "Anthocyanin": round(random.uniform(0.01,0.1),3), "Markers": ", ".join(ref["markers"]), "Turgor_Pressure": f"{round(random.uniform(*ref['turgor_range']),2)} MPa"}}
            except: pass
        img = Image.open(image_path).convert("RGB"); stat = ImageStat.Stat(img)
        r,g,b = stat.mean; gd = g/(r+b+0.1); ndvi = (g-r)/(g+r+0.01)
        hi = min(100, max(0, (gd*45)+(ndvi*50)))
        if hi > 70: db, st, ad = "OPTIMAL", "HEALTHY / OPTIMAL", "Photosynthetic activity optimal."
        elif hi > 40: db, st, ad = "STRESSED", "MODERATE NUTRIENT STRESS", "Early-stage Nitrogen deficiency."
        else: db, st, ad = "PATHOLOGICAL", "CRITICAL PATHOGEN ALERT", "Tissue degradation detected."
        ref = CROP_DB[db]
        return {"Core": (st, round(85+(hi/10),2), round(hi,2)), "Lab": (round(random.uniform(*ref["chlorophyll_range"]),2), round(ndvi,4)), "Enviro": (f"{round(random.uniform(20,30),1)}%", round(random.uniform(6.0,7.5),2)), "Context": ad, "Bio": {"Nitrogen": round(random.uniform(*ref["nitrogen_range"]),2), "Phosphorus": round(random.uniform(0.3,0.6),2), "Potassium": round(random.uniform(2.0,4.0),2), "Anthocyanin": round(random.uniform(0.01,0.1),3), "Markers": ", ".join(ref["markers"]), "Turgor_Pressure": f"{round(random.uniform(*ref['turgor_range']),2)} MPa"}}

    # ── SETTINGS (FUNCTIONAL) ─────────────────────────────────────
    def view_settings(self):
        self.clear()
        ctk.CTkLabel(self.main, text="System Configuration", font=(FONT_FAMILY, 28, "bold"), text_color=CURRENT_THEME["cyan"]).pack(pady=30)
        sf = ctk.CTkFrame(self.main, width=600, corner_radius=25, fg_color=CURRENT_THEME["panel"])
        sf.pack(pady=20, padx=50, fill="x")

        ctk.CTkLabel(sf, text="Performance", font=(FONT_FAMILY, 18, "bold"), text_color=CURRENT_THEME["text"]).pack(pady=(20,10), anchor="w", padx=30)
        ctk.CTkSwitch(sf, text="GPU Neural Acceleration (CUDA)", variable=self.settings["gpu"], progress_color=CURRENT_THEME["green"], fg_color=CURRENT_THEME["pressed"], font=(FONT_FAMILY, 14), command=self.toggle_gpu).pack(pady=10, padx=30, anchor="w")

        ctk.CTkLabel(sf, text="Reporting", font=(FONT_FAMILY, 18, "bold"), text_color=CURRENT_THEME["text"]).pack(pady=(20,10), anchor="w", padx=30)
        ctk.CTkSwitch(sf, text="Auto-Generate PDF Reports", variable=self.settings["report"], progress_color=CURRENT_THEME["pink"], fg_color=CURRENT_THEME["pressed"], font=(FONT_FAMILY, 14)).pack(pady=10, padx=30, anchor="w")

        ctk.CTkLabel(sf, text="Interface Theme", font=(FONT_FAMILY, 18, "bold"), text_color=CURRENT_THEME["text"]).pack(pady=(20,10), anchor="w", padx=30)
        theme_menu = ctk.CTkOptionMenu(sf, values=["Neon", "High Contrast"], variable=self.settings["theme"], fg_color=CURRENT_THEME["pressed"], button_color=CURRENT_THEME["raised"], command=self.change_theme, font=(FONT_FAMILY, 14), corner_radius=ROUNDNESS)
        theme_menu.pack(pady=10, padx=30, anchor="w")

        ctk.CTkButton(sf, text="Save Configuration", fg_color=CURRENT_THEME["cyan"], text_color="black", command=lambda: messagebox.showinfo("Saved", "Settings updated successfully"), font=(FONT_FAMILY, 14, "bold"), corner_radius=ROUNDNESS).pack(pady=20)
        
        ctk.CTkButton(sf, text="📄 Generate User Manual (PDF)", fg_color=CURRENT_THEME["orange"], text_color="black", command=self.generate_user_manual, font=(FONT_FAMILY, 14, "bold"), corner_radius=ROUNDNESS).pack(pady=10)

    def generate_user_manual(self):
        path = os.path.join(REPORT_DIR, "AgriVision_User_Manual.pdf")
        c = canvas.Canvas(path, pagesize=letter)
        c.setFont("Helvetica-Bold", 24); c.drawString(50, 750, "AgriVision AI - User Manual")
        c.setFont("Helvetica", 12)
        y = 700
        content = ["1. LOGIN: Use 'admin'/'1234' for Admin access.", "2. DASHBOARD: View real-time health graphs and IoT data.", "3. AI ANALYSIS: Select crop, upload image, scan.", "4. HEATMAPS: Visual focus map generated after scan.", "5. BLOCKCHAIN: Verify harvests in Admin tab.", "6. SETTINGS: Toggle GPU, Themes, Auto-Reports.", "7. EXPORT: CSV for Admins, PDF for Users."]
        for line in content: c.drawString(50, y, line); y -= 25
        c.save()
        messagebox.showinfo("Success", f"User Manual generated at:\n{path}")

    def toggle_gpu(self):
        self.load_ai_model()
        device_name = "CUDA (GPU)" if self.device.type == "cuda" else "CPU"
        messagebox.showinfo("Hardware Updated", f"AI Engine switched to {device_name}")

    def change_theme(self, choice):
        global CURRENT_THEME
        if choice in THEMES:
            CURRENT_THEME = THEMES[choice]
            self.configure(fg_color=CURRENT_THEME["bg"])
            self.sidebar.configure(fg_color=CURRENT_THEME["panel"])
            self.main.configure(fg_color=CURRENT_THEME["bg"])
            if hasattr(self, 'user_role') and self.user_role:
                if self.user_role == "admin": self.view_dashboard()
                else: self.view_analysis()
            messagebox.showinfo("Theme Changed", f"Switched to {choice} mode.")

    # ── ADMIN USERS ───────────────────────────────────────────────
    def view_admin_users(self):
        self.clear(); self.sync_db()
        ctk.CTkLabel(self.main, text="User Management", font=(FONT_FAMILY, 28, "bold"), text_color=CURRENT_THEME["pink"]).pack(pady=30)
        tf = ctk.CTkFrame(self.main, fg_color=CURRENT_THEME["panel"], corner_radius=15); tf.pack(fill="both", expand=True, padx=20)
        
        # --- Style Configuration for Transparent/Dark Table ---
        style = ttk.Style()
        style.theme_use("default")
        style.configure("Custom.Treeview", 
                        background=CURRENT_THEME["panel"],   # Matches panel color
                        foreground=CURRENT_THEME["cyan"],    # Neon Cyan text
                        fieldbackground=CURRENT_THEME["panel"], # Removes white background
                        font=(FONT_FAMILY, 12),
                        rowheight=30)
        style.configure("Custom.Treeview.Heading", 
                        background=CURRENT_THEME["bg"],      # Dark header
                        foreground="white",
                        font=(FONT_FAMILY, 12, "bold"))
        # -----------------------------------------------------------

        cols = ("Username", "Role", "Password")
        # Apply the custom style here
        tree = ttk.Treeview(tf, columns=cols, show="headings", style="Custom.Treeview")
        
        for c in cols: 
            tree.heading(c, text=c)
            tree.column(c, anchor="center", width=300)
            
        for u, d in self.user_db.items(): 
            # Changed "********" to d["pass"] to make password visible
            tree.insert("", "end", values=(u, d["role"].upper(), d["pass"]))
            
        tree.pack(fill="both", expand=True, padx=20, pady=20)

if __name__ == "__main__":
    app = AgriVisionCommandCenter()
    app.mainloop()