"""
UE2 Klassen-Vergleich: Xbox vs PC RavenShield
Lädt .u-Files aus zwei Ordnern und zeigt Unterschiede in einer Tabelle.
"""

import struct, os, threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# ── UE2 Parser ─────────────────────────────────────────────────────────────────

def read_ci(data, pos):
    b = data[pos]; pos += 1
    val = b & 0x3F
    neg = b & 0x80
    if b & 0x40:
        b = data[pos]; pos += 1
        val |= (b & 0x7F) << 6
        if b & 0x80:
            b = data[pos]; pos += 1
            val |= (b & 0x7F) << 13
            if b & 0x80:
                b = data[pos]; pos += 1
                val |= (b & 0x7F) << 20
                if b & 0x80:
                    b = data[pos]; pos += 1
                    val |= (b & 0x3F) << 27
    return (-val if neg else val), pos

def read_names(data, nc, no):
    names = []
    pos = no
    for _ in range(nc):
        if pos >= len(data): break
        slen = data[pos]; pos += 1
        if slen == 0 or pos + slen > len(data): break
        nm = data[pos:pos+slen-1].decode('ascii', errors='replace')
        pos += slen + 4
        names.append(nm)
    return names

def read_imports(data, ic, io, names):
    imports = []
    pos = io
    for _ in range(ic):
        if pos >= len(data): break
        cp, pos = read_ci(data, pos)
        cn, pos = read_ci(data, pos)
        outer   = struct.unpack_from('<i', data, pos)[0]; pos += 4
        ni, pos = read_ci(data, pos)
        imports.append(names[ni] if 0 <= ni < len(names) else f'?{ni}')
    return imports

def read_exports(data, ec, eo, names, imports):
    exports = []
    pos = eo
    for _ in range(ec):
        if pos >= len(data): break
        cls_idx, pos = read_ci(data, pos)
        sup_idx, pos = read_ci(data, pos)
        outer        = struct.unpack_from('<i', data, pos)[0]; pos += 4
        nam_idx, pos = read_ci(data, pos)
        flags        = struct.unpack_from('<I', data, pos)[0]; pos += 4
        ser_size, pos= read_ci(data, pos)
        ser_off,  pos= read_ci(data, pos)

        nm = names[nam_idx] if 0 <= nam_idx < len(names) else f'?{nam_idx}'

        if sup_idx < 0 and -sup_idx-1 < len(imports):
            sup_nm = imports[-sup_idx-1]
        else:
            sup_nm = ''

        if cls_idx < 0 and -cls_idx-1 < len(imports):
            cls_nm = imports[-cls_idx-1]
        elif cls_idx == 0:
            cls_nm = 'Class'
        else:
            cls_nm = f'Exp#{cls_idx}'

        exports.append({'name': nm, 'cls': cls_nm, 'super': sup_nm,
                        'flags': flags, 'ser_size': ser_size})
    return exports

def scan_u_dir(u_dir, progress_cb=None):
    classes = {}
    files = [f for f in os.listdir(u_dir) if f.lower().endswith('.u')]
    for i, fn in enumerate(sorted(files)):
        if progress_cb:
            progress_cb(fn, i, len(files))
        pkg = fn[:-2]
        path = os.path.join(u_dir, fn)
        try:
            data = open(path, 'rb').read()
            if len(data) < 36: continue
            if struct.unpack_from('<I', data, 0)[0] != 0x9E2A83C1: continue
            ver  = struct.unpack_from('<H', data, 4)[0]
            lic  = struct.unpack_from('<H', data, 6)[0]
            nc,no,ec,eo,ic,io = [struct.unpack_from('<I',data,o)[0]
                                  for o in [12,16,20,24,28,32]]
            names   = read_names(data, nc, no)
            imports = read_imports(data, ic, io, names)
            exports = read_exports(data, ec, eo, names, imports)
            for e in exports:
                if e['cls'] not in ('Class', 'State'):
                    continue
                is_abstract = bool(e['flags'] & 0x00000001)
                classes[e['name']] = {
                    'pkg': pkg, 'super': e['super'],
                    'abstract': is_abstract,
                    'ver': ver, 'lic': lic,
                }
        except Exception:
            pass
    return classes

def compute_status(xb, pc):
    if xb and pc:
        if xb['abstract'] and not pc['abstract']:  return 'abstract_fixed'
        if not xb['abstract'] and pc['abstract']:  return 'ABSTRACT_ON_PC'
        if xb['super'] != pc['super']:             return 'super_differs'
        return 'ok'
    if xb: return 'xbox_only'
    return 'pc_only'

