import tkinter as tk
from tkinter import ttk, messagebox, font
import json
import os
from datetime import datetime, date
import calendar

DATA_FILE = "users_data.json"

MONTHS_UA = [
    "Січень","Лютий","Березень","Квітень","Травень","Червень",
    "Липень","Серпень","Вересень","Жовтень","Листопад","Грудень"
]

BG = "#1a1a2e"
BG2 = "#16213e"
BG3 = "#0f3460"
ACCENT = "#e94560"
ACCENT2 = "#53d8fb"
TEXT = "#eaeaea"
TEXT2 = "#a0a0b0"
GREEN = "#4caf50"
BLUE = "#2196f3"
YELLOW = "#ffb300"
WHITE = "#ffffff"


def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def compute_stats(work_days, year=None, month=None):
    total_days = total_hours = days_12 = days_8 = days_other = 0
    for key, hours in work_days.items():
        try:
            d = datetime.strptime(key, "%Y-%m-%d").date()
        except:
            continue
        if year and d.year != year:
            continue
        if month and d.month != month:
            continue
        total_days += 1
        total_hours += hours
        if hours == 12:
            days_12 += 1
        elif hours == 8:
            days_8 += 1
        else:
            days_other += 1
    avg = round(total_hours / total_days, 1) if total_days > 0 else 0
    return total_days, total_hours, days_12, days_8, days_other, avg


