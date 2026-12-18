import ast
import math
import operator
import re
import sys
import time
import tkinter as tk
from fractions import Fraction

MAKS_FONKSIYON = 25

RENKLER = [
    "#2563eb", "#dc2626", "#16a34a", "#9333ea", "#ea580c",
    "#0891b2", "#db2777", "#4f46e5", "#65a30d", "#b45309",
    "#0284c7", "#e11d48", "#059669", "#7c3aed", "#d97706",
    "#0d9488", "#c026d3", "#4338ca", "#4d7c0f", "#9a3412",
    "#0369a1", "#be123c", "#047857", "#6d28d9", "#854d0e"
]


# --------------------------------------------------------------------------
#  Math core (independent of Tk, easy to test)
# --------------------------------------------------------------------------

def cbrt(x):
    return math.copysign(abs(x) ** (1 / 3), x)


def fact(x):
    return math.gamma(x + 1) if x >= 0 else float("nan")


def cot(x):
    return 1.0 / math.tan(x)


def sec(x):
    return 1.0 / math.cos(x)


def csc(x):
    return 1.0 / math.sin(x)


SABITLER = {"pi": math.pi, "e": math.e, "tau": math.tau}

FONKSIYONLAR = {
    "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "cot": cot, "sec": sec, "csc": csc,
    "asin": math.asin, "arcsin": math.asin,
    "acos": math.acos, "arccos": math.acos,
    "atan": math.atan, "arctan": math.atan,
    "sinh": math.sinh, "cosh": math.cosh, "tanh": math.tanh,
    "sqrt": math.sqrt, "kok": math.sqrt, "kök": math.sqrt,
    "cbrt": cbrt, "kupkok": cbrt,
    "abs": abs, "mutlak": abs,
    "log": math.log10, "log10": math.log10, "log2": math.log2,
    "ln": math.log, "exp": math.exp,
    "floor": math.floor, "taban": math.floor,
    "ceil": math.ceil, "tavan": math.ceil,
    "round": round, "fact": fact,
}

_FONK_ADLARI = "|".join(re.escape(a) for a in sorted(FONKSIYONLAR, key=len, reverse=True))


def guvenli_us(a, b):
    """a**b; fractional powers of negative bases with an odd denominator (e.g. x^(1/3)) return real values."""
    if a < 0 and b != int(b):
        kesir = Fraction(b).limit_denominator(50)
        if abs(float(kesir) - b) < 1e-9 and kesir.denominator % 2 == 1:
            r = (-a) ** b
            return -r if kesir.numerator % 2 else r
        raise ValueError("Fractional power of a negative base")
    r = a ** b
    if isinstance(r, complex):
        raise ValueError("Complex result")
    return r


IKILI = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: guvenli_us, ast.Mod: operator.mod,
}


def mutlak_donustur(metin):
    if metin.count("|") % 2 != 0:
        raise ValueError("Unclosed absolute value")
    parcalar = metin.split("|")
    sonuc = parcalar[0]
    for idx in range(1, len(parcalar)):
        if idx % 2 == 1:
            ic = parcalar[idx].strip()
            if not ic:
                raise ValueError("Empty absolute value")
            sonuc += f"abs({ic})"
        else:
            sonuc += parcalar[idx]
    return sonuc


def on_isle(metin):
    """Converts user notation (2x, x^2, |x|, √x ...) into a Python expression."""
    if len(metin) > 300:
        raise ValueError("Expression too long")
    m = metin.strip().lower().replace(",", ".").replace("^", "**")
    m = m.replace("÷", "/").replace("×", "*").replace("π", "pi")
    m = mutlak_donustur(m)
    m = re.sub(r'√\s*(?=\()', 'sqrt', m)
    m = re.sub(r'√\s*(\d+\.?\d*|pi|tau|e|x)', r'sqrt(\1)', m)
    # 2x, 2sin(x), 2(x+1): leaves log10( and 1e-3 untouched
    m = re.sub(r'(?<![a-z_\d.])(\d+\.?\d*)(?!e[+-]?\d)\s*(?=[a-z(])', r'\1*', m)
    # xsin(x) -> x*sin(x)
    m = re.sub(r'(?<![a-z_])x(?=(?:' + _FONK_ADLARI + r')\()', 'x*', m)
    # pix -> pi*x, xpi -> x*pi
    m = re.sub(r'\b(pi|tau|e)(?=x(?![a-z]))', r'\1*', m)
    m = re.sub(r'(?<![a-z_])x(?=(?:pi|tau)\b)', 'x*', m)
    # x(x+1), pi(x), e(x)
    m = re.sub(r'\b(x|pi|e|tau)\s*(?=\()', r'\1*', m)
    # (..)(..), (..)x, (..)2
    m = re.sub(r'\)\s*(?=[a-z\d(])', ')*', m)
    return m