STATUS_COLORS = {
    'ok':             '#1a1a1a',
    'abstract_fixed': '#0066cc',
    'ABSTRACT_ON_PC': '#cc2200',
    'super_differs':  '#cc7700',
    'xbox_only':      '#006600',
    'pc_only':        '#880088',
}

# ── GUI ────────────────────────────────────────────────────────────────────────

class ClassCompareApp:
    def __init__(self, root):
        self.root = root
        root.title("UE2 Klassen-Vergleich — Xbox vs PC")
        root.geometry("1100x700")

        self.xbox_dir = tk.StringVar()
        self.pc_dir   = tk.StringVar()
        self.filter_var = tk.StringVar()
        self.status_filter = tk.StringVar(value='alle')

        self.xbox_classes = {}
        self.pc_classes   = {}
        self.all_rows     = []

        self._build_ui()

    # ── UI-Aufbau ──────────────────────────────────────────────────────────────

    def _build_ui(self):
        top = ttk.Frame(self.root, padding=8)
        top.pack(fill='x')

        # Ordner-Auswahl
        dir_frame = ttk.LabelFrame(top, text="Ordner", padding=5)
        dir_frame.pack(fill='x', pady=(0, 6))
        dir_frame.columnconfigure(1, weight=1)

        ttk.Label(dir_frame, text="Xbox .u:").grid(row=0, column=0, sticky='w')
        ttk.Entry(dir_frame, textvariable=self.xbox_dir).grid(row=0, column=1, sticky='ew', padx=4)
        ttk.Button(dir_frame, text="…", width=3,
                   command=lambda: self._browse(self.xbox_dir)).grid(row=0, column=2)

        ttk.Label(dir_frame, text="PC .u:").grid(row=1, column=0, sticky='w', pady=(4,0))
        ttk.Entry(dir_frame, textvariable=self.pc_dir).grid(row=1, column=1, sticky='ew', padx=4, pady=(4,0))
        ttk.Button(dir_frame, text="…", width=3,
                   command=lambda: self._browse(self.pc_dir)).grid(row=1, column=2, pady=(4,0))

        # Buttons + Filter
        ctrl = ttk.Frame(top)
        ctrl.pack(fill='x', pady=(0, 4))

        ttk.Button(ctrl, text="▶ Scannen", command=self._start_scan).pack(side='left', padx=(0,6))
        ttk.Button(ctrl, text="💾 TSV speichern", command=self._save_tsv).pack(side='left', padx=(0,12))

        ttk.Label(ctrl, text="Filter:").pack(side='left')
        ttk.Entry(ctrl, textvariable=self.filter_var, width=20).pack(side='left', padx=4)
        self.filter_var.trace_add('write', lambda *_: self._apply_filter())

        ttk.Label(ctrl, text="Status:").pack(side='left', padx=(12,4))
        status_opts = ['alle','ok','ABSTRACT_ON_PC','abstract_fixed',
                       'super_differs','xbox_only','pc_only']
        cb = ttk.Combobox(ctrl, textvariable=self.status_filter,
                          values=status_opts, state='readonly', width=16)
        cb.pack(side='left')
        self.status_filter.trace_add('write', lambda *_: self._apply_filter())

        # Status-Legende
        leg = ttk.Frame(top)
        leg.pack(fill='x', pady=(0,4))
        for st, col in STATUS_COLORS.items():
            lbl = tk.Label(leg, text=f"■ {st}", fg=col, font=('Courier New', 8))
            lbl.pack(side='left', padx=6)

        # Tabelle
        cols = ('Klasse','Status','Xbox-Pkg','Xbox-Super','Xbox-Abstract',
                'PC-Pkg','PC-Super','PC-Abstract')
        self.tree = ttk.Treeview(self.root, columns=cols, show='headings',
                                 selectmode='browse')
        widths = [220, 130, 100, 160, 80, 100, 160, 80]
        for col, w in zip(cols, widths):
            self.tree.heading(col, text=col,
                              command=lambda c=col: self._sort_by(c))
            self.tree.column(col, width=w, minwidth=60)

        vsb = ttk.Scrollbar(self.root, orient='vertical',   command=self.tree.yview)
        hsb = ttk.Scrollbar(self.root, orient='horizontal', command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.pack(side='left', fill='both', expand=True)
        vsb.pack(side='right', fill='y')
        hsb.pack(side='bottom', fill='x')

        # Tag-Farben
        for st, col in STATUS_COLORS.items():
            self.tree.tag_configure(st, foreground=col)

        # Statusbar
        self.status_var = tk.StringVar(value="Bereit")
        ttk.Label(self.root, textvariable=self.status_var,
                  relief='sunken', anchor='w').pack(fill='x', side='bottom')

        self.progress = ttk.Progressbar(self.root, mode='indeterminate')
        self.progress.pack(fill='x', side='bottom')

    # ── Hilfsfunktionen ────────────────────────────────────────────────────────

    def _browse(self, var):
        d = filedialog.askdirectory()
        if d:
            var.set(d)

    def _start_scan(self):
        xb = self.xbox_dir.get().strip()
        pc = self.pc_dir.get().strip()
        if not xb or not pc:
            messagebox.showerror("Fehler", "Beide Ordner angeben!")
            return
        if not os.path.isdir(xb) or not os.path.isdir(pc):
            messagebox.showerror("Fehler", "Ordner nicht gefunden!")
            return

        self.progress.start()
        self.status_var.set("Scanne…")
        self.tree.delete(*self.tree.get_children())

        def worker():
            def cb(fn, i, n):
                self.root.after(0, lambda f=fn, x=i, t=n:
                    self.status_var.set(f"[{x+1}/{t}] {f}"))

            xb_cls = scan_u_dir(xb, lambda f,i,n: cb(f'Xbox: {f}',i,n))
            pc_cls = scan_u_dir(pc, lambda f,i,n: cb(f'PC:   {f}',i,n))
            self.root.after(0, lambda: self._on_scan_done(xb_cls, pc_cls))

        threading.Thread(target=worker, daemon=True).start()

    def _on_scan_done(self, xb_cls, pc_cls):
        self.progress.stop()
        self.xbox_classes = xb_cls
        self.pc_classes   = pc_cls

        all_names = sorted(set(xb_cls) | set(pc_cls))
        self.all_rows = []
        for nm in all_names:
            xb = xb_cls.get(nm)
            pc = pc_cls.get(nm)
            st = compute_status(xb, pc)
            self.all_rows.append({
                'Klasse':         nm,
                'Status':         st,
                'Xbox-Pkg':       xb['pkg']      if xb else '',
                'Xbox-Super':     xb['super']    if xb else '',
                'Xbox-Abstract':  str(xb['abstract']) if xb else '',
                'PC-Pkg':         pc['pkg']      if pc else '',
                'PC-Super':       pc['super']    if pc else '',
                'PC-Abstract':    str(pc['abstract']) if pc else '',
            })

        self._apply_filter()
        counts = {}
        for r in self.all_rows:
            counts[r['Status']] = counts.get(r['Status'], 0) + 1
        summary = '  '.join(f"{st}:{n}" for st, n in sorted(counts.items()))
        self.status_var.set(f"{len(self.all_rows)} Klassen  |  {summary}")

    def _apply_filter(self):
        self.tree.delete(*self.tree.get_children())
        text   = self.filter_var.get().lower()
        status = self.status_filter.get()

        for r in self.all_rows:
            if status != 'alle' and r['Status'] != status:
                continue
            if text and text not in r['Klasse'].lower() \
                    and text not in r['Xbox-Pkg'].lower() \
                    and text not in r['PC-Pkg'].lower():
                continue
            self.tree.insert('', 'end',
                values=(r['Klasse'], r['Status'],
                        r['Xbox-Pkg'], r['Xbox-Super'], r['Xbox-Abstract'],
                        r['PC-Pkg'],   r['PC-Super'],   r['PC-Abstract']),
                tags=(r['Status'],))

    def _sort_by(self, col):
        items = [(self.tree.set(k, col), k) for k in self.tree.get_children()]
        items.sort()
        for i, (_, k) in enumerate(items):
            self.tree.move(k, '', i)

    def _save_tsv(self):
        if not self.all_rows:
            messagebox.showwarning("Leer", "Zuerst scannen!")
            return
        path = filedialog.asksaveasfilename(
            defaultextension='.tsv',
            filetypes=[('TSV', '*.tsv'), ('Alle', '*.*')])
        if not path:
            return
        cols = ['Klasse','Status','Xbox-Pkg','Xbox-Super','Xbox-Abstract',
                'PC-Pkg','PC-Super','PC-Abstract']
        with open(path, 'w', encoding='utf-8') as f:
            f.write('\t'.join(cols) + '\n')
            for r in self.all_rows:
                f.write('\t'.join(r[c] for c in cols) + '\n')
        messagebox.showinfo("Gespeichert", path)


def main():
    root = tk.Tk()
    app = ClassCompareApp(root)
    root.mainloop()

if __name__ == '__main__':
    main()
