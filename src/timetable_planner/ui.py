"""Tkinter viewer for ranked timetables: a weekly grid with one colour per course."""

import tkinter as tk
from tkinter import messagebox

BG = "#f4f5f7"
INK = "#1f2933"
MUTED = "#6b7280"
HEADER = "#1e293b"
ACCENT = "#2563eb"
GRID = "#d9dde3"
PALETTE = ["#2563eb", "#059669", "#d97706", "#7c3aed", "#db2777", "#0891b2", "#65a30d", "#dc2626"]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
FIRST_HOUR, LAST_HOUR = 8, 19  # rows run 08:30 to 18:30
FONT = "Segoe UI"


class TimetableGUI:
    def __init__(self, top_results, courses_map):
        self.top_results = top_results
        self.courses_map = courses_map
        self.current_index = 0
        self.colours = {code: PALETTE[i % len(PALETTE)] for i, code in enumerate(courses_map)}

        self.root = tk.Tk()
        self.root.title("NTU Course Planner")
        self.root.geometry("1100x800")
        self.root.minsize(760, 560)
        self.root.configure(bg=BG)

        self.setup_ui()
        self.update_view()
        self.root.bind("<Left>", lambda _e: self.prev_sol())
        self.root.bind("<Right>", lambda _e: self.next_sol())
        self.root.mainloop()

    # ---- layout -----------------------------------------------------------------
    def setup_ui(self):
        header = tk.Frame(self.root, bg=HEADER)
        header.pack(fill="x")
        self.title_label = tk.Label(
            header, text="", font=(FONT, 18, "bold"), fg="white", bg=HEADER, pady=12
        )
        self.title_label.pack(side="left", padx=24)
        self.subtitle_label = tk.Label(header, text="", font=(FONT, 10), fg="#cbd5e1", bg=HEADER)
        self.subtitle_label.pack(side="right", padx=24)

        self.cards = tk.Frame(self.root, bg=BG)
        self.cards.pack(fill="x", padx=20, pady=(14, 4))

        self.chips = tk.Frame(self.root, bg=BG)
        self.chips.pack(fill="x", padx=20, pady=(4, 6))

        self.canvas = tk.Canvas(self.root, bg="white", highlightthickness=1,
                                highlightbackground=GRID)
        self.canvas.pack(expand=True, fill="both", padx=20, pady=(4, 8))
        self.canvas.bind("<Configure>", lambda _e: self.draw_grid())

        nav = tk.Frame(self.root, bg=BG)
        nav.pack(fill="x", padx=20, pady=(0, 14))
        self._button(nav, "<  Previous", self.prev_sol, "#64748b").pack(side="left")
        tk.Label(nav, text="Use the left and right arrow keys", font=(FONT, 9), fg=MUTED,
                 bg=BG).pack(side="left", expand=True)
        self._button(nav, "Next  >", self.next_sol, ACCENT).pack(side="right")

    @staticmethod
    def _button(parent, text, command, colour):
        return tk.Button(parent, text=text, command=command, width=14, bg=colour, fg="white",
                         activebackground=colour, activeforeground="white", relief="flat",
                         font=(FONT, 10, "bold"), pady=6, cursor="hand2")

    def _card(self, label, value, warn=False):
        card = tk.Frame(self.cards, bg="white", highlightthickness=1,
                        highlightbackground="#fecaca" if warn else GRID)
        card.pack(side="left", expand=True, fill="x", padx=4)
        tk.Label(card, text=str(value), font=(FONT, 20, "bold"), bg="white",
                 fg="#dc2626" if warn else INK).pack(pady=(8, 0))
        tk.Label(card, text=label, font=(FONT, 9), bg="white", fg=MUTED).pack(pady=(0, 8))

    def _chip(self, code, index, no_vacancy):
        chip = tk.Frame(self.chips, bg="white", highlightthickness=1, highlightbackground=GRID)
        chip.pack(side="left", padx=4)
        tk.Frame(chip, bg=self.colours[code], width=6).pack(side="left", fill="y")
        tk.Label(chip, text=f"{code}", font=(FONT, 10, "bold"), bg="white", fg=INK).pack(
            side="left", padx=(8, 4), pady=5)
        tk.Label(chip, text=f"index {index}", font=(FONT, 10), bg="white", fg=MUTED).pack(
            side="left", padx=(0, 8))
        if no_vacancy:
            tk.Label(chip, text="NO VACANCY", font=(FONT, 8, "bold"), bg="#fee2e2", fg="#b91c1c",
                     padx=5).pack(side="left", padx=(0, 8))

    # ---- data -------------------------------------------------------------------
    def _lessons(self, solution):
        for code, idx in solution.assignment.items():
            for lesson in self.courses_map[code].get_index(idx).lessons:
                yield code, lesson

    def update_view(self):
        solution = self.top_results[self.current_index]
        shortfall, f_days, streak, morning_lessons, aus = solution.score
        self.solution = solution

        self.title_label.config(text=f"Rank #{self.current_index + 1}")
        self.subtitle_label.config(text=f"Schedule {self.current_index + 1} of {len(self.top_results)}")

        for frame in (self.cards, self.chips):
            for child in frame.winfo_children():
                child.destroy()
        no_vac = len(solution.vacancy_shortfall)
        self._card("indexes without vacancy", no_vac, warn=no_vac > 0)
        self._card("free days", f_days)
        self._card("longest free streak (days)", streak)
        self._card("early lesson points (before 10:00)", -morning_lessons)
        self._card("academic units", aus)
        for code, idx in solution.assignment.items():
            self._chip(code, idx, (code, idx) in solution.vacancy_shortfall)
        self.draw_grid()

    # ---- grid -------------------------------------------------------------------
    def draw_grid(self):
        c = self.canvas
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 50 or h < 50:
            return
        lessons = list(self._lessons(self.solution))
        busy_days = {lesson.day for _, lesson in lessons}
        days = [d for d in range(1, 8) if d <= 5 or d in busy_days]
        left, top = 62, 34
        col_w = (w - left - 8) / len(days)
        rows = LAST_HOUR - FIRST_HOUR
        row_h = (h - top - 8) / rows

        for i, day in enumerate(days):
            x = left + i * col_w
            c.create_text(x + col_w / 2, top / 2, text=DAYS[day - 1], font=(FONT, 11, "bold"),
                          fill=INK)
            c.create_line(x, top, x, h - 8, fill=GRID)
        c.create_line(left + len(days) * col_w, top, left + len(days) * col_w, h - 8, fill=GRID)
        for r in range(rows + 1):
            y = top + r * row_h
            c.create_line(left, y, w - 8, y, fill=GRID)
            if r < rows:
                c.create_text(left - 10, y + 1, text=f"{FIRST_HOUR + r:02d}30", anchor="ne",
                              font=(FONT, 9), fill=MUTED)

        column = {d: i for i, d in enumerate(days)}
        for code, lesson in lessons:
            if lesson.day not in column:
                continue
            x0 = left + column[lesson.day] * col_w + 3
            y0 = top + (lesson.start - FIRST_HOUR) * row_h + 2
            y1 = top + (min(lesson.end, LAST_HOUR) - FIRST_HOUR) * row_h - 2
            c.create_rectangle(x0, y0, x0 + col_w - 6, y1, fill=self.colours[code], outline="")
            tall = y1 - y0 > 40
            c.create_text(x0 + 8, y0 + 6, anchor="nw", fill="white", font=(FONT, 10 if tall else 9, "bold"),
                          text=code if tall else f"{code} {lesson.lesson_type}")
            if tall:
                c.create_text(x0 + 8, y0 + 24, anchor="nw", fill="white", font=(FONT, 9),
                              text=lesson.lesson_type)

    # ---- navigation -------------------------------------------------------------
    def next_sol(self):
        if self.current_index < len(self.top_results) - 1:
            self.current_index += 1
            self.update_view()
        else:
            messagebox.showinfo("End", "This is the last schedule.")

    def prev_sol(self):
        if self.current_index > 0:
            self.current_index -= 1
            self.update_view()
