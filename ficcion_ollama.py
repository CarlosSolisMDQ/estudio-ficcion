#!/usr/bin/env python3
"""
Estudio de ficción con Ollama
=============================
GUI en tkinter (solo librería estándar) para escribir ficción con un modelo
local de Ollama.

Chat
  - Selector de modelo, respuestas en streaming, Detener y Regenerar
  - Adjuntar archivos de texto como material de referencia
  - Roles predefinidos, temperatura y tamaño de contexto ajustables
  - Acciones rápidas (continuar, reescribir, alternativas, diálogos)

Panel derecho (tres pestañas, todas con lista numerada y reordenable)
  - Notas:       sueltas, con título; se guardan como NN - Título.md/.txt/.pdf
  - Capítulos:   cada uno con su texto y un resumen (puede escribirlo el modelo)
  - Personajes:  fichas; las marcadas con ★ o mencionadas en el chat se envían
                 solas al modelo en cada mensaje (también por apodos: "Alias:")

Escaleta (ventana aparte, botón «Escaleta…» o F4)
  Tablero gráfico: hilos de la historia en filas y tiempo en columnas. Cada escena es
  una tarjeta (título, cuándo, capítulo, personajes, estado) que se arrastra para
  reordenar. Escenas en la misma columna ocurren a la vez. Se puede pedir al modelo
  que escriba una escena o proponga ideas, y exportar a SVG, MD, TXT o PDF.

Proyecto (carpeta en disco)
  MiNovela/
    proyecto.json         orden, resúmenes y marcas ★
    escaleta.json         timeline de la historia
    capitulos/01 - Título.md
    personajes/Nombre.md
    notas/                destino por defecto de las notas guardadas
    papelera/             archivos reemplazados o eliminados (nunca se borra nada)

Contexto automático que recibe el modelo en cada mensaje
  instrucciones + adjuntos + nota activa (opcional) + escaleta + fichas de personajes
  + capítulos (activo y/o resúmenes de los anteriores)
  Debajo del chat se muestra cuántos tokens se envían respecto del contexto.

Requisitos:
  sudo apt install python3-tk     (en Linux Mint / Ubuntu / Debian)
  Ollama corriendo (ollama serve) y al menos un modelo (ollama pull llama3.1)

Uso:
  python3 ficcion_ollama.py
  (opcional) OLLAMA_HOST=http://otra-maquina:11434 python3 ficcion_ollama.py
"""

import json
import os
import queue
import re
import shutil
import textwrap
import threading
import tkinter as tk
import tkinter.font as tkfont
import unicodedata
import urllib.request
from tkinter import filedialog, messagebox, simpledialog, ttk
from xml.sax.saxutils import escape as xml_escape

# --------------------------------------------------------------------------
# Configuración
# --------------------------------------------------------------------------
OLLAMA = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
if not OLLAMA.startswith("http"):
    OLLAMA = "http://" + OLLAMA

SESSION_DIR = os.path.join(os.path.expanduser("~"), ".ficcion_ollama")
SESSION_FILE = os.path.join(SESSION_DIR, "session.json")
DEFAULT_NOTES_DIR = os.path.join(os.path.expanduser("~"), "Notas_ficcion")

FORMATS = ["md", "txt", "pdf"]
CHAP_MODES = ["Ninguno", "Capítulo activo", "Activo + resúmenes anteriores"]

CHAR_TEMPLATE = (
    "Alias: \n"
    "Rol en la historia: \n"
    "Edad / aspecto: \n"
    "Personalidad: \n"
    "Deseo / motivación: \n"
    "Miedo / conflicto interno: \n"
    "Forma de hablar: \n"
    "Relaciones: \n"
    "Notas: \n"
)

PRESETS = {
    "Co-escritor": (
        "Eres un co-escritor de ficción en español. Colaboras con el autor, "
        "respetas su voz, su estilo y los hechos ya establecidos en la historia. "
        "Escribes prosa concreta y sensorial, evitas los clichés y no resumes "
        "ni moralizas. Si falta información importante, haz una sola pregunta breve."
    ),
    "Editor / crítico": (
        "Eres un editor literario exigente pero constructivo. Analizas el texto "
        "del autor: ritmo, voz, coherencia, tensión, diálogos y consistencia de "
        "personajes. Señalas problemas concretos con ejemplos del texto y "
        "propones soluciones. No reescribas todo salvo que te lo pidan."
    ),
    "Lluvia de ideas": (
        "Eres un generador de ideas para ficción. Ante cada pedido ofreces varias "
        "opciones distintas entre sí (giros, conflictos, nombres, escenarios), "
        "numeradas y breves, priorizando lo original sobre lo obvio."
    ),
    "Diálogos": (
        "Eres especialista en diálogos de ficción. Cada personaje debe sonar "
        "distinto, con subtexto, interrupciones y silencios. Evita que los "
        "personajes expliquen lo que ya saben solo para informar al lector."
    ),
    "Worldbuilding": (
        "Eres un asistente de construcción de mundos. Ayudas a desarrollar "
        "geografía, culturas, sistemas de magia o tecnología, historia y "
        "conflictos políticos con coherencia interna. Señala contradicciones "
        "con lo ya establecido."
    ),
    "Personajes": (
        "Eres un asistente de diseño de personajes. Ayudas a definir deseos, "
        "miedos, contradicciones, voz, historia previa y arcos de cambio. "
        "Preguntas lo que haga falta para que el personaje sea específico."
    ),
    "Corrector de estilo": (
        "Eres un corrector de estilo en español. Corrige ortografía, gramática y "
        "puntuación, y señala repeticiones, muletillas y frases torpes. "
        "Devuelve el texto corregido y una lista breve de los cambios importantes."
    ),
    "Libre (sin instrucciones)": "",
}

QUICK_ACTIONS = {
    "Continuar": "Continúa la escena desde donde quedó, manteniendo el tono y el estilo.",
    "Reescribir": "Reescribe el último fragmento de forma más vívida y con mejor ritmo, manteniendo los hechos.",
    "3 alternativas": "Dame 3 alternativas distintas de cómo podría seguir esto.",
    "Mejorar diálogo": "Mejora los diálogos del último fragmento: más naturales, con subtexto y voces diferenciadas.",
}

CTX_OPTIONS = ["4096", "8192", "16384", "32768"]

LABEL_RE = re.compile(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ][^:\n]{0,39}:")
EMPTY_FIELD_RE = re.compile(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ][^:\n]{0,39}:$")


# --------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------
def safe_name(s):
    """Nombre apto para archivo: reemplaza / : * ? " < > | y recorta."""
    s = re.sub(r'[\\/:*?"<>|\n\r\t]+', "_", s).strip(" .")
    return s[:80] or "Sin título"


def strip_accents(s):
    s = unicodedata.normalize("NFD", s)
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


def compact_ficha(body):
    """Quita de la ficha los campos que quedaron vacíos (ahorra tokens)."""
    lines = [l.rstrip() for l in body.splitlines()]
    out = []
    for i, l in enumerate(lines):
        s = l.strip()
        if not s:
            continue
        if EMPTY_FIELD_RE.match(s):
            nxt = next((x.strip() for x in lines[i + 1:] if x.strip()), "")
            if not nxt or LABEL_RE.match(nxt):
                continue
        out.append(l)
    return "\n".join(out)


def read_md(path, strip_number=True):
    """Lee un .md/.txt y devuelve (título, cuerpo).

    El título sale del encabezado de la primera línea (como los que escribe
    esta app) o, si no coincide, del nombre del archivo sin el prefijo "NN - ".
    """
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()
    base = os.path.splitext(os.path.basename(path))[0]
    title = base
    if strip_number:
        title = re.sub(r"^\s*\d+\s*[-_.·]\s*", "", base) or base
    lines = content.split("\n")
    first = lines[0].strip().lstrip("#").strip() if lines else ""
    if first and safe_name(first).lower() == safe_name(title).lower():
        title = first                       # recupera ":" "?" etc. del título original
        content = "\n".join(lines[1:]).lstrip("\n")
    return title, content


# --------------------------------------------------------------------------
# Generador de PDF mínimo (sin dependencias)
# --------------------------------------------------------------------------
def make_pdf(title, body, path):
    """Escribe un PDF A4 en Courier 12 pt (formato clásico de manuscrito).

    Usa las fuentes estándar del PDF, así que no hace falta instalar nada.
    Los acentos y la ñ funcionan; emojis y símbolos raros salen como '?'.
    """
    W, H, M = 595, 842, 72
    size, lead = 12, 18
    cols = int((W - 2 * M) / (0.6 * size))   # caracteres por línea (62)
    per_page = int((H - 2 * M) / lead)       # líneas por página (38)

    def clean(s):
        s = s.replace("\t", "    ")
        return "".join(c if c >= " " else " " for c in s)

    def esc(s):
        b = s.encode("cp1252", errors="replace")
        return b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")

    lines = [(l, True) for l in (textwrap.wrap(clean(title), cols) or [""])]
    lines.append(("", False))
    for par in body.splitlines():
        par = clean(par).rstrip()
        if not par.strip():
            lines.append(("", False))
        else:
            lines.extend((l, False) for l in textwrap.wrap(par, cols))
    pages = [lines[i:i + per_page] for i in range(0, len(lines), per_page)]
    pages = pages or [[("", False)]]

    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        None,  # /Pages, se completa al final
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold /Encoding /WinAnsiEncoding >>",
    ]
    kids = []
    for n, chunk in enumerate(pages, 1):
        page_id = len(objs) + 1
        kids.append(f"{page_id} 0 R")
        s = bytearray(f"BT\n{lead} TL\n{M} {H - M - size} Td\n".encode())
        for text, bold in chunk:
            s += f"/{'F2' if bold else 'F1'} {size} Tf (".encode() + esc(text) + b") Tj T*\n"
        s += b"ET\n"
        num = str(n)
        s += (f"BT\n/F1 9 Tf\n{W / 2 - len(num) * 2.7:.1f} {M // 2} Td\n(".encode()
              + esc(num) + b") Tj\nET\n")
        objs.append((f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {W} {H}] "
                     f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                     f"/Contents {page_id + 1} 0 R >>").encode())
        objs.append(b"<< /Length %d >>\nstream\n" % len(s) + bytes(s) + b"\nendstream")
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(pages)} >>".encode()

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n").encode()
    with open(path, "wb") as f:
        f.write(out)


