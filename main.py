import json
import math
import os
import random
import threading
import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass, field
from typing import Any, List

from dotenv import load_dotenv
from openai import OpenAI, OpenAIError
from tkinter import messagebox, ttk


load_dotenv()


@dataclass
class ProductResearchResult:
    title: str = "Unknown"
    summary: str = "No summary was returned."
    features: List[str] = field(default_factory=list)
    dimensions: str = "unknown"
    manufacturer: str = "unknown"
    average_price: str = "unknown"
    notable_versions: List[str] = field(default_factory=list)
    sources: List[str] = field(default_factory=list)

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "ProductResearchResult":
        return cls(
            title=payload.get("title") or "Unknown",
            summary=payload.get("summary") or "No summary was returned.",
            features=_as_text_list(payload.get("features")),
            dimensions=payload.get("dimensions") or "unknown",
            manufacturer=payload.get("manufacturer") or "unknown",
            average_price=payload.get("average_price") or "unknown",
            notable_versions=_as_text_list(payload.get("notable_versions")),
            sources=_as_text_list(payload.get("sources")),
        )

    def as_text(self) -> str:
        sections = [
            f"Title: {self.title}",
            f"Manufacturer: {self.manufacturer}",
            f"Dimensions: {self.dimensions}",
            f"Average Price: {self.average_price}",
            "",
            "Summary:",
            f"  {self.summary}",
        ]

        if self.features:
            sections.append("")
            sections.append("Key Features:")
            sections.extend(f"  - {feature}" for feature in self.features)

        if self.notable_versions:
            sections.append("")
            sections.append("Notable Versions / SKUs:")
            sections.extend(f"  - {variant}" for variant in self.notable_versions)

        if self.sources:
            sections.append("")
            sections.append("Suggested Sources:")
            sections.extend(f"  - {source}" for source in self.sources)

        return "\n".join(sections)


def _as_text_list(value: Any) -> List[str]:
    if isinstance(value, list):
        return [str(item) for item in value if item]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def _extract_text_from_response(response: Any) -> str:
    """
    Prefer candidate parts, fall back to response.text.
    """
    # Try candidates > content > parts
    try:
        for cand in getattr(response, "candidates", []) or []:
            content = getattr(cand, "content", None)
            parts = getattr(content, "parts", None) if content else None
            if parts:
                texts = []
                for part in parts:
                    text = getattr(part, "text", None)
                    if text:
                        texts.append(text)
                if texts:
                    return "\n".join(texts).strip()
    except Exception:
        pass

    return (getattr(response, "text", "") or "").strip()


def _extract_json_payload(text_block: str) -> dict[str, Any]:
    """
    Extract and parse safely, tolerating code fences.
    """
    snippet = text_block.strip()
    if "```" in snippet:
        start = snippet.find("```")
        end = snippet.rfind("```")
        if start != -1 and end != -1 and end > start:
            fenced = snippet[start + 3 : end].strip()
            # Drop an optional leading json tag
            if fenced.lower().startswith("json"):
                fenced = fenced[4:].strip()
            snippet = fenced or snippet

    try:
        return json.loads(snippet)
    except json.JSONDecodeError as exc:
        # Try to salvage by locating the first '{' and last '}'.
        first = snippet.find("{")
        last = snippet.rfind("}")
        if first != -1 and last != -1 and last > first:
            candidate = snippet[first : last + 1]
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                pass

        raise RuntimeError(
            "Unable to parse research response. Please try again."
        ) from exc


