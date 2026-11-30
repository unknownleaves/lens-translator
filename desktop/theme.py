"""Dependency-free Lens visual identity."""
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageDraw, ImageTk

BG="#071727"
PANEL="#10283e"
FIELD="#0b2033"
TEXT="#edf5ff"
MUTED="#9db3ca"
TEAL="#12d8c3"
BLUE="#087fd1"

def apply(root):
    root.configure(bg=BG)
    
    style=ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=BG, foreground=TEXT, font=("Segoe UI",10))
    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=PANEL)
    style.configure("TLabel", background=BG, foreground=TEXT)
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("Title.TLabel", font=("Segoe UI",21,"bold"))
    style.configure("Heading.TLabel", font=("Segoe UI",11,"bold"))
    style.configure("TButton", background=PANEL, foreground=TEXT, bordercolor="#29475e", lightcolor=PANEL, darkcolor=PANEL, focuscolor=BLUE, padding=(9,6), width=0)
    style.configure("Compact.TButton", padding=(5,4), width=0)
    style.configure("Nav.TButton", anchor="w", padding=(12,9), width=0)
    style.map("TButton", background=[("disabled",FIELD),("active","#214764")], foreground=[("disabled",MUTED)])
    style.configure("Accent.TButton", background=TEAL, foreground=BG, font=("Segoe UI",10,"bold"))
    style.map("Accent.TButton", background=[("disabled",PANEL),("active","#5debdc")], foreground=[("disabled",MUTED)])
    style.configure("TCombobox", fieldbackground=FIELD, background=PANEL, foreground=TEXT, arrowcolor=TEXT, bordercolor="#29475e", lightcolor=PANEL, darkcolor=PANEL, padding=5)
    style.map("TCombobox", fieldbackground=[("readonly",FIELD)], foreground=[("readonly",TEXT)], selectbackground=[("readonly",FIELD)], selectforeground=[("readonly",TEXT)])
    root.option_add("*TCombobox*Listbox.background", FIELD)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    style.configure("Horizontal.TProgressbar", troughcolor=FIELD, background=TEAL, bordercolor=PANEL, lightcolor=TEAL, darkcolor=TEAL)
    style.configure("TScrollbar", background="#29475e", troughcolor=FIELD, arrowcolor=MUTED, bordercolor=FIELD, lightcolor="#29475e", darkcolor="#29475e", gripcount=0, arrowsize=10)
    style.configure("TPanedwindow", background=BG)
    style.configure("Sash", sashthickness=6, background=PANEL)
    style.configure("TNotebook", background=BG, borderwidth=0)
    style.configure("TNotebook.Tab", background=PANEL, foreground=MUTED, padding=(12,7), lightcolor=PANEL, darkcolor=PANEL, bordercolor=BG)
    style.map("TNotebook.Tab", background=[("selected",FIELD)], foreground=[("selected",TEXT)])

def icon(size=128):
    im=Image.new("RGBA",(256,256),(0,0,0,0))
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((5,5,251,251),radius=48,fill=BG,outline=TEAL,width=7)
    d.ellipse((44,44,212,212),fill="#123b63",outline="#55caff",width=12)
    d.ellipse((65,65,191,191),fill="#09253b",outline=BLUE,width=9)
    d.arc((78,78,178,178),210,350,fill=TEAL,width=12)
    d.line((109,95,109,158,152,158),fill=TEXT,width=17,joint="curve")
    for x,y,sx,sy in [(28,28,1,1),(228,28,-1,1),(28,228,1,-1),(228,228,-1,-1)]:
        d.line((x+sx*24,y,x,y,x,y+sy*24),fill=TEXT,width=6)
    return im.resize((size,size),Image.Resampling.LANCZOS)
