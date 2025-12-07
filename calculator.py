#!/usr/bin/env python3
"""
calculator.py - Comprehensive scientific calculator with a Tkinter GUI.

Place this file and run:
  python calculator.py

No external dependencies required (uses Python standard library).
"""

import tkinter as tk
from tkinter import ttk, messagebox
import math
import ast
import operator
import sys
import traceback
import re
import os
import json
from tkinter import filedialog

# --- Safe evaluator using AST ---
class SafeEvaluator:
    """Evaluate math expressions safely using AST and a whitelist."""
    def __init__(self):
        # Allowed binary operators
        self._binops = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
            ast.Pow: operator.pow,
            ast.Mod: operator.mod,
            ast.FloorDiv: operator.floordiv,
        }
        # Allowed unary operators
        self._unaryops = {
            ast.UAdd: operator.pos,
            ast.USub: operator.neg,
        }
        # Whitelisted functions mapped to math module
        self._functions = {
            'sin': math.sin,
            'cos': math.cos,
            'tan': math.tan,
            'asin': math.asin,
            'acos': math.acos,
            'atan': math.atan,
            'sinh': math.sinh,
            'cosh': math.cosh,
            'tanh': math.tanh,
            'log': lambda x: math.log10(x),
            'ln': math.log,
            'log2': math.log2,
            'sqrt': math.sqrt,
            'exp': math.exp,
            'abs': abs,
            'fact': math.factorial,
            'factorial': math.factorial,
            'floor': math.floor,
            'ceil': math.ceil,
            'round': round,
            'deg': math.degrees,
            'rad': math.radians,
            'pow': pow,
            'max': max,
            'min': min,
        }
        # Constants
        self._names = {
            'pi': math.pi,
            'e': math.e,
        }
    def eval(self, expr):
        # Normalize
        expr = expr.strip()
        if not expr:
            raise ValueError('Empty expression')
        # allow caret as exponent
        expr = expr.replace('^', '**')
        # remove spaces for easier processing
        expr = expr.replace(' ', '')

        # Insert implicit multiplication in common cases:
        #  - number followed by '(' or letter -> 2( or 2pi -> 2*(, 2*pi
        #  - ')' followed by '(' or letter or digit -> )( or )2 -> )*( or )*2
        #  - letter (constant) followed by digit or letter -> pi2 -> pi*2
        # We avoid inserting between a function name and '(', so patterns do not touch letter->'('
        expr = re.sub(r'(\d)(?=\()', r'\1*', expr)
        expr = re.sub(r'(\d)(?=[A-Za-z])', r'\1*', expr)
        expr = re.sub(r'(\))(?=[A-Za-z0-9\(])', r'\1*', expr)
        # insert * between full identifiers and digits or other identifiers (don't split within a name)
        expr = re.sub(r'([A-Za-z]+)(?=\d)', r'\1*', expr)

        # Preprocess percent: replace 'number%' with '(number/100)'
        # Use regex so we only replace trailing percent on numbers (not modulo operator usage)
        expr = re.sub(r'(\d+(\.\d+)?)\%', r'(\1/100)', expr)

        # Auto-close unbalanced parentheses by appending required ')'
        open_par = expr.count('(')
        close_par = expr.count(')')
        if open_par > close_par:
            expr = expr + (')' * (open_par - close_par))

        # Parse
        node = ast.parse(expr, mode='eval')
        return self._eval(node.body)

    def _eval(self, node):
        if isinstance(node, ast.BinOp):
            left = self._eval(node.left)
            right = self._eval(node.right)
            op_type = type(node.op)
            if op_type in self._binops:
                return self._binops[op_type](left, right)
            raise ValueError(f'Unsupported binary operator: {op_type.__name__}')
        elif isinstance(node, ast.UnaryOp):
            operand = self._eval(node.operand)
            op_type = type(node.op)
            if op_type in self._unaryops:
                return self._unaryops[op_type](operand)
            raise ValueError('Unsupported unary operator')
        elif isinstance(node, ast.Constant):  # Python 3.8+
            if isinstance(node.value, (int, float)):
                return node.value
            raise ValueError('Unsupported constant type')
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                fname = node.func.id
                if fname in self._functions:
                    args = [self._eval(arg) for arg in node.args]
                    return self._functions[fname](*args)
            raise ValueError(f'Unsupported function call: {ast.dump(node.func)}')
        elif isinstance(node, ast.Name):
            if node.id in self._names:
                return self._names[node.id]
            raise ValueError(f'Unknown identifier: {node.id}')
        elif isinstance(node, ast.Expr):
            return self._eval(node.value)
        elif isinstance(node, ast.Tuple):
            return tuple(self._eval(elt) for elt in node.elts)
        else:
            raise ValueError(f'Unsupported expression: {ast.dump(node)}')