def _insa(n):
    """Builds an x -> float closure from whitelisted AST nodes. Rejects everything else."""
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
        v = float(n.value)
        return lambda x: v
    if isinstance(n, ast.Name):
        if n.id == "x":
            return lambda x: x
        if n.id in SABITLER:
            v = SABITLER[n.id]
            return lambda x: v
        raise ValueError(f"Unknown name: {n.id}")
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.UAdd, ast.USub)):
        f = _insa(n.operand)
        return (lambda x: -f(x)) if isinstance(n.op, ast.USub) else f
    if isinstance(n, ast.BinOp) and type(n.op) in IKILI:
        a, b, op = _insa(n.left), _insa(n.right), IKILI[type(n.op)]
        return lambda x: op(a(x), b(x))
    if isinstance(n, ast.Call):
        if not isinstance(n.func, ast.Name) or n.keywords:
            raise ValueError("Unsupported call")
        if n.func.id not in FONKSIYONLAR:
            raise ValueError(f"Unknown function: {n.func.id}")
        if len(n.args) != 1:
            raise ValueError(f"{n.func.id}() takes exactly one argument")
        fn, arg = FONKSIYONLAR[n.func.id], _insa(n.args[0])
        return lambda x: float(fn(arg(x)))
    raise ValueError("Unsupported expression")


def derle(metin):
    """Compiles text into an x -> float function. Never uses eval/exec.
    Domain errors are not raised here; hesapla() returns None for them."""
    agac = ast.parse(on_isle(metin), mode="eval").body
    return _insa(agac)


def hesapla(f, x):
    if f is None:
        return None
    try:
        y = f(x)
        return y if isinstance(y, float) and math.isfinite(y) else None
    except (ArithmeticError, ValueError, TypeError):
        return None


def kok_bul(g, a, b):
    """Finds a real root of g in [a,b] by bisection.
    Returns None at asymptotes/discontinuities (where |g| does not approach zero)."""
    ga, gb = g(a), g(b)
    if ga is None or gb is None:
        return None
    if ga == 0:
        return a
    if gb == 0:
        return b
    if ga * gb > 0:
        return None
    for _ in range(40):
        m = (a + b) / 2
        gm = g(m)
        if gm is None:
            return None
        if gm == 0:
            return m
        if ga * gm < 0:
            b = m
        else:
            a, ga = m, gm
    m = (a + b) / 2
    gm = g(m)
    return m if gm is not None and abs(gm) < 1e-6 else None


def dokunma_bul(g, a, b):
    """Finds tangent roots (e.g. x^2) by ternary search for the minimum of |g|."""
    def mutlak(t):
        y = g(t)
        return float("inf") if y is None else abs(y)

    for _ in range(60):
        m1 = a + (b - a) / 3
        m2 = b - (b - a) / 3
        if mutlak(m1) <= mutlak(m2):
            b = m2
        else:
            a = m1
    t = (a + b) / 2
    return t if mutlak(t) < 1e-7 else None


def fark(f1, f2, x):
    y1, y2 = hesapla(f1, x), hesapla(f2, x)
    return None if y1 is None or y2 is None else y1 - y2


def fmt(v):
    v = round(v, 2)
    return f"{0.0 if v == 0 else v:.10g}"


def adim_bul(o):
    h = 55.0 / o
    t = 10 ** math.floor(math.log10(h))
    c = h / t
    return t * (1 if c <= 1 else 2 if c <= 2 else 5 if c <= 5 else 10)


def hata_mesaji(exc):
    if isinstance(exc, ValueError):
        return str(exc)
    if isinstance(exc, SyntaxError):
        return "Syntax error"
    return "Invalid expression"


# --------------------------------------------------------------------------
#  User interface
# --------------------------------------------------------------------------

