"""Upgraduri – publicare de mână a unei versiuni noi (de ex. instalatorul UA Docs construit pe calculator).

Alegeți programul, numărul versiunii, ce e nou și fișierul (.exe sau .apk) → Publică.
Programele instalate văd versiunea nouă și întreabă singure „Instalează / Amână”.
Tokenul GitHub (cu drept de scriere în repo-ul upgraduri) se ține în %APPDATA%\\upgraduri\\token.txt.
"""
import json
import os
import re
import sys
import threading
import tkinter as tk
import urllib.request
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, str(Path(__file__).parent))
APPS = {"My Books World – Windows": "mybooksworld-pc", "My Books World – Android": "mybooksworld-android",
        "UA Docs – Windows": "uadocs-pc", "UA Docs – Android": "uadocs-android"}
CFG = Path(os.environ.get("APPDATA") or Path.home()) / "upgraduri"
MANIFEST = "https://raw.githubusercontent.com/lunguilie3-bot/upgraduri/main/manifest.json"


def current():
    try:
        with urllib.request.urlopen(MANIFEST, timeout=10) as r:
            return json.loads(r.read().decode()).get("apps", {})
    except Exception:
        return {}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Upgraduri – publică o versiune nouă")
        self.geometry("620x560")
        self.man = current()
        f = ttk.Frame(self, padding=14)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text="Programul").grid(row=0, column=0, sticky="w")
        self.app = ttk.Combobox(f, values=list(APPS), state="readonly", width=40)
        self.app.grid(row=0, column=1, sticky="we", pady=4)
        self.app.bind("<<ComboboxSelected>>", self.on_app)
        self.info = ttk.Label(f, text="", foreground="#666")
        self.info.grid(row=1, column=1, sticky="w")
        ttk.Label(f, text="Număr versiune (întreg, mai mare decât cel de acum)").grid(row=2, column=0, sticky="w")
        self.build = ttk.Entry(f)
        self.build.grid(row=2, column=1, sticky="we", pady=4)
        ttk.Label(f, text="Nume versiune (ex. v5.9.4)").grid(row=3, column=0, sticky="w")
        self.ver = ttk.Entry(f)
        self.ver.grid(row=3, column=1, sticky="we", pady=4)
        ttk.Label(f, text="Ce e nou").grid(row=4, column=0, sticky="nw")
        self.notes = tk.Text(f, height=7, wrap="word")
        self.notes.grid(row=4, column=1, sticky="we", pady=4)
        ttk.Label(f, text="Fișierul (.exe / .apk)").grid(row=5, column=0, sticky="w")
        row = ttk.Frame(f)
        row.grid(row=5, column=1, sticky="we")
        self.file = ttk.Entry(row)
        self.file.pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Alege…", command=self.pick).pack(side="left", padx=4)
        ttk.Label(f, text="Token GitHub").grid(row=6, column=0, sticky="w")
        self.token = ttk.Entry(f, show="•")
        self.token.grid(row=6, column=1, sticky="we", pady=4)
        try:
            self.token.insert(0, (CFG / "token.txt").read_text().strip())
        except Exception:
            pass
        self.go = ttk.Button(f, text="⬆ Publică", command=self.publish)
        self.go.grid(row=7, column=1, sticky="e", pady=8)
        self.log = tk.Text(f, height=8, state="disabled", background="#f6f2ea")
        self.log.grid(row=8, column=0, columnspan=2, sticky="nsew")
        f.columnconfigure(1, weight=1)
        f.rowconfigure(8, weight=1)

    def on_app(self, _=None):
        a = self.man.get(APPS[self.app.get()])
        self.info.config(text=f"Acum publicat: {a['version']} (nr. {a['build']}, {a['date']})" if a else "Încă nepublicat")
        self.build.delete(0, "end")
        self.build.insert(0, str((a or {}).get("build", 0) + 1))

    def pick(self):
        p = filedialog.askopenfilename(filetypes=[("Instalatoare", "*.exe *.apk"), ("Toate", "*.*")])
        if p:
            self.file.delete(0, "end")
            self.file.insert(0, p)
            m = re.search(r"v?(\d+(?:\.\d+)+)", Path(p).name)
            if m and not self.ver.get():
                self.ver.insert(0, m.group(0))

    def say(self, t):
        self.log.config(state="normal")
        self.log.insert("end", t + "\n")
        self.log.see("end")
        self.log.config(state="disabled")

    def publish(self):
        app = APPS.get(self.app.get())
        tok, path = self.token.get().strip(), self.file.get().strip()
        if not app or not self.build.get().isdigit() or not Path(path).is_file() or not tok:
            messagebox.showwarning("Upgraduri", "Completați programul, numărul, fișierul și tokenul.")
            return
        old = (self.man.get(app) or {}).get("build", 0)
        if int(self.build.get()) <= old and not messagebox.askyesno("Upgraduri", f"Numărul {self.build.get()} nu e mai mare decât {old}: programele NU vor vedea versiunea ca nouă. Continuați?"):
            return
        CFG.mkdir(parents=True, exist_ok=True)
        (CFG / "token.txt").write_text(tok)
        os.environ["UPGRADURI_TOKEN"] = tok
        os.environ["NOTES"] = self.notes.get("1.0", "end").strip()
        self.go.config(state="disabled")
        self.say(f"Încarc {Path(path).name} ({Path(path).stat().st_size / 1048576:.1f} MB)…")

        def work():
            try:
                import builtins
                import publish
                publish.TOKEN = tok
                orig = builtins.print
                builtins.print = lambda *a, **k: self.after(0, self.say, " ".join(map(str, a)))
                try:
                    publish.main(app, self.build.get(), self.ver.get() or self.build.get(), path)
                finally:
                    builtins.print = orig
                self.after(0, self.say, "✓ Gata. Programele instalate o vor vedea la următoarea pornire.")
                self.man = current()
            except BaseException as e:  # SystemExit from publish carries GitHub's answer
                self.after(0, self.say, f"⚠ {e}")
            finally:
                self.after(0, lambda: self.go.config(state="normal"))
        threading.Thread(target=work, daemon=True).start()


if __name__ == "__main__":
    App().mainloop()
