import tkinter as tk
from tkinter import ttk
import random
import time
import os
from THATBombGameTester import test_expression, connect_bridge, close_bridge


# -------------------------------------------------
# CONFIG
# -------------------------------------------------

WINDOW_W = 900
WINDOW_H = 540

BOMB_IMAGE_PATH = "bomb.png"
EXPLOSION_IMAGE_PATH = "explosion.png"


DIFFICULTY_SETTINGS = {
    "Easy": {
        "time_sec": 120,
        "ops": [
            "A",
            "B",
            "A+B",
            "A-B",
            "A*B",
            "0.5*A",
            "0.5*B",
            "B+B"
        ],
    },

    "Medium": {
        "time_sec": 120,
        "ops": [
            "A+B",
            "0.5*A+B",
            "0.25*A+0.5*B",
            "0.5*B-0.25*A",
            "A-0.5*B",
            "B-0.5*A",
            "0.75*A-0.25*B",
            "0.75*B-0.25*A",
            "A*B",
            "0.5*A*B"
        ],
    },

    "Hard": {
        "time_sec": 120,
        "ops": [
            "0.75*A+0.25*B",
            "0.25*A+0.25*B",
            "0.5*A-0.25*B",
            "0.25*B-0.25*A",
            "0.5*A+0.25*B",
            "0.5*A-0.5*B",
            "0.5*B-0.5*A",
            "0.75*A+0.5*B",
            "0.75*B+0.5*A",
            "0.75*A-0.25*B",
            "0.75*B-0.5*A"
        ],
    },
}

# -------------------------------------------------
# GAME LOGIC
# -------------------------------------------------

def pick_equation(difficulty_name):
    ops = DIFFICULTY_SETTINGS[difficulty_name]["ops"]
    return random.choice(ops)

def pick_equation_different(difficulty_name, current_eq, max_tries=20):
    ops = DIFFICULTY_SETTINGS[difficulty_name]["ops"]
    if len(ops) <= 1:
        return current_eq  # nothing else to pick

    new_eq = current_eq
    tries = 0
    while new_eq == current_eq and tries < max_tries:
        new_eq = random.choice(ops)
        tries += 1

    return new_eq

EQUATION_MAP = {
    # --- Base variables ---
    "A": ("var", "A"),
    "B": ("var", "B"),

    # --- Simple linear ---
    "A+B": ("add", "A", "B"),
    "A-B": ("sub", "A", "B"),
    "B+B": ("add", "B", "B"),

    # --- Scaling ---
    "0.5*A": ("scale", 0.5, "A"),
    "0.5*B": ("scale", 0.5, "B"),

    # --- Multiplication ---
    "A*B": ("mul", "A", "B"),
    "0.5*A*B": ("scale", 0.5, ("mul", "A", "B")),

    # --- Mixed linear combinations ---
    "0.5*A+B": ("add", ("scale", 0.5, "A"), "B"),
    "0.25*A+0.5*B": ("add", ("scale", 0.25, "A"), ("scale", 0.5, "B")),
    "0.5*B-0.25*A": ("sub", ("scale", 0.5, "B"), ("scale", 0.25, "A")),
    "A-0.5*B": ("sub", "A", ("scale", 0.5, "B")),
    "B-0.5*A": ("sub", "B", ("scale", 0.5, "A")),
    "0.75*A-0.25*B": ("sub", ("scale", 0.75, "A"), ("scale", 0.25, "B")),
    "0.75*B-0.25*A": ("sub", ("scale", 0.75, "B"), ("scale", 0.25, "A")),

    # --- Hard difficulty ---
    "0.75*A+0.25*B": ("add", ("scale", 0.75, "A"), ("scale", 0.25, "B")),
    "0.25*A+0.25*B": ("add", ("scale", 0.25, "A"), ("scale", 0.25, "B")),
    "0.5*A-0.25*B": ("sub", ("scale", 0.5, "A"), ("scale", 0.25, "B")),
    "0.25*B-0.25*A": ("sub", ("scale", 0.25, "B"), ("scale", 0.25, "A")),
    "0.5*A+0.25*B": ("add", ("scale", 0.5, "A"), ("scale", 0.25, "B")),
    "0.5*A-0.5*B": ("sub", ("scale", 0.5, "A"), ("scale", 0.5, "B")),
    "0.5*B-0.5*A": ("sub", ("scale", 0.5, "B"), ("scale", 0.5, "A")),
    "0.75*A+0.5*B": ("add", ("scale", 0.75, "A"), ("scale", 0.5, "B")),
    "0.75*B+0.5*A": ("add", ("scale", 0.75, "B"), ("scale", 0.5, "A")),
    "0.75*B-0.5*A": ("sub", ("scale", 0.75, "B"), ("scale", 0.5, "A"))
}

