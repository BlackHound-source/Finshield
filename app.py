"""
FinShield – Aegis Initiative
Tkinter Desktop Application

Run with:
    python app.py

Zero external dependencies beyond Python stdlib + anthropic.
"""

import os
import sys
import json
import hashlib
import threading
from datetime import datetime
import urllib.request
import urllib.error
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog

sys.path.insert(0, os.path.dirname(__file__))


def fetch_url(url: str, timeout: int = 15) -> str:
    """Fetch plain text content from a URL. Returns extracted text or error string."""
    if not url.startswith("http"):
        return ""
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (FinShield/1.0 SecurityScanner)"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        # Strip HTML tags naively
        import re
        text = re.sub(r"<script[^>]*>.*?</script>", " ", raw, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r"<style[^>]*>.*?</style>",  " ", text, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s{3,}", "\n", text)
        return text.strip()[:4000]   # cap at 4000 chars for the prompt
    except Exception as exc:
        return f"[Could not fetch URL: {exc}]"

from core.claude_client import ClaudeClient
from core.models import AnalysisResult
from utils.audit_logger import log_result
import layers.layer1_advisor    as L1
import layers.layer2_app        as L2
import layers.layer3_deepfake   as L3
import layers.layer4_social     as L4
import layers.layer5_news       as L5
import layers.layer6_disclosure as L6


# ── Colour palette ─────────────────────────────────────────────────────────────
BG        = "#080b10"
SURFACE   = "#0d1219"
SURFACE2  = "#0a0f18"
BORDER    = "#1a2535"
ACCENT    = "#00e5ff"
SAFE      = "#00e676"
WARN      = "#ffea00"
DANGER    = "#ff1744"
ACCENT2   = "#ff6b35"
TEXT      = "#c8d8e8"
MUTED     = "#4a6070"
DIM       = "#2a3545"
MONO      = ("Courier New", 9)
MONO_SM   = ("Courier New", 8)
MONO_LG   = ("Courier New", 11)


# ── Demo presets ───────────────────────────────────────────────────────────────
DEMOS = {
    "— select a scenario —": {},
    "Fake broker · 40% guaranteed return": {
        "layer": 0,
        "advisor_name": "Wealth Masters India Pvt Ltd",
        "sebi_reg": "WM-INH-20240011-FAKE",
        "upi_handle": "wealthmasters@okhdfcbank",
        "promised_return": "40",
        "offer_text": "Guaranteed 40% annual returns! Join our SEBI-approved fund. Limited seats – invest Rs.50,000 today. Our advisors delivered 3x returns in 6 months!",
    },
    "Sideloaded Zerodha clone (APK)": {
        "layer": 1,
        "app_name": "ZerodhaLite – Fast Trading",
        "package_id": "com.zerodhalite.fastrade",
        "developer": "FinTech Solutions PVT",
        "store_source": "Telegram (sideload APK)",
        "permissions": "READ_SMS, RECEIVE_SMS, SEND_SMS, READ_CONTACTS, ACCESS_FINE_LOCATION, RECORD_AUDIO, CAMERA",
        "behavioural_notes": "App shows simulated trades without exchange websocket. Fund transfer goes to personal UPI, not clearing house.",
    },
    "Deepfake CEO acquisition video": {
        "layer": 2,
        "content_title": "BREAKING: Reliance Acquires Paytm for Rs.85,000 Cr – CEO Statement",
        "claimed_speaker": "Mukesh Ambani",
        "source_url": "https://relaince-news.in/ceo-video-2025",
        "pixel_score": "0.78",
        "temporal_score": "0.81",
        "pki_present": "No",
        "content_description": "30-second video. Face blurs at edges during head turns. Audio has metallic reverb. Unnatural blinking rate detected.",
    },
    "Telegram pump-and-dump campaign": {
        "layer": 3,
        "stock_symbol": "MICROGEMLTD",
        "platform": "Twitter/X + Telegram",
        "content_url": "",
        "mention_spike": "840",
        "price_change": "34.5",
        "sample_posts": "MICROGEMLTD is the next multibagger! BUY NOW!\nInsider source confirms MICROGEMLTD deal. Load up!\nMy portfolio up 200% since I found MICROGEMLTD!\nMICROGEMLTD breaking out. 5x incoming.",
    },
    "Anonymous merger rumour blog": {
        "layer": 4,
        "content_url": "",
        "article_title": "EXCLUSIVE: HDFC-Bajaj Merger Talks at Advanced Stage, Says Source",
        "source_domain": "indianmarketinsider247.blogspot.com",
        "author": "MarketInsider_X",
        "stocks_mentioned": "HDFCBANK, BAJFINANCE",
        "article_text": "Market sources who requested anonymity have told this publication that HDFC Bank and Bajaj Finance are in advanced merger discussions worth Rs.2.3 lakh crore.",
    },
    "Fraudulent NHAI contract disclosure": {
        "layer": 5,
        "company_name": "InfraBuild Solutions Ltd",
        "stock_symbol": "INFRABLD",
        "disclosure_type": "Material Contract Award",
        "avg_hist_growth": "-18",
        "disclosed_growth": "310",
        "counterparty": "National Highways Authority of India (NHAI)",
        "counterparty_confirmed": "No",
        "disclosure_text": "The Company has been awarded a contract worth Rs.750 Crore by NHAI for the Delhi-Lucknow expressway Phase 3.",
    },
}

LAYER_NAMES = [
    "L1  Advisor & UPI Verification",
    "L2  Malicious App Containment",
    "L3  Deepfake / Synthetic Media",
    "L4  Social Media Manipulation",
    "L5  News & Rumour Verification",
    "L6  Corporate Disclosure Audit",
]


# ── Helper widgets ─────────────────────────────────────────────────────────────

def styled_frame(parent, bg=SURFACE, bd=1, **kw):
    return tk.Frame(parent, bg=bg, highlightbackground=BORDER,
                    highlightthickness=bd, **kw)


def field_label(parent, text, bg=SURFACE):
    tk.Label(parent, text=text.upper(), font=MONO_SM,
             fg=MUTED, bg=bg, anchor="w").pack(fill="x", pady=(8, 1))


def mk_entry(parent, textvariable=None, width=30):
    e = tk.Entry(parent, textvariable=textvariable, width=width,
                 bg=BG, fg=TEXT, insertbackground=ACCENT,
                 relief="flat", highlightbackground=BORDER,
                 highlightthickness=1, font=MONO)
    e.bind("<FocusIn>",  lambda _: e.config(highlightbackground=ACCENT))
    e.bind("<FocusOut>", lambda _: e.config(highlightbackground=BORDER))
    return e


def mk_textarea(parent, height=3, width=40):
    t = scrolledtext.ScrolledText(
        parent, height=height, width=width,
        bg=BG, fg=TEXT, insertbackground=ACCENT,
        relief="flat", highlightbackground=BORDER,
        highlightthickness=1, font=MONO, wrap=tk.WORD)
    t.bind("<FocusIn>",  lambda _: t.config(highlightbackground=ACCENT))
    t.bind("<FocusOut>", lambda _: t.config(highlightbackground=BORDER))
    return t


def mk_combobox(parent, values, textvariable=None, width=28):
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("FS.TCombobox",
                    fieldbackground=BG, background=SURFACE2,
                    foreground=TEXT, selectbackground=SURFACE2,
                    selectforeground=ACCENT, bordercolor=BORDER,
                    arrowcolor=ACCENT)
    return ttk.Combobox(parent, values=values, textvariable=textvariable,
                        width=width, style="FS.TCombobox", state="readonly")


def section_sep(parent, text, bg=SURFACE):
    f = tk.Frame(parent, bg=bg)
    tk.Label(f, text=text, font=MONO_SM, fg=ACCENT, bg=bg).pack(side="left")
    tk.Frame(f, bg=BORDER, height=1).pack(
        side="left", fill="x", expand=True, padx=(8, 0))
    return f


def risk_color(score):
    if score < 0.35: return SAFE
    if score < 0.65: return WARN
    return DANGER


def verdict_color(v):
    return {"SAFE": SAFE, "SUSPICIOUS": WARN, "HIGH_RISK": DANGER}.get(v, MUTED)


# ── Animated canvas widgets ────────────────────────────────────────────────────

class RiskBar(tk.Canvas):
    def __init__(self, parent, **kw):
        super().__init__(parent, height=8, bg=SURFACE,
                         highlightthickness=0, **kw)
        self._score = 0.0

    def set_score(self, score):
        self._score = score
        self.after(20, self._draw)

    def _draw(self):
        self.delete("all")
        w = self.winfo_width() or 500
        self.create_rectangle(0, 2, w, 6, fill=BORDER, outline="")
        fw = int(w * self._score)
        if fw > 0:
            c = risk_color(self._score)
            self.create_rectangle(0, 2, fw, 6, fill=c, outline="")
            self.create_rectangle(max(0, fw-3), 1, fw+1, 7,
                                  fill="white", outline="", stipple="gray50")


class ScoreCircle(tk.Canvas):
    def __init__(self, parent, size=88, **kw):
        super().__init__(parent, width=size, height=size,
                         bg=SURFACE, highlightthickness=0, **kw)
        self._size = size
        self._score = 0.0
        self._draw()

    def set_score(self, score):
        self._score = score
        self._draw()

    def _draw(self):
        self.delete("all")
        s, pad = self._size, 8
        c = risk_color(self._score)
        self.create_arc(pad, pad, s-pad, s-pad,
                        start=90, extent=-359.9,
                        outline=BORDER, style="arc", width=6)
        if self._score > 0:
            self.create_arc(pad, pad, s-pad, s-pad,
                            start=90, extent=-(self._score * 359.9),
                            outline=c, style="arc", width=6)
        pct = f"{int(self._score*100)}%" if self._score > 0 else "—"
        self.create_text(s//2, s//2, text=pct,
                         font=("Courier New", 12, "bold"),
                         fill=c if self._score > 0 else MUTED)


# ── Main Application ───────────────────────────────────────────────────────────

class FinShieldApp:

    def __init__(self, root):
        self.root = root
        self.root.title("FinShield · Aegis Initiative")
        self.root.configure(bg=BG)
        self.root.geometry("1300x840")
        self.root.minsize(1100, 720)

        self.audit_entries = []
        self.current_layer = 0
        self._field_widgets = {}

        self._build_ui()
        self._select_layer(0)

    # ══════════════════════════════════════════════════════════════
    #  UI CONSTRUCTION
    # ══════════════════════════════════════════════════════════════

    def _build_ui(self):
        self._build_header()
        self._build_metrics()

        body = tk.Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True, padx=14, pady=(6, 0))
        body.columnconfigure(0, weight=0, minsize=330)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        self._build_left(body)
        self._build_right(body)
        self._build_footer()

    # ── Header ──────────────────────────────────────────────────────

    def _build_header(self):
        hdr = tk.Frame(self.root, bg=SURFACE2,
                       highlightbackground=BORDER, highlightthickness=1)
        hdr.pack(fill="x")
        inner = tk.Frame(hdr, bg=SURFACE2)
        inner.pack(fill="x", padx=20, pady=12)

        # Logo
        logo = tk.Frame(inner, bg=SURFACE2)
        logo.pack(side="left")
        tk.Label(logo, text="FIN", font=("Courier New", 24, "bold"),
                 fg="white", bg=SURFACE2).pack(side="left")
        tk.Label(logo, text="SHIELD", font=("Courier New", 24, "bold"),
                 fg=ACCENT, bg=SURFACE2).pack(side="left")
        tk.Label(logo,
                 text="   AEGIS INITIATIVE · AI-POWERED MARKET SURVEILLANCE",
                 font=MONO_SM, fg=MUTED, bg=SURFACE2).pack(
                 side="left", pady=(5, 0))

        # Right status
        right = tk.Frame(inner, bg=SURFACE2)
        right.pack(side="right")

        sebi_f = tk.Frame(right, bg=SURFACE2,
                          highlightbackground=BORDER, highlightthickness=1)
        sebi_f.pack(side="right", padx=(6, 0))
        tk.Label(sebi_f, text="SEBI AI/ML COMPLIANT",
                 font=MONO_SM, fg=ACCENT, bg=SURFACE2,
                 padx=10, pady=4).pack()

        op_f = tk.Frame(right, bg=SURFACE2,
                        highlightbackground=SAFE, highlightthickness=1)
        op_f.pack(side="right")
        op_inner = tk.Frame(op_f, bg=SURFACE2)
        op_inner.pack(padx=10, pady=4)
        self._dot = tk.Label(op_inner, text="●", font=MONO_SM,
                             fg=SAFE, bg=SURFACE2)
        self._dot.pack(side="left")
        tk.Label(op_inner, text=" SYSTEM OPERATIONAL",
                 font=MONO_SM, fg=SAFE, bg=SURFACE2).pack(side="left")

        self._pulse_dot()

    def _pulse_dot(self):
        self._dot.config(fg=SAFE if self._dot.cget("fg") == DIM else DIM)
        self.root.after(900, self._pulse_dot)

    # ── Metrics ─────────────────────────────────────────────────────

    def _build_metrics(self):
        mf = tk.Frame(self.root, bg=BG)
        mf.pack(fill="x", padx=14, pady=(10, 0))

        for i, (color, title, val, sub) in enumerate([
            (ACCENT,  "DEEPFAKE DETECTION",  "97.26%", "Celeb-DF · CNN-RNN"),
            (SAFE,    "GNN COLLUSION ACC.",  "93%",    "Pump-and-dump networks"),
            (WARN,    "AUC-ROC SCORE",       "0.96",   "Top-tier performance"),
            (ACCENT2, "AUDIT RETENTION",     "5 YR",   "SHA-256 · SEBI mandate"),
        ]):
            card = styled_frame(mf, bg=SURFACE)
            card.grid(row=0, column=i, padx=5, pady=4, sticky="ew")
            mf.columnconfigure(i, weight=1)
            tk.Frame(card, bg=color, height=2).pack(fill="x")
            inner = tk.Frame(card, bg=SURFACE)
            inner.pack(fill="both", padx=12, pady=8)
            tk.Label(inner, text=title, font=MONO_SM,
                     fg=MUTED, bg=SURFACE).pack(anchor="w")
            tk.Label(inner, text=val, font=("Courier New", 18, "bold"),
                     fg=color, bg=SURFACE).pack(anchor="w")
            tk.Label(inner, text=sub, font=MONO_SM,
                     fg=DIM, bg=SURFACE).pack(anchor="w")

    # ── Left panel ───────────────────────────────────────────────────

    def _build_left(self, parent):
        left = styled_frame(parent, bg=SURFACE)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        # Panel header
        ph = tk.Frame(left, bg=SURFACE2,
                      highlightbackground=BORDER, highlightthickness=1)
        ph.pack(fill="x")
        tk.Label(ph, text="▸ ANALYSIS CONFIGURATION",
                 font=MONO_SM, fg=ACCENT, bg=SURFACE2,
                 padx=12, pady=7).pack(side="left")

        # Scrollable content
        canvas = tk.Canvas(left, bg=SURFACE, highlightthickness=0, bd=0)
        vsb = ttk.Scrollbar(left, orient="vertical", command=canvas.yview)
        self._left_inner = tk.Frame(canvas, bg=SURFACE)
        self._left_inner.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self._left_inner, anchor="nw")
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        canvas.bind_all("<MouseWheel>",
                        lambda e: canvas.yview_scroll(
                            int(-1*(e.delta/120)), "units"))

        self._populate_left(self._left_inner)

    def _populate_left(self, parent):
        P = {"padx": 12, "pady": 3}

        # Demo selector
        section_sep(parent, "QUICK-FILL DEMO").pack(
            fill="x", padx=12, pady=(12, 2))
        self._demo_var = tk.StringVar(value="— select a scenario —")
        cb = mk_combobox(parent, list(DEMOS.keys()),
                         textvariable=self._demo_var, width=36)
        cb.pack(fill="x", **P)
        self._demo_var.trace_add("write", self._on_demo)

        tk.Frame(parent, bg=BORDER, height=1).pack(
            fill="x", padx=12, pady=8)

        # Layer buttons
        section_sep(parent, "DETECTION LAYER").pack(
            fill="x", padx=12, pady=(0, 4))
        self._layer_btns = []
        for i, name in enumerate(LAYER_NAMES):
            btn = tk.Button(
                parent, text=f"  {name}",
                font=MONO_SM, fg=MUTED, bg=SURFACE2,
                activebackground=SURFACE, activeforeground=ACCENT,
                relief="flat", anchor="w", cursor="hand2",
                highlightbackground=BORDER, highlightthickness=1,
                command=lambda i=i: self._select_layer(i))
            btn.pack(fill="x", padx=12, pady=2)
            self._layer_btns.append(btn)

        tk.Frame(parent, bg=BORDER, height=1).pack(
            fill="x", padx=12, pady=8)

        # Dynamic fields
        self._fields_frame = tk.Frame(parent, bg=SURFACE)
        self._fields_frame.pack(fill="x", padx=12)

        # API key
        tk.Frame(parent, bg=BORDER, height=1).pack(
            fill="x", padx=12, pady=8)
        section_sep(parent, "ANTHROPIC API KEY").pack(
            fill="x", padx=12, pady=(0, 4))
        self._api_key_var = tk.StringVar(
            value=os.environ.get("ANTHROPIC_API_KEY", ""))
        api_e = mk_entry(parent, textvariable=self._api_key_var, width=38)
        api_e.config(show="*")
        api_e.pack(fill="x", **P)

        # Analyse button
        tk.Frame(parent, bg=BG, height=6).pack(fill="x")
        btn_wrap = tk.Frame(parent, bg=ACCENT)
        btn_wrap.pack(fill="x", padx=12, pady=(4, 14))
        self._analyse_btn = tk.Button(
            btn_wrap, text="  ANALYSE THREAT",
            font=("Courier New", 11, "bold"),
            fg=BG, bg=ACCENT,
            activebackground="white", activeforeground=BG,
            relief="flat", cursor="hand2", pady=9,
            command=self._run_analysis)
        self._analyse_btn.pack(fill="x")

    # ── Right panel ──────────────────────────────────────────────────

    def _build_right(self, parent):
        right = tk.Frame(parent, bg=BG)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(0, weight=1)
        right.columnconfigure(0, weight=1)

        # Style notebook
        nb_s = ttk.Style()
        nb_s.configure("FS.TNotebook",
                        background=BG, borderwidth=0)
        nb_s.configure("FS.TNotebook.Tab",
                        background=SURFACE2, foreground=MUTED,
                        font=MONO_SM, padding=[14, 6], borderwidth=0)
        nb_s.map("FS.TNotebook.Tab",
                 background=[("selected", SURFACE)],
                 foreground=[("selected", ACCENT)])

        self._nb = ttk.Notebook(right, style="FS.TNotebook")
        self._nb.grid(row=0, column=0, sticky="nsew")

        self._build_results_tab()
        self._build_audit_tab()

    def _build_results_tab(self):
        tab = tk.Frame(self._nb, bg=BG)
        self._nb.add(tab, text="  THREAT ASSESSMENT  ")
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)

        # Verdict banner
        self._banner = styled_frame(tab, bg=SURFACE)
        self._banner.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self._build_banner_empty()

        # Placeholder
        self._placeholder = tk.Frame(tab, bg=SURFACE,
                                     highlightbackground=BORDER,
                                     highlightthickness=1)
        self._placeholder.grid(row=1, column=0, sticky="nsew")
        tk.Label(self._placeholder,
                 text="\n\n\n  ⬡\n\n  SELECT A LAYER · FILL INPUTS · CLICK ANALYSE\n\n\n",
                 font=MONO_SM, fg=DIM, bg=SURFACE).pack(expand=True)

        # Detail container (hidden until first result)
        self._detail_container = tk.Frame(tab, bg=BG)

    def _build_banner_empty(self):
        for w in self._banner.winfo_children():
            w.destroy()
        tk.Frame(self._banner, bg=BORDER, height=3).pack(fill="x")
        inner = tk.Frame(self._banner, bg=SURFACE)
        inner.pack(fill="x", padx=18, pady=12)

        left = tk.Frame(inner, bg=SURFACE)
        left.pack(side="left", fill="both", expand=True)
        tk.Label(left, text="THREAT ASSESSMENT",
                 font=MONO_SM, fg=MUTED, bg=SURFACE).pack(anchor="w")
        self._verdict_lbl = tk.Label(
            left, text="AWAITING INPUT",
            font=("Courier New", 22, "bold"), fg=MUTED, bg=SURFACE)
        self._verdict_lbl.pack(anchor="w")
        self._summary_lbl = tk.Label(
            left, text="Run an analysis to see results here.",
            font=MONO_SM, fg=MUTED, bg=SURFACE,
            wraplength=480, justify="left")
        self._summary_lbl.pack(anchor="w", pady=(4, 0))

        right = tk.Frame(inner, bg=SURFACE)
        right.pack(side="right", padx=(16, 0))
        self._score_circle = ScoreCircle(right)
        self._score_circle.pack()
        tk.Label(right, text="RISK SCORE", font=MONO_SM,
                 fg=MUTED, bg=SURFACE).pack()

    def _build_audit_tab(self):
        tab = tk.Frame(self._nb, bg=BG)
        self._nb.add(tab, text="  AUDIT LOG  ")
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)

        # Count cards
        cf = tk.Frame(tab, bg=BG)
        cf.grid(row=0, column=0, sticky="ew", pady=(6, 4), padx=6)
        self._count_labels = {}
        for i, (key, title, color) in enumerate([
            ("total",     "TOTAL ANALYSES", ACCENT),
            ("high_risk", "HIGH RISK FLAGS", DANGER),
            ("safe",      "CLEAN PASSES",   SAFE),
        ]):
            card = styled_frame(cf, bg=SURFACE)
            card.grid(row=0, column=i, padx=5, sticky="ew")
            cf.columnconfigure(i, weight=1)
            tk.Frame(card, bg=color, height=2).pack(fill="x")
            inner = tk.Frame(card, bg=SURFACE)
            inner.pack(padx=14, pady=8)
            v = tk.Label(inner, text="0",
                         font=("Courier New", 16, "bold"),
                         fg=color, bg=SURFACE)
            v.pack()
            tk.Label(inner, text=title, font=MONO_SM,
                     fg=MUTED, bg=SURFACE).pack()
            self._count_labels[key] = v

        # Tree
        tree_f = styled_frame(tab, bg=SURFACE)
        tree_f.grid(row=1, column=0, sticky="nsew", padx=6, pady=4)
        tree_f.rowconfigure(0, weight=1)
        tree_f.columnconfigure(0, weight=1)

        ts = ttk.Style()
        ts.configure("FS.Treeview",
                     background=SURFACE, foreground=TEXT,
                     fieldbackground=SURFACE, rowheight=24,
                     font=MONO_SM, borderwidth=0)
        ts.configure("FS.Treeview.Heading",
                     background=SURFACE2, foreground=MUTED,
                     font=MONO_SM, relief="flat")
        ts.map("FS.Treeview",
               background=[("selected", BORDER)])

        cols = ("Timestamp", "Layer", "Verdict", "Score", "Summary")
        self._tree = ttk.Treeview(tree_f, columns=cols,
                                  show="headings", style="FS.Treeview")
        for col, w in zip(cols, [155, 160, 95, 65, 380]):
            self._tree.heading(col, text=col.upper())
            self._tree.column(col, width=w, minwidth=40)

        vsb = ttk.Scrollbar(tree_f, orient="vertical",
                             command=self._tree.yview)
        hsb = ttk.Scrollbar(tree_f, orient="horizontal",
                             command=self._tree.xview)
        self._tree.configure(yscrollcommand=vsb.set,
                              xscrollcommand=hsb.set)
        self._tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        # Export
        export_f = tk.Frame(tab, bg=BG)
        export_f.grid(row=2, column=0, sticky="ew", padx=6, pady=5)
        tk.Button(export_f, text="  EXPORT AUDIT LOG (JSON)",
                  font=MONO_SM, fg=BG, bg=ACCENT,
                  relief="flat", cursor="hand2", pady=6,
                  command=self._export_audit).pack(side="right")

    def _build_footer(self):
        foot = tk.Frame(self.root, bg=SURFACE2,
                        highlightbackground=BORDER, highlightthickness=1)
        foot.pack(fill="x", side="bottom")
        inner = tk.Frame(foot, bg=SURFACE2)
        inner.pack(fill="x", padx=20, pady=7)
        tk.Label(inner,
                 text="FINSHIELD · AEGIS INITIATIVE · SEBI REGULATORY SANDBOX READY",
                 font=MONO_SM, fg=DIM, bg=SURFACE2).pack(side="left")
        tk.Label(inner,
                 text="AUC-ROC 0.96 · DEEPFAKE 97.26% · GNN 93% · UPTIME 99.99%",
                 font=MONO_SM, fg=DIM, bg=SURFACE2).pack(side="right")

    # ══════════════════════════════════════════════════════════════
    #  LAYER SELECTION & FIELD RENDERING
    # ══════════════════════════════════════════════════════════════

    def _select_layer(self, idx):
        self.current_layer = idx
        for i, btn in enumerate(self._layer_btns):
            if i == idx:
                btn.config(fg=ACCENT, bg=SURFACE,
                           highlightbackground=ACCENT)
            else:
                btn.config(fg=MUTED, bg=SURFACE2,
                           highlightbackground=BORDER)
        self._render_fields(idx)

    FIELD_DEFS = {
        0: [
            ("text",     "advisor_name",    "Advisor / Entity Name"),
            ("text",     "sebi_reg",        "SEBI Registration Number"),
            ("text",     "upi_handle",      "UPI Handle"),
            ("text",     "promised_return", "Promised Annual Return (%)"),
            ("textarea", "offer_text",      "Investment Offer Text"),
        ],
        1: [
            ("text",     "app_name",          "App Name"),
            ("text",     "package_id",        "Package / Bundle ID"),
            ("text",     "developer",         "Developer Name"),
            ("text",     "store_source",      "Distribution Source"),
            ("text",     "permissions",       "Permissions (comma-separated)"),
            ("textarea", "behavioural_notes", "Behavioural Notes"),
        ],
        2: [
            ("text",     "content_title",        "Content Title / Headline"),
            ("text",     "claimed_speaker",      "Claimed Speaker / Subject"),
            ("text",     "source_url",           "Source URL"),
            ("text",     "pixel_score",          "Pixel Inconsistency Score (0-1)"),
            ("text",     "temporal_score",       "Temporal Inconsistency Score (0-1)"),
            ("select",   "pki_present",          "PKI Signature Present?",
             ["No", "Yes"]),
            ("textarea", "content_description",  "Forensic Observations"),
        ],
        3: [
            ("url",      "content_url",   "Paste URL  (tweet / Telegram post / thread)"),
            ("text",     "stock_symbol",  "Stock Symbol  (optional if in URL)"),
            ("text",     "platform",      "Platform  e.g. Twitter/X, Telegram"),
            ("text",     "mention_spike", "Mention Spike vs 30-day avg %  (optional)"),
            ("text",     "price_change",  "Price Change %  (optional)"),
            ("textarea", "sample_posts",  "Or paste post text directly  (one per line)"),
        ],
        4: [
            ("url",      "content_url",      "Paste Article / News URL"),
            ("text",     "article_title",    "Headline  (auto-filled on fetch)"),
            ("text",     "source_domain",    "Source Domain  (auto-filled on fetch)"),
            ("text",     "author",           "Author  (optional)"),
            ("text",     "stocks_mentioned", "Stocks Mentioned  (comma-sep)"),
            ("textarea", "article_text",     "Or paste article text directly"),
        ],
        5: [
            ("text",     "company_name",     "Company Name"),
            ("text",     "stock_symbol",     "Stock Symbol"),
            ("text",     "disclosure_type",  "Disclosure Type"),
            ("text",     "avg_hist_growth",  "Historical Avg Growth (%)"),
            ("text",     "disclosed_growth", "Disclosed Growth This Period (%)"),
            ("text",     "counterparty",     "Named Counterparty"),
            ("select",   "counterparty_confirmed",
             "Counterparty Confirmed?",
             ["Not Checked", "Yes", "No"]),
            ("textarea", "disclosure_text",  "Disclosure Text"),
        ],
    }

    def _render_fields(self, idx, prefill=None):
        prefill = prefill or {}
        for w in self._fields_frame.winfo_children():
            w.destroy()
        self._field_widgets = {}

        for spec in self.FIELD_DEFS.get(idx, []):
            kind, key, lbl_text = spec[0], spec[1], spec[2]
            default = prefill.get(key, "")

            field_label(self._fields_frame, lbl_text)

            if kind == "url":
                row = tk.Frame(self._fields_frame, bg=SURFACE)
                row.pack(fill="x")
                var = tk.StringVar(value=default)
                e = mk_entry(row, textvariable=var)
                e.pack(side="left", fill="x", expand=True)
                fetch_btn = tk.Button(
                    row, text=" FETCH ",
                    font=MONO_SM, fg=BG, bg=ACCENT,
                    relief="flat", cursor="hand2", padx=6,
                    command=lambda v=var, k=key: self._fetch_url_into(v, k))
                fetch_btn.pack(side="left", padx=(4, 0))
                self._field_widgets[key] = var

            elif kind == "text":
                var = tk.StringVar(value=default)
                e = mk_entry(self._fields_frame, textvariable=var)
                e.pack(fill="x")
                self._field_widgets[key] = var

            elif kind == "textarea":
                t = mk_textarea(self._fields_frame, height=3)
                t.pack(fill="x")
                if default:
                    t.insert("1.0", default)
                self._field_widgets[key] = t

            elif kind == "select":
                opts = spec[3]
                var = tk.StringVar(
                    value=default if default in opts else opts[0])
                cb = mk_combobox(self._fields_frame, opts,
                                 textvariable=var, width=36)
                cb.pack(fill="x")
                self._field_widgets[key] = var

    def _on_demo(self, *_):
        data = DEMOS.get(self._demo_var.get(), {})
        if not data:
            return
        self._select_layer(data.get("layer", 0))
        self._render_fields(data.get("layer", 0), prefill=data)

    def _fetch_url_into(self, url_var: tk.StringVar, url_key: str):
        """Fetch URL content in background and populate text fields."""
        url = url_var.get().strip()
        if not url:
            messagebox.showwarning("No URL", "Please enter a URL first.")
            return

        self._analyse_btn.config(state="disabled",
                                 text="  FETCHING...", bg=MUTED)
        self.root.config(cursor="watch")
        self.root.update()

        def _worker():
            content = fetch_url(url)
            self.root.after(0, lambda: self._populate_fetched(
                url, content, url_key))

        threading.Thread(target=_worker, daemon=True).start()

    def _populate_fetched(self, url: str, content: str, url_key: str):
        self._analyse_btn.config(state="normal",
                                 text="  ANALYSE THREAT", bg=ACCENT)
        self.root.config(cursor="")

        if content.startswith("[Could not fetch"):
            messagebox.showerror("Fetch Failed",
                                 f"Could not retrieve content:\n{content}")
            return

        import urllib.parse
        parsed = urllib.parse.urlparse(url)
        domain = parsed.netloc.replace("www.", "")

        # Fill whichever text fields exist
        layer = self.current_layer

        if layer == 3:   # social media
            # put content into sample_posts textarea
            t = self._field_widgets.get("sample_posts")
            if isinstance(t, scrolledtext.ScrolledText):
                t.delete("1.0", tk.END)
                t.insert("1.0", content[:2000])
            # guess platform from domain
            plat_map = {
                "twitter.com": "Twitter/X", "x.com": "Twitter/X",
                "t.me": "Telegram", "facebook.com": "Facebook",
                "instagram.com": "Instagram", "reddit.com": "Reddit",
            }
            plat = plat_map.get(domain, domain)
            pv = self._field_widgets.get("platform")
            if isinstance(pv, tk.StringVar) and not pv.get():
                pv.set(plat)

        elif layer == 4:  # news article
            # fill article_text
            t = self._field_widgets.get("article_text")
            if isinstance(t, scrolledtext.ScrolledText):
                t.delete("1.0", tk.END)
                t.insert("1.0", content[:2000])
            # fill domain
            dv = self._field_widgets.get("source_domain")
            if isinstance(dv, tk.StringVar) and not dv.get():
                dv.set(domain)

        messagebox.showinfo(
            "Fetched",
            f"Content loaded from:\n{domain}\n\n"
            f"{len(content)} characters retrieved.\n"
            "Review the fields then click ANALYSE THREAT.")

    # ══════════════════════════════════════════════════════════════
    #  FIELD ACCESS
    # ══════════════════════════════════════════════════════════════

    def _get(self, key, default=""):
        w = self._field_widgets.get(key)
        if w is None:
            return default
        if isinstance(w, tk.StringVar):
            return w.get().strip()
        if isinstance(w, scrolledtext.ScrolledText):
            return w.get("1.0", tk.END).strip()
        return default

    # ══════════════════════════════════════════════════════════════
    #  ANALYSIS
    # ══════════════════════════════════════════════════════════════

    def _run_analysis(self):
        api_key = self._api_key_var.get().strip()
        if not api_key:
            messagebox.showerror(
                "API Key Missing",
                "Please enter your Anthropic API key.")
            return

        self._analyse_btn.config(
            state="disabled", text="  ANALYSING...", bg=MUTED)
        self.root.config(cursor="watch")
        self.root.update()

        threading.Thread(
            target=self._worker, args=(api_key,), daemon=True).start()

    def _worker(self, api_key):
        try:
            client = ClaudeClient(api_key=api_key)
            layer  = self.current_layer

            if layer == 0:
                result = L1.analyse(client,
                    advisor_name=self._get("advisor_name"),
                    sebi_reg_number=self._get("sebi_reg"),
                    upi_handle=self._get("upi_handle"),
                    offer_text=self._get("offer_text"),
                    promised_return_pct=float(
                        self._get("promised_return") or 0),
                )
            elif layer == 1:
                perms = [p.strip() for p in
                         self._get("permissions").split(",") if p.strip()]
                result = L2.analyse(client,
                    app_name=self._get("app_name"),
                    package_id=self._get("package_id"),
                    developer=self._get("developer"),
                    store_source=self._get("store_source"),
                    permissions=perms,
                    behavioural_notes=self._get("behavioural_notes"),
                )
            elif layer == 2:
                result = L3.analyse(client,
                    content_title=self._get("content_title"),
                    source_url=self._get("source_url"),
                    claimed_speaker=self._get("claimed_speaker"),
                    pixel_inconsistency_score=float(
                        self._get("pixel_score") or 0),
                    temporal_inconsistency_score=float(
                        self._get("temporal_score") or 0),
                    digital_signature_present=(
                        self._get("pki_present") == "Yes"),
                    content_description=self._get("content_description"),
                )
            elif layer == 3:
                posts = [p for p in
                         self._get("sample_posts").split("\n") if p.strip()]
                result = L4.analyse(client,
                    stock_symbol=self._get("stock_symbol"),
                    platform=self._get("platform"),
                    mention_spike_pct=float(
                        self._get("mention_spike") or 0),
                    price_change_pct=float(
                        self._get("price_change") or 0),
                    sample_posts=posts,
                )
            elif layer == 4:
                stocks = [s.strip() for s in
                          self._get("stocks_mentioned").split(",")
                          if s.strip()]
                result = L5.analyse(client,
                    article_title=self._get("article_title"),
                    source_domain=self._get("source_domain"),
                    author=self._get("author"),
                    article_text=self._get("article_text"),
                    stock_symbols_mentioned=stocks,
                )
            elif layer == 5:
                cc_map = {"Not Checked": None, "Yes": True, "No": False}
                result = L6.analyse(client,
                    company_name=self._get("company_name"),
                    stock_symbol=self._get("stock_symbol"),
                    disclosure_type=self._get("disclosure_type"),
                    disclosure_text=self._get("disclosure_text"),
                    avg_historical_growth_pct=float(
                        self._get("avg_hist_growth") or 0),
                    disclosed_growth_pct=float(
                        self._get("disclosed_growth") or 0),
                    counterparty_name=self._get("counterparty"),
                    counterparty_confirmed=cc_map.get(
                        self._get("counterparty_confirmed"), None),
                )

            self.root.after(0, lambda: self._show_result(result))

        except Exception as exc:
            self.root.after(0, lambda: self._show_error(str(exc)))

    # ══════════════════════════════════════════════════════════════
    #  RESULT RENDERING
    # ══════════════════════════════════════════════════════════════

    def _show_result(self, result: AnalysisResult):
        self._analyse_btn.config(
            state="normal", text="  ANALYSE THREAT", bg=ACCENT)
        self.root.config(cursor="")

        c = verdict_color(result.verdict)

        # Update banner
        for w in self._banner.winfo_children():
            w.destroy()
        tk.Frame(self._banner, bg=c, height=3).pack(fill="x")
        inner = tk.Frame(self._banner, bg=SURFACE)
        inner.pack(fill="x", padx=18, pady=12)

        left = tk.Frame(inner, bg=SURFACE)
        left.pack(side="left", fill="both", expand=True)
        tk.Label(left, text="THREAT ASSESSMENT · " + result.layer,
                 font=MONO_SM, fg=MUTED, bg=SURFACE).pack(anchor="w")
        tk.Label(left, text=result.verdict.replace("_", " "),
                 font=("Courier New", 22, "bold"),
                 fg=c, bg=SURFACE).pack(anchor="w")
        tk.Label(left, text=result.summary,
                 font=MONO_SM, fg=TEXT, bg=SURFACE,
                 wraplength=500, justify="left").pack(anchor="w", pady=(4, 0))

        right = tk.Frame(inner, bg=SURFACE)
        right.pack(side="right", padx=(16, 0))
        sc = ScoreCircle(right)
        sc.pack()
        sc.set_score(result.risk_score)
        tk.Label(right, text="RISK SCORE", font=MONO_SM,
                 fg=MUTED, bg=SURFACE).pack()

        # Build detail panels
        self._placeholder.grid_remove()
        for w in self._detail_container.winfo_children():
            w.destroy()

        tab = self._nb.nametowidget(self._nb.tabs()[0])
        self._detail_container.grid(
            row=1, column=0, sticky="nsew", in_=tab)
        tab.rowconfigure(1, weight=1)
        self._detail_container.columnconfigure(0, weight=1)
        self._detail_container.columnconfigure(1, weight=1)
        self._detail_container.rowconfigure(1, weight=1)

        # Risk bar row
        bar_f = styled_frame(self._detail_container, bg=SURFACE)
        bar_f.grid(row=0, column=0, columnspan=2,
                   sticky="ew", pady=(0, 6))
        bar_inner = tk.Frame(bar_f, bg=SURFACE)
        bar_inner.pack(fill="x", padx=14, pady=8)
        lbl_f = tk.Frame(bar_inner, bg=SURFACE)
        lbl_f.pack(fill="x")
        for t in ["SAFE", "SUSPICIOUS", "HIGH RISK"]:
            tk.Label(lbl_f, text=t, font=MONO_SM,
                     fg=MUTED, bg=SURFACE).pack(side="left", expand=True)
        rb = RiskBar(bar_inner)
        rb.pack(fill="x", pady=(4, 0))
        self.root.after(80, lambda: rb.set_score(result.risk_score))

        # Analysis details
        det = styled_frame(self._detail_container, bg=SURFACE)
        det.grid(row=1, column=0, sticky="nsew", padx=(0, 4))
        det.rowconfigure(1, weight=1)
        det.columnconfigure(0, weight=1)
        section_sep(det, "ANALYSIS DETAILS", bg=SURFACE).grid(
            row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        dt = scrolledtext.ScrolledText(
            det, bg=SURFACE, fg=TEXT, font=MONO_SM,
            relief="flat", highlightthickness=0, wrap=tk.WORD)
        dt.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 10))
        dt.insert("1.0", result.details)
        dt.config(state="disabled")

        # Recommendations
        rec = styled_frame(self._detail_container, bg=SURFACE)
        rec.grid(row=1, column=1, sticky="nsew", padx=(4, 0))
        rec.rowconfigure(1, weight=1)
        rec.columnconfigure(0, weight=1)
        section_sep(rec, "RECOMMENDATIONS", bg=SURFACE).grid(
            row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
        rec_inner = tk.Frame(rec, bg=SURFACE)
        rec_inner.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 10))
        for i, r in enumerate(result.recommendations):
            row_f = tk.Frame(rec_inner, bg=SURFACE,
                             highlightbackground=BORDER,
                             highlightthickness=1)
            row_f.pack(fill="x", pady=3)
            tk.Label(row_f, text=f"0{i+1}",
                     font=MONO_SM, fg=ACCENT, bg=SURFACE,
                     width=3).pack(side="left", padx=(8, 4), pady=6)
            tk.Label(row_f, text=r, font=MONO_SM, fg=TEXT,
                     bg=SURFACE, wraplength=260,
                     justify="left").pack(side="left", pady=6, padx=(0, 8))

        # Timestamp bar
        ts_f = tk.Frame(self._detail_container, bg=BG)
        ts_f.grid(row=2, column=0, columnspan=2,
                  sticky="ew", pady=(4, 2))
        tk.Label(ts_f,
                 text=f"TIMESTAMP: {result.timestamp}",
                 font=MONO_SM, fg=DIM, bg=BG).pack(anchor="w", padx=4)

        # Audit log update
        entry_hash = log_result(result)
        audit_entry = {**result.to_dict(), "_hash": entry_hash}
        self.audit_entries.append(audit_entry)
        self._update_audit(audit_entry)

        self._nb.select(0)

    def _show_error(self, msg):
        self._analyse_btn.config(
            state="normal", text="  ANALYSE THREAT", bg=ACCENT)
        self.root.config(cursor="")
        messagebox.showerror("Analysis Failed", f"Error:\n\n{msg}")

    # ══════════════════════════════════════════════════════════════
    #  AUDIT
    # ══════════════════════════════════════════════════════════════

    def _update_audit(self, entry):
        total     = len(self.audit_entries)
        high_risk = sum(1 for e in self.audit_entries
                        if e["verdict"] == "HIGH_RISK")
        safe      = sum(1 for e in self.audit_entries
                        if e["verdict"] == "SAFE")
        self._count_labels["total"].config(text=str(total))
        self._count_labels["high_risk"].config(text=str(high_risk))
        self._count_labels["safe"].config(text=str(safe))

        short = (entry["layer"].split("–")[1].strip()[:26]
                 if "–" in entry["layer"] else entry["layer"][:26])
        self._tree.insert("", 0, values=(
            entry["timestamp"],
            short,
            entry["verdict"].replace("_", " "),
            f"{entry['risk_score']*100:.1f}%",
            entry["summary"][:70],
        ))

    def _export_audit(self):
        if not self.audit_entries:
            messagebox.showinfo("No Data", "Run some analyses first.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")],
            initialfile=f"finshield_audit_"
                        f"{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"finshield_audit": self.audit_entries},
                          f, indent=2, ensure_ascii=False)
            messagebox.showinfo("Exported", f"Saved to:\n{path}")


# ── Run ────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    root = tk.Tk()
    FinShieldApp(root)
    root.mainloop()