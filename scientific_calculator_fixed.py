import datetime
import math
import re
import tkinter as tk
from tkinter import messagebox, simpledialog


class Calculator:
    def __init__(self, root):
        self.root = root
        self.root.title("Научный калькулятор")
        self.root.geometry("430x840")
        self.root.resizable(False, False)
        self.input_var = tk.StringVar()
        self.input_var.trace_add("write", self.live_update)
        self.history = []
        self._animating = False
        self._anim_job = None
        self.create_interface()

    def create_interface(self):
        self.entry = tk.Entry(
            self.root, textvariable=self.input_var, font=("Arial", 25),
            bd=5, relief=tk.FLAT, justify="right"
        )
        self.entry.grid(row=0, column=0, columnspan=4, padx=10, pady=(20, 5), sticky="nsew")
        self.entry.focus_set()
        self.entry.bind("<ButtonRelease-1>", lambda e: self.root.after_idle(self.move_cursor_end))

        tk.Button(
            self.root, text="История", font=("Arial", 12), command=self.open_history
        ).grid(row=1, column=0, padx=(10, 2), pady=5, sticky="ew")

        self.result_label = tk.Label(
            self.root, text="", font=("Arial", 16), fg="gray", anchor="e"
        )
        self.result_label.grid(row=1, column=1, columnspan=3, padx=10, pady=5, sticky="nsew")

        buttons = [
            ('7', 2, 0), ('8', 2, 1), ('9', 2, 2), ('/', 2, 3),
            ('4', 3, 0), ('5', 3, 1), ('6', 3, 2), ('*', 3, 3),
            ('1', 4, 0), ('2', 4, 1), ('3', 4, 2), ('-', 4, 3),
            ('.', 5, 0), ('0', 5, 1), ('=', 5, 2), ('+', 5, 3),
            ('⌫', 6, 0), ('C', 6, 1), ('±', 6, 2), ('√', 6, 3),
            ('sin', 7, 0), ('cos', 7, 1), ('tan', 7, 2), ('√⁴', 7, 3),
            ('∫', 8, 0), ('x', 8, 1), ('(', 8, 2), (')', 8, 3),
            ('^', 9, 0), ('!', 9, 1), ('π', 9, 2), ('e', 9, 3),
            ('log', 10, 0), ('ln', 10, 1), ('i', 10, 2), ('%', 10, 3),
            ('Σ', 11, 0), ('ζ', 11, 1), ('lim', 11, 2)
        ]

        for text, row, col in buttons:
            options = {"font": ("Arial", 18)}
            if text == "=":
                options.update(bg="orange", command=self.calculate)
            elif text == "C":
                options.update(bg="lightcoral", command=self.clear)
            elif text == "⌫":
                options.update(bg="lightgrey", command=self.backspace)
            elif text == "∫":
                options.update(bg="lightblue", command=self.open_integral_dialog)
            elif text == "Σ":
                options.update(bg="lightgreen", command=self.open_summation_dialog)
            elif text == "ζ":
                options.update(bg="lightyellow", command=self.open_zeta_dialog)
            elif text == "lim":
                options.update(bg="lightcyan", command=self.open_limit_dialog)
            else:
                options["command"] = lambda t=text: self.on_button_click(t)
            tk.Button(self.root, text=text, **options).grid(
                row=row, column=col, sticky="nsew", padx=2, pady=2
            )

        tk.Button(
            self.root, text="УДАЛИТЬ ИСТОРИЮ", font=("Arial", 15, "bold"),
            bg="#8b2635", fg="white", command=self.clear_history
        ).grid(row=12, column=0, columnspan=4, padx=5, pady=8, sticky="nsew")

        for i in range(13):
            self.root.grid_rowconfigure(i, weight=1)
        for i in range(4):
            self.root.grid_columnconfigure(i, weight=1)

    def move_cursor_end(self):
        self.entry.icursor(tk.END)
        self.entry.xview_moveto(1)

    def _clean_float(self, value):
        if not isinstance(value, float):
            return value
        if abs(value - round(value)) < 1e-12:
            return int(round(value))
        for denom in range(2, 100):
            nearest_int = round(value * denom)
            clean_val = nearest_int / denom
            if abs(value - clean_val) < 1e-12:
                return clean_val
        return value

    def format_number(self, value):
        if isinstance(value, float):
            value = self._clean_float(value)

        if isinstance(value, complex):
            real = 0 if abs(value.real) < 1e-10 else value.real
            imag = 0 if abs(value.imag) < 1e-10 else value.imag

            def fmt(n):
                if abs(n - round(n)) < 1e-10:
                    return str(int(round(n)))
                return format(n, ".12g")

            if imag == 0:
                return fmt(real)
            if real == 0:
                if imag == 1:
                    return "i"
                if imag == -1:
                    return "-i"
                return fmt(imag) + "i"

            sign = "+" if imag > 0 else "-"
            coeff = abs(imag)
            imag_text = "i" if coeff == 1 else fmt(coeff) + "i"
            return fmt(real) + sign + imag_text

        if isinstance(value, float):
            if abs(value - round(value)) < 1e-10:
                return str(int(round(value)))
            return format(value, ".12g")

        return str(value)

    def _cancel_animation(self):
        if self._anim_job is not None:
            self.root.after_cancel(self._anim_job)
            self._anim_job = None
        self._animating = False

    def animate_to_result(self, target_result, start_expr=""):
        self._cancel_animation()
        if isinstance(target_result, complex) or "i" in str(target_result):
            self.input_var.set(self.format_number(target_result))
            return

        try:
            target_num = float(target_result)
        except (ValueError, TypeError):
            self.input_var.set(str(target_result))
            return

        if not math.isfinite(target_num):
            self.input_var.set(str(target_result))
            return

        start_num = 0.0
        match = re.search(r"[-+]?\d+(?:\.\d+)?$", start_expr.strip())
        if match:
            try:
                start_num = float(match.group(0))
            except ValueError:
                start_num = 0.0

        if abs(target_num - start_num) < 1e-12:
            self.input_var.set(str(target_result))
            return

        steps, interval_ms = 18, 15
        self._animating = True
        self.result_label.config(text=f"= {target_result}")

        def step(current_step):
            if current_step >= steps:
                self._animating = False
                self._anim_job = None
                self.input_var.set(str(target_result))
                self.result_label.config(text="")
                return

            progress = current_step / steps
            eased = 1 - (1 - progress) ** 3
            current_val = start_num + (target_num - start_num) * eased
            self.input_var.set(self.format_number(current_val))
            self._anim_job = self.root.after(
                interval_ms, lambda: step(current_step + 1)
            )

        step(1)

    def on_button_click(self, char):
        self._cancel_animation()
        current = self.input_var.get()

        if char == "^":
            self.input_var.set(current + "^")
        elif char == "!":
            if current and (current[-1].isdigit() or current[-1] in ")!"):
                self.input_var.set(current + "!")
        elif char in ("sin", "cos", "tan", "log", "ln", "√", "√⁴"):
            mapping = {
                "log": "log(", "ln": "ln(", "sin": "sin(",
                "cos": "cos(", "tan": "tan(", "√": "√", "√⁴": "√⁴"
            }
            self.input_var.set(current + mapping[char])
        elif char == "±":
            if current:
                try:
                    self.input_var.set(str(-float(current)))
                except ValueError:
                    self.input_var.set("-(" + current + ")")
        elif char == "π":
            self.input_var.set(current + "π")
        elif char == "e":
            self.input_var.set(current + "e")
        else:
            self.input_var.set(current + str(char))

    def clear(self):
        self._cancel_animation()
        self.input_var.set("")
        self.result_label.config(text="")

    def backspace(self):
        self._cancel_animation()
        self.input_var.set(self.input_var.get()[:-1])

    def factorial(self, n):
        if isinstance(n, complex) and abs(n.imag) > 1e-10:
            raise ValueError("Факториал комплексного числа не поддерживается")
        val = n.real if isinstance(n, complex) else n
        if val < 0 and float(val).is_integer():
            raise ValueError("Факториал отрицательного целого числа не определён")
        return math.gamma(val + 1)

    def root4(self, n):
        if isinstance(n, complex):
            return n ** 0.25
        if n < 0:
            return complex(n) ** 0.25
        return n ** 0.25

    def square_root(self, n):
        if isinstance(n, complex) or n < 0:
            return complex(n) ** 0.5
        return math.sqrt(n)

    def get_context(self):
        return {
            "sin": math.sin, "cos": math.cos, "tan": math.tan,
            "sqrt": self.square_root, "root4": self.root4,
            "factorial": self.factorial, "log": math.log10,
            "ln": math.log, "log10": math.log10, "abs": abs,
            "pow": pow, "pi": math.pi, "e": math.e,
            "i": 1j, "j": 1j, "complex": complex
        }

    def prepare(self, expr):
        missing = expr.count("(") - expr.count(")")
        if missing > 0:
            expr += ")" * missing

        expr = (
            expr.replace("×", "*").replace("÷", "/").replace("−", "-")
            .replace("π", "pi").replace("^", "**").replace("%", "/100")
        )
        expr = re.sub(r"(\d)\s*i\b", r"\1*i", expr)
        expr = re.sub(
            r"√⁴\s*(\d+(?:\.\d+)?|\([^()]*\))",
            r"root4(\1)", expr
        )
        expr = re.sub(
            r"√\s*(\d+(?:\.\d+)?|\([^()]*\))",
            r"sqrt(\1)", expr
        )

        while "!" in expr:
            i = expr.index("!")
            j = i - 1
            if j < 0:
                raise ValueError("Факториал без числа")

            if expr[j] == ")":
                depth = 0
                k = j
                while k >= 0:
                    if expr[k] == ")":
                        depth += 1
                    elif expr[k] == "(":
                        depth -= 1
                    if depth == 0:
                        break
                    k -= 1
                if k < 0:
                    raise ValueError("Не закрыта скобка")
                while k > 0 and (expr[k - 1].isalnum() or expr[k - 1] == "_"):
                    k -= 1
            else:
                k = j
                while k >= 0 and (expr[k].isalnum() or expr[k] in "._"):
                    k -= 1
                k += 1
                if k > j:
                    raise ValueError("Факториал без числа")

            expr = expr[:k] + "factorial(" + expr[k:i] + ")" + expr[i + 1:]

        return expr

    def evaluate(self, expr):
        return eval(self.prepare(expr), {"__builtins__": None}, self.get_context())

    def live_update(self, *args):
        self.move_cursor_end()
        if self._animating:
            return

        expr = self.input_var.get()
        if not expr or "x" in expr:
            self.result_label.config(text="")
            return

        try:
            result = self.evaluate(expr)
            self.result_label.config(text="= " + self.format_number(result))
        except Exception:
            self.result_label.config(text="")

    def calculate(self):
        try:
            expr = self.input_var.get()
            result = self.evaluate(expr)
            shown_result = self.format_number(result)
            if str(result) != expr.strip():
                self.add_history(expr, shown_result)
            self.animate_to_result(shown_result, start_expr=expr)
        except Exception:
            self._cancel_animation()
            messagebox.showerror("Ошибка", "Некорректное выражение")

    def add_history(self, expr, result, shown=None):
        now = datetime.datetime.now()
        self.history.append({
            "expr": expr, "shown": shown or expr, "result": result,
            "date": now.date(), "time": now.strftime("%H:%M")
        })

    def clear_history(self, parent=None, on_cleared=None):
        if not self.history:
            messagebox.showinfo("История", "История уже пустая.", parent=parent)
            return

        if messagebox.askyesno(
            "Очистить историю", "Удалить всю историю примеров?", parent=parent
        ):
            self.history.clear()
            if on_cleared:
                on_cleared()

    def open_history(self):
        bg = "#f2f1f2"
        window = tk.Toplevel(self.root)
        window.title("История")
        window.geometry("430x640")
        window.configure(bg=bg)

        def restore(item):
            self._cancel_animation()
            self.input_var.set(item["expr"])
            window.destroy()

        header = tk.Frame(window, bg=bg)
        header.pack(side=tk.TOP, fill=tk.X, padx=10, pady=10)

        tk.Button(
            header, text="←", font=("Arial", 18), bd=0, bg=bg,
            command=window.destroy
        ).pack(side=tk.LEFT)

        tk.Label(
            header, text="История", font=("Arial", 20, "bold"), bg=bg
        ).pack(side=tk.LEFT, padx=15)

        tk.Button(
            header, text="Очистить", font=("Arial", 13), bd=0, bg=bg,
            command=lambda: self.clear_history(window, render)
        ).pack(side=tk.RIGHT)

        scrollbar = tk.Scrollbar(window)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        text = tk.Text(
            window, font=("Arial", 14), bg=bg, bd=0, relief=tk.FLAT,
            wrap=tk.WORD, cursor="arrow", yscrollcommand=scrollbar.set
        )
        text.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=15, pady=(0, 10))
        scrollbar.config(command=text.yview)

        text.tag_config(
            "date", foreground="gray", font=("Arial", 13),
            justify="left", spacing1=10
        )
        text.tag_config("time", foreground="gray", font=("Arial", 11), justify="right")
        text.tag_config("expr", foreground="black", font=("Arial", 22), justify="right")
        text.tag_config("res", foreground="gray", font=("Arial", 20), justify="right")
        text.tag_config(
            "empty", foreground="gray", font=("Arial", 14),
            justify="center", spacing1=40
        )

        def render():
            text.config(state=tk.NORMAL)
            text.delete("1.0", tk.END)

            if not self.history:
                text.insert(tk.END, "История пуста", "empty")
            else:
                last_date = None
                today = datetime.date.today()

                for i, item in enumerate(self.history):
                    if item["date"] != last_date:
                        last_date = item["date"]
                        label = (
                            "Сегодня" if last_date == today
                            else last_date.strftime("%d.%m.%Y")
                        )
                        text.insert(tk.END, label + "\n", "date")

                    tag = f"item{i}"
                    text.insert(tk.END, item["time"] + "\n", ("time", tag))
                    text.insert(tk.END, item["shown"] + "\n", ("expr", tag))
                    text.insert(tk.END, item["result"] + "\n\n", ("res", tag))
                    text.tag_bind(
                        tag, "<Button-1>",
                        lambda event, it=item: restore(it)
                    )
                    text.tag_bind(
                        tag, "<Enter>", lambda event: text.config(cursor="hand2")
                    )
                    text.tag_bind(
                        tag, "<Leave>", lambda event: text.config(cursor="arrow")
                    )

            text.config(state=tk.DISABLED)
            text.see(tk.END)

        render()

    def ask_limit(self, prompt):
        while True:
            s = simpledialog.askstring("Предел", prompt)
            if s is None:
                return None

            s = s.replace(",", ".").strip()
            try:
                return float(self.evaluate(s))
            except Exception:
                messagebox.showerror("Ошибка", "Введите число или выражение")

    def open_integral_dialog(self):
        expr = self.input_var.get()
        if not expr:
            messagebox.showwarning(
                "Внимание", "Введите выражение с переменной x"
            )
            return

        a = self.ask_limit("Нижний предел a:")
        if a is None:
            return

        b = self.ask_limit("Верхний предел b:")
        if b is None:
            return

        self.compute_integral(expr, a, b)

    def compute_integral(self, expr, a, b):
        try:
            context = self.get_context()
            prepared = self.prepare(expr)

            def f(x):
                context["x"] = x
                value = eval(prepared, {"__builtins__": None}, context)
                if isinstance(value, complex):
                    if abs(value.imag) > 1e-12:
                        raise ValueError("Комплексные интегралы не поддерживаются")
                    value = value.real
                value = float(value)
                if not math.isfinite(value):
                    raise ValueError("Функция имеет бесконечное значение")
                return value

            # Адаптивный метод Симпсона: автоматически увеличивает точность
            # там, где функция быстро меняется.
            midpoint = (a + b) / 2
            fa = f(a)
            fm = f(midpoint)
            fb = f(b)

            whole = (b - a) * (fa + 4 * fm + fb) / 6
            tolerance = 1e-10 * max(1.0, abs(whole))

            def adaptive_simpson(left, right, f_left, f_mid, f_right,
                                 estimate, eps, depth):
                mid = (left + right) / 2
                left_mid = (left + mid) / 2
                right_mid = (mid + right) / 2

                f_left_mid = f(left_mid)
                f_right_mid = f(right_mid)

                left_estimate = (
                    (mid - left) *
                    (f_left + 4 * f_left_mid + f_mid) / 6
                )
                right_estimate = (
                    (right - mid) *
                    (f_mid + 4 * f_right_mid + f_right) / 6
                )

                combined = left_estimate + right_estimate
                error = combined - estimate

                if abs(error) <= 15 * eps:
                    return combined + error / 15

                if depth <= 0:
                    raise ValueError(
                        "Не удалось достичь нужной точности. "
                        "Возможно, функция имеет разрыв."
                    )

                return (
                    adaptive_simpson(
                        left, mid, f_left, f_left_mid, f_mid,
                        left_estimate, eps / 2, depth - 1
                    )
                    +
                    adaptive_simpson(
                        mid, right, f_mid, f_right_mid, f_right,
                        right_estimate, eps / 2, depth - 1
                    )
                )

            total = adaptive_simpson(
                a, b, fa, fm, fb, whole, tolerance, 25
            )

            rounded = self.format_number(total)
            self.add_history(
                expr, rounded, shown=f"∫ {expr} dx  [{a}; {b}]"
            )
            self.animate_to_result(rounded, start_expr="0")
            messagebox.showinfo(
                "Результат интеграла",
                f"Интеграл на [{a}, {b}]:\n{rounded}"
            )

        except Exception as error:
            self._cancel_animation()
            messagebox.showerror(
                "Ошибка",
                f"Не удалось вычислить интеграл:\n{error}"
            )

    def open_summation_dialog(self):
        expr = self.input_var.get()
        if not expr:
            messagebox.showwarning(
                "Внимание", "Введите выражение с переменной x"
            )
            return

        a = self.ask_limit("Нижний предел (целое число):")
        if a is None:
            return

        b = self.ask_limit("Верхний предел (целое число):")
        if b is None:
            return

        self.compute_summation(expr, a, b)

    def compute_summation(self, expr, a, b):
        try:
            a = int(round(a))
            b = int(round(b))
            if a > b:
                a, b = b, a
            if abs(b - a) > 1_000_000:
                messagebox.showerror("Ошибка", "Слишком большой диапазон!")
                return

            context = self.get_context()
            prepared = self.prepare(expr)

            def f(x):
                context["x"] = x
                return eval(prepared, {"__builtins__": None}, context)

            total = 0
            for x in range(a, b + 1):
                total += f(x)

            rounded = self.format_number(total)
            self.add_history(
                expr, rounded, shown=f"Σ {expr}  [{a}; {b}]"
            )
            self.animate_to_result(rounded, start_expr="0")
            messagebox.showinfo(
                "Результат суммы", f"Сумма от {a} до {b}:\n{rounded}"
            )

        except Exception:
            self._cancel_animation()
            messagebox.showerror("Ошибка", "Не удалось вычислить сумму")

    def open_zeta_dialog(self):
        expr = self.input_var.get()
        if not expr:
            messagebox.showwarning(
                "Внимание", "Введите выражение с переменной x"
            )
            return

        s = self.ask_limit("Значение s для ζ(s):")
        if s is None:
            return

        self.compute_zeta(expr, s)

    def compute_zeta(self, expr, s):
        try:
            if abs(s - 1) < 1e-10:
                messagebox.showerror("Ошибка", "ζ(1) расходится")
                return

            n_terms = 100000
            total = 0.0

            if s > 1:
                for n in range(1, n_terms + 1):
                    total += 1.0 / (n ** s)
            else:
                eta = 0.0
                for n in range(1, n_terms + 1):
                    eta += ((-1) ** (n - 1)) / (n ** s)
                total = eta / (1 - 2 ** (1 - s))

            rounded = self.format_number(total)
            self.add_history(expr, rounded, shown=f"ζ({s})")
            self.animate_to_result(rounded, start_expr="0")
            messagebox.showinfo("Дзета-функция", f"ζ({s}) ≈ {rounded}")

        except Exception:
            self._cancel_animation()
            messagebox.showerror("Ошибка", "Не удалось вычислить")

    def open_limit_dialog(self):
        expr = self.input_var.get()
        if not expr:
            messagebox.showwarning(
                "Внимание", "Введите выражение с переменной x"
            )
            return

        var = simpledialog.askstring(
            "Предел", "Переменная (обычно x):", initialvalue="x"
        )
        if var is None:
            return

        c = self.ask_limit(f"{var} стремится к (число):")
        if c is None:
            return

        self.compute_limit(expr, var, c)

    def compute_limit(self, expr, var, c):
        try:
            context = self.get_context()
            prepared = self.prepare(expr)

            def f(x):
                context[var] = x
                return eval(prepared, {"__builtins__": None}, context)

            eps = 1e-8
            left_val = f(c - eps)
            right_val = f(c + eps)

            if abs(left_val - right_val) < 1e-3:
                result = (left_val + right_val) / 2
            elif abs(left_val) > 1e10 and abs(right_val) > 1e10:
                result = float('inf') if left_val > 0 else float('-inf')
            else:
                raise ValueError("Предел не сходится")

            rounded = self.format_number(result)
            self.add_history(
                expr, rounded, shown=f"lim({var}->{c}) {expr}"
            )
            self.animate_to_result(rounded, start_expr="0")
            messagebox.showinfo(
                "Предел", f"lim({var}->{c}) ≈ {rounded}"
            )

        except Exception:
            self._cancel_animation()
            messagebox.showerror("Ошибка", "Не удалось вычислить предел")


if __name__ == "__main__":
    root = tk.Tk()
    app = Calculator(root)
    root.mainloop()