def equation_to_expr(eq_str):
    s = eq_str.replace(" ", "")
    if s not in EQUATION_MAP:
        raise ValueError("Unknown equation string: " + s)
    return EQUATION_MAP[s]


# -------------------------------------------------
# UI APP
# -------------------------------------------------

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("THAT Bomb Game")
        self.geometry("{}x{}".format(WINDOW_W, WINDOW_H))
        self.resizable(False, False)
        self.solved_count = 0
        self.target_solved = 5

        # Global state
        self.difficulty = None
        self.target_equation = None
        self.time_limit_sec = None

        # Container for screens
        self.container = tk.Frame(self)
        self.container.pack(fill="both", expand=True)

        self.screens = {}
        self.show_menu()
        # Connect bridge once at startup (so first check is fast)
        connect_bridge()

    def show_menu(self):
        self._show_screen(MainMenuScreen)

    def start_game(self, difficulty_name):
        self.difficulty = difficulty_name
        self.time_limit_sec = DIFFICULTY_SETTINGS[difficulty_name]["time_sec"]
        self.target_equation = pick_equation(difficulty_name)
        self.solved_count = 0
        self.target_solved = 5
        self._show_screen(GameScreen)

    def _show_screen(self, screen_cls):
        # Destroy current screen if any
        for child in self.container.winfo_children():
            child.destroy()

        screen = screen_cls(self.container, self)
        screen.pack(fill="both", expand=True)
        self.screens[screen_cls.__name__] = screen

    def destroy(self):
        # Ensure serial port closes cleanly
        try:
            close_bridge()
        except Exception:
            pass
        super().destroy()



# -------------------------------------------------
# MAIN MENU SCREEN
# -------------------------------------------------