class FonksiyonCizici:
    def __init__(self, pencere):
        self.pencere = pencere
        self.olcek = 35.0
        self.kx = 0.0
        self.ky = 0.0
        self.fx = 0
        self.fy = 0
        self.cizim_bekliyor = False
        self.fonksiyonlar = []
        self.son_veri = None
        self.etiketler = []
        self.son_hareket = 0.0
        self.sikistirma = None

        pencere.title("Advanced Multi-Function Plotter (25 Functions + Intersections + Live Position)")
        pencere.geometry("1080x650")
        self.arayuz_kur()

        self.fonksiyon_ekle("x^2 - 4")
        self.fonksiyon_ekle("x + 2")
        pencere.after(300, self.dokunmatik_kur)

    # ---------------- layout ----------------

    def arayuz_kur(self):
        p = self.pencere
        sol_panel = tk.Frame(p, width=270, bg="#f3f4f6", padx=8, pady=8, relief=tk.RAISED, bd=1)
        sol_panel.pack(side=tk.LEFT, fill=tk.Y)
        sol_panel.pack_propagate(False)

        self.sayac_etiketi = tk.Label(sol_panel, text=f"Functions (0/{MAKS_FONKSIYON})",
                                      font=("Arial", 11, "bold"), bg="#f3f4f6")
        self.sayac_etiketi.pack(anchor="w")

        arac1 = tk.Frame(sol_panel, bg="#f3f4f6", pady=2)
        arac1.pack(fill=tk.X)
        tk.Button(arac1, text="√ Root", font=("Arial", 8, "bold"), bg="#dbeafe",
                  command=lambda: self.metin_ekle("sqrt()")).pack(side=tk.LEFT, padx=1)
        tk.Button(arac1, text="|x| Abs", font=("Arial", 8, "bold"), bg="#fce7f3",
                  command=lambda: self.metin_ekle("||")).pack(side=tk.LEFT, padx=1)
        tk.Button(arac1, text="a/b Divide", font=("Arial", 8, "bold"), bg="#fef3c7",
                  command=lambda: self.metin_ekle("/")).pack(side=tk.LEFT, padx=1)
        tk.Button(arac1, text="Reset (R)", font=("Arial", 8), bg="#e5e7eb",
                  command=self.sifirla).pack(side=tk.RIGHT)

        arac2 = tk.Frame(sol_panel, bg="#f3f4f6", pady=2)
        arac2.pack(fill=tk.X)
        for sembol in ["sin()", "cos()", "tan()", "ln()", "log()", "π"]:
            ek = "pi" if sembol == "π" else sembol
            tk.Button(arac2, text=sembol, font=("Arial", 8), bg="#e0e7ff", padx=3,
                      command=lambda s=ek: self.metin_ekle(s)).pack(side=tk.LEFT, padx=1)

        liste_dis = tk.Frame(sol_panel, bg="#f3f4f6")
        liste_dis.pack(fill=tk.BOTH, expand=True, pady=4)
        # The scrollbar is packed first so it always keeps its space; the canvas gets the rest.
        self.liste_tuval = tk.Canvas(liste_dis, bg="#f3f4f6", highlightthickness=0, width=220)
        kaydirma = tk.Scrollbar(liste_dis, orient="vertical", command=self.liste_tuval.yview)
        kaydirma.pack(side=tk.RIGHT, fill=tk.Y)
        self.liste_tuval.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.liste_icerik = tk.Frame(self.liste_tuval, bg="#f3f4f6")
        self.liste_icerik.bind(
            "<Configure>", lambda e: self.liste_tuval.configure(scrollregion=self.liste_tuval.bbox("all")))
        pencere_id = self.liste_tuval.create_window((0, 0), window=self.liste_icerik, anchor="nw")
        self.liste_tuval.bind(
            "<Configure>", lambda e: self.liste_tuval.itemconfigure(pencere_id, width=e.width))
        self.liste_tuval.configure(yscrollcommand=kaydirma.set)

        # Mouse wheel scrolls the function list while the cursor is over it.
        for olay in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            liste_dis.bind_all(olay, self.liste_kaydir, add="+")

        self.btn_ekle = tk.Button(sol_panel, text=f"+ Add Function (Max. {MAKS_FONKSIYON})",
                                  font=("Arial", 10, "bold"), bg="#2563eb", fg="white", pady=5,
                                  command=lambda: self.fonksiyon_ekle("", odak=True))
        self.btn_ekle.pack(fill=tk.X, pady=4)

        self.tuval = tk.Canvas(p, bg="white", highlightthickness=0)
        self.tuval.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        self.koordinat_etiketi = tk.Label(
            self.tuval, text="X: 0.00   |   Y: 0.00", font=("Consolas", 10, "bold"),
            bg="#1f2937", fg="#f9fafb", padx=10, pady=5, relief=tk.RAISED, bd=1)
        self.koordinat_etiketi.place(x=12, y=12)

        # Large touch-friendly zoom buttons (many smart boards deliver no pinch gesture).
        zoom_cerceve = tk.Frame(self.tuval, bg="white")
        zoom_cerceve.place(relx=1.0, rely=1.0, x=-14, y=-14, anchor="se")
        for metin, carpan in (("+", 1.25), ("−", 0.8)):
            tk.Button(zoom_cerceve, text=metin, font=("Arial", 18, "bold"), width=3, bg="#e5e7eb",
                      relief=tk.FLAT, command=lambda c=carpan: self.yakinlastir(c)).pack(pady=3)

        self.tuval.bind("<Motion>", self.fare_hareket)
        self.tuval.bind("<MouseWheel>", self.tekerlek)
        self.tuval.bind("<Button-4>", self.tekerlek)
        self.tuval.bind("<Button-5>", self.tekerlek)
        self.tuval.bind("<ButtonPress-1>", self.tikla)
        self.tuval.bind("<B1-Motion>", self.surukle)
        self.tuval.bind("<Configure>", lambda e: self.cizim_planla())
        p.bind("<r>", self.r_tusu)
        p.bind("<R>", self.r_tusu)
        for tus in ("<plus>", "<equal>", "<KP_Add>"):
            p.bind(tus, lambda e: self.tus_zoom(1.25))
        for tus in ("<minus>", "<KP_Subtract>"):
            p.bind(tus, lambda e: self.tus_zoom(0.8))

    # ---------------- function rows ----------------

    def fonksiyon_ekle(self, varsayilan="", odak=False):
        if len(self.fonksiyonlar) >= MAKS_FONKSIYON:
            return
        kullanilan = {f["renk"] for f in self.fonksiyonlar}
        renk = next((r for r in RENKLER if r not in kullanilan), RENKLER[len(self.fonksiyonlar) % len(RENKLER)])

        satir = tk.Frame(self.liste_icerik, bg="#f9fafb", pady=3, padx=4, relief=tk.GROOVE, bd=1)
        satir.pack(fill=tk.X, pady=2)
        ust = tk.Frame(satir, bg="#f9fafb")
        ust.pack(fill=tk.X)

        tk.Label(ust, text="●", fg=renk, bg="#f9fafb", font=("Arial", 12, "bold")).pack(side=tk.LEFT)
        veri = {"satir": satir, "renk": renk, "kod": None}

        def sil():
            self.fonksiyonlar.remove(veri)
            if self.son_veri is veri:
                self.son_veri = None
            satir.destroy()
            self.sayac_guncelle()
            self.cizim_planla()

        tk.Button(ust, text="✕", font=("Arial", 8), bg="#fee2e2", fg="#b91c1c", bd=0, padx=4,
                  command=sil).pack(side=tk.RIGHT)
        durum = tk.Label(ust, text=" ", fg="green", bg="#f9fafb", font=("Arial", 9, "bold"))
        durum.pack(side=tk.RIGHT, padx=2)
        giris = tk.Entry(ust, font=("Arial", 10), width=12)
        giris.insert(0, varsayilan)
        giris.pack(side=tk.LEFT, padx=4, fill=tk.X, expand=True)
        hata = tk.Label(satir, text="", fg="#b45309", bg="#f9fafb", font=("Arial", 8),
                        wraplength=200, justify=tk.LEFT, anchor="w")

        def guncelle(e=None):
            m = giris.get().strip()
            if not m:
                veri["kod"] = None
                durum.config(text=" ")
                hata.pack_forget()
            else:
                try:
                    veri["kod"] = derle(m)
                    durum.config(text="✓", fg="green")
                    hata.pack_forget()
                except Exception as exc:
                    veri["kod"] = None
                    durum.config(text="!", fg="#d97706")
                    hata.config(text=hata_mesaji(exc))
                    hata.pack(fill=tk.X)
            self.cizim_planla()

        veri["giris"] = giris
        veri["guncelle"] = guncelle
        giris.bind("<KeyRelease>", guncelle)
        giris.bind("<FocusIn>", lambda e: setattr(self, "son_veri", veri))

        self.fonksiyonlar.append(veri)
        self.sayac_guncelle()
        if varsayilan:
            guncelle()
        if odak:
            giris.focus_set()
            # Scroll to the new row so it is visible even when the list is long.
            self.pencere.update_idletasks()
            self.liste_tuval.yview_moveto(1.0)
        self.cizim_planla()

    def liste_kaydir(self, e):
        """Scrolls the function list with the mouse wheel when the pointer is over the left panel."""
        try:
            hedef = self.pencere.winfo_containing(e.x_root, e.y_root)
        except KeyError:
            return
        if hedef is None or str(hedef).startswith(str(self.tuval)):
            return
        if self.liste_icerik.winfo_height() <= self.liste_tuval.winfo_height():
            return
        if e.num == 4 or getattr(e, "delta", 0) > 0:
            self.liste_tuval.yview_scroll(-2, "units")
        else:
            self.liste_tuval.yview_scroll(2, "units")

    def sayac_guncelle(self):
        self.sayac_etiketi.config(text=f"Functions ({len(self.fonksiyonlar)}/{MAKS_FONKSIYON})")
        self.btn_ekle.config(state=tk.DISABLED if len(self.fonksiyonlar) >= MAKS_FONKSIYON else tk.NORMAL)

    def metin_ekle(self, sembol):
        veri = self.son_veri
        if veri is None or veri not in self.fonksiyonlar:
            if not self.fonksiyonlar:
                self.fonksiyon_ekle("")
            if not self.fonksiyonlar:
                return
            veri = self.fonksiyonlar[-1]
        giris = veri["giris"]
        giris.focus_set()
        giris.insert(tk.INSERT, sembol)
        if sembol.endswith((")", "|")):
            giris.icursor(giris.index(tk.INSERT) - 1)
        veri["guncelle"]()

    # ---------------- drawing ----------------

    def cizim_planla(self):
        if not self.cizim_bekliyor:
            self.cizim_bekliyor = True
            self.pencere.after(15, self.ciz)

    def ciz(self):
        self.cizim_bekliyor = False
        self.tuval.delete("all")
        self.etiketler = []
        w, h = self.tuval.winfo_width(), self.tuval.winfo_height()
        if w <= 1:
            w, h = 760, 620
        cx, cy = w / 2 + self.kx, h / 2 + self.ky

        self.izgara_ciz(w, h, cx, cy)

        veriler = []
        for f_item in self.fonksiyonlar:
            g, renk = f_item["kod"], f_item["renk"]
            if g is None:
                continue
            harita = self.egri_ciz(g, renk, w, h, cx, cy)
            veriler.append((g, renk, harita))

        if len(veriler) > 1:
            self.kesisim_ciz(veriler, w, h, cx, cy)
        self.etiketleri_ciz()

    def izgara_ciz(self, w, h, cx, cy):
        olcek = self.olcek
        adim = adim_bul(olcek)
        sol, sag = -cx / olcek, (w - cx) / olcek
        ust, alt = cy / olcek, (cy - h) / olcek

        for n in range(math.floor(sol / adim), math.ceil(sag / adim) + 1):
            i = n * adim
            px = cx + i * olcek
            self.tuval.create_line(px, 0, px, h, fill="#e5e7eb")
            if n != 0:
                ty = max(12, min(h - 12, cy + 12))
                self.tuval.create_text(px, ty, text=f"{i:.10g}", fill="#6b7280", font=("Arial", 8))

        for n in range(math.floor(alt / adim), math.ceil(ust / adim) + 1):
            i = n * adim
            py = cy - i * olcek
            self.tuval.create_line(0, py, w, py, fill="#e5e7eb")
            if n != 0:
                tx = max(18, min(w - 20, cx - 16))
                self.tuval.create_text(tx, py, text=f"{i:.10g}", fill="#6b7280", font=("Arial", 8))

        if 0 <= cy <= h:
            self.tuval.create_line(0, cy, w, cy, fill="#111827", width=2)
        if 0 <= cx <= w:
            self.tuval.create_line(cx, 0, cx, h, fill="#111827", width=2)

    def _cizgi(self, noktalar, renk):
        if len(noktalar) >= 4:
            self.tuval.create_line(noktalar, fill=renk, width=2.5)

    @staticmethod
    def _kes(p0, q0, p1, q1, alt, ust):
        """Clips a segment to the horizontal band alt <= y <= ust; None if fully outside."""
        if (q0 < alt and q1 < alt) or (q0 > ust and q1 > ust):
            return None
        a0, b0, a1, b1 = p0, q0, p1, q1
        dq = b1 - b0

        def x_at(y):
            return a0 + (y - b0) / dq * (a1 - a0)

        if b0 < alt:
            p0, q0 = x_at(alt), alt
        elif b0 > ust:
            p0, q0 = x_at(ust), ust
        if b1 < alt:
            p1, q1 = x_at(alt), alt
        elif b1 > ust:
            p1, q1 = x_at(ust), ust
        return p0, q0, p1, q1

    def egri_ciz(self, g, renk, w, h, cx, cy):
        """Draws the curve, its roots and y-intercept; returns the px -> (x, y) map.
        Steep parts are subdivided and clipped to the view instead of being dropped."""
        olcek = self.olcek
        gf = lambda t: hesapla(g, t)
        sinir = 1e12

        def gk(t):
            y = gf(t)
            return None if y is None else max(-sinir, min(sinir, y))

        alt, ust = -h, 2 * h
        noktalar, kokler, harita, onceki = [], [], {}, []

        def bosalt():
            nonlocal noktalar
            self._cizgi(noktalar, renk)
            noktalar = []

        def ekle(p0, q0, p1, q1):
            nonlocal noktalar
            k = self._kes(p0, q0, p1, q1, alt, ust)
            if k is None:
                bosalt()
                return
            a0, b0, a1, b1 = k
            if noktalar and (abs(noktalar[-2] - a0) > 1e-6 or abs(noktalar[-1] - b0) > 1e-6):
                bosalt()
            if not noktalar:
                noktalar.extend([a0, b0])
            noktalar.extend([a1, b1])

        def birlestir(x0, y0, x1, y1, d=0):
            """Joins two samples. Large jumps are bisected: a steep but continuous curve
            stays connected, a real discontinuity (asymptote) is left open."""
            p0, p1 = cx + x0 * olcek, cx + x1 * olcek
            q0, q1 = cy - y0 * olcek, cy - y1 * olcek
            if abs(q1 - q0) <= h or (q0 < alt and q1 < alt) or (q0 > ust and q1 > ust):
                ekle(p0, q0, p1, q1)
                return
            xm = (x0 + x1) / 2
            ym = gk(xm)
            if ym is None:
                return
            if d >= 6:
                if min(y0, y1) <= ym <= max(y0, y1):
                    ekle(p0, q0, p1, q1)
                return
            birlestir(x0, y0, xm, ym, d + 1)
            birlestir(xm, ym, x1, y1, d + 1)

        def kok_ekle(k):
            if k is not None and not any(abs(k - q) < 5.0 / olcek for q in kokler):
                kokler.append(k)

        for px in range(0, w + 3, 3):
            xm = (px - cx) / olcek
            ym = gk(xm)
            harita[px] = (xm, ym)
            if ym is None:
                bosalt()
                onceki = []
                continue

            if onceki:
                ox, oy = onceki[-1]
                if oy * ym <= 0 and not (oy == 0 and ym == 0):
                    kok_ekle(kok_bul(gf, ox, xm))
            if len(onceki) == 2:
                (x0, y0), (_, y1) = onceki
                if (y0 * y1 > 0 and y1 * ym > 0 and abs(y1) <= abs(y0) and abs(y1) <= abs(ym)
                        and abs(y1) * olcek < 20):
                    kok_ekle(dokunma_bul(gf, x0, xm))
            if onceki:
                birlestir(onceki[-1][0], onceki[-1][1], xm, ym)
            onceki = (onceki + [(xm, ym)])[-2:]
        bosalt()

        y0 = gf(0.0)
        if y0 is not None:
            py0 = cy - y0 * olcek
            if 0 <= cx <= w and 0 <= py0 <= h:
                self.tuval.create_oval(cx - 4, py0 - 4, cx + 4, py0 + 4, fill=renk, outline="white")
                self.etiketler.append((cx + 26, py0 - 8, f"(0,{fmt(y0)})", renk))
        for k in kokler:
            pkx = cx + k * olcek
            if 0 <= pkx <= w and 0 <= cy <= h:
                self.tuval.create_oval(pkx - 4, cy - 4, pkx + 4, cy + 4, fill=renk, outline="white")
                self.etiketler.append((pkx, cy - 12, f"({fmt(k)},0)", renk))
        return harita

    def etiketleri_ciz(self):
        """Draws root / intercept labels last, each on a white box so grid lines don't cut the text."""
        for x, y, metin, renk in self.etiketler:
            t = self.tuval.create_text(x, y, text=metin, fill=renk, font=("Arial", 8, "bold"))
            kutu = self.tuval.bbox(t)
            if kutu:
                x0, y0, x1, y1 = kutu
                r = self.tuval.create_rectangle(x0 - 2, y0 - 1, x1 + 2, y1 + 1, fill="white", outline="")
                self.tuval.tag_lower(r, t)

    def kesisim_ciz(self, veriler, w, h, cx, cy):
        olcek = self.olcek
        bulunan = []
        for a in range(len(veriler)):
            for b in range(a + 1, len(veriler)):
                g1, _, h1 = veriler[a]
                g2, _, h2 = veriler[b]
                odiff, ox_val = None, None
                for px, (xm, y1) in h1.items():
                    y2 = h2[px][1]
                    if y1 is None or y2 is None:
                        odiff = None
                        continue
                    diff = y1 - y2
                    if odiff is not None and odiff * diff <= 0 and not (odiff == 0 and diff == 0):
                        kxm = kok_bul(lambda t: fark(g1, g2, t), ox_val, xm)
                        kym = hesapla(g1, kxm) if kxm is not None else None
                        if kym is not None and not any(
                                math.hypot(kxm - ik, kym - iy) < 8.0 / olcek for ik, iy in bulunan):
                            bulunan.append((kxm, kym))
                            pkx, pky = cx + kxm * olcek, cy - kym * olcek
                            if 0 <= pkx <= w and 0 <= pky <= h:
                                self.tuval.create_oval(pkx - 5, pky - 5, pkx + 5, pky + 5,
                                                       fill="#111827", outline="#facc15", width=2)
                                self.tuval.create_rectangle(pkx - 36, pky + 8, pkx + 36, pky + 23,
                                                            fill="#fef08a", outline="#ca8a04")
                                self.tuval.create_text(pkx, pky + 15, text=f"({fmt(kxm)}, {fmt(kym)})",
                                                       fill="#111827", font=("Arial", 8, "bold"))
                    odiff, ox_val = diff, xm

    # ---------------- mouse / keyboard ----------------

    def dokunmatik_kur(self):
        """Two-finger pinch zoom + pan on Windows touch screens (WM_GESTURE).
        Any failure is ignored: mouse, wheel, keys and the +/- buttons keep working."""
        if sys.platform != "win32":
            return
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            WM_GESTURE, GID_ZOOM, GF_BEGIN, GF_END, GWLP_WNDPROC = 0x0119, 3, 1, 4, -4
            LRESULT = ctypes.c_ssize_t
            WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT,
                                         wintypes.WPARAM, wintypes.LPARAM)

            class POINTS(ctypes.Structure):
                _fields_ = [("x", ctypes.c_short), ("y", ctypes.c_short)]

            def gesture_yapisi(paket):
                class GESTUREINFO(ctypes.Structure):
                    _pack_ = paket
                    _fields_ = [("cbSize", wintypes.UINT), ("dwFlags", wintypes.DWORD),
                                ("dwID", wintypes.DWORD), ("hwndTarget", wintypes.HWND),
                                ("ptsLocation", POINTS), ("dwInstanceID", wintypes.DWORD),
                                ("dwSequenceID", wintypes.DWORD), ("ullArguments", ctypes.c_ulonglong),
                                ("cbExtraArgs", wintypes.UINT)]
                return GESTUREINFO

            yapilar = [gesture_yapisi(4), gesture_yapisi(8)]
            calisan = []

            if ctypes.sizeof(ctypes.c_void_p) == 8:
                set_long = user32.SetWindowLongPtrW
            else:
                set_long = user32.SetWindowLongW
            set_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
            set_long.restype = ctypes.c_void_p
            user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT,
                                               wintypes.WPARAM, wintypes.LPARAM]
            user32.CallWindowProcW.restype = LRESULT
            user32.GetGestureInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            user32.CloseGestureInfoHandle.argtypes = [ctypes.c_void_p]
            user32.ScreenToClient.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
            user32.SetGestureConfig.argtypes = [wintypes.HWND, wintypes.DWORD, wintypes.UINT,
                                                ctypes.c_void_p, wintypes.UINT]

            def zoom_isle(hwnd_, gi):
                self.son_hareket = time.monotonic()
                mesafe = gi.ullArguments & 0xFFFFFFFF
                pt = wintypes.POINT(gi.ptsLocation.x, gi.ptsLocation.y)
                user32.ScreenToClient(hwnd_, ctypes.byref(pt))
                if gi.dwFlags & GF_BEGIN:
                    self.sikistirma = (mesafe, pt.x, pt.y)
                elif self.sikistirma and mesafe > 0:
                    m0, x0, y0 = self.sikistirma
                    self.kx += pt.x - x0
                    self.ky += pt.y - y0
                    if m0 > 0:
                        self.yakinlastir(mesafe / m0, pt.x, pt.y)
                    self.cizim_planla()
                    self.sikistirma = (mesafe, pt.x, pt.y)
                if gi.dwFlags & GF_END:
                    self.sikistirma = None

            def isle(hwnd_, msg, wparam, lparam):
                if msg == WM_GESTURE:
                    try:
                        for Yapi in calisan + [y for y in yapilar if y not in calisan]:
                            gi = Yapi()
                            gi.cbSize = ctypes.sizeof(Yapi)
                            if user32.GetGestureInfo(lparam, ctypes.byref(gi)):
                                calisan[:] = [Yapi]
                                if gi.dwID == GID_ZOOM:
                                    zoom_isle(hwnd_, gi)
                                    user32.CloseGestureInfoHandle(lparam)
                                    return 0
                                break
                    except Exception:
                        pass
                return user32.CallWindowProcW(self._eski_proc, hwnd_, msg, wparam, lparam)

            hwnd = self.tuval.winfo_id()
            self._yeni_proc = WNDPROC(isle)
            eski = set_long(hwnd, GWLP_WNDPROC, ctypes.cast(self._yeni_proc, ctypes.c_void_p))
            if not eski:
                return
            self._eski_proc = eski

            def kaldir(e):
                if e.widget is self.tuval:
                    try:
                        set_long(hwnd, GWLP_WNDPROC, self._eski_proc)
                    except Exception:
                        pass

            self.tuval.bind("<Destroy>", kaldir, add="+")

            class GESTURECONFIG(ctypes.Structure):
                _fields_ = [("dwID", wintypes.DWORD), ("dwWant", wintypes.DWORD), ("dwBlock", wintypes.DWORD)]

            cfg = GESTURECONFIG(GID_ZOOM, 1, 0)
            user32.SetGestureConfig(hwnd, 0, 1, ctypes.byref(cfg), ctypes.sizeof(cfg))
        except Exception:
            pass

    def fare_hareket(self, e):
        w, h = self.tuval.winfo_width(), self.tuval.winfo_height()
        cx, cy = w / 2 + self.kx, h / 2 + self.ky
        xm = (e.x - cx) / self.olcek
        ym = (cy - e.y) / self.olcek
        self.koordinat_etiketi.config(text=f"X: {xm:.2f}   |   Y: {ym:.2f}")

    def yakinlastir(self, carpan, mx=None, my=None):
        yeni = min(max(self.olcek * carpan, 0.02), 800)
        c = yeni / self.olcek
        if c == 1:
            return
        w, h = self.tuval.winfo_width(), self.tuval.winfo_height()
        mx = w / 2 if mx is None else mx
        my = h / 2 if my is None else my
        self.kx = mx - w / 2 - (mx - (w / 2 + self.kx)) * c
        self.ky = my - h / 2 - (my - (h / 2 + self.ky)) * c
        self.olcek = yeni
        self.cizim_planla()

    def tekerlek(self, e):
        self.yakinlastir(1.25 if (e.num == 4 or e.delta > 0) else 0.8, e.x, e.y)

    def tikla(self, e):
        self.tuval.focus_set()
        self.fx, self.fy = e.x, e.y

    def surukle(self, e):
        if time.monotonic() - self.son_hareket < 0.35:
            # Ignore mouse events that Windows emulates during a pinch gesture.
            self.fx, self.fy = e.x, e.y
            return
        self.kx += e.x - self.fx
        self.ky += e.y - self.fy
        self.fx, self.fy = e.x, e.y
        self.fare_hareket(e)
        self.cizim_planla()

    def sifirla(self):
        self.olcek, self.kx, self.ky = 35.0, 0.0, 0.0
        self.cizim_planla()

    def r_tusu(self, e):
        try:
            odak = self.pencere.focus_get()
        except KeyError:
            odak = None
        if not isinstance(odak, tk.Entry):
            self.sifirla()

    def tus_zoom(self, carpan):
        try:
            odak = self.pencere.focus_get()
        except KeyError:
            odak = None
        if not isinstance(odak, tk.Entry):
            self.yakinlastir(carpan)


def main():
    pencere = tk.Tk()
    FonksiyonCizici(pencere)
    pencere.mainloop()


if __name__ == "__main__":
    main()