# --- GUI Application ---
class CalculatorApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Comprehensive Calculator")
        # allow resizing
        self.resizable(True, True)
        # data file for persistence
        self._data_file = os.path.join(os.path.dirname(__file__), 'calculator_data.json')
        self.eval_engine = SafeEvaluator()
        self.memory = 0.0
        self.history = []  # list of (expr, result)
        # Initialize all GUI widgets
        self._build_ui()
        self._bind_keys()
        # load persisted data (history, memory, theme, geometry)
        try:
            self._load_data()
        except Exception:
            pass
        # ensure we save on exit
        try:
            self.protocol('WM_DELETE_WINDOW', self._on_close)
        except Exception:
            pass

    def _build_ui(self):
        pad = 6
        main = ttk.Frame(self, padding=pad)
        main.grid(row=0, column=0, sticky='nsew')
        # allow root window to expand the main frame and history frame
        try:
            self.columnconfigure(0, weight=3)
            self.columnconfigure(1, weight=1)
            self.rowconfigure(0, weight=1)
        except Exception:
            pass

        # Display
        self.display_var = tk.StringVar()
        display = ttk.Entry(main, textvariable=self.display_var, font=('Consolas', 18), justify='right', width=28)
        display.grid(row=0, column=0, columnspan=6, pady=(0,8), sticky='ew')
        display.focus_set()
        # keep reference for theme toggling
        self.display_widget = display

        # Result label
        self.result_var = tk.StringVar()
        result_label = ttk.Label(main, textvariable=self.result_var, font=('Consolas', 10), foreground='blue')
        result_label.grid(row=1, column=0, columnspan=6, sticky='ew', pady=(0,8))
        self.result_label_widget = result_label
        # clicking result should insert it into input and copy to clipboard
        self.result_label_widget.bind('<Button-1>', lambda e: self._use_result())

        # Buttons layout
        btn_cfg = {'width':6, 'padx':2, 'pady':2}
        buttons = [
            ('MC',1,0), ('MR',1,1), ('M+',1,2), ('M-',1,3), ('(',1,4), (')',1,5),
            ('7',2,0), ('8',2,1), ('9',2,2), ('/',2,3), ('sqrt',2,4), ('^',2,5),
            ('4',3,0), ('5',3,1), ('6',3,2), ('*',3,3), ('log',3,4), ('ln',3,5),
            ('1',4,0), ('2',4,1), ('3',4,2), ('-',4,3), ('sin',4,4), ('cos',4,5),
            ('0',5,0), ('.',5,1), ('%',5,2), ('+',5,3), ('tan',5,4), ('exp',5,5),
            ('±',6,0), ('fact',6,1), ('ans',6,2), ('←',6,3), ('C',6,4), ('=',6,5),
        ]
        for (text,r,c) in buttons:
            # use ttk.Button with a unified Calc.TButton style so native look is preserved
            b = ttk.Button(main, text=text, width=btn_cfg['width'], command=lambda t=text: self._on_button(t), style='Calc.TButton')
            # keep reference for theming and focus management
            if not hasattr(self, 'buttons'):
                self.buttons = []
            self.buttons.append(b)
            b.grid(row=r+1, column=c, padx=btn_cfg['padx'], pady=btn_cfg['pady'], sticky='nsew')

        # allow columns/rows to expand when window is resized
        for i in range(6):
            main.columnconfigure(i, weight=1)
        for i in range(8):
            main.rowconfigure(i, weight=1)

        # History box
        hist_frame = ttk.Frame(self, padding=pad)
        hist_frame.grid(row=0, column=1, sticky='nsew')
        # placeholder label (italic) shown until history has items
        self.hist_placeholder = ttk.Label(hist_frame, text="History will be here", font=('Consolas', 10, 'italic'))
        self.hist_placeholder.grid(row=1, column=0, pady=(4,0))
        self.hist_list = tk.Listbox(hist_frame, height=18, width=28)
        self.hist_list.grid(row=2, column=0, pady=(4,0), sticky='nsew')
        self.hist_list.bind('<Double-Button-1>', self._on_history_double)
        ttk.Button(hist_frame, text="Clear History", command=self._clear_history).grid(row=3, column=0, pady=(6,0))
        # export/import
        ttk.Button(hist_frame, text="Export", command=self._export_history).grid(row=4, column=0, pady=(6,0))
        ttk.Button(hist_frame, text="Import", command=self._import_history).grid(row=5, column=0, pady=(6,0))
        # Dark mode toggle
        self.dark_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(hist_frame, text='Dark Mode', variable=self.dark_var, command=self._apply_theme).grid(row=6, column=0, pady=(6,0))
        # configure hist_frame expansion
        try:
            hist_frame.columnconfigure(0, weight=1)
            hist_frame.rowconfigure(2, weight=1)
        except Exception:
            pass

        # Right-click menu for display and result label
        self._make_context_menu(display)
        self._make_context_menu(self.result_label_widget)
        # create styles for buttons to support theme switching
        style = ttk.Style()
        # save original theme and style lookups so we can fully restore later
        try:
            self._original_theme = style.theme_use()
        except Exception:
            self._original_theme = None
        try:
            self._orig_button_bg = style.lookup('TButton', 'background')
        except Exception:
            self._orig_button_bg = None
        try:
            self._orig_button_fg = style.lookup('TButton', 'foreground')
        except Exception:
            self._orig_button_fg = None
        # Configure a calculator button style with consistent padding/font/relief
        try:
            style.configure('Calc.TButton', padding=(6, 4), font=('Consolas', 12), relief='raised')
            # ensure entry font/padding is consistent too
            style.configure('TEntry', font=('Consolas', 18), padding=4)
        except Exception:
            pass

    def _make_context_menu(self, widget):
        menu = tk.Menu(self, tearoff=0)
        # Decide copy/paste target depending on widget type
        if isinstance(widget, ttk.Entry) or getattr(widget, 'winfo_class', lambda: '')() == 'Entry':
            menu.add_command(label="Copy", command=lambda: self._copy_display())
            menu.add_command(label="Paste", command=lambda: self._paste_display())
        else:
            # result label or other widgets: copy result
            menu.add_command(label="Copy", command=lambda: self._copy_result())
        # If widget is the result label, copy result; if it's the display Entry, copy/paste
        def _popup(e):
            try:
                menu.tk_popup(e.x_root, e.y_root)
            finally:
                menu.grab_release()
        widget.bind("<Button-3>", _popup)

    def _apply_theme(self):
        style = ttk.Style()
        # Try a theme that allows styling
        try:
            style.theme_use('clam')
        except Exception:
            pass

        try:
            if self.dark_var.get():
                # Dark theme colors
                entry_bg = '#333333'
                entry_fg = 'white'
                label_bg = '#333333'
                label_fg = 'white'
                button_bg = '#444444'
                button_fg = 'white'
                hist_bg = '#222222'
                hist_fg = 'white'
            else:
                # Light theme: restore original ttk theme and style lookups where possible
                try:
                    if getattr(self, '_original_theme', None):
                        style.theme_use(self._original_theme)
                except Exception:
                    pass
                entry_bg = 'white'
                entry_fg = 'black'
                label_bg = 'SystemButtonFace'
                label_fg = 'black'
                # try to use the originally looked-up values if present
                button_bg = self._orig_button_bg or 'SystemButtonFace'
                button_fg = self._orig_button_fg or 'black'
                hist_bg = 'white'
                hist_fg = 'black'

            # Configure common ttk styles (both modes share this call but with mode values set above)
            try:
                style.configure('TEntry', fieldbackground=entry_bg, foreground=entry_fg)
            except Exception:
                pass
            try:
                style.configure('TLabel', background=label_bg, foreground=label_fg)
            except Exception:
                pass
            # Configure the calculator button style (keep padding consistent)
            try:
                style.configure('Calc.TButton', background=button_bg, foreground=button_fg, font=('Consolas', 12), padding=(6,4))
                # map active/background states to keep appearance stable
                try:
                    style.map('Calc.TButton', background=[('active', button_bg)], foreground=[('active', button_fg)])
                except Exception:
                    pass
            except Exception:
                pass

            # Apply to widgets directly when necessary
            try:
                self.display_widget.configure(background=entry_bg, foreground=entry_fg)
            except Exception:
                pass
            try:
                self.result_label_widget.configure(background=label_bg, foreground=label_fg)
            except Exception:
                pass
            try:
                self.hist_list.configure(bg=hist_bg, fg=hist_fg)
            except Exception:
                pass

            # Update each button for both ttk and tk compatibility
            for b in getattr(self, 'buttons', []):
                # buttons are tk.Button instances: set bg/fg and font consistently
                    try:
                        # ensure buttons use the unified Calc.TButton style
                        b.configure(style='Calc.TButton')
                    except Exception:
                        pass
        except Exception:
            pass

    def _copy_display(self):
        try:
            self.clipboard_clear()
            # if Entry has selection, copy that; otherwise copy full display
            try:
                sel = self.display_widget.selection_get()
            except Exception:
                sel = None
            if sel:
                self.clipboard_append(sel)
            else:
                self.clipboard_append(self.display_var.get())
        except Exception:
            pass

    def _paste_display(self):
        try:
            txt = self.selection_get(selection='CLIPBOARD')
            self.display_var.set(self.display_var.get() + txt)
        except Exception:
            pass

    def _copy_result(self):
        try:
            self.clipboard_clear()
            self.clipboard_append(self.result_var.get())
        except Exception:
            pass

    def _use_result(self):
        """Insert the current result into the input display and copy to clipboard."""
        val = self.result_var.get()
        if not val:
            return
        try:
            # put into display
            self.display_var.set(val)
            # copy to clipboard (like Ctrl+C)
            self.clipboard_clear()
            self.clipboard_append(val)
            # set focus to entry so user can edit
            try:
                self.display_widget.focus_set()
                self.display_widget.icursor(tk.END)
            except Exception:
                pass
            # also update memory variable (store into calculator memory as convenience)
            try:
                # try to parse numeric and store
                self.memory = float(val)
                self.result_var.set(f"{val}")
            except Exception:
                pass
        except Exception:
            pass

    def _bind_keys(self):
        # Bind only control keys; let the Entry widget handle character input
        self.bind('<Return>', lambda e: self._on_button('='))
        self.bind('<KP_Enter>', lambda e: self._on_button('='))
        self.bind('<Escape>', lambda e: self._on_button('C'))
        self.bind('<Up>', self._history_up)
        self.bind('<Down>', self._history_down)
        # Copy shortcut: copy selection or result
        self.bind('<Control-c>', self._on_copy_shortcut)
        self.bind('<Control-C>', self._on_copy_shortcut)

    def _on_copy_shortcut(self, event=None):
        # If display has focus or selection, copy that; otherwise copy result
        try:
            focused = self.focus_get()
            if focused == self.display_widget or (hasattr(self.display_widget, 'selection_get') and self.display_widget.selection_present()):
                self._copy_display()
            else:
                self._copy_result()
        except Exception:
            try:
                self._copy_result()
            except Exception:
                pass

    def _export_history(self):
        try:
            path = filedialog.asksaveasfilename(defaultextension='.json', filetypes=[('JSON', '*.json')])
            if not path:
                return
            data = {'history': [(e, r) for (e, r) in self.history]}
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    def _import_history(self):
        try:
            path = filedialog.askopenfilename(filetypes=[('JSON', '*.json')])
            if not path:
                return
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            hist = data.get('history', [])
            # replace current history
            self.history.clear()
            self.hist_list.delete(0, tk.END)
            # imported history assumed oldest-first; populate according to order toggle
            if self.order_newest_var.get():
                for item in reversed(hist):
                    expr, res = item
                    self.history.insert(0, (expr, res))
                    disp = self._format_value(res)
                    self.hist_list.insert(0, f"{expr} = {disp}")
            else:
                for item in hist:
                    expr, res = item
                    self.history.append((expr, res))
                    disp = self._format_value(res)
                    self.hist_list.insert(tk.END, f"{expr} = {disp}")
            try:
                if getattr(self, 'hist_placeholder', None):
                    self.hist_placeholder.grid_forget()
            except Exception:
                pass
            try:
                self._save_data()
            except Exception:
                pass
        except Exception:
            pass

    # --- Persistence: load/save history and settings ---
    def _load_data(self):
        if not os.path.isfile(self._data_file):
            return
        try:
            with open(self._data_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception:
            return
        try:
            hist = data.get('history', [])
            # detect saved order flag
            saved_order_newest = data.get('order_newest', True)
            self.order_newest_var.set(bool(saved_order_newest))
            # history stored as list of [expr, res]
            if self.order_newest_var.get():
                # saved is oldest-first; we will insert so newest is at 0
                for item in reversed(hist):
                    expr, res = item
                    self.history.insert(0, (expr, res))
                    disp = self._format_value(res)
                    self.hist_list.insert(0, f"{expr} = {disp}")
            else:
                # show oldest first: insert in order
                for item in hist:
                    expr, res = item
                    self.history.append((expr, res))
                    disp = self._format_value(res)
                    self.hist_list.insert(tk.END, f"{expr} = {disp}")
            if self.history:
                try:
                    if getattr(self, 'hist_placeholder', None):
                        self.hist_placeholder.grid_forget()
                except Exception:
                    pass
        except Exception:
            pass
        try:
            if 'memory' in data:
                self.memory = data['memory']
        except Exception:
            pass
        try:
            if 'dark' in data:
                self.dark_var.set(bool(data.get('dark', False)))
                self._apply_theme()
        except Exception:
            pass
        try:
            geo = data.get('geometry')
            if geo:
                try:
                    self.geometry(geo)
                except Exception:
                    pass
        except Exception:
            pass

    def _save_data(self):
        data = {}
        try:
            # save history oldest-first so file is easier to read; convert depending on order
            if self.order_newest_var.get():
                # history is newest-first internally; reverse to save oldest-first
                data['history'] = list(reversed([(e, r) for (e, r) in self.history]))
            else:
                data['history'] = [(e, r) for (e, r) in self.history]
            data['memory'] = self.memory
            data['dark'] = bool(self.dark_var.get())
            data['order_newest'] = bool(self.order_newest_var.get())
            try:
                data['geometry'] = self.geometry()
            except Exception:
                data['geometry'] = None
            with open(self._data_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    def _on_close(self):
        try:
            self._save_data()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            try:
                self.quit()
            except Exception:
                pass

    def _format_value(self, v):
        """Format numeric values: drop trailing .0 for integers."""
        try:
            if isinstance(v, float):
                if v.is_integer():
                    return str(int(v))
                return str(v)
            return str(v)
        except Exception:
            return str(v)

    def _on_history_double(self, event):
        sel = self.hist_list.curselection()
        if sel:
            idx = sel[0]
            expr, res = self.history[idx]
            self.display_var.set(expr)
            self.result_var.set(self._format_value(res))

    def _on_history_right_click(self, event):
        try:
            widget = event.widget
            idx = widget.nearest(event.y)
            if idx < 0:
                return
            # select the clicked item
            widget.selection_clear(0, tk.END)
            widget.selection_set(idx)
            expr, res = self.history[idx]
            menu = tk.Menu(self, tearoff=0)
            menu.add_command(label='Copy', command=lambda: self.clipboard_append(self._format_value(res)))
            menu.add_command(label='Insert', command=lambda: self.display_widget.insert(tk.INSERT, expr))
            def _del():
                try:
                    # remove from history and listbox
                    del self.history[idx]
                    widget.delete(idx)
                    if not self.history and getattr(self, 'hist_placeholder', None):
                        self.hist_placeholder.grid()
                    try:
                        self._save_data()
                    except Exception:
                        pass
                except Exception:
                    pass
            menu.add_command(label='Delete', command=_del)
            menu.tk_popup(event.x_root, event.y_root)
        except Exception:
            pass

    def _clear_history(self):
        self.history.clear()
        self.hist_list.delete(0, tk.END)
        # show placeholder again
        try:
            if getattr(self, 'hist_placeholder', None):
                self.hist_placeholder.grid()
        except Exception:
            pass
        try:
            self._save_data()
        except Exception:
            pass

    def _rebuild_history_display(self, *_):
        # rebuild the listbox display according to the order toggle and active filter
        self.hist_list.delete(0, tk.END)
        if not self.history:
            try:
                if getattr(self, 'hist_placeholder', None):
                    self.hist_placeholder.grid()
            except Exception:
                pass
            return
        try:
            show = []
            for (e, r) in self.history:
                show.append((e, r))
            if self.order_newest_var.get():
                # history is stored newest-first, so iterate directly
                items = show
            else:
                # show oldest-first: reverse
                items = list(reversed(show))
            # apply filter
            q = self.hist_search_var.get().lower().strip() if getattr(self, 'hist_search_var', None) else ''
            for (e, r) in items:
                if q and q not in e.lower() and q not in str(r).lower():
                    continue
                self.hist_list.insert(tk.END, f"{e} = {self._format_value(r)}")
        except Exception:
            pass

    def _filter_history(self):
        self._rebuild_history_display()

    def _history_up(self, event=None):
        if self.history:
            last_expr, last_res = self.history[-1]
            self.display_var.set(last_expr)

    def _history_down(self, event=None):
        if self.history:
            last_expr, last_res = self.history[-1]
            self.display_var.set(last_expr)

    def _on_button(self, label):
        cur = self.display_var.get()
        if label == 'C':
            self.display_var.set('')
            self.result_var.set('')
        elif label == '←':
            try:
                # delete at current insert position
                pos = self.display_widget.index(tk.INSERT)
                if pos > 0:
                    self.display_widget.delete(pos-1)
                else:
                    # fallback
                    self.display_var.set(cur[:-1])
            except Exception:
                self.display_var.set(cur[:-1])
        elif label == '=':
            self._evaluate()
        elif label == 'ans':
            if self.history:
                try:
                    self.display_widget.insert(tk.INSERT, str(self.history[-1][1]))
                except Exception:
                    self.display_var.set(cur + str(self.history[-1][1]))
        elif label == 'MC':
            self.memory = 0.0
            self.result_var.set('Memory cleared')
        elif label == 'MR':
            try:
                self.display_widget.insert(tk.INSERT, str(self.memory))
            except Exception:
                self.display_var.set(cur + str(self.memory))
        elif label == 'M+':
            try:
                val = self._safe_eval(cur) if cur.strip() else 0.0
                # keep numeric memory but format display
                try:
                    num = float(val)
                except Exception:
                    num = val
                if isinstance(num, float) and num.is_integer():
                    num = int(num)
                try:
                    self.memory += float(num)
                except Exception:
                    # fallback: store non-numeric
                    self.memory = num
                self.result_var.set(f"Memory: {self._format_value(self.memory)}")
            except Exception as e:
                self.result_var.set('Error')
        elif label == 'M-':
            try:
                val = self._safe_eval(cur) if cur.strip() else 0.0
                try:
                    num = float(val)
                except Exception:
                    num = val
                if isinstance(num, float) and num.is_integer():
                    num = int(num)
                try:
                    self.memory -= float(num)
                except Exception:
                    self.memory = num
                self.result_var.set(f"Memory: {self._format_value(self.memory)}")
            except Exception:
                self.result_var.set('Error')
        elif label == '±':
            if cur.startswith('-'):
                self.display_var.set(cur[1:])
            else:
                self.display_var.set('-' + cur)
        else:
            # map ^ to **, sqrt => sqrt(
            insert = label
            if label == '^':
                insert = '**'
            elif label in ('sqrt', 'log', 'ln', 'sin', 'cos', 'tan', 'exp', 'fact'):
                insert = f"{label}("
            elif label == '%':
                insert = '%'
            elif label == 'pi':
                insert = 'pi'
            try:
                self.display_widget.insert(tk.INSERT, insert)
            except Exception:
                self.display_var.set(cur + insert)
        # ensure Entry keeps focus so BackSpace and typing work
        try:
            self.display_widget.focus_set()
        except Exception:
            pass

    def _evaluate(self):
        expr = self.display_var.get().strip()
        if not expr:
            return
        try:
            res = self._safe_eval(expr)
            # format result for display
            disp = self._format_value(res)
            self.result_var.set(disp)
            # insert newest at top
            self.history.insert(0, (expr, res))
            # remove placeholder if present
            try:
                if getattr(self, 'hist_placeholder', None):
                    self.hist_placeholder.grid_forget()
            except Exception:
                pass
            self.hist_list.insert(0, f"{expr} = {disp}")
            try:
                self._save_data()
            except Exception:
                pass
        except Exception as e:
            self.result_var.set("Error")
            # Optionally show more details on debug mode
            # print(traceback.format_exc())

    def _safe_eval(self, expr):
        # Replace implicit power notation like x^y already handled on typing.
        try:
            return self.eval_engine.eval(expr)
        except Exception as e:
            raise

def main():
    app = CalculatorApp()
    app.mainloop()

if __name__ == '__main__':
    main()