class MainMenuScreen(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app

        title = tk.Label(self, text="THAT Bomb Game", font=("Arial", 28, "bold"))
        title.pack(pady=30)

        subtitle = tk.Label(self, text="Select difficulty", font=("Arial", 14))
        subtitle.pack(pady=10)

        btn_frame = tk.Frame(self)
        btn_frame.pack(pady=10)

        for name in ["Easy", "Medium", "Hard"]:
            b = ttk.Button(btn_frame, text=name, command=lambda n=name: self.app.start_game(n))
            b.pack(pady=8, ipadx=20, ipady=6)

        quit_btn = ttk.Button(self, text="Quit", command=self.app.destroy)
        quit_btn.pack(pady=30)


# -------------------------------------------------
# GAME SCREEN (bomb background + timer + equation)
# -------------------------------------------------

class GameScreen(tk.Frame):
    def __init__(self, parent, app):              

        super().__init__(parent)
        self.app = app

        self.start_time = time.time()
        self.deadline = self.start_time + self.app.time_limit_sec
        self.running = True

        # Canvas used for background image and overlay text
        self.canvas = tk.Canvas(self, width=WINDOW_W, height=WINDOW_H, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        # Load background image
        self.bg_img = None
        if os.path.exists(BOMB_IMAGE_PATH):
            try:
                self.bg_img = tk.PhotoImage(file=BOMB_IMAGE_PATH)
            except Exception:
                self.bg_img = None

        self.bg_item_id = None

        if self.bg_img is not None:
            self.bg_item_id = self.canvas.create_image(0, 0, anchor="nw", image=self.bg_img)

        self.explosion_img = None
        if os.path.exists(EXPLOSION_IMAGE_PATH):
            try:
                self.explosion_img = tk.PhotoImage(file=EXPLOSION_IMAGE_PATH)
            except Exception:
                self.explosion_img = None

        else:
            # Fallback if image missing
            self.canvas.create_rectangle(0, 0, WINDOW_W, WINDOW_H, fill="black", outline="")
            self.canvas.create_text(
                WINDOW_W // 2, 40,
                text="Missing bomb.png (using fallback background)",
                fill="white",
                font=("Arial", 14)
            )

        # Overlay UI elements (timer + equation)
        self.timer_text_id = self.canvas.create_text(
            WINDOW_W // 2 - 5, 270,
            text="02:00",
            fill="red",
            font=("Consolas", 28, "bold")
        )

        self.eq_text_id = self.canvas.create_text(
            WINDOW_W // 2, 400,
            text="Wire: Y = " + str(self.app.target_equation),
            fill="black",
            font=("Arial", 22, "bold")
        )

        self.progress_text_id = self.canvas.create_text(
            120, 120,
            text="Solved: {}/{}".format(self.app.solved_count, self.app.target_solved),
            fill="white",
            font=("Arial", 16, "bold")
        )

        # Buttons
        self.back_btn = ttk.Button(self, text="Back to Menu", command=self.on_back)
        self.back_btn.place(x=20, y=20)

        self.check_btn = ttk.Button(self, text="Check Wiring", command=self.on_check_wiring)
        self.check_btn.place(x=20, y=60)

        # Status line
        self.status_var = tk.StringVar(value="Build the circuit, then press Check Wiring.")
        self.status_label = tk.Label(self, textvariable=self.status_var, bg="black", fg="white")
        self.status_label.place(x=20, y=WINDOW_H - 30)

        # Start ticking
        self.tick()
    
    def explode(self):
        self.running = False

        # Swap background to explosion image if available
        if self.explosion_img is not None and self.bg_item_id is not None:
            self.canvas.itemconfigure(self.bg_item_id, image=self.explosion_img)
        elif self.explosion_img is not None:
            # If bg_item_id wasn't created for some reason, just draw it
            self.canvas.create_image(0, 0, anchor="nw", image=self.explosion_img)

        self.status_var.set("BOOM. Time is up.")

        # Disable buttons
        try:
            self.check_btn.state(["disabled"])
            self.back_btn.state(["disabled"])
        except Exception:
            pass


    def update_progress_display(self):
        self.canvas.itemconfigure(
            self.progress_text_id,
            text="Solved: {}/{}".format(self.app.solved_count, self.app.target_solved)
        )

    def next_puzzle(self):
        # Pick a new target equation
        old_eq = self.app.target_equation
        self.app.target_equation = pick_equation_different(self.app.difficulty, old_eq)

        # Update the on-screen equation text
        self.canvas.itemconfigure(
            self.eq_text_id,
            text="Wire: Y = " + str(self.app.target_equation)
        )

        self.start_time = time.time()
        self.deadline = self.start_time + self.app.time_limit_sec
        self.update_progress_display()
        self.status_var.set("Next puzzle loaded. Rewire and press Check Wiring.")


    def on_back(self):
        self.running = False
        self.app.show_menu()

    def on_check_wiring(self):
        try:
            expr = equation_to_expr(self.app.target_equation)
            status, info = test_expression(expr)

            if status == "pass":
                self.app.solved_count += 1
                self.update_progress_display()

                if self.app.solved_count >= self.app.target_solved:
                    self.running = False
                    self.status_var.set("YOU WIN. Defused {} circuits!".format(self.app.target_solved))
                    try:
                        self.check_btn.state(["disabled"])
                    except Exception:
                        pass
                    return
                self.status_var.set("PASS. Correct wiring! Loading next equation...")
                self.next_puzzle()
                return
            elif status == "reject_overload":
                self.status_var.set("REJECTED. Overload predicted - lower A/B or change wiring.")
            else:
                self.status_var.set("FAIL. Not correct yet.")

            # Optional: print useful debug info to console
            print("Equation:", self.app.target_equation)
            print("A_volt={:.3f}  B_volt={:.3f}  Y_volt={:.3f}".format(
                info["A_volt"], info["B_volt"], info["Y_volt"]
            ))
            print("A_unit={:.3f}  B_unit={:.3f}  Y_expected_volt={:.3f}".format(
                info["A_unit"], info["B_unit"], info["Y_volt_expected"]
            ))
            if "abs_error_v" in info:
                print("abs_error_v={:.3f}  tol={:.3f}".format(info["abs_error_v"], info["tolerance_v"]))
            print("-----")

        except Exception as e:
            self.status_var.set("ERROR: " + str(e))


    def tick(self):
        if not self.running:
            return

        now = time.time()
        remaining = int(max(0, self.deadline - now))

        mm = remaining // 60
        ss = remaining % 60
        timer_str = "{:02d}:{:02d}".format(mm, ss)
        self.canvas.itemconfigure(self.timer_text_id, text=timer_str)

        if remaining <= 0:
            self.explode()
            return

        # schedule next update
        self.after(200, self.tick)


# -------------------------------------------------
# ENTRY
# -------------------------------------------------

if __name__ == "__main__":
    app = App()
    app.mainloop()