class AdminPanel(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("🛡 Адмін-панель бота")
        self.geometry("1200x750")
        self.configure(bg=BG)
        self.resizable(True, True)
        self.selected_uid = None
        self.cal_year = date.today().year
        self.cal_month = date.today().month
        self._build_ui()
        self.refresh_users()

    def _build_ui(self):
        title_frame = tk.Frame(self, bg=BG, pady=10)
        title_frame.pack(fill="x", padx=20)
        tk.Label(
            title_frame, text="🛡  АДМІН-ПАНЕЛЬ БОТА", bg=BG, fg=ACCENT,
            font=("Segoe UI", 18, "bold")
        ).pack(side="left")
        self.status_label = tk.Label(
            title_frame, text="", bg=BG, fg=TEXT2, font=("Segoe UI", 10)
        )
        self.status_label.pack(side="right")

        main = tk.Frame(self, bg=BG)
        main.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        left = tk.Frame(main, bg=BG2, width=320)
        left.pack(side="left", fill="y", padx=(0, 10))
        left.pack_propagate(False)

        right = tk.Frame(main, bg=BG2)
        right.pack(side="left", fill="both", expand=True)

        self._build_left(left)
        self._build_right(right)

    def _build_left(self, parent):
        hdr = tk.Frame(parent, bg=BG3, pady=8, padx=12)
        hdr.pack(fill="x")
        tk.Label(hdr, text="👥 Учасники", bg=BG3, fg=ACCENT2, font=("Segoe UI", 12, "bold")).pack(side="left")
        self.user_count_label = tk.Label(hdr, text="", bg=BG3, fg=TEXT2, font=("Segoe UI", 10))
        self.user_count_label.pack(side="right")

        search_frame = tk.Frame(parent, bg=BG2, pady=6, padx=8)
        search_frame.pack(fill="x")
        tk.Label(search_frame, text="🔍", bg=BG2, fg=TEXT2, font=("Segoe UI", 11)).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace("w", lambda *a: self.filter_users())
        search_entry = tk.Entry(
            search_frame, textvariable=self.search_var, bg=BG3, fg=TEXT,
            insertbackground=TEXT, relief="flat", font=("Segoe UI", 10), bd=4
        )
        search_entry.pack(side="left", fill="x", expand=True, padx=4)

        list_frame = tk.Frame(parent, bg=BG2)
        list_frame.pack(fill="both", expand=True, padx=8, pady=4)

        scrollbar = tk.Scrollbar(list_frame, bg=BG3, troughcolor=BG2, relief="flat")
        scrollbar.pack(side="right", fill="y")

        self.user_listbox = tk.Listbox(
            list_frame, bg=BG2, fg=TEXT, font=("Segoe UI", 11),
            selectbackground=BG3, selectforeground=ACCENT2,
            relief="flat", bd=0, activestyle="none",
            yscrollcommand=scrollbar.set, cursor="hand2"
        )
        self.user_listbox.pack(fill="both", expand=True)
        scrollbar.config(command=self.user_listbox.yview)
        self.user_listbox.bind("<<ListboxSelect>>", self.on_user_select)

        btn_frame = tk.Frame(parent, bg=BG2, pady=8, padx=8)
        btn_frame.pack(fill="x")
        self._btn(btn_frame, "🔄 Оновити", self.refresh_users, ACCENT2).pack(fill="x", pady=2)
        self._btn(btn_frame, "🗑 Видалити користувача", self.delete_user, ACCENT).pack(fill="x", pady=2)

    def _build_right(self, parent):
        self.notebook = ttk.Notebook(parent)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=8)

        style = ttk.Style()
        style.theme_use("default")
        style.configure("TNotebook", background=BG2, borderwidth=0)
        style.configure("TNotebook.Tab", background=BG3, foreground=TEXT2, padding=[12, 6], font=("Segoe UI", 10))
        style.map("TNotebook.Tab", background=[("selected", ACCENT)], foreground=[("selected", WHITE)])

        self.tab_profile = tk.Frame(self.notebook, bg=BG2)
        self.tab_calendar = tk.Frame(self.notebook, bg=BG2)
        self.tab_stats = tk.Frame(self.notebook, bg=BG2)
        self.tab_all = tk.Frame(self.notebook, bg=BG2)

        self.notebook.add(self.tab_profile, text="👤 Профіль")
        self.notebook.add(self.tab_calendar, text="📅 Календар")
        self.notebook.add(self.tab_stats, text="📊 Статистика")
        self.notebook.add(self.tab_all, text="📋 Всі записи")

        self._build_tab_profile()
        self._build_tab_calendar()
        self._build_tab_stats()
        self._build_tab_all()

    def _build_tab_profile(self):
        f = self.tab_profile
        self.profile_frame = tk.Frame(f, bg=BG2)
        self.profile_frame.pack(fill="both", expand=True, padx=20, pady=20)
        self._show_empty(self.profile_frame, "Оберіть користувача зі списку")

    def _build_tab_calendar(self):
        f = self.tab_calendar
        nav = tk.Frame(f, bg=BG2)
        nav.pack(fill="x", padx=10, pady=8)
        self._btn(nav, "◀", self.cal_prev, BG3).pack(side="left", padx=4)
        self.cal_label = tk.Label(nav, text="", bg=BG2, fg=ACCENT2, font=("Segoe UI", 13, "bold"))
        self.cal_label.pack(side="left", padx=10)
        self._btn(nav, "▶", self.cal_next, BG3).pack(side="left", padx=4)

        self.cal_frame = tk.Frame(f, bg=BG2)
        self.cal_frame.pack(fill="both", expand=True, padx=10, pady=4)
        self._show_empty(self.cal_frame, "Оберіть користувача")

    def _build_tab_stats(self):
        f = self.tab_stats
        filter_frame = tk.Frame(f, bg=BG2)
        filter_frame.pack(fill="x", padx=15, pady=10)
        tk.Label(filter_frame, text="Рік:", bg=BG2, fg=TEXT2, font=("Segoe UI", 10)).pack(side="left")
        self.stats_year_var = tk.StringVar(value=str(date.today().year))
        year_spin = tk.Spinbox(
            filter_frame, from_=2020, to=2035, textvariable=self.stats_year_var,
            bg=BG3, fg=TEXT, buttonbackground=BG3, relief="flat",
            font=("Segoe UI", 10), width=6, command=self.update_stats
        )
        year_spin.pack(side="left", padx=6)
        tk.Label(filter_frame, text="Місяць:", bg=BG2, fg=TEXT2, font=("Segoe UI", 10)).pack(side="left", padx=(10,0))
        self.stats_month_var = tk.StringVar(value="0")
        months = ["Весь рік"] + MONTHS_UA
        month_cb = ttk.Combobox(
            filter_frame, textvariable=self.stats_month_var,
            values=[str(i) for i in range(13)], state="readonly", width=4
        )
        months_display = ttk.Combobox(
            filter_frame, values=months, state="readonly", width=14,
            font=("Segoe UI", 10)
        )
        months_display.current(0)
        months_display.pack(side="left", padx=6)
        months_display.bind("<<ComboboxSelected>>", lambda e: self._on_month_select(months_display.current()))

        self._btn(filter_frame, "Показати", self.update_stats, ACCENT2).pack(side="left", padx=10)

        self.stats_frame = tk.Frame(f, bg=BG2)
        self.stats_frame.pack(fill="both", expand=True, padx=15, pady=5)
        self._show_empty(self.stats_frame, "Оберіть користувача")
        self._stats_month_index = 0

    def _on_month_select(self, idx):
        self._stats_month_index = idx
        self.update_stats()

    def _build_tab_all(self):
        f = self.tab_all
        hdr = tk.Frame(f, bg=BG2)
        hdr.pack(fill="x", padx=10, pady=8)
        tk.Label(hdr, text="Всі відпрацьовані дні користувача", bg=BG2, fg=ACCENT2, font=("Segoe UI", 11, "bold")).pack(side="left")
        self._btn(hdr, "✏️ Редагувати", self.edit_selected_day, BLUE).pack(side="right", padx=4)
        self._btn(hdr, "🗑 Видалити день", self.delete_selected_day, ACCENT).pack(side="right", padx=4)

        cols = ("date", "weekday", "hours", "type")
        self.all_tree = ttk.Treeview(f, columns=cols, show="headings", height=20)
        self.all_tree.heading("date", text="Дата")
        self.all_tree.heading("weekday", text="День тижня")
        self.all_tree.heading("hours", text="Годин")
        self.all_tree.heading("type", text="Тип зміни")
        self.all_tree.column("date", width=110, anchor="center")
        self.all_tree.column("weekday", width=130, anchor="center")
        self.all_tree.column("hours", width=80, anchor="center")
        self.all_tree.column("type", width=120, anchor="center")

        style = ttk.Style()
        style.configure("Treeview", background=BG3, foreground=TEXT, fieldbackground=BG3,
                        font=("Segoe UI", 10), rowheight=28)
        style.configure("Treeview.Heading", background=BG, foreground=ACCENT2,
                        font=("Segoe UI", 10, "bold"))
        style.map("Treeview", background=[("selected", ACCENT)])

        sb = tk.Scrollbar(f, command=self.all_tree.yview, bg=BG3, troughcolor=BG2, relief="flat")
        self.all_tree.configure(yscrollcommand=sb.set)
        self.all_tree.pack(side="left", fill="both", expand=True, padx=(10,0), pady=(0,10))
        sb.pack(side="left", fill="y", pady=(0,10))

    def _btn(self, parent, text, command, color):
        return tk.Button(
            parent, text=text, command=command, bg=color, fg=WHITE,
            font=("Segoe UI", 9, "bold"), relief="flat", cursor="hand2",
            padx=10, pady=5, activebackground=BG, activeforeground=WHITE
        )

    def _show_empty(self, parent, msg):
        for w in parent.winfo_children():
            w.destroy()
        tk.Label(parent, text=msg, bg=BG2, fg=TEXT2, font=("Segoe UI", 12)).pack(expand=True)

    def refresh_users(self):
        self.data = load_data()
        self.filter_users()
        self.user_count_label.config(text=f"{len(self.data)} осіб")
        self.set_status(f"Оновлено: {datetime.now().strftime('%H:%M:%S')}")

    def filter_users(self):
        query = self.search_var.get().lower()
        self.user_listbox.delete(0, "end")
        self.uid_map = {}
        idx = 0
        for uid, user in self.data.items():
            name = user.get("name", "—")
            pos = user.get("position", "")
            display = f"  {name}"
            if pos:
                display += f"  ({pos})"
            if query and query not in name.lower() and query not in pos.lower() and query not in uid:
                continue
            self.user_listbox.insert("end", display)
            self.uid_map[idx] = uid
            idx += 1

    def on_user_select(self, event):
        sel = self.user_listbox.curselection()
        if not sel:
            return
        self.selected_uid = self.uid_map.get(sel[0])
        if self.selected_uid:
            self.show_profile()
            self.draw_calendar()
            self.update_stats()
            self.load_all_days()

    def show_profile(self):
        if not self.selected_uid:
            return
        user = self.data.get(self.selected_uid, {})
        work_days = user.get("work_days", {})
        f = self.profile_frame
        for w in f.winfo_children():
            w.destroy()

        def row(label, value, color=TEXT):
            r = tk.Frame(f, bg=BG2)
            r.pack(fill="x", pady=3)
            tk.Label(r, text=label, bg=BG2, fg=TEXT2, font=("Segoe UI", 10), width=20, anchor="w").pack(side="left")
            tk.Label(r, text=value, bg=BG2, fg=color, font=("Segoe UI", 11, "bold"), anchor="w").pack(side="left")

        tk.Label(f, text="👤 Інформація про користувача", bg=BG2, fg=ACCENT2,
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 10))

        row("Telegram ID:", self.selected_uid, ACCENT2)
        row("Ім'я:", user.get("name", "—"))
        row("Посада:", user.get("position", "—"))
        row("Зареєстровано:", user.get("created_at", "—"))

        tk.Frame(f, bg=BG3, height=1).pack(fill="x", pady=10)
        tk.Label(f, text="📊 Загальна статистика", bg=BG2, fg=ACCENT2,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 8))

        td, th, d12, d8, do, avg = compute_stats(work_days)
        now = date.today()
        mtd, mth, md12, md8, mdo, mavg = compute_stats(work_days, now.year, now.month)

        stats_grid = tk.Frame(f, bg=BG2)
        stats_grid.pack(fill="x")

        def stat_card(parent, title, value, color, col, row_idx):
            card = tk.Frame(parent, bg=BG3, padx=15, pady=10)
            card.grid(row=row_idx, column=col, padx=5, pady=5, sticky="ew")
            tk.Label(card, text=title, bg=BG3, fg=TEXT2, font=("Segoe UI", 9)).pack()
            tk.Label(card, text=value, bg=BG3, fg=color, font=("Segoe UI", 16, "bold")).pack()

        for i in range(3):
            stats_grid.columnconfigure(i, weight=1)

        stat_card(stats_grid, "Всього днів", str(td), GREEN, 0, 0)
        stat_card(stats_grid, "Всього годин", str(th), ACCENT2, 1, 0)
        stat_card(stats_grid, "Середня зміна", f"{avg}год", YELLOW, 2, 0)
        stat_card(stats_grid, "🟩 Змін 12год", str(d12), GREEN, 0, 1)
        stat_card(stats_grid, "🟦 Змін 8год", str(d8), BLUE, 1, 1)
        stat_card(stats_grid, "🟨 Інших змін", str(do), YELLOW, 2, 1)

        tk.Frame(f, bg=BG3, height=1).pack(fill="x", pady=10)
        tk.Label(f, text=f"🗓 Поточний місяць ({MONTHS_UA[now.month-1]})", bg=BG2, fg=ACCENT2,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 4))
        row("Днів:", str(mtd), GREEN)
        row("Годин:", str(mth), ACCENT2)

    def draw_calendar(self):
        if not self.selected_uid:
            return
        user = self.data.get(self.selected_uid, {})
        work_days = user.get("work_days", {})
        year = self.cal_year
        month = self.cal_month
        self.cal_label.config(text=f"{MONTHS_UA[month-1]} {year}")

        f = self.cal_frame
        for w in f.winfo_children():
            w.destroy()

        today = date.today()
        days_header = ["Пн","Вт","Ср","Чт","Пт","Сб","Нд"]
        colors_hdr = [TEXT2]*5 + [ACCENT, ACCENT]

        for col, (d, c) in enumerate(zip(days_header, colors_hdr)):
            tk.Label(f, text=d, bg=BG2, fg=c, font=("Segoe UI", 10, "bold"), width=7).grid(row=0, column=col, pady=(4,8))

        cal = calendar.monthcalendar(year, month)
        for r, week in enumerate(cal, start=1):
            for c, day in enumerate(week):
                if day == 0:
                    tk.Label(f, text="", bg=BG2, width=7, height=2).grid(row=r, column=c, padx=3, pady=3)
                    continue
                key = f"{year}-{month:02d}-{day:02d}"
                is_today = (day == today.day and month == today.month and year == today.year)
                if key in work_days:
                    h = work_days[key]
                    if h == 12:
                        bg_color = "#1b5e20"
                        fg_color = "#a5d6a7"
                        symbol = f"🟩\n{day}\n{h}г"
                    elif h == 8:
                        bg_color = "#0d47a1"
                        fg_color = "#90caf9"
                        symbol = f"🟦\n{day}\n{h}г"
                    else:
                        bg_color = "#e65100"
                        fg_color = "#ffcc80"
                        symbol = f"🟨\n{day}\n{h}г"
                    border = ACCENT2 if is_today else bg_color
                else:
                    bg_color = BG3 if is_today else BG2
                    fg_color = ACCENT if is_today else TEXT2
                    symbol = str(day)
                    border = ACCENT if is_today else BG3

                cell = tk.Frame(f, bg=border, padx=1, pady=1)
                cell.grid(row=r, column=c, padx=3, pady=3)
                tk.Label(
                    cell, text=symbol, bg=bg_color, fg=fg_color,
                    font=("Segoe UI", 9, "bold"), width=5, height=3,
                    relief="flat"
                ).pack()

        td, th, d12, d8, do, avg = compute_stats(work_days, year, month)
        summary = f"📆 {td} дн.   ⏱ {th} год.   🟩×{d12}   🟦×{d8}   🟨×{do}   📈 сер. {avg} год."
        tk.Label(f, text=summary, bg=BG2, fg=TEXT2, font=("Segoe UI", 10), pady=8).grid(
            row=len(cal)+2, column=0, columnspan=7
        )

    def cal_prev(self):
        self.cal_month -= 1
        if self.cal_month == 0:
            self.cal_month = 12
            self.cal_year -= 1
        self.draw_calendar()

    def cal_next(self):
        self.cal_month += 1
        if self.cal_month == 13:
            self.cal_month = 1
            self.cal_year += 1
        self.draw_calendar()

    def update_stats(self):
        if not self.selected_uid:
            return
        user = self.data.get(self.selected_uid, {})
        work_days = user.get("work_days", {})
        year = int(self.stats_year_var.get())
        month_idx = getattr(self, "_stats_month_index", 0)
        month = month_idx if month_idx > 0 else None
        label = f"{MONTHS_UA[month-1]} {year}" if month else f"Рік {year}"
        td, th, d12, d8, do, avg = compute_stats(work_days, year, month)

        f = self.stats_frame
        for w in f.winfo_children():
            w.destroy()

        tk.Label(f, text=f"📊 Статистика — {label}", bg=BG2, fg=ACCENT2,
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 15))

        canvas = tk.Canvas(f, bg=BG2, highlightthickness=0, height=200)
        canvas.pack(fill="x", pady=10)

        def draw_bar(canvas, x, y, w, h, max_h, value, color, label_text):
            bar_h = int((value / max_h) * 150) if max_h > 0 else 0
            canvas.create_rectangle(x, y - bar_h, x + w, y, fill=color, outline="")
            canvas.create_text(x + w//2, y - bar_h - 12, text=str(value), fill=TEXT, font=("Segoe UI", 9, "bold"))
            canvas.create_text(x + w//2, y + 14, text=label_text, fill=TEXT2, font=("Segoe UI", 8))

        max_val = max(td, d12, d8, do, 1)
        base_y = 175
        bw = 60
        draw_bar(canvas, 30, base_y, bw, 150, max_val, td, ACCENT2, "Всього днів")
        draw_bar(canvas, 120, base_y, bw, 150, max_val, d12, GREEN, "12 год")
        draw_bar(canvas, 210, base_y, bw, 150, max_val, d8, BLUE, "8 год")
        draw_bar(canvas, 300, base_y, bw, 150, max_val, do, YELLOW, "Інше")

        info = [
            ("📆 Всього днів", str(td), TEXT),
            ("⏱ Всього годин", str(th), ACCENT2),
            ("📈 Середня зміна", f"{avg} год", YELLOW),
            ("🟩 Змін 12год", str(d12), GREEN),
            ("🟦 Змін 8год", str(d8), BLUE),
            ("🟨 Інших змін", str(do), YELLOW),
        ]
        grid = tk.Frame(f, bg=BG2)
        grid.pack(fill="x", pady=10)
        for i, (lbl, val, col) in enumerate(info):
            card = tk.Frame(grid, bg=BG3, padx=15, pady=8)
            card.grid(row=i//3, column=i%3, padx=5, pady=5, sticky="ew")
            grid.columnconfigure(i%3, weight=1)
            tk.Label(card, text=lbl, bg=BG3, fg=TEXT2, font=("Segoe UI", 9)).pack()
            tk.Label(card, text=val, bg=BG3, fg=col, font=("Segoe UI", 14, "bold")).pack()

    def load_all_days(self):
        if not self.selected_uid:
            return
        user = self.data.get(self.selected_uid, {})
        work_days = user.get("work_days", {})
        for row in self.all_tree.get_children():
            self.all_tree.delete(row)
        weekdays = ["Понеділок","Вівторок","Середа","Четвер","П'ятниця","Субота","Неділя"]
        for key in sorted(work_days.keys(), reverse=True):
            h = work_days[key]
            try:
                d = datetime.strptime(key, "%Y-%m-%d").date()
                wd = weekdays[d.weekday()]
            except:
                wd = "—"
            shift = "🟩 Довга (12год)" if h == 12 else ("🟦 Коротка (8год)" if h == 8 else f"🟨 Інша ({h}год)")
            tags = ("green",) if h == 12 else (("blue",) if h == 8 else ("yellow",))
            self.all_tree.insert("", "end", values=(key, wd, f"{h} год", shift), iid=key, tags=tags)
        self.all_tree.tag_configure("green", foreground="#a5d6a7")
        self.all_tree.tag_configure("blue", foreground="#90caf9")
        self.all_tree.tag_configure("yellow", foreground="#ffcc80")

    def delete_selected_day(self):
        sel = self.all_tree.selection()
        if not sel or not self.selected_uid:
            messagebox.showwarning("Увага", "Оберіть день для видалення")
            return
        key = sel[0]
        if messagebox.askyesno("Підтвердження", f"Видалити відмітку за {key}?"):
            user = self.data.get(self.selected_uid, {})
            if key in user["work_days"]:
                del user["work_days"][key]
                save_data(self.data)
                self.load_all_days()
                self.draw_calendar()
                self.show_profile()
                self.update_stats()
                self.set_status(f"Видалено день: {key}")

    def edit_selected_day(self):
        sel = self.all_tree.selection()
        if not sel or not self.selected_uid:
            messagebox.showwarning("Увага", "Оберіть день для редагування")
            return
        key = sel[0]
        user = self.data.get(self.selected_uid, {})
        current = user["work_days"].get(key, 8)
        win = tk.Toplevel(self)
        win.title(f"Редагування {key}")
        win.geometry("300x200")
        win.configure(bg=BG)
        win.grab_set()
        tk.Label(win, text=f"Дата: {key}", bg=BG, fg=ACCENT2, font=("Segoe UI", 11, "bold")).pack(pady=10)
        tk.Label(win, text="Кількість годин:", bg=BG, fg=TEXT, font=("Segoe UI", 10)).pack()
        var = tk.IntVar(value=current)
        frame_btns = tk.Frame(win, bg=BG)
        frame_btns.pack(pady=8)
        for h, lbl, col in [(12,"🟩 12 год", GREEN),(8,"🟦 8 год", BLUE)]:
            tk.Radiobutton(frame_btns, text=lbl, variable=var, value=h,
                           bg=BG, fg=col, selectcolor=BG3, font=("Segoe UI", 10),
                           activebackground=BG).pack(side="left", padx=8)
        spin_frame = tk.Frame(win, bg=BG)
        spin_frame.pack()
        tk.Label(spin_frame, text="Або введіть:", bg=BG, fg=TEXT2, font=("Segoe UI", 9)).pack(side="left")
        spin = tk.Spinbox(spin_frame, from_=1, to=24, textvariable=var, width=4,
                          bg=BG3, fg=TEXT, relief="flat", font=("Segoe UI", 10))
        spin.pack(side="left", padx=6)

        def save_edit():
            try:
                h = int(var.get())
                if h < 1 or h > 24:
                    raise ValueError
                user["work_days"][key] = h
                save_data(self.data)
                self.load_all_days()
                self.draw_calendar()
                self.show_profile()
                self.update_stats()
                self.set_status(f"Оновлено {key}: {h} год")
                win.destroy()
            except:
                messagebox.showerror("Помилка", "Невірне значення")

        self._btn(win, "💾 Зберегти", save_edit, ACCENT2).pack(pady=10)

    def delete_user(self):
        if not self.selected_uid:
            messagebox.showwarning("Увага", "Оберіть користувача")
            return
        user = self.data.get(self.selected_uid, {})
        name = user.get("name", "—")
        if messagebox.askyesno("Підтвердження", f"Видалити користувача {name} ({self.selected_uid})?"):
            del self.data[self.selected_uid]
            save_data(self.data)
            self.selected_uid = None
            self.refresh_users()
            self._show_empty(self.profile_frame, "Оберіть користувача зі списку")
            self.set_status(f"Користувача видалено: {name}")

    def set_status(self, msg):
        self.status_label.config(text=msg)


if __name__ == "__main__":
    app = AdminPanel()
    app.mainloop()
