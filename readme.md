# 🤖 ULTRON PRIME — The Ultimate Cross-Platform Autonomous Desktop Intelligence

**Architected, Engineered & Maintained by [Maheshwar](https://github.com/Maheshwar-labs)**  
*Platforms: Windows | macOS | Linux | Python 3.11+*

## 🌐 Overview & Core Capabilities

**ULTRON PRIME** is a full-scale Supreme Desktop Intelligence built by **Maheshwar** to provide A-to-Z sovereignty over your computer. It merges native real-time audio streaming (Gemini Live API) with offline-ready fallbacks (Ollama, LM Studio, Whisper, Piper) to listen, see your screen/webcam, recall conversations, and execute multi-step workflows.

* **🎙️ Voice & Clap Launcher:** Real-time voice interaction, wake-word/push-to-talk (`Ctrl + Space`), and background tray launcher via `clap_launcher.pyw`.
* **🚶 Presence Awareness:** Detects idle states or lock screens to hold non-urgent alerts until you return.
* **🧠 Persistent Memory:** Local conversation logs (`memory/conversations/`) and long-term fact vault (`memory/long_term.json`).
* **🖥️ OS & Hardware Control:** Manage apps, volume, brightness, dark mode, Wi-Fi, power states, and system telemetry with undo support.
* **👁️ Vision & Biometrics:** Real-time screen/webcam analysis, Face Lock (`face_lock/`), and Holo Desk (`holo_desk/`).
* **🧵 Background Agents & HUD:** Autonomous deep-research agents (`agents/`), 3D reactor core HUD (`gui/`), and QR-paired mobile remote (`dashboard/`).

---

## 💻 Installation & Quickstart

### Method 1: VS Code Editor
1. **Open Repository:** Open VS Code and clone or open `https://github.com/Maheshwar-labs/Ultron-Prime.git`.
2. **Select Interpreter:** Press `Ctrl + Shift + P`, select `Python: Select Interpreter`, and choose Python 3.11+.
3. **Step 1 — Run Setup:** Open `setup.py` and click **▶ Run Python File** to install OS dependencies and automation engines.
4. **Step 2 — Launch:** Open `main.py` and click **▶ Run Python File** (enter your Gemini API key on first launch).

### Method 2: Command Prompt / Terminal
```bash
git clone https://github.com/Maheshwar-labs/Ultron-Prime.git
cd Ultron-Prime

# (Optional) Virtual Environment
python -m venv venv
venv\Scripts\activate  # Windows | source venv/bin/activate on macOS/Linux

# Step 1: Install dependencies
python setup.py

# Step 2: Launch ULTRON PRIME
python main.py
```

### Essential Utilities
* `pythonw clap_launcher.pyw` — Starts system tray double-clap listener.
* `python tools/make_release.py` — Generates a clean public release archive.

---

## 🗂️ Project Directory Structure

```text
Ultron-Prime/
├── main.py                  # Core loop (Gemini Live, audio I/O, tool dispatch)
├── setup.py                 # OS-aware automated dependency installer
├── ui.py                    # Main HUD entry & plugin bridge
├── clap_launcher.pyw        # System tray double-clap launcher
├── actions/                 # Core OS, file, browser & hardware controls
├── agents/                  # Autonomous background research routines
├── core/                    # Presence, task engine, safety gates & undo logic
├── dashboard/               # QR-paired mobile remote web dashboard
├── face_lock/               # Biometric webcam face lock module
├── gui/                     # Command-center HUD & 3D reactor core
├── holo_desk/               # Interactive holographic desk module
├── memory/                  # Local conversation logs & long-term vault
├── plugins/                 # Drop-in modular Python skills
└── providers/               # LLM, Whisper STT & Piper TTS engines
```

---

## 💬 Quick Command Examples
* *"Open VS Code, set volume to 40%, and check my CPU and RAM usage."*
* *"Organize my Desktop folder by file type"* (say *"Undo"* to revert).
* *"What did we talk about yesterday regarding my project?"*
* *"Look at my screen and explain this error"* or *"Play focus music on the HUD."*

## 🔒 Privacy & Creator
* **100% Local Storage:** API keys, memory logs, and reports remain isolated on your machine and ignored by `.gitignore`.
* **Creator:** Engineered by **[Maheshwar](https://github.com/Maheshwar-labs)** | **Repo:** [Maheshwar-labs/Ultron-Prime](https://github.com/Maheshwar-labs/Ultron-Prime)