class ProductResearcher:
    def __init__(self) -> None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "Missing OPENAI_API_KEY. Create a .env with OPENAI_API_KEY set."
            )
        self.client = OpenAI(api_key=api_key)

    def research(self, title: str) -> ProductResearchResult:
        prompt = self._build_prompt(title)

        try:
            response = self.client.responses.create(
                model="gpt-4.1-mini",
                temperature=0.2,
                max_output_tokens=2000,
                input=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "input_text",
                                "text": prompt,
                            }
                        ],
                    }
                ],
            )
        except OpenAIError as exc:
            raise RuntimeError(f"OpenAI API error: {exc}") from exc

        text_block = (response.output_text or "").strip()
        payload = _extract_json_payload(text_block)
        return ProductResearchResult.from_payload(payload)

    @staticmethod
    def _build_prompt(title: str) -> str:
        return f"""
You are a diligent product intelligence analyst.
Task: collect the most complete specs and facts you can about:
"{title}"

Rules:
- Use only pre-training knowledge. Do not invent unknown facts.
- Be thorough: include materials, weight, dimensions (with units), release year, region notes, connectivity/ports, battery/performance where relevant, OS/firmware, compatibility, certifications/safety marks, sustainability notes, in-box contents/accessories, warranty/support norms, and common SKUs/variants.
- Provide a realistic average_price with currency or a sensible range by market.
- Provide at least 5 reputable sources (retailer or manufacturer domains preferred) with clear URLs/domains.
- Keep summary high-signal (positioning + audience + standout traits).
- Keep features concise but cover build, performance, connectivity, power, compatibility, and differentiators.

Return STRICTLY minified JSON ONLY (no markdown, no code fences, no prose) with these keys:
- title (string)
- summary (2-3 sentences)
- features (array of strings; concise but specific)
- dimensions (string; include units or "unknown")
- manufacturer (string; "unknown" if not found)
- average_price (string; include currency or market range)
- notable_versions (array of strings summarizing variants/trims/release years)
- sources (array of strings with domains/URLs; at least 5 when possible)

If any field is unknown, set it to "unknown" (or [] for lists). Do not add extra keys.
"""


class PatternAnimator:
    def __init__(self, canvas: tk.Canvas) -> None:
        self.canvas = canvas
        self.running = False
        self.anim_job: str | None = None
        self.particles: list[dict[str, Any]] = []
        self.confetti: list[dict[str, Any]] = []
        self.mode: str = "orbit"  # orbit | celebrate
        self.celebrate_frames = 0
        self.banner_id: int | None = None
        self.canvas.bind("<Configure>", self._reset_particles)

    def start(self) -> None:
        if self.running and self.mode == "orbit":
            return
        self.mode = "orbit"
        self.running = True
        if not self.particles:
            self._reset_particles()
        self._animate()

    def celebrate(self, message: str = "Research complete!") -> None:
        # Switch to celebration: clear orbit and show confetti + banner.
        self.mode = "celebrate"
        self.running = True
        self.celebrate_frames = 0
        self.canvas.delete("particle")
        self.particles.clear()
        self.confetti.clear()
        self.canvas.delete("banner")
        self.banner_id = self.canvas.create_text(
            self.canvas.winfo_width() / 2,
            self.canvas.winfo_height() / 2,
            text=message,
            fill="#ecfeff",
            font=("Segoe UI Semibold", 16),
            tags="banner",
        )
        self._spawn_confetti(48)
        self._animate()

    def stop(self) -> None:
        self.running = False
        if self.anim_job:
            self.canvas.after_cancel(self.anim_job)
            self.anim_job = None
        self.canvas.delete("particle")
        self.canvas.delete("confetti")
        self.canvas.delete("banner")
        self.particles.clear()
        self.confetti.clear()

    def _reset_particles(self, _event: Any = None) -> None:
        if self.mode != "orbit":
            return
        self.canvas.delete("particle")
        width = max(self.canvas.winfo_width(), 200)
        height = max(self.canvas.winfo_height(), 100)
        max_orbit = min(width, height) / 2 - 10

        palette = ["#22d3ee", "#38bdf8", "#a855f7", "#f472b6", "#f97316"]
        self.particles = []

        for _ in range(32):
            orbit = random.uniform(max_orbit * 0.2, max_orbit)
            size = random.uniform(3, 9)
            angle = random.uniform(0, math.tau)
            speed = random.uniform(0.01, 0.03) * random.choice([-1, 1])
            color = random.choice(palette)
            particle_id = self.canvas.create_oval(
                0,
                0,
                0,
                0,
                outline=color,
                width=1.25,
                tags="particle",
            )
            self.particles.append(
                {
                    "id": particle_id,
                    "orbit": orbit,
                    "angle": angle,
                    "speed": speed,
                    "size": size,
                }
            )

    def _spawn_confetti(self, count: int = 12) -> None:
        width = max(self.canvas.winfo_width(), 200)
        palette = ["#22d3ee", "#38bdf8", "#a855f7", "#f472b6", "#f97316", "#34d399"]
        for _ in range(count):
            x = random.uniform(0, width)
            y = -10
            vy = random.uniform(2.4, 4.2)
            vx = random.uniform(-1.5, 1.5)
            size = random.uniform(6, 12)
            color = random.choice(palette)
            item_id = self.canvas.create_rectangle(
                x,
                y,
                x + size,
                y + size * 0.35,
                fill=color,
                outline="",
                tags="confetti",
            )
            self.confetti.append(
                {
                    "id": item_id,
                    "x": x,
                    "y": y,
                    "vx": vx,
                    "vy": vy,
                    "size": size,
                }
            )

    def _animate(self) -> None:
        if not self.running:
            return

        if self.mode == "celebrate":
            self._animate_confetti()
        else:
            self._animate_orbit()

        self.anim_job = self.canvas.after(25, self._animate)

    def _animate_orbit(self) -> None:
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        center_x = width / 2
        center_y = height / 2

        for particle in self.particles:
            particle["angle"] += particle["speed"]
            x = center_x + particle["orbit"] * math.cos(particle["angle"])
            y = center_y + particle["orbit"] * math.sin(particle["angle"])
            size = particle["size"]
            self.canvas.coords(
                particle["id"],
                x - size,
                y - size,
                x + size,
                y + size,
            )

    def _animate_confetti(self) -> None:
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()

        self.celebrate_frames += 1
        if self.celebrate_frames % 6 == 0:
            self._spawn_confetti(12)

        still_falling: list[dict[str, Any]] = []
        for bit in self.confetti:
            bit["x"] += bit["vx"]
            bit["y"] += bit["vy"]
            self.canvas.coords(
                bit["id"],
                bit["x"],
                bit["y"],
                bit["x"] + bit["size"],
                bit["y"] + bit["size"] * 0.35,
            )
            if bit["y"] < height + 20:
                still_falling.append(bit)
            else:
                self.canvas.delete(bit["id"])
        self.confetti = still_falling

        if self.celebrate_frames > 140:
            # End celebration after ~3.5s
            self.stop()


class ResearchApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Product Research Studio")
        self.configure(bg="#020617")
        self.researcher: ProductResearcher | None = None
        self.status_var = tk.StringVar(value="Ready to research any product title.")

        self._center_window()
        self._build_styles()
        self._build_layout()

    def _center_window(self) -> None:
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        width = max(screen_w // 2, 640)
        height = max(screen_h // 2, 480)
        pos_x = (screen_w - width) // 2
        pos_y = (screen_h - height) // 2
        self.geometry(f"{width}x{height}+{pos_x}+{pos_y}")

    def _build_styles(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        base_font = tkfont.Font(family="Segoe UI", size=11)
        self.option_add("*Font", base_font)
        self.option_add("*TButton.Font", base_font)
        self.option_add("*TEntry.Font", base_font)

        title_font = tkfont.Font(family="Segoe UI Semibold", size=22)
        desc_font = tkfont.Font(family="Segoe UI", size=11)
        action_font = tkfont.Font(family="Segoe UI Semibold", size=12)

        style.configure("Card.TFrame", background="#0b1224")
        style.configure("TLabel", background="#0b1224", foreground="#dce7ff")
        style.configure(
            "Title.TLabel",
            font=title_font,
            foreground="#fefefe",
        )
        style.configure(
            "Description.TLabel",
            font=desc_font,
            foreground="#a5b4fc",
        )
        style.configure(
            "Status.TLabel",
            background="#050915",
            foreground="#7dd3fc",
        )
        style.configure(
            "Action.TButton",
            padding=(16, 10),
            font=action_font,
        )
        style.map(
            "Action.TButton",
            background=[("active", "#22d3ee"), ("!disabled", "#38bdf8")],
            foreground=[("disabled", "#1e293b"), ("!disabled", "#04101f")],
        )

    def _build_layout(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        outer = ttk.Frame(self, padding=32, style="Card.TFrame")
        outer.grid(row=0, column=0, sticky="nsew")
        outer.columnconfigure(0, weight=1)

        header = ttk.Frame(outer, style="Card.TFrame")
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)

        ttk.Label(header, text="Product Research Studio", style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            header,
            text="Drop a specific product name or model number and let ChatGPT "
            "surface specs, features, manufacturers, and price ranges.",
            wraplength=640,
            style="Description.TLabel",
        ).grid(row=1, column=0, pady=(8, 16), sticky="w")

        self.input_var = tk.StringVar()
        entry = ttk.Entry(
            outer,
            textvariable=self.input_var,
            width=60,
        )
        entry.grid(row=1, column=0, sticky="ew")
        entry.focus()

        self.research_button = ttk.Button(
            outer,
            text="Research",
            style="Action.TButton",
            command=self._handle_research,
        )
        self.research_button.grid(row=2, column=0, pady=(12, 8), sticky="ew")

        self.pattern_canvas = tk.Canvas(
            outer,
            height=160,
            background="#050915",
            highlightthickness=0,
        )
        self.pattern_canvas.grid(row=3, column=0, pady=(8, 16), sticky="ew")
        self.animator = PatternAnimator(self.pattern_canvas)

        result_container = ttk.Frame(outer, style="Card.TFrame")
        result_container.grid(row=4, column=0, sticky="nsew")
        outer.rowconfigure(4, weight=1)
        result_container.rowconfigure(0, weight=1)
        result_container.columnconfigure(0, weight=1)

        self.output_widget = tk.Text(
            result_container,
            wrap="word",
            state="disabled",
            background="#050915",
            foreground="#e2e8f0",
            insertbackground="#38bdf8",
            relief="flat",
            padx=16,
            pady=16,
        )
        self.output_widget.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(
            result_container, orient="vertical", command=self.output_widget.yview
        )
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.output_widget.configure(yscrollcommand=scrollbar.set)

        status_bar = ttk.Label(
            outer,
            textvariable=self.status_var,
            style="Status.TLabel",
        )
        status_bar.grid(row=5, column=0, pady=(12, 0), sticky="w")

    def _handle_research(self) -> None:
        query = self.input_var.get().strip()
        if not query:
            messagebox.showinfo(
                "Missing Title", "Please enter a product name, model number, or SKU."
            )
            return

        self.research_button.configure(state="disabled")
        self.status_var.set("Researching… generating insights with ChatGPT.")
        self._write_output("Working on it…")
        self.animator.start()

        thread = threading.Thread(target=self._run_research, args=(query,), daemon=True)
        thread.start()

    def _run_research(self, query: str) -> None:
        attempts = 0
        last_error: str | None = None
        while attempts < 3:
            attempts += 1
            try:
                if self.researcher is None:
                    self.researcher = ProductResearcher()
                result = self.researcher.research(query)
                self.after(0, lambda: self._handle_success(result))
                return
            except Exception as exc:
                last_error = str(exc)
                if "Unable to parse research response" in last_error and attempts < 3:
                    # Retry quietly
                    continue
                break

        # If we exit loop without success
        message = last_error or "Unknown error."
        self.after(0, lambda m=message: self._handle_error(m))

    def _handle_success(self, result: ProductResearchResult) -> None:
        self._write_output(result.as_text())
        self.status_var.set("Research complete. Feel free to run another query.")
        self.research_button.configure(state="normal")
        self.animator.celebrate("Done! Insights ready.")

    def _handle_error(self, message: str) -> None:
        safe_message = message.strip() or "Unknown error. Please check your API key, network, and try again."
        # Mirror the message in the output pane and status bar so nothing is hidden.
        self._write_output(f"Something went wrong:\n  {safe_message}")
        self.status_var.set(f"Unable to finish research: {safe_message}")
        self.research_button.configure(state="normal")
        self.animator.stop()

    def _write_output(self, text: str) -> None:
        self.output_widget.configure(state="normal")
        self.output_widget.delete("1.0", tk.END)
        self.output_widget.insert("1.0", text)
        self.output_widget.configure(state="disabled")


if __name__ == "__main__":
    app = ResearchApp()
    app.mainloop()