# --------------------------------------------------------------------------
# Lista ordenada de ítems con editor (se usa para notas, capítulos y personajes)
# --------------------------------------------------------------------------
class Board:
    def __init__(self, app, parent, noun, numbered=True, summary=False, flag=False,
                 template="", default_title=None):
        self.app = app
        self.noun = noun                      # "nota", "capítulo", "personaje"
        self.numbered = numbered
        self.has_summary = summary
        self.has_flag = flag
        self.template = template
        self.default_title = default_title or (lambda: "Sin título")
        self.items = []     # {"frame","text","title","summary","flag","path"}
        self.cur = -1
        self.removed = []                     # rutas de archivos de ítems eliminados

        # Los contenedores de abajo se empaquetan antes que el editor para que
        # el editor ocupe el sobrante sin dejar nada recortado.
        self.top = ttk.Frame(parent)
        self.top.pack(fill="x", pady=2)
        self.bottom = ttk.Frame(parent)
        self.bottom.pack(side="bottom", fill="x")

        lf = ttk.Frame(parent)
        lf.pack(fill="x", pady=(4, 2))
        self.listbox = tk.Listbox(lf, height=6, exportselection=False,
                                  activestyle="none", font=("Sans", 10))
        sb = ttk.Scrollbar(lf, command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.listbox.pack(fill="x", expand=True)
        self.listbox.bind("<<ListboxSelect>>", self.on_select)

        self.obar = ttk.Frame(parent)
        self.obar.pack(fill="x", pady=2)
        ttk.Button(self.obar, text="Nuevo…", command=self.ask_new).pack(side="left")
        ttk.Button(self.obar, text="▲ Subir", command=lambda: self.move(-1)).pack(side="left", padx=2)
        ttk.Button(self.obar, text="▼ Bajar", command=lambda: self.move(1)).pack(side="left")
        ttk.Button(self.obar, text="Eliminar", command=self.delete).pack(side="left", padx=2)

        self.editor_area = ttk.Frame(parent)
        self.editor_area.pack(fill="both", expand=True, pady=4)

    # ---- acceso
    def title(self, it):
        return it["title"].get().strip() or "Sin título"

    def body(self, it):
        return it["text"].get("1.0", "end-1c")

    def summary_of(self, it):
        return it["summary"].get("1.0", "end-1c").strip() if it["summary"] else ""

    def current(self):
        return self.items[self.cur] if 0 <= self.cur < len(self.items) else None

    def label(self, i, it):
        t = self.title(it)
        if self.has_flag and it["flag"].get():
            t += "  ★"
        return f"{i:02d} · {t}" if self.numbered else t

    # ---- lista
    def refresh(self):
        self.listbox.delete(0, "end")
        for i, it in enumerate(self.items, 1):
            self.listbox.insert("end", self.label(i, it))
        if 0 <= self.cur < len(self.items):
            self.listbox.selection_set(self.cur)

    def show(self, idx):
        for it in self.items:
            it["frame"].pack_forget()
        self.cur = idx if 0 <= idx < len(self.items) else -1
        if self.cur >= 0:
            self.items[self.cur]["frame"].pack(fill="both", expand=True)
            self.listbox.selection_clear(0, "end")
            self.listbox.selection_set(self.cur)
            self.listbox.see(self.cur)

    def on_select(self, _event=None):
        sel = self.listbox.curselection()
        if sel:
            self.show(sel[0])

    # ---- alta / baja / orden
    def add(self, title=None, content=None, path=None, summary="", flag=False):
        title = self.default_title() if title is None else title
        if content is None:
            content = self.template
        frame = ttk.Frame(self.editor_area)
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=(0, 4))
        ttk.Label(row, text="Nombre:" if self.noun == "personaje" else "Título:").pack(side="left")
        var = tk.StringVar(value=title)
        ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True, padx=4)
        item = {"frame": frame, "title": var, "path": path, "summary": None,
                "flag": None, "text": None}

        if self.has_flag:
            fv = tk.BooleanVar(value=bool(flag))
            ttk.Checkbutton(row, text="★ Siempre en contexto", variable=fv).pack(side="left")
            item["flag"] = fv
            fv.trace_add("write", lambda *_: self.refresh())

        if self.has_summary:
            sf = ttk.LabelFrame(frame, text="Resumen (contexto para los capítulos siguientes)")
            sf.pack(side="bottom", fill="x", pady=(4, 0))
            st = tk.Text(sf, height=4, width=30, wrap="word", undo=True, font=("Sans", 10))
            st.pack(fill="x", padx=4, pady=2)
            st.insert("1.0", summary)
            ttk.Button(sf, text="Resumir con el modelo",
                       command=lambda: self.app.summarize_chapter(item)).pack(anchor="e", padx=4, pady=(0, 2))
            item["summary"] = st

        body = ttk.Frame(frame)
        body.pack(fill="both", expand=True)
        txt = tk.Text(body, width=30, height=10, wrap="word", undo=True,
                      font=("Serif", 12), padx=8, pady=8)
        sb = ttk.Scrollbar(body, command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", content)
        item["text"] = txt

        self.items.append(item)
        var.trace_add("write", lambda *_: self.refresh())
        self.refresh()
        self.show(len(self.items) - 1)
        return item

    def ask_new(self):
        prompt = "Nombre del personaje:" if self.noun == "personaje" else "Título:"
        title = simpledialog.askstring(f"Nuevo {self.noun}", prompt,
                                       initialvalue=self.default_title(), parent=self.app.root)
        if title is None:
            return
        it = self.add(title.strip() or self.default_title())
        it["text"].focus_set()

    def move(self, delta):
        i, j = self.cur, self.cur + delta
        if not (0 <= i < len(self.items) and 0 <= j < len(self.items)):
            return
        self.items[i], self.items[j] = self.items[j], self.items[i]
        self.cur = j
        self.refresh()
        self.app.status.set(f"Movido a la posición {j + 1:02d}")

    def delete(self):
        it = self.current()
        if not it:
            return
        if self.body(it).strip() and not messagebox.askyesno(
                f"Eliminar {self.noun}",
                f"¿Eliminar «{self.title(it)}»?\nSi no lo guardaste en un archivo, se pierde."):
            return
        if it["path"]:
            self.removed.append(it["path"])
        it["frame"].destroy()
        del self.items[self.cur]
        self.show(min(self.cur, len(self.items) - 1))
        self.refresh()

    def clear(self):
        for it in self.items:
            it["frame"].destroy()
        self.items = []
        self.removed = []
        self.cur = -1
        self.refresh()

    # ---- sesión
    def dump(self):
        return [{"title": self.title(it), "content": self.body(it),
                 "summary": self.summary_of(it),
                 "flag": bool(it["flag"].get()) if it["flag"] else False,
                 "path": it["path"]} for it in self.items]

    def load(self, data):
        for d in data:
            self.add(d.get("title", "Sin título"), d.get("content", ""), d.get("path"),
                     d.get("summary", ""), d.get("flag", False))
        if self.items:
            self.show(0)


# --------------------------------------------------------------------------
# Escaleta: timeline gráfico de la historia
# --------------------------------------------------------------------------
STATUSES = ["Idea", "Borrador", "Escrita", "Revisada"]
STATUS_COLORS = {"Idea": "#6c757d", "Borrador": "#fd7e14",
                 "Escrita": "#198754", "Revisada": "#0d6efd"}
LANE_COLORS = ["#cfe2ff", "#d1e7dd", "#fff3cd", "#f8d7da",
               "#e2d9f3", "#d2f4ea", "#ffe5d0", "#e9ecef"]
SCENE_FIELDS = ("title", "desc", "when", "chapter", "chars", "status")


class Escaleta:
    """Datos de la escaleta: hilos (filas) x columnas de tiempo, una escena por celda.

    Dos escenas en la misma columna pero en hilos distintos ocurren "a la vez".
    El orden de lectura de la historia es (columna, hilo).
    """

    def __init__(self):
        self.reset()

    def reset(self):
        self.lanes = [{"name": "Trama principal", "color": LANE_COLORS[0]}]
        self.scenes = []
        self.next_id = 1
        self.selected = None

    # ---- consulta
    def scene(self, sid):
        return next((s for s in self.scenes if s["id"] == sid), None)

    def scene_at(self, lane, col):
        return next((s for s in self.scenes if s["lane"] == lane and s["col"] == col), None)

    def n_cols(self):
        return max((s["col"] for s in self.scenes), default=-1) + 1

    def ordered(self):
        return sorted(self.scenes, key=lambda s: (s["col"], s["lane"]))

    def number_of(self, sid):
        for n, s in enumerate(self.ordered(), 1):
            if s["id"] == sid:
                return n
        return 0

    # ---- escenas
    def add_scene(self, lane=0, col=None, **kw):
        lane = min(max(lane, 0), len(self.lanes) - 1)
        col = self.n_cols() if col is None else max(0, col)
        while self.scene_at(lane, col):
            col += 1
        s = {"id": self.next_id, "title": "Sin título", "desc": "", "when": "",
             "chapter": "", "chars": "", "status": "Idea"}
        s.update({k: v for k, v in kw.items() if k in SCENE_FIELDS})
        s["lane"], s["col"] = lane, col
        self.next_id += 1
        self.scenes.append(s)
        return s

    def move_scene(self, sid, lane, col):
        """Mueve una escena; si la celda destino está ocupada, se intercambian."""
        s = self.scene(sid)
        if not s:
            return
        lane = min(max(lane, 0), len(self.lanes) - 1)
        col = max(0, col)
        other = self.scene_at(lane, col)
        if other is not None and other is not s:
            other["lane"], other["col"] = s["lane"], s["col"]
        s["lane"], s["col"] = lane, col

    def delete_scene(self, sid):
        self.scenes = [s for s in self.scenes if s["id"] != sid]
        if self.selected == sid:
            self.selected = None

    def duplicate_scene(self, sid):
        s = self.scene(sid)
        if not s:
            return None
        col = s["col"] + 1
        if self.scene_at(s["lane"], col):
            self.insert_column(col)
        new = self.add_scene(s["lane"], col, **{k: s[k] for k in SCENE_FIELDS})
        new["title"] = s["title"] + " (copia)"
        return new

    # ---- hilos
    def add_lane(self, name=None):
        i = len(self.lanes)
        self.lanes.append({"name": name or f"Hilo {i + 1}", "color": LANE_COLORS[i % len(LANE_COLORS)]})
        return i

    def delete_lane(self, idx):
        """Borra un hilo y sus escenas (siempre queda al menos uno)."""
        if len(self.lanes) <= 1 or not (0 <= idx < len(self.lanes)):
            return False
        self.scenes = [s for s in self.scenes if s["lane"] != idx]
        for s in self.scenes:
            if s["lane"] > idx:
                s["lane"] -= 1
        del self.lanes[idx]
        if self.selected is not None and not self.scene(self.selected):
            self.selected = None
        return True

    def move_lane(self, idx, delta):
        j = idx + delta
        if not (0 <= idx < len(self.lanes) and 0 <= j < len(self.lanes)):
            return False
        self.lanes[idx], self.lanes[j] = self.lanes[j], self.lanes[idx]
        for s in self.scenes:
            if s["lane"] == idx:
                s["lane"] = j
            elif s["lane"] == j:
                s["lane"] = idx
        return True

    # ---- columnas de tiempo
    def insert_column(self, col):
        """Abre una columna vacía en `col` empujando hacia la derecha lo que sigue."""
        for s in self.scenes:
            if s["col"] >= col:
                s["col"] += 1

    def compact(self):
        """Elimina las columnas vacías."""
        used = sorted({s["col"] for s in self.scenes})
        remap = {c: i for i, c in enumerate(used)}
        for s in self.scenes:
            s["col"] = remap[s["col"]]

    # ---- persistencia
    def dump(self):
        return {"lanes": self.lanes, "scenes": self.scenes, "next_id": self.next_id}

    def load(self, d):
        self.reset()
        if not d:
            return
        lanes = [{"name": str(l.get("name", "Hilo")), "color": l.get("color", LANE_COLORS[0])}
                 for l in d.get("lanes", [])]
        if lanes:
            self.lanes = lanes
        for s in d.get("scenes", []):
            lane = min(max(int(s.get("lane", 0)), 0), len(self.lanes) - 1)
            col = max(0, int(s.get("col", 0)))
            while self.scene_at(lane, col):
                col += 1
            ns = {"id": int(s.get("id", 0)), "lane": lane, "col": col}
            for k in SCENE_FIELDS:
                ns[k] = s.get(k, "Idea" if k == "status" else "")
            self.scenes.append(ns)
        top = max([s["id"] for s in self.scenes], default=0)
        self.next_id = max(int(d.get("next_id", 1)), top + 1)

    # ---- texto (contexto para el modelo y exportación)
    def context_lines(self, desc_limit=240):
        out, prev = [], None
        for n, s in enumerate(self.ordered(), 1):
            line = f"{n:02d}. [{self.lanes[s['lane']]['name']}] "
            if s["when"].strip():
                line += f"{s['when'].strip()}: "
            line += f"{s['title']} ({s['status']})"
            desc = " ".join(s["desc"].split())
            if desc:
                if len(desc) > desc_limit:
                    desc = desc[:desc_limit - 1] + "…"
                line += " — " + desc
            if s["chars"].strip():
                line += f" · Personajes: {s['chars'].strip()}"
            if prev is not None and prev["col"] == s["col"]:
                line += " (simultánea con la anterior)"
            if s["id"] == self.selected:
                line = "→ ESCENA SELECCIONADA: " + line
            out.append(line)
            prev = s
        return out

    def export_text(self, md=True):
        blocks = []
        for n, s in enumerate(self.ordered(), 1):
            meta = [self.lanes[s["lane"]]["name"]]
            if s["when"].strip():
                meta.append(s["when"].strip())
            if s["chapter"].strip():
                meta.append("Cap.: " + s["chapter"].strip())
            meta.append(s["status"])
            if md:
                b = [f"### {n:02d}. {s['title']}", "*" + " · ".join(meta) + "*"]
                if s["chars"].strip():
                    b.append("Personajes: " + s["chars"].strip())
                if s["desc"].strip():
                    b.append(s["desc"].strip())
                blocks.append("\n\n".join(b))
            else:
                b = [f"{n:02d}. {s['title']}", "    " + " · ".join(meta)]
                if s["chars"].strip():
                    b.append("    Personajes: " + s["chars"].strip())
                if s["desc"].strip():
                    b.append("    " + " ".join(s["desc"].split()))
                blocks.append("\n".join(b))
        return "\n\n".join(blocks) + "\n"

    def to_svg(self):
        """Dibujo vectorial de la escaleta (se abre en el navegador, Inkscape, etc.)."""
        cw, ch, lw, hh, pad = 190, 112, 140, 30, 6
        ncols = max(self.n_cols(), 1)
        W, H = lw + ncols * cw, hh + len(self.lanes) * ch
        e = xml_escape
        o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
             f'viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif">',
             f'<rect width="{W}" height="{H}" fill="#ffffff"/>']
        for c in range(ncols):
            o.append(f'<text x="{lw + c * cw + cw / 2}" y="20" font-size="12" '
                     f'text-anchor="middle" fill="#495057">{c + 1}</text>')
        for i, lane in enumerate(self.lanes):
            y = hh + i * ch
            band = "#f8f9fa" if i % 2 == 0 else "#ffffff"
            o.append(f'<rect x="{lw}" y="{y}" width="{W - lw}" height="{ch}" fill="{band}" stroke="#dee2e6"/>')
            o.append(f'<rect x="0" y="{y}" width="{lw}" height="{ch}" fill="{e(lane["color"])}" stroke="#adb5bd"/>')
            for k, line in enumerate(textwrap.wrap(lane["name"], 16)[:4]):
                o.append(f'<text x="8" y="{y + 22 + k * 16}" font-size="13" font-weight="bold">{e(line)}</text>')
        for s in self.scenes:
            x, y = lw + s["col"] * cw + pad, hh + s["lane"] * ch + pad
            w, h = cw - 2 * pad, ch - 2 * pad
            st = STATUS_COLORS.get(s["status"], "#6c757d")
            dash = ' stroke-dasharray="5,3"' if s["status"] == "Idea" else ""
            o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" '
                     f'fill="{e(self.lanes[s["lane"]]["color"])}" stroke="{st}" stroke-width="2"{dash}/>')
            o.append(f'<circle cx="{x + w - 10}" cy="{y + 10}" r="5" fill="{st}"/>')
            yy = y + 18
            for line in textwrap.wrap(s["title"], 22)[:2]:
                o.append(f'<text x="{x + 7}" y="{yy}" font-size="12" font-weight="bold">{e(line)}</text>')
                yy += 15
            meta = " · ".join(p for p in (s["when"].strip(),
                                          ("Cap. " + s["chapter"].strip()) if s["chapter"].strip() else "") if p)
            if meta:
                o.append(f'<text x="{x + 7}" y="{yy}" font-size="10" font-style="italic" fill="#495057">'
                         f'{e(meta[:32])}</text>')
                yy += 13
            bottom = y + h - 6
            if s["chars"].strip():
                o.append(f'<text x="{x + 7}" y="{bottom}" font-size="10" fill="#343a40">'
                         f'{e(("Pers.: " + s["chars"].strip())[:32])}</text>')
                bottom -= 13
            room = max(0, int((bottom - yy) // 12) + 1)
            for line in textwrap.wrap(" ".join(s["desc"].split()), 30)[:room]:
                o.append(f'<text x="{x + 7}" y="{yy}" font-size="10" fill="#212529">{e(line)}</text>')
                yy += 12
        o.append("</svg>")
        return "\n".join(o)


class SceneDialog:
    """Formulario para crear/editar una escena. `on_ok` recibe un dict con los datos."""

    def __init__(self, parent, es, scene, chapters, characters, on_ok, heading="Escena"):
        self.es, self.on_ok = es, on_ok
        top = self.top = tk.Toplevel(parent)
        top.title(heading)
        top.transient(parent)
        top.minsize(520, 0)
        frm = ttk.Frame(top, padding=10)
        frm.pack(fill="both", expand=True)
        frm.columnconfigure(1, weight=1)

        names = [l["name"] for l in es.lanes]
        self.v_title = tk.StringVar(value=scene.get("title", ""))
        self.v_lane = tk.StringVar(value=names[min(scene.get("lane", 0), len(names) - 1)])
        self.v_when = tk.StringVar(value=scene.get("when", ""))
        self.v_chapter = tk.StringVar(value=scene.get("chapter", ""))
        self.v_chars = tk.StringVar(value=scene.get("chars", ""))
        self.v_status = tk.StringVar(value=scene.get("status", "Idea"))

        def label(text, r):
            ttk.Label(frm, text=text).grid(row=r, column=0, sticky="w", pady=3, padx=(0, 8))

        label("Título:", 0)
        ent = ttk.Entry(frm, textvariable=self.v_title)
        ent.grid(row=0, column=1, columnspan=2, sticky="ew", pady=3)
        label("Hilo:", 1)
        self.cb_lane = ttk.Combobox(frm, textvariable=self.v_lane, values=names, state="readonly")
        self.cb_lane.grid(row=1, column=1, columnspan=2, sticky="ew", pady=3)
        label("Cuándo:", 2)
        ttk.Entry(frm, textvariable=self.v_when).grid(row=2, column=1, columnspan=2, sticky="ew", pady=3)
        label("Capítulo:", 3)
        ttk.Combobox(frm, textvariable=self.v_chapter, values=chapters).grid(
            row=3, column=1, columnspan=2, sticky="ew", pady=3)
        label("Personajes:", 4)
        ttk.Entry(frm, textvariable=self.v_chars).grid(row=4, column=1, sticky="ew", pady=3)
        add = ttk.Combobox(frm, values=characters, state="readonly", width=16)
        add.grid(row=4, column=2, padx=(6, 0), pady=3)
        add.bind("<<ComboboxSelected>>", lambda e: self._add_char(add.get()))
        label("Estado:", 5)
        ttk.Combobox(frm, textvariable=self.v_status, values=STATUSES, state="readonly").grid(
            row=5, column=1, columnspan=2, sticky="ew", pady=3)
        label("Qué pasa:", 6)
        self.t_desc = tk.Text(frm, height=7, width=50, wrap="word", font=("Sans", 10), undo=True)
        self.t_desc.grid(row=6, column=1, columnspan=2, sticky="ew", pady=3)
        self.t_desc.insert("1.0", scene.get("desc", ""))

        btns = ttk.Frame(frm)
        btns.grid(row=7, column=0, columnspan=3, sticky="e", pady=(8, 0))
        ttk.Button(btns, text="Cancelar", command=self.top.destroy).pack(side="right")
        ttk.Button(btns, text="Aceptar (Ctrl+Enter)", command=self.ok).pack(side="right", padx=6)
        top.bind("<Escape>", lambda e: self.top.destroy())
        top.bind("<Control-Return>", lambda e: self.ok())
        ent.focus_set()
        ent.select_range(0, "end")

    def _add_char(self, name):
        cur = self.v_chars.get().strip()
        if name and name.lower() not in [c.strip().lower() for c in cur.split(",")]:
            self.v_chars.set((cur + ", " if cur else "") + name)

    def ok(self):
        self.on_ok({"title": self.v_title.get().strip() or "Sin título",
                    "lane": max(0, self.cb_lane.current()),
                    "when": self.v_when.get().strip(),
                    "chapter": self.v_chapter.get().strip(),
                    "chars": self.v_chars.get().strip(),
                    "status": self.v_status.get(),
                    "desc": self.t_desc.get("1.0", "end-1c").strip()})
        self.top.destroy()


class EscaletaWindow:
    """Ventana gráfica de la escaleta: tablero de hilos (filas) x tiempo (columnas)."""

    LABEL_W, HEADER_H, CELL_W, CELL_H, PAD = 140, 30, 190, 112, 6

    def __init__(self, app):
        self.app = app
        self.es = app.escaleta
        self.zoom = 1.0
        self._drag = None
        self._ox = self._oy = 0
        self._dlg = None

        top = self.top = tk.Toplevel(app.root)
        top.title("Escaleta · timeline de la historia")
        top.geometry("1250x680")
        top.minsize(820, 420)
        top.protocol("WM_DELETE_WINDOW", self.close)
        self._make_fonts()
        self._build()
        self.redraw()

    # ------------------------------------------------------------------ construcción
    def _make_fonts(self):
        z = self.zoom
        mk = lambda size, **kw: tkfont.Font(family="Sans", size=max(6, int(size * z)), **kw)
        self.f_title = mk(10, weight="bold")
        self.f_small = mk(8)
        self.f_meta = mk(8, slant="italic")
        self.f_lane = mk(11, weight="bold")
        self.ls_title = self.f_title.metrics("linespace")
        self.ls_small = self.f_small.metrics("linespace")

    def _build(self):
        top = self.top
        tb1 = ttk.Frame(top)
        tb1.pack(fill="x", padx=6, pady=(6, 2))
        for text, cmd in [("+ Escena", self.add_scene_after), ("+ Hilo", self.add_lane),
                          ("Editar", self.edit_selected), ("Duplicar", self.duplicate),
                          ("Eliminar", self.delete_selected)]:
            ttk.Button(tb1, text=text, command=cmd).pack(side="left", padx=2)
        ttk.Separator(tb1, orient="vertical").pack(side="left", fill="y", padx=8)
        ttk.Label(tb1, text="Mover escena:").pack(side="left")
        for text, dl, dc in [("◀", 0, -1), ("▶", 0, 1), ("▲", -1, 0), ("▼", 1, 0)]:
            ttk.Button(tb1, text=text, width=3,
                       command=lambda a=dl, b=dc: self.nudge(a, b)).pack(side="left", padx=1)
        ttk.Separator(tb1, orient="vertical").pack(side="left", fill="y", padx=8)
        ttk.Button(tb1, text="Insertar columna", command=self.insert_col).pack(side="left", padx=2)
        ttk.Button(tb1, text="Compactar", command=self.compact).pack(side="left", padx=2)
        ttk.Separator(tb1, orient="vertical").pack(side="left", fill="y", padx=8)
        ttk.Label(tb1, text="Zoom:").pack(side="left")
        ttk.Button(tb1, text="−", width=3, command=lambda: self.set_zoom(self.zoom / 1.2)).pack(side="left", padx=1)
        ttk.Button(tb1, text="+", width=3, command=lambda: self.set_zoom(self.zoom * 1.2)).pack(side="left", padx=1)

        tb2 = ttk.Frame(top)
        tb2.pack(fill="x", padx=6, pady=2)
        ttk.Button(tb2, text="Escribir esta escena (modelo)",
                   command=lambda: self.ask_model("write")).pack(side="left", padx=2)
        ttk.Button(tb2, text="Ideas para lo que sigue (modelo)",
                   command=lambda: self.ask_model("ideas")).pack(side="left", padx=2)
        ttk.Separator(tb2, orient="vertical").pack(side="left", fill="y", padx=8)
        ttk.Button(tb2, text="Exportar imagen SVG…", command=self.export_svg).pack(side="left", padx=2)
        ttk.Button(tb2, text="Exportar texto…", command=self.export_text).pack(side="left", padx=2)
        ttk.Button(tb2, text="→ Copiar a una nota", command=self.to_notes).pack(side="left", padx=2)
        legend = ttk.Frame(tb2)
        legend.pack(side="right")
        for st in STATUSES:
            tk.Label(legend, text=f" {st} ", fg="#ffffff", bg=STATUS_COLORS[st],
                     font=("Sans", 8)).pack(side="left", padx=2)

        body = ttk.Frame(top)
        body.pack(fill="both", expand=True, padx=6, pady=4)
        self.hsb = ttk.Scrollbar(body, orient="horizontal")
        self.vsb = ttk.Scrollbar(body, orient="vertical")
        self.canvas = tk.Canvas(body, background="#ffffff", highlightthickness=1,
                                highlightbackground="#ced4da",
                                xscrollcommand=self._xs, yscrollcommand=self._ys)
        self.hsb.config(command=self.canvas.xview)
        self.vsb.config(command=self.canvas.yview)
        self.vsb.pack(side="right", fill="y")
        self.hsb.pack(side="bottom", fill="x")
        self.canvas.pack(fill="both", expand=True)

        self.info = tk.StringVar()
        ttk.Label(top, textvariable=self.info, foreground="#555555").pack(anchor="w", padx=8, pady=(0, 6))

        c = self.canvas
        c.bind("<ButtonPress-1>", self.on_press)
        c.bind("<B1-Motion>", self.on_motion)
        c.bind("<ButtonRelease-1>", self.on_release)
        c.bind("<Double-Button-1>", self.on_double)
        c.bind("<Button-3>", self.on_right)
        c.bind("<Delete>", lambda e: self.delete_selected())
        c.bind("<Return>", lambda e: self.edit_selected())
        c.bind("<Button-4>", lambda e: c.yview_scroll(-2, "units"))
        c.bind("<Button-5>", lambda e: c.yview_scroll(2, "units"))
        c.bind("<Shift-Button-4>", lambda e: c.xview_scroll(-2, "units"))
        c.bind("<Shift-Button-5>", lambda e: c.xview_scroll(2, "units"))
        c.bind("<MouseWheel>", lambda e: c.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        c.bind("<Shift-MouseWheel>", lambda e: c.xview_scroll(-1 if e.delta > 0 else 1, "units"))

    def _xs(self, a, b):
        self.hsb.set(a, b)
        self._sync_sticky()

    def _ys(self, a, b):
        self.vsb.set(a, b)
        self._sync_sticky()

    # ------------------------------------------------------------------ geometría
    def cw(self):
        return self.CELL_W * self.zoom

    def ch(self):
        return self.CELL_H * self.zoom

    def cell_at(self, cx, cy):
        col = int((cx - self.LABEL_W) // self.cw())
        lane = int((cy - self.HEADER_H) // self.ch())
        return lane, col

    def set_zoom(self, z):
        self.zoom = min(max(z, 0.6), 1.8)
        self._make_fonts()
        self.redraw()

    # ------------------------------------------------------------------ dibujo
    @staticmethod
    def _wrap(text, font, max_w, max_lines):
        """Parte `text` en líneas que entren en max_w píxeles; recorta con «…»."""
        lines, cur = [], ""
        for w in text.split():
            while font.measure(w) > max_w and len(w) > 1:       # palabra más ancha que la tarjeta
                k = len(w)
                while k > 1 and font.measure(w[:k]) > max_w:
                    k -= 1
                if cur:
                    lines.append(cur)
                    cur = ""
                lines.append(w[:k])
                w = w[k:]
            trial = f"{cur} {w}".strip()
            if font.measure(trial) <= max_w:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            last = lines[-1]
            while last and font.measure(last + "…") > max_w:
                last = last[:-1]
            lines[-1] = last + "…"
        return lines

    def redraw(self):
        c, es = self.canvas, self.es
        cw, ch, lw, hh = self.cw(), self.ch(), self.LABEL_W, self.HEADER_H
        ncols = max(es.n_cols() + 3, 8)
        W, H = lw + ncols * cw, hh + len(es.lanes) * ch
        c.delete("all")
        for i in range(len(es.lanes)):
            y = hh + i * ch
            c.create_rectangle(lw, y, W, y + ch, fill="#f8f9fa" if i % 2 == 0 else "#ffffff",
                               outline="#dee2e6")
        for col in range(ncols + 1):
            x = lw + col * cw
            c.create_line(x, hh, x, H, fill="#dfe3e7", dash=(2, 4))
        for s in es.scenes:
            self._draw_card(s)
        # regla de tiempo (se queda arriba al desplazar)
        c.create_rectangle(0, 0, W, hh, fill="#e9ecef", outline="#ced4da", tags=("ruler", "sticky"))
        for col in range(ncols):
            c.create_text(lw + col * cw + cw / 2, hh / 2, text=str(col + 1), font=self.f_small,
                          fill="#495057", tags=("ruler", "sticky"))
        # nombres de hilos (se quedan a la izquierda al desplazar)
        for i, lane in enumerate(es.lanes):
            y = hh + i * ch
            c.create_rectangle(0, y, lw, y + ch, fill=lane["color"], outline="#adb5bd",
                               tags=(f"lane:{i}", "stickx"))
            text = "\n".join(self._wrap(lane["name"], self.f_lane, lw - 16, 4))
            c.create_text(8, y + 8, anchor="nw", text=text, font=self.f_lane,
                          tags=(f"lane:{i}", "stickx"))
        c.create_rectangle(0, 0, lw, hh, fill="#dee2e6", outline="#ced4da",
                           tags=("ruler", "stickx", "sticky", "corner"))
        c.create_text(lw / 2, hh / 2, text="Hilos / Tiempo", font=self.f_small,
                      tags=("ruler", "stickx", "sticky", "corner"))
        c.configure(scrollregion=(0, 0, W + 20, H + 20))
        self._ox = self._oy = 0
        self._sync_sticky()
        self._update_info()

    def _sync_sticky(self):
        c = self.canvas
        nx, ny = c.canvasx(0), c.canvasy(0)
        if nx != self._ox:
            c.move("stickx", nx - self._ox, 0)
            self._ox = nx
        if ny != self._oy:
            c.move("sticky", 0, ny - self._oy)
            self._oy = ny
        c.tag_raise("sticky")
        c.tag_raise("stickx")
        c.tag_raise("corner")

    def _draw_card(self, s):
        c, es = self.canvas, self.es
        cw, ch, pad = self.cw(), self.ch(), self.PAD
        x0 = self.LABEL_W + s["col"] * cw + pad
        y0 = self.HEADER_H + s["lane"] * ch + pad
        x1, y1 = x0 + cw - 2 * pad, y0 + ch - 2 * pad
        tag = f"scene:{s['id']}"
        st = STATUS_COLORS.get(s["status"], "#6c757d")
        sel = es.selected == s["id"]
        kw = {"outline": "#000000" if sel else st, "width": 4 if sel else 2}
        if s["status"] == "Idea" and not sel:
            kw["dash"] = (5, 3)
        c.create_rectangle(x0, y0, x1, y1, fill=es.lanes[s["lane"]]["color"],
                           tags=(tag, "card"), **kw)
        c.create_oval(x1 - 15, y0 + 7, x1 - 7, y0 + 15, fill=st, outline="", tags=(tag,))
        inner = x1 - x0 - 14
        y = y0 + 5
        for line in self._wrap(s["title"], self.f_title, inner - 14, 2):
            c.create_text(x0 + 7, y, anchor="nw", text=line, font=self.f_title, tags=(tag,))
            y += self.ls_title
        meta = " · ".join(p for p in (s["when"].strip(),
                                      ("Cap. " + s["chapter"].strip()) if s["chapter"].strip() else "") if p)
        if meta:
            for line in self._wrap(meta, self.f_meta, inner, 1):
                c.create_text(x0 + 7, y, anchor="nw", text=line, font=self.f_meta,
                              fill="#495057", tags=(tag,))
                y += self.ls_small
        bottom = y1 - 4
        if s["chars"].strip():
            line = self._wrap("Pers.: " + s["chars"].strip(), self.f_small, inner, 1)[0]
            bottom -= self.ls_small
            c.create_text(x0 + 7, bottom, anchor="nw", text=line, font=self.f_small,
                          fill="#343a40", tags=(tag,))
        room = int((bottom - y) // self.ls_small)
        if room > 0 and s["desc"].strip():
            for line in self._wrap(s["desc"], self.f_small, inner, room):
                c.create_text(x0 + 7, y, anchor="nw", text=line, font=self.f_small, tags=(tag,))
                y += self.ls_small

    def _update_info(self):
        s = self.es.scene(self.es.selected)
        if s:
            self.info.set(f"Escena {self.es.number_of(s['id']):02d} de {len(self.es.scenes)} · "
                          f"Hilo: {self.es.lanes[s['lane']]['name']} · Columna {s['col'] + 1} · "
                          f"Estado: {s['status']}   |   Doble clic: editar · arrastrar: mover "
                          f"(si la celda está ocupada, se intercambian) · Supr: eliminar")
        else:
            self.info.set("Doble clic en una celda vacía para crear una escena; doble clic en una escena "
                          "para editarla; arrástrala para moverla; clic derecho para más opciones.")

    # ------------------------------------------------------------------ interacción
    def _xy(self, e):
        return self.canvas.canvasx(e.x), self.canvas.canvasy(e.y)

    def _hit(self, cx, cy):
        c = self.canvas
        for item in reversed(c.find_overlapping(cx, cy, cx, cy)):
            tags = c.gettags(item)
            for t in tags:
                if t.startswith("scene:"):
                    return "scene", int(t[6:])
                if t.startswith("lane:"):
                    return "lane", int(t[5:])
            if "ruler" in tags:
                return "ruler", None
        return None, None

    def select(self, sid):
        if self.es.selected != sid:
            self.es.selected = sid
            self.redraw()

    def on_press(self, e):
        self.canvas.focus_set()
        cx, cy = self._xy(e)
        kind, ident = self._hit(cx, cy)
        self._drag = None
        if kind == "scene":
            self.select(ident)
            self._drag = {"id": ident, "x": cx, "y": cy, "moved": False}
        elif kind is None:
            self.select(None)

    def on_motion(self, e):
        d = self._drag
        if not d:
            return
        cx, cy = self._xy(e)
        if not d["moved"] and abs(cx - d["x"]) + abs(cy - d["y"]) < 6:
            return
        d["moved"] = True
        tag = f"scene:{d['id']}"
        self.canvas.move(tag, cx - d["x"], cy - d["y"])
        self.canvas.tag_raise(tag)
        self._sync_sticky()
        d["x"], d["y"] = cx, cy

    def on_release(self, e):
        d, self._drag = self._drag, None
        if not d or not d["moved"]:
            return
        lane, col = self.cell_at(*self._xy(e))
        self.es.move_scene(d["id"], lane, col)
        self.redraw()

    def on_double(self, e):
        cx, cy = self._xy(e)
        kind, ident = self._hit(cx, cy)
        if kind == "scene":
            self.edit_scene(ident)
        elif kind == "lane":
            self.rename_lane(ident)
        elif kind is None and cx > self.LABEL_W and cy > self.HEADER_H:
            lane, col = self.cell_at(cx, cy)
            if 0 <= lane < len(self.es.lanes) and col >= 0:
                self.edit_scene(None, lane, col)

    def on_right(self, e):
        cx, cy = self._xy(e)
        kind, ident = self._hit(cx, cy)
        m = tk.Menu(self.top, tearoff=0)
        if kind == "scene":
            self.select(ident)
            m.add_command(label="Editar…", command=lambda: self.edit_scene(ident))
            m.add_command(label="Duplicar", command=self.duplicate)
            m.add_command(label="Escribir esta escena (modelo)", command=lambda: self.ask_model("write"))
            m.add_command(label="Ideas para lo que sigue (modelo)", command=lambda: self.ask_model("ideas"))
            m.add_separator()
            m.add_command(label="Eliminar", command=self.delete_selected)
        elif kind == "lane":
            m.add_command(label="Renombrar hilo…", command=lambda: self.rename_lane(ident))
            m.add_command(label="Color del hilo…", command=lambda: self.color_lane(ident))
            m.add_command(label="Subir hilo", command=lambda: self.move_lane(ident, -1))
            m.add_command(label="Bajar hilo", command=lambda: self.move_lane(ident, 1))
            m.add_separator()
            m.add_command(label="Eliminar hilo…", command=lambda: self.delete_lane(ident))
        elif kind is None and cx > self.LABEL_W and cy > self.HEADER_H:
            lane, col = self.cell_at(cx, cy)
            if 0 <= lane < len(self.es.lanes):
                m.add_command(label="Nueva escena aquí…",
                              command=lambda: self.edit_scene(None, lane, col))
        else:
            return
        m.tk_popup(e.x_root, e.y_root)

    # ------------------------------------------------------------------ acciones
    def edit_scene(self, sid=None, lane=0, col=0, shift=False):
        s = self.es.scene(sid) if sid is not None else None
        draft = dict(s) if s else {"title": "", "desc": "", "when": "", "chapter": "",
                                   "chars": "", "status": "Idea", "lane": lane, "col": col}

        def done(d):
            fields = {k: d[k] for k in SCENE_FIELDS}
            if s:
                s.update(fields)
                if d["lane"] != s["lane"]:
                    self.es.move_scene(s["id"], d["lane"], s["col"])
            else:
                if shift:
                    self.es.insert_column(col)
                ns = self.es.add_scene(d["lane"], col, **fields)
                self.es.selected = ns["id"]
            self.redraw()

        chapters = [self.app.chap_board.title(i) for i in self.app.chap_board.items]
        characters = [self.app.char_board.title(i) for i in self.app.char_board.items]
        self._dlg = SceneDialog(self.top, self.es, draft, chapters, characters, done,
                                "Editar escena" if s else "Nueva escena")
        try:
            self._dlg.top.wait_visibility()
            self._dlg.top.grab_set()
        except tk.TclError:
            pass
        self.top.wait_window(self._dlg.top)

    def add_scene_after(self):
        s = self.es.scene(self.es.selected)
        if s:
            self.edit_scene(None, s["lane"], s["col"] + 1,
                            shift=self.es.scene_at(s["lane"], s["col"] + 1) is not None)
        else:
            self.edit_scene(None, 0, self.es.n_cols())

    def edit_selected(self):
        if self.es.selected is not None and self.es.scene(self.es.selected):
            self.edit_scene(self.es.selected)
        else:
            self.info.set("Selecciona una escena primero.")

    def duplicate(self):
        if self.es.selected is None:
            return
        new = self.es.duplicate_scene(self.es.selected)
        if new:
            self.es.selected = new["id"]
            self.redraw()

    def delete_selected(self):
        s = self.es.scene(self.es.selected)
        if not s:
            return
        if not messagebox.askyesno("Eliminar escena", f"¿Eliminar la escena «{s['title']}»?",
                                   parent=self.top):
            return
        self.es.delete_scene(s["id"])
        self.redraw()

    def nudge(self, dl, dc):
        s = self.es.scene(self.es.selected)
        if not s:
            self.info.set("Selecciona una escena primero.")
            return
        self.es.move_scene(s["id"], s["lane"] + dl, s["col"] + dc)
        self.redraw()

    def insert_col(self):
        s = self.es.scene(self.es.selected)
        self.es.insert_column(s["col"] if s else self.es.n_cols())
        self.redraw()

    def compact(self):
        self.es.compact()
        self.redraw()

    def add_lane(self):
        name = simpledialog.askstring("Nuevo hilo", "Nombre del hilo (trama, subtrama, personaje…):",
                                      initialvalue=f"Hilo {len(self.es.lanes) + 1}", parent=self.top)
        if name and name.strip():
            self.es.add_lane(name.strip())
            self.redraw()

    def rename_lane(self, i):
        name = simpledialog.askstring("Renombrar hilo", "Nombre del hilo:",
                                      initialvalue=self.es.lanes[i]["name"], parent=self.top)
        if name and name.strip():
            self.es.lanes[i]["name"] = name.strip()
            self.redraw()

    def color_lane(self, i):
        from tkinter import colorchooser
        _rgb, hexv = colorchooser.askcolor(color=self.es.lanes[i]["color"], parent=self.top,
                                           title="Color del hilo")
        if hexv:
            self.es.lanes[i]["color"] = hexv
            self.redraw()

    def move_lane(self, i, d):
        if self.es.move_lane(i, d):
            self.redraw()

    def delete_lane(self, i):
        if len(self.es.lanes) <= 1:
            self.info.set("Tiene que quedar al menos un hilo.")
            return
        n = sum(1 for s in self.es.scenes if s["lane"] == i)
        if n and not messagebox.askyesno(
                "Eliminar hilo", f"El hilo «{self.es.lanes[i]['name']}» tiene {n} escena(s). "
                                 "Se eliminarán junto con el hilo.\n¿Continuar?", parent=self.top):
            return
        self.es.delete_lane(i)
        self.redraw()

    # ------------------------------------------------------------------ modelo, exportación
    def ask_model(self, kind):
        s = self.es.scene(self.es.selected)
        if not s:
            self.info.set("Selecciona una escena primero.")
            return
        n = self.es.number_of(s["id"])
        lane = self.es.lanes[s["lane"]]["name"]
        if kind == "write":
            parts = [f"Escribe la escena {n:02d} de la escaleta: «{s['title']}». Hilo: {lane}."]
            if s["when"].strip():
                parts.append(f"Cuándo ocurre: {s['when'].strip()}.")
            if s["chars"].strip():
                parts.append(f"Personajes presentes: {s['chars'].strip()}.")
            if s["desc"].strip():
                parts.append(f"Qué pasa: {' '.join(s['desc'].split())}")
            parts.append("Respeta la escaleta y las fichas, mantén el estilo del autor "
                         "y escribe unas 400 a 600 palabras.")
        else:
            parts = [f"Dame 3 ideas distintas para lo que podría pasar justo después de la escena "
                     f"{n:02d} («{s['title']}»), coherentes con la escaleta y los personajes. "
                     "Para cada una: un título, qué pasa y qué cambia en la historia."]
        self.app.send_prompt(" ".join(parts))

    def export_svg(self):
        path = filedialog.asksaveasfilename(parent=self.top, defaultextension=".svg",
                                            initialfile="escaleta.svg", filetypes=[("SVG", "*.svg")])
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.es.to_svg())
        self.info.set(f"Imagen guardada: {path}")

    def export_text(self):
        path = filedialog.asksaveasfilename(
            parent=self.top, defaultextension=".md", initialfile="Escaleta.md",
            filetypes=[("Markdown", "*.md"), ("Texto", "*.txt"), ("PDF", "*.pdf")])
        if not path:
            return
        ext = os.path.splitext(path)[1].lower()
        try:
            if ext == ".pdf":
                make_pdf("Escaleta", self.es.export_text(md=False), path)
            elif ext == ".md":
                with open(path, "w", encoding="utf-8") as f:
                    f.write("# Escaleta\n\n" + self.es.export_text(md=True))
            else:
                with open(path, "w", encoding="utf-8") as f:
                    f.write("Escaleta\n\n" + self.es.export_text(md=False))
        except Exception as e:
            messagebox.showerror("Error al exportar", str(e), parent=self.top)
            return
        self.info.set(f"Escaleta exportada: {path}")

    def to_notes(self):
        if not self.es.scenes:
            self.info.set("La escaleta está vacía.")
            return
        self.app.notes_board.add("Escaleta", self.es.export_text(md=False))
        self.info.set("Escaleta copiada como una nota nueva (pestaña Notas).")

    def close(self):
        self.app.escaleta_win = None
        self.top.destroy()


# --------------------------------------------------------------------------
# Aplicación
# --------------------------------------------------------------------------
class App:
    def __init__(self, root):
        self.root = root
        root.title("Estudio de ficción · Ollama")
        root.geometry("1400x850")
        root.minsize(1000, 650)

        self.q = queue.Queue()
        self.stop_event = threading.Event()
        self.busy = False
        self.summarizing = False
        self.messages = []          # historial {"role", "content"}
        self.current = ""           # respuesta en curso
        self.attachments = {}       # nombre -> texto
        self.notes_dir = DEFAULT_NOTES_DIR
        self.project_dir = None
        self.escaleta = Escaleta()
        self.escaleta_win = None

        self.model_var = tk.StringVar()
        self.preset_var = tk.StringVar(value="Co-escritor")
        self.temp_var = tk.DoubleVar(value=0.9)
        self.ctx_var = tk.StringVar(value="8192")
        self.fmt_var = tk.StringVar(value="md")
        self.use_notes = tk.BooleanVar(value=False)
        self.chap_ctx_var = tk.StringVar(value=CHAP_MODES[2])
        self.auto_chars = tk.BooleanVar(value=True)
        self.use_escaleta = tk.BooleanVar(value=True)
        self.status = tk.StringVar(value="Listo")
        self.ctx_info = tk.StringVar(value="")
        self.wordcount = tk.StringVar(value="")

        self._build_ui()
        self._load_session()
        if not self.notes_board.items:
            self.notes_board.add("Notas")
        self._update_dir_label()
        self._update_project_label()
        self.refresh_models()
        root.bind("<Control-s>", lambda e: self.save_project())
        root.bind("<F4>", lambda e: self.open_escaleta())
        self._poll()
        self._tick()
        root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        paned = ttk.PanedWindow(self.root, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=6, pady=6)

        left = ttk.Frame(paned)
        right = ttk.Frame(paned)
        paned.add(left, weight=3)
        paned.add(right, weight=2)

        # ---- barra superior (modelo, preset, parámetros)
        top = ttk.Frame(left)
        top.pack(fill="x")
        ttk.Label(top, text="Modelo:").pack(side="left")
        self.model_cb = ttk.Combobox(top, textvariable=self.model_var, width=28, state="readonly")
        self.model_cb.pack(side="left", padx=4)
        ttk.Button(top, text="⟳", width=3, command=self.refresh_models).pack(side="left")

        ttk.Label(top, text="  Rol:").pack(side="left")
        preset_cb = ttk.Combobox(top, textvariable=self.preset_var, values=list(PRESETS),
                                 width=22, state="readonly")
        preset_cb.pack(side="left", padx=4)
        preset_cb.bind("<<ComboboxSelected>>", self.on_preset)
        ttk.Button(top, text="Escaleta…", command=self.open_escaleta).pack(side="left", padx=8)

        params = ttk.Frame(left)
        params.pack(fill="x", pady=(4, 0))
        ttk.Label(params, text="Temperatura:").pack(side="left")
        self.temp_label = ttk.Label(params, text="0.90", width=4)
        ttk.Scale(params, from_=0.0, to=2.0, variable=self.temp_var, length=160,
                  command=lambda v: self.temp_label.config(text=f"{float(v):.2f}")).pack(side="left", padx=4)
        self.temp_label.pack(side="left")
        ttk.Label(params, text="   Contexto (tokens):").pack(side="left")
        ctx_cb = ttk.Combobox(params, textvariable=self.ctx_var, values=CTX_OPTIONS,
                              width=7, state="readonly")
        ctx_cb.pack(side="left", padx=4)

        ctxbar = ttk.Frame(left)
        ctxbar.pack(fill="x", pady=(4, 0))
        ttk.Label(ctxbar, text="Capítulos en contexto:").pack(side="left")
        ttk.Combobox(ctxbar, textvariable=self.chap_ctx_var, values=CHAP_MODES, width=28,
                     state="readonly").pack(side="left", padx=4)
        ttk.Checkbutton(ctxbar, text="Fichas automáticas",
                        variable=self.auto_chars).pack(side="left", padx=8)
        ttk.Checkbutton(ctxbar, text="Escaleta en contexto",
                        variable=self.use_escaleta).pack(side="left", padx=8)

        # ---- instrucciones del sistema
        ttk.Label(left, text="Instrucciones para el modelo (editable):").pack(anchor="w", pady=(6, 0))
        self.system_text = tk.Text(left, height=3, wrap="word", font=("Sans", 10))
        self.system_text.pack(fill="x")
        self.system_text.insert("1.0", PRESETS["Co-escritor"])

        # ---- chat
        chat_frame = ttk.Frame(left)
        chat_frame.pack(fill="both", expand=True, pady=6)
        # height/width chicos: el widget se expande solo; si pidiera 24 líneas
        # empujaría fuera de la ventana los botones de abajo.
        self.chat = tk.Text(chat_frame, wrap="word", state="disabled", font=("Serif", 12),
                            height=8, width=40, padx=10, pady=10, spacing3=2)
        sb = ttk.Scrollbar(chat_frame, command=self.chat.yview)
        self.chat.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.chat.pack(fill="both", expand=True)
        self.chat.tag_configure("user_h", foreground="#1a5fb4", font=("Sans", 10, "bold"))
        self.chat.tag_configure("assistant_h", foreground="#26a269", font=("Sans", 10, "bold"))
        self.chat.tag_configure("user", foreground="#333333")
        self.chat.tag_configure("assistant", foreground="#000000")
        self.chat.tag_configure("error", foreground="#c01c28")

        menu = tk.Menu(self.chat, tearoff=0)
        menu.add_command(label="Copiar selección a notas",
                         command=lambda: self.selection_to(self.notes_board))
        menu.add_command(label="Copiar selección al capítulo activo",
                         command=lambda: self.selection_to(self.chap_board))
        menu.add_command(label="Copiar selección a la ficha activa",
                         command=lambda: self.selection_to(self.char_board))
        menu.add_separator()
        menu.add_command(label="Copiar", command=lambda: self.chat.event_generate("<<Copy>>"))
        self.chat.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))

        # ---- adjuntos
        att = ttk.Frame(left)
        att.pack(fill="x")
        ttk.Button(att, text="📎 Adjuntar archivo(s)", command=self.attach_files).pack(side="left")
        ttk.Button(att, text="Quitar adjuntos", command=self.clear_attachments).pack(side="left", padx=4)
        self.att_label = ttk.Label(att, text="Sin adjuntos")
        self.att_label.pack(side="left", padx=6)

        # ---- acciones rápidas
        quick = ttk.Frame(left)
        quick.pack(fill="x", pady=(4, 0))
        ttk.Label(quick, text="Rápidas:").pack(side="left")
        for name, prompt in QUICK_ACTIONS.items():
            ttk.Button(quick, text=name,
                       command=lambda p=prompt: self.quick(p)).pack(side="left", padx=2)

        # ---- entrada
        self.input = tk.Text(left, height=4, wrap="word", font=("Sans", 11))
        self.input.pack(fill="x", pady=(6, 4))
        self.input.bind("<Control-Return>", self.send)
        self.input.focus_set()

        btns = ttk.Frame(left)
        btns.pack(fill="x")
        self.send_btn = ttk.Button(btns, text="Enviar (Ctrl+Enter)", command=self.send)
        self.send_btn.pack(side="left")
        self.stop_btn = ttk.Button(btns, text="■ Detener", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=4)
        ttk.Button(btns, text="↻ Regenerar", command=self.regenerate).pack(side="left")
        ttk.Button(btns, text="Limpiar chat", command=self.clear_chat).pack(side="left", padx=4)
        ttk.Button(btns, text="Guardar chat…", command=self.export_chat).pack(side="left")

        ttk.Label(left, textvariable=self.ctx_info, foreground="#444444",
                  wraplength=760, justify="left").pack(anchor="w", pady=(4, 0))
        ttk.Label(left, textvariable=self.status, foreground="#666666").pack(anchor="w")

        # ---- panel derecho: proyecto + pestañas
        pbar = ttk.Frame(right)
        pbar.pack(fill="x")
        ttk.Label(pbar, text="Proyecto:", font=("Sans", 11, "bold")).pack(side="left")
        self.project_label = ttk.Label(pbar, text="(sin carpeta)", foreground="#666666")
        self.project_label.pack(side="left", padx=6)
        ttk.Button(pbar, text="Guardar", command=self.save_project).pack(side="right")
        ttk.Button(pbar, text="Abrir…", command=self.open_project).pack(side="right", padx=2)
        ttk.Button(pbar, text="Nuevo…", command=self.new_project).pack(side="right")

        ttk.Label(right, textvariable=self.wordcount, foreground="#666666").pack(side="bottom", anchor="w")
        self.tabs = ttk.Notebook(right)
        self.tabs.pack(fill="both", expand=True, pady=4)
        tab_notes, tab_chap, tab_char = (ttk.Frame(self.tabs) for _ in range(3))
        self.tabs.add(tab_notes, text="Notas")
        self.tabs.add(tab_chap, text="Capítulos")
        self.tabs.add(tab_char, text="Personajes")

        self.notes_board = Board(self, tab_notes, "nota")
        self.chap_board = Board(self, tab_chap, "capítulo", summary=True,
                                default_title=lambda: f"Capítulo {len(self.chap_board.items) + 1}")
        self.char_board = Board(self, tab_char, "personaje", numbered=False, flag=True,
                                template=CHAR_TEMPLATE, default_title=lambda: "Nuevo personaje")
        self.boards = [self.notes_board, self.chap_board, self.char_board]
        for b in self.boards:
            self._add_capture_buttons(b)

        # -- extras de la pestaña Notas
        ttk.Button(self.notes_board.obar, text="Abrir…", command=self.open_note).pack(side="left")
        nbot = self.notes_board.bottom
        sbar = ttk.Frame(nbot)
        sbar.pack(fill="x", pady=2)
        ttk.Label(sbar, text="Formato:").pack(side="left")
        ttk.Combobox(sbar, textvariable=self.fmt_var, values=FORMATS, width=5,
                     state="readonly").pack(side="left", padx=4)
        ttk.Button(sbar, text="Guardar", command=self.save_note).pack(side="left")
        ttk.Button(sbar, text="Guardar como…", command=self.save_note_as).pack(side="left", padx=2)
        ttk.Button(sbar, text="Guardar todas", command=self.save_all).pack(side="left")
        dbar = ttk.Frame(nbot)
        dbar.pack(fill="x", pady=2)
        ttk.Button(dbar, text="📁 Carpeta…", command=self.choose_dir).pack(side="left")
        self.dir_label = ttk.Label(dbar, text="", foreground="#666666")
        self.dir_label.pack(side="left", padx=6)
        ttk.Checkbutton(nbot, text="Usar la nota activa como contexto (biblia de la historia)",
                        variable=self.use_notes).pack(anchor="w")

        # -- extras de la pestaña Capítulos
        ttk.Button(self.chap_board.bottom, text="Exportar manuscrito…",
                   command=self.export_manuscript).pack(anchor="w", pady=2)

        # -- extras de la pestaña Personajes
        ttk.Label(self.char_board.bottom, foreground="#666666", wraplength=380, justify="left",
                  text="Las fichas con ★ se envían siempre al modelo; las demás, cuando se "
                       "menciona su nombre (o un apodo de la línea «Alias:») en el chat."
                  ).pack(anchor="w", pady=2)

    def _add_capture_buttons(self, board):
        ttk.Button(board.top, text="← Última respuesta",
                   command=lambda: self.last_to(board)).pack(side="left")
        ttk.Button(board.top, text="← Selección",
                   command=lambda: self.selection_to(board)).pack(side="left", padx=2)

    def active_board(self):
        try:
            return self.boards[self.tabs.index(self.tabs.select())]
        except Exception:
            return None

    # ------------------------------------------------------------ Modelos
    def refresh_models(self):
        def work():
            try:
                with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=5) as r:
                    names = sorted(m["name"] for m in json.load(r).get("models", []))
                self.q.put(("models", names))
            except Exception as e:
                self.q.put(("status", f"No pude conectar con Ollama en {OLLAMA}: {e}"))

        self.status.set("Buscando modelos…")
        threading.Thread(target=work, daemon=True).start()

    def on_preset(self, _event=None):
        self.system_text.delete("1.0", "end")
        self.system_text.insert("1.0", PRESETS.get(self.preset_var.get(), ""))

    # ------------------------------------------------------------ Chat
    def _append(self, text, tag):
        self.chat.configure(state="normal")
        self.chat.insert("end", text, tag)
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def _header(self, role):
        if role == "user":
            self._append("Tú\n", "user_h")
        else:
            self._append(f"{self.model_var.get() or 'Modelo'}\n", "assistant_h")

    def _render(self):
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        self.chat.configure(state="disabled")
        for m in self.messages:
            self._header(m["role"])
            self._append(m["content"] + "\n\n", m["role"])

    def _have_model(self):
        if not self.model_var.get():
            messagebox.showwarning("Sin modelo", "Elige un modelo en el menú desplegable "
                                   "(¿está corriendo Ollama?).")
            return False
        return True

    def send(self, _event=None):
        if self.busy:
            return "break"
        text = self.input.get("1.0", "end").strip()
        if not text or not self._have_model():
            return "break"
        self.input.delete("1.0", "end")
        self.messages.append({"role": "user", "content": text})
        self._header("user")
        self._append(text + "\n\n", "user")
        self._start_generation()
        return "break"

    def quick(self, prompt):
        if self.busy or not self._have_model():
            return
        self.messages.append({"role": "user", "content": prompt})
        self._header("user")
        self._append(prompt + "\n\n", "user")
        self._start_generation()

    def regenerate(self):
        if self.busy or not self._have_model():
            return
        if self.messages and self.messages[-1]["role"] == "assistant":
            self.messages.pop()
            self._render()
        if self.messages and self.messages[-1]["role"] == "user":
            self._start_generation()

    # ---- contexto automático
    @staticmethod
    def _aliases(body):
        out = []
        for line in body.splitlines():
            m = re.match(r"\s*alias(?:es)?\s*:\s*(.+)", line, re.I)
            if m:
                out += [a.strip() for a in re.split(r"[,;]", m.group(1)) if a.strip()]
        return out

    def _mentioned(self, item, recent):
        cb = self.char_board
        title = cb.title(item)
        names = self._aliases(cb.body(item))
        if title.strip().lower() not in ("nuevo personaje", "sin título"):
            names += [title] + title.split()[:1]
        for n in names:
            n = strip_accents(n.strip())
            if len(n) >= 3 and re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", recent):
                return True
        return False

    def _active_characters(self):
        """Fichas con ★ + las mencionadas en los últimos mensajes."""
        recent = strip_accents(" ".join(m["content"] for m in self.messages[-6:]))
        if self.use_escaleta.get():
            sc = self.escaleta.scene(self.escaleta.selected)
            if sc:
                recent += " " + strip_accents(" ".join((sc["title"], sc["desc"], sc["chars"])))
        out = []
        for it in self.char_board.items:
            if it["flag"].get() or (self.auto_chars.get() and self._mentioned(it, recent)):
                out.append(it)
        return out

    def _build_messages(self):
        parts = [self.system_text.get("1.0", "end").strip()]
        info = []

        if self.attachments:
            docs = "\n\n".join(f"### Archivo: {n}\n{t}" for n, t in self.attachments.items())
            parts.append("MATERIAL DE REFERENCIA ADJUNTO POR EL AUTOR "
                         "(úsalo como contexto, no lo repitas salvo que te lo pidan):\n\n" + docs)

        nb = self.notes_board
        note = nb.current()
        if self.use_notes.get() and note and nb.body(note).strip():
            parts.append(f"NOTAS DEL AUTOR SOBRE LA HISTORIA — «{nb.title(note)}» "
                         "(hechos establecidos que debes respetar):\n\n" + nb.body(note).strip())
            info.append(f"Nota: {nb.title(note)}")

        if self.use_escaleta.get() and self.escaleta.scenes:
            lines = self.escaleta.context_lines()
            parts.append("ESCALETA DE LA HISTORIA (escenas en orden; úsala como guion y no "
                         "contradigas lo planificado):\n\n" + "\n".join(lines))
            info.append(f"Escaleta: {len(lines)} escena(s)")

        cb = self.char_board
        chars = self._active_characters()
        if chars:
            fichas = "\n\n".join(f"### {cb.title(it)}\n{compact_ficha(cb.body(it))}" for it in chars)
            parts.append("FICHAS DE PERSONAJES (datos establecidos por el autor; "
                         "respétalos y no los contradigas):\n\n" + fichas)
            info.append("Fichas: " + ", ".join(cb.title(it) for it in chars))

        chb = self.chap_board
        cur = chb.current()
        mode = self.chap_ctx_var.get()
        if cur and mode != CHAP_MODES[0]:
            if mode == CHAP_MODES[2]:
                prev, missing = [], 0
                for i, it in enumerate(chb.items[:chb.cur], 1):
                    s = chb.summary_of(it)
                    if s:
                        prev.append(f"Capítulo {i:02d} — {chb.title(it)}: {s}")
                    else:
                        missing += 1
                if prev:
                    parts.append("RESUMEN DE LOS CAPÍTULOS ANTERIORES:\n\n" + "\n\n".join(prev))
                if prev or missing:
                    info.append(f"{len(prev)} resumen(es) previos"
                                + (f", {missing} capítulo(s) sin resumen" if missing else ""))
            if chb.body(cur).strip():
                parts.append(f"CAPÍTULO ACTIVO — {chb.cur + 1:02d} · {chb.title(cur)} "
                             "(texto actual del autor):\n\n" + chb.body(cur).strip())
                info.append(f"Cap. {chb.cur + 1:02d} activo")

        system = "\n\n".join(p for p in parts if p)
        msgs = [{"role": "system", "content": system}] if system else []
        return msgs + self.messages, info

    def _start_generation(self):
        msgs, info = self._build_messages()
        ctx = int(self.ctx_var.get())
        tokens = sum(len(m["content"]) for m in msgs) // 4
        warn = "  ⚠ puede recortarse: sube el contexto o reduce lo que se envía" if tokens > ctx * 0.8 else ""
        self.ctx_info.set(f"Contexto enviado: ~{tokens} / {ctx} tokens{warn}"
                          + (" · " + " · ".join(info) if info else ""))

        self.busy = True
        self.current = ""
        self.stop_event.clear()
        self.send_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.status.set("Generando…")
        self._header("assistant")
        options = {"temperature": round(self.temp_var.get(), 2), "num_ctx": ctx}
        threading.Thread(target=self._worker, args=(self.model_var.get(), msgs, options),
                         daemon=True).start()

    def _worker(self, model, msgs, options):
        try:
            body = json.dumps({"model": model, "messages": msgs,
                               "stream": True, "options": options}).encode()
            req = urllib.request.Request(f"{OLLAMA}/api/chat", data=body,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=600) as resp:
                for line in resp:
                    if self.stop_event.is_set():
                        break
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if "error" in data:
                        self.q.put(("error", data["error"]))
                        return
                    chunk = data.get("message", {}).get("content", "")
                    if chunk:
                        self.q.put(("chunk", chunk))
                    if data.get("done"):
                        break
            self.q.put(("done", None))
        except Exception as e:
            self.q.put(("error", str(e)))

    def stop(self):
        self.stop_event.set()

    def _finish(self):
        if self.current.strip():
            self.messages.append({"role": "assistant", "content": self.current})
        self._append("\n\n", "assistant")
        self.busy = False
        self.send_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.status.set("Listo")

    def _poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "chunk":
                    self.current += val
                    self._append(val, "assistant")
                elif kind == "done":
                    self._finish()
                elif kind == "error":
                    self._append(f"\n[Error: {val}]", "error")
                    self._finish()
                elif kind == "models":
                    self.model_cb["values"] = val
                    if val and self.model_var.get() not in val:
                        self.model_var.set(val[0])
                    self.status.set(f"{len(val)} modelo(s) disponible(s)" if val
                                    else "Ollama no tiene modelos instalados (ollama pull llama3.1)")
                elif kind == "status":
                    self.status.set(val)
                elif kind == "summary":
                    item, text = val
                    self.summarizing = False
                    try:
                        item["summary"].delete("1.0", "end")
                        item["summary"].insert("1.0", text)
                        self.status.set("Resumen generado (puedes editarlo)")
                    except tk.TclError:
                        self.status.set("El capítulo ya no existe")
                elif kind == "summary_err":
                    self.summarizing = False
                    self.status.set(f"No pude resumir: {val}")
        except queue.Empty:
            pass
        self.root.after(40, self._poll)

    def clear_chat(self):
        if self.busy:
            return
        if self.messages and not messagebox.askyesno("Limpiar chat", "¿Borrar la conversación actual?"):
            return
        self.messages.clear()
        self._render()

    def export_chat(self):
        if not self.messages:
            return
        path = filedialog.asksaveasfilename(defaultextension=".md",
                                            filetypes=[("Markdown", "*.md"), ("Texto", "*.txt")])
        if not path:
            return
        out = []
        for m in self.messages:
            who = "Tú" if m["role"] == "user" else (self.model_var.get() or "Modelo")
            out.append(f"**{who}:**\n\n{m['content']}\n")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n---\n\n".join(out))
        self.status.set(f"Chat guardado en {path}")

    # ------------------------------------------------------------ Adjuntos
    def attach_files(self):
        paths = filedialog.askopenfilenames(
            title="Adjuntar archivos de texto",
            filetypes=[("Texto", "*.txt *.md *.markdown *.rst *.json *.csv *.fountain *.tex"),
                       ("Todos", "*.*")])
        for p in paths:
            try:
                with open(p, "r", encoding="utf-8", errors="replace") as f:
                    self.attachments[os.path.basename(p)] = f.read()
            except Exception as e:
                messagebox.showerror("Error", f"No pude leer {p}:\n{e}")
        self._update_attachments()

    def clear_attachments(self):
        self.attachments.clear()
        self._update_attachments()

    def _update_attachments(self):
        if not self.attachments:
            self.att_label.config(text="Sin adjuntos")
            return
        chars = sum(len(t) for t in self.attachments.values())
        tokens = chars // 4
        names = ", ".join(self.attachments)
        if len(names) > 50:
            names = names[:47] + "…"
        self.att_label.config(text=f"{names} (~{tokens} tokens)")
        ctx = int(self.ctx_var.get())
        if tokens > ctx * 0.7:
            messagebox.showwarning(
                "Adjuntos muy largos",
                f"Los adjuntos ocupan ~{tokens} tokens y el contexto es de {ctx}.\n"
                "Ollama recortaría el texto sin avisar. Sube el 'Contexto (tokens)' "
                "o adjunta menos material.")

    # ------------------------------------------------------------ Escaleta
    def open_escaleta(self):
        w = self.escaleta_win
        if w is not None:
            try:
                w.top.deiconify()
                w.top.lift()
                w.redraw()
                return
            except tk.TclError:
                pass
        self.escaleta_win = EscaletaWindow(self)

    def send_prompt(self, text):
        """Envía un mensaje al chat (lo usa la ventana de la escaleta)."""
        if self.busy:
            self.status.set("Espera a que termine la generación en curso")
            return
        self.quick(text)
        self.root.lift()

    # ------------------------------------------------------------ Captura desde el chat
    def append_to(self, board, text):
        text = text.strip()
        if not text:
            return
        it = board.current() or board.add(board.default_title())
        txt = it["text"]
        existing = txt.get("1.0", "end").strip()
        txt.insert("end", ("\n\n" if existing else "") + text + "\n")
        txt.see("end")
        self.status.set(f"Texto copiado a {board.noun}: {board.title(it)}")

    def last_to(self, board):
        for m in reversed(self.messages):
            if m["role"] == "assistant":
                self.append_to(board, m["content"])
                return
        self.status.set("Todavía no hay respuestas del modelo")

    def selection_to(self, board):
        try:
            sel = self.chat.get("sel.first", "sel.last")
        except tk.TclError:
            self.status.set("Selecciona texto en el chat primero")
            return
        self.append_to(board, sel)

    # ------------------------------------------------------------ Notas: guardado en archivos
    def _filename(self, idx, ext):
        """'NN - Título.ext', con la numeración según la posición actual."""
        nb = self.notes_board
        return f"{idx + 1:02d} - {safe_name(nb.title(nb.items[idx]))}.{ext}"

    def _write_note(self, idx, path):
        nb = self.notes_board
        it = nb.items[idx]
        title, body = nb.title(it), nb.body(it)
        ext = os.path.splitext(path)[1].lower()
        if ext == ".pdf":
            make_pdf(title, body, path)
        elif ext == ".md":
            with open(path, "w", encoding="utf-8") as f:
                f.write(f"# {title}\n\n{body}\n")
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(f"{title}\n\n{body}\n")

    def _safe_write(self, idx, path):
        try:
            self._write_note(idx, path)
            return True
        except Exception as e:
            messagebox.showerror("Error al guardar", f"No pude guardar {path}:\n{e}")
            return False

    def save_note(self):
        nb = self.notes_board
        if not nb.current():
            self.status.set("No hay ninguna nota para guardar")
            return
        os.makedirs(self.notes_dir, exist_ok=True)
        path = os.path.join(self.notes_dir, self._filename(nb.cur, self.fmt_var.get()))
        if self._safe_write(nb.cur, path):
            self.status.set(f"Nota guardada: {path}")

    def save_note_as(self):
        nb = self.notes_board
        if not nb.current():
            self.status.set("No hay ninguna nota para guardar")
            return
        ext = self.fmt_var.get()
        os.makedirs(self.notes_dir, exist_ok=True)
        path = filedialog.asksaveasfilename(
            initialdir=self.notes_dir, initialfile=self._filename(nb.cur, ext),
            defaultextension="." + ext,
            filetypes=[("Markdown", "*.md"), ("Texto", "*.txt"), ("PDF", "*.pdf"), ("Todos", "*.*")])
        if path and self._safe_write(nb.cur, path):
            self.status.set(f"Nota guardada: {path}")

    def save_all(self):
        nb = self.notes_board
        if not nb.items:
            return
        os.makedirs(self.notes_dir, exist_ok=True)
        ext = self.fmt_var.get()
        ok = 0
        for i in range(len(nb.items)):
            if self._safe_write(i, os.path.join(self.notes_dir, self._filename(i, ext))):
                ok += 1
        self.status.set(f"{ok} nota(s) guardadas en {self.notes_dir} (.{ext})")

    def choose_dir(self):
        d = filedialog.askdirectory(initialdir=self.notes_dir if os.path.isdir(self.notes_dir)
                                    else os.path.expanduser("~"),
                                    title="Carpeta donde guardar las notas")
        if d:
            self.notes_dir = d
            self._update_dir_label()

    def _update_dir_label(self):
        d = self.notes_dir
        self.dir_label.config(text=("…" + d[-45:]) if len(d) > 46 else d)

    def open_note(self):
        path = filedialog.askopenfilename(
            initialdir=self.notes_dir if os.path.isdir(self.notes_dir) else None,
            filetypes=[("Texto", "*.txt *.md *.markdown"), ("Todos", "*.*")])
        if not path:
            return
        title, content = read_md(path)
        self.notes_board.add(title, content)

    # ------------------------------------------------------------ Resumen de capítulos con el modelo
    def summarize_chapter(self, item):
        if self.busy or self.summarizing:
            self.status.set("Espera a que termine la generación en curso")
            return
        if not self._have_model():
            return
        text = self.chap_board.body(item).strip()
        if not text:
            self.status.set("El capítulo está vacío")
            return
        ctx = int(self.ctx_var.get())
        tokens = len(text) // 4
        if tokens > ctx * 0.8:
            messagebox.showwarning(
                "Capítulo muy largo",
                f"El capítulo ocupa ~{tokens} tokens y el contexto es de {ctx}.\n"
                "Ollama lo recortaría y el resumen saldría incompleto. "
                "Sube el 'Contexto (tokens)' y vuelve a intentarlo.")
            return
        self.summarizing = True
        self.status.set("Resumiendo capítulo…")
        model = self.model_var.get()

        def work():
            try:
                payload = {
                    "model": model, "stream": False,
                    "options": {"temperature": 0.3, "num_ctx": ctx},
                    "messages": [
                        {"role": "system", "content":
                            "Eres un asistente editorial. Resumes capítulos de ficción de forma "
                            "fiel y compacta, en español, sin juicios ni comentarios."},
                        {"role": "user", "content":
                            "Resume este capítulo en 120 a 180 palabras: hechos clave, personajes "
                            "involucrados, lugares y cambios en la trama. Sin introducción.\n\n" + text}]}
                req = urllib.request.Request(f"{OLLAMA}/api/chat", data=json.dumps(payload).encode(),
                                             headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=600) as r:
                    data = json.load(r)
                self.q.put(("summary", (item, data.get("message", {}).get("content", "").strip())))
            except Exception as e:
                self.q.put(("summary_err", str(e)))

        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------ Proyecto (carpeta en disco)
    def _update_project_label(self):
        d = self.project_dir
        self.project_label.config(text=os.path.basename(d.rstrip("/\\")) if d else "(sin carpeta)")

    def new_project(self):
        name = simpledialog.askstring("Nuevo proyecto",
                                      "Nombre del proyecto (se creará una carpeta con ese nombre):",
                                      parent=self.root)
        if not name or not name.strip():
            return
        parent = filedialog.askdirectory(title="¿Dentro de qué carpeta se crea el proyecto?",
                                         initialdir=os.path.expanduser("~"))
        if not parent:
            return
        path = os.path.join(parent, safe_name(name))
        if os.path.isdir(path) and os.listdir(path) and not messagebox.askyesno(
                "La carpeta ya existe", f"«{path}» ya existe y no está vacía.\n¿Usarla igualmente?"):
            return
        self.project_dir = path
        self.notes_dir = os.path.join(path, "notas")
        self._update_dir_label()
        self._update_project_label()
        self.save_project()

    def open_project(self):
        d = filedialog.askdirectory(title="Abrir carpeta de proyecto",
                                    initialdir=self.project_dir or os.path.expanduser("~"))
        if not d:
            return
        looks_ok = (os.path.isfile(os.path.join(d, "proyecto.json"))
                    or os.path.isdir(os.path.join(d, "capitulos"))
                    or os.path.isdir(os.path.join(d, "personajes")))
        if not looks_ok and not messagebox.askyesno(
                "Abrir proyecto", "Esa carpeta no parece un proyecto (no tiene capitulos/, "
                                  "personajes/ ni proyecto.json).\n¿Abrirla igualmente?"):
            return
        if (self.chap_board.items or self.char_board.items) and not messagebox.askyesno(
                "Abrir proyecto", "Esto reemplaza los capítulos y personajes que tienes ahora "
                                  "(las notas no se tocan; la escaleta se reemplaza si el proyecto tiene una).\n"
                                  "Si no los guardaste en un proyecto, se pierden.\n"
                                  "¿Continuar?"):
            return
        self.load_project(d)

    def load_project(self, d):
        try:
            with open(os.path.join(d, "proyecto.json"), "r", encoding="utf-8") as f:
                manifest = json.load(f)
        except Exception:
            manifest = {}

        self.chap_board.clear()
        self.char_board.clear()

        def md_files(folder):
            if not os.path.isdir(folder):
                return []
            return sorted(f for f in os.listdir(folder) if f.lower().endswith((".md", ".txt")))

        def fill(board, folder, entries, name_key, strip_number, extra):
            seen = set()
            for e in entries:
                fn = e.get("archivo")
                path = os.path.join(folder, fn) if fn else None
                if path and os.path.isfile(path):
                    title, body = read_md(path, strip_number)
                    board.add(e.get(name_key) or title, body, path, **extra(e))
                    seen.add(fn)
            for fn in md_files(folder):          # archivos que no estaban en el manifiesto
                if fn not in seen:
                    path = os.path.join(folder, fn)
                    title, body = read_md(path, strip_number)
                    board.add(title, body, path)
            if board.items:
                board.show(0)

        fill(self.chap_board, os.path.join(d, "capitulos"), manifest.get("capitulos", []),
             "titulo", True, lambda e: {"summary": e.get("resumen", "")})
        fill(self.char_board, os.path.join(d, "personajes"), manifest.get("personajes", []),
             "nombre", False, lambda e: {"flag": e.get("siempre", False)})

        try:                                   # la escaleta se reemplaza solo si el proyecto tiene una
            with open(os.path.join(d, "escaleta.json"), "r", encoding="utf-8") as f:
                self.escaleta.load(json.load(f))
        except (OSError, ValueError):
            pass
        if self.escaleta_win is not None:
            self.escaleta_win.redraw()

        self.project_dir = d
        self.notes_dir = os.path.join(d, "notas")
        self._update_dir_label()
        self._update_project_label()
        self.status.set(f"Proyecto abierto: {len(self.chap_board.items)} capítulo(s), "
                        f"{len(self.char_board.items)} personaje(s)")

    @staticmethod
    def _to_trash(path, trash):
        """Mueve un archivo a papelera/ (nunca se borra nada)."""
        os.makedirs(trash, exist_ok=True)
        name, ext = os.path.splitext(os.path.basename(path))
        dest, k = os.path.join(trash, name + ext), 1
        while os.path.exists(dest):
            dest = os.path.join(trash, f"{name} ({k}){ext}")
            k += 1
        shutil.move(path, dest)

    def _sync_board(self, board, folder, namer, entry_fn, trash):
        """Escribe los ítems en `folder`; lo que quedó obsoleto va a la papelera."""
        prev = {it["path"] for it in board.items if it["path"]} | set(board.removed)
        new_paths, used, entries = set(), set(), []
        for i, it in enumerate(board.items, 1):
            title = board.title(it)
            fn = namer(i, title)
            base, ext = os.path.splitext(fn)
            k = 2
            while fn.lower() in used:                # p. ej. dos personajes con el mismo nombre
                fn = f"{base} ({k}){ext}"
                k += 1
            used.add(fn.lower())
            path = os.path.join(folder, fn)
            with open(path, "w", encoding="utf-8") as f:
                f.write(f"# {title}\n\n{board.body(it)}\n")
            it["path"] = path
            new_paths.add(path)
            entries.append(entry_fn(it, fn, title))
        here = os.path.abspath(folder)
        for p in prev - new_paths:
            if os.path.isfile(p) and os.path.dirname(os.path.abspath(p)) == here:
                self._to_trash(p, trash)
        board.removed = []
        return entries

    def save_project(self, silent=False):
        if not self.project_dir:
            if not silent:
                self.new_project()
            return
        d = self.project_dir
        try:
            for sub in ("capitulos", "personajes", "notas", "papelera"):
                os.makedirs(os.path.join(d, sub), exist_ok=True)
            trash = os.path.join(d, "papelera")
            chapters = self._sync_board(
                self.chap_board, os.path.join(d, "capitulos"),
                lambda i, t: f"{i:02d} - {safe_name(t)}.md",
                lambda it, fn, t: {"archivo": fn, "titulo": t,
                                   "resumen": self.chap_board.summary_of(it)}, trash)
            people = self._sync_board(
                self.char_board, os.path.join(d, "personajes"),
                lambda i, t: f"{safe_name(t)}.md",
                lambda it, fn, t: {"archivo": fn, "nombre": t,
                                   "siempre": bool(it["flag"].get())}, trash)
            with open(os.path.join(d, "proyecto.json"), "w", encoding="utf-8") as f:
                json.dump({"version": 1, "nombre": os.path.basename(d.rstrip("/\\")),
                           "capitulos": chapters, "personajes": people},
                          f, ensure_ascii=False, indent=2)
            with open(os.path.join(d, "escaleta.json"), "w", encoding="utf-8") as f:
                json.dump(self.escaleta.dump(), f, ensure_ascii=False, indent=2)
        except Exception as e:
            if silent:
                print("No pude guardar el proyecto:", e)
            else:
                messagebox.showerror("Error al guardar el proyecto", str(e))
            return
        self.status.set(f"Proyecto guardado en {d} "
                        f"({len(self.chap_board.items)} capítulos, {len(self.char_board.items)} personajes)")

    def export_manuscript(self):
        cb = self.chap_board
        if not cb.items:
            self.status.set("No hay capítulos para exportar")
            return
        name = os.path.basename(self.project_dir.rstrip("/\\")) if self.project_dir else "Manuscrito"
        path = filedialog.asksaveasfilename(
            initialdir=self.project_dir or os.path.expanduser("~"),
            initialfile=f"{safe_name(name)}.pdf", defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf"), ("Markdown", "*.md"), ("Texto", "*.txt")])
        if not path:
            return
        ext = os.path.splitext(path)[1].lower()
        chunks = []
        for i, it in enumerate(cb.items, 1):
            head = f"{i:02d} · {cb.title(it)}"
            if ext == ".md":
                chunks.append(f"## {head}\n\n{cb.body(it).strip()}\n")
            else:
                chunks.append(f"{head.upper()}\n\n{cb.body(it).strip()}\n")
        try:
            if ext == ".pdf":
                make_pdf(name, "\n\n".join(chunks), path)
            elif ext == ".md":
                with open(path, "w", encoding="utf-8") as f:
                    f.write(f"# {name}\n\n" + "\n".join(chunks))
            else:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(f"{name}\n\n" + "\n\n".join(chunks))
        except Exception as e:
            messagebox.showerror("Error al exportar", str(e))
            return
        words = sum(len(cb.body(it).split()) for it in cb.items)
        self.status.set(f"Manuscrito exportado: {path} ({len(cb.items)} capítulos, {words} palabras)")

    # ------------------------------------------------------------ Contador de palabras
    def _tick(self):
        b = self.active_board()
        it = b.current() if b else None
        if it:
            words = len(b.body(it).split())
            if b is self.chap_board:
                total = sum(len(b.body(x).split()) for x in b.items)
                self.wordcount.set(f"Capítulo {b.cur + 1:02d}: {words} palabras · "
                                   f"Total de {len(b.items)} capítulos: {total} palabras")
            elif b.numbered:
                self.wordcount.set(f"Nota {b.cur + 1:02d}: {words} palabras")
            else:
                self.wordcount.set(f"Ficha: {words} palabras")
        else:
            self.wordcount.set("")
        self.root.after(800, self._tick)

    # ------------------------------------------------------------ Sesión
    def _load_session(self):
        try:
            with open(SESSION_FILE, "r", encoding="utf-8") as f:
                s = json.load(f)
        except Exception:
            return
        self.messages = s.get("messages", [])
        if s.get("system") is not None:
            self.system_text.delete("1.0", "end")
            self.system_text.insert("1.0", s["system"])
        self.preset_var.set(s.get("preset", "Co-escritor"))
        self.temp_var.set(s.get("temperature", 0.9))
        self.temp_label.config(text=f"{self.temp_var.get():.2f}")
        self.ctx_var.set(s.get("num_ctx", "8192"))
        if s.get("model"):
            self.model_var.set(s["model"])
        if s.get("save_format") in FORMATS:
            self.fmt_var.set(s["save_format"])
        if s.get("notes_dir"):
            self.notes_dir = s["notes_dir"]
        if s.get("chap_ctx") in CHAP_MODES:
            self.chap_ctx_var.set(s["chap_ctx"])
        self.auto_chars.set(s.get("auto_chars", True))
        pd = s.get("project_dir")
        if pd and os.path.isdir(pd):
            self.project_dir = pd
        self.notes_board.load(s.get("notes", []))
        self.chap_board.load(s.get("chapters", []))
        self.char_board.load(s.get("characters", []))
        self.escaleta.load(s.get("escaleta"))
        self.use_escaleta.set(s.get("use_escaleta", True))
        self._render()

    def _save_session(self):
        try:
            os.makedirs(SESSION_DIR, exist_ok=True)
            data = {"messages": self.messages,
                    "system": self.system_text.get("1.0", "end-1c"),
                    "preset": self.preset_var.get(),
                    "temperature": self.temp_var.get(),
                    "num_ctx": self.ctx_var.get(),
                    "model": self.model_var.get(),
                    "save_format": self.fmt_var.get(),
                    "notes_dir": self.notes_dir,
                    "chap_ctx": self.chap_ctx_var.get(),
                    "auto_chars": self.auto_chars.get(),
                    "project_dir": self.project_dir,
                    "notes": self.notes_board.dump(),
                    "chapters": self.chap_board.dump(),
                    "characters": self.char_board.dump(),
                    "escaleta": self.escaleta.dump(),
                    "use_escaleta": self.use_escaleta.get()}
            with open(SESSION_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print("No pude guardar la sesión:", e)

    def on_close(self):
        self.stop_event.set()
        self._save_session()
        if self.project_dir:
            self.save_project(silent=True)
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
