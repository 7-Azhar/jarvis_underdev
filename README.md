STARK ENGINE v4.0 — Infinite Gesture-Controlled 3D Workspace

STARK ENGINE v4.0 is a real-time gesture-driven 3D visualization engine that transforms your webcam into an infinite interactive workspace. Using computer vision and hand-tracking, users can rotate, pan, zoom, and switch between procedural 3D meshes without a mouse or keyboard.

This project is built for experimentation, learning, and futuristic UI exploration.

✨ Features

Real-time hand tracking using webcam

Gesture-based rotate, pan, zoom controls

Procedural 3D meshes:

Cube

Sphere

Cylinder

Torus

Infinite grid workspace with camera panning

Physics-based object inertia (spin momentum)

Smooth gesture interpolation & adaptive motion smoothing

Fullscreen transparent UI overlay

Modular, extensible architecture

🧠 Gesture Controls
Gesture	Action
Right hand pinch + drag	Rotate 3D object
Left hand pinch + drag	Pan workspace
Both hands pinch	Zoom in / out
Right hand pinch on UI button	Switch mesh
RESET VIEW button	Reset camera & zoom
🖥️ System Requirements

Python 3.9 – 3.12

Webcam (mandatory)

Windows / Linux (macOS may require camera permission fixes)

GPU optional (CPU works fine)

📦 Installation
1️⃣ Clone the repository
git clone https://github.com/your-username/stark-engine-v4.git
cd stark-engine-v4

2️⃣ Create virtual environment (recommended)
python -m venv venv
venv\Scripts\activate   # Windows
source venv/bin/activate # Linux/Mac

3️⃣ Install dependencies
pip install -r requirements.txt


Required packages

opencv-python
numpy
mediapipe
PyQt6

▶️ Run the Engine
python main.py


The application will launch in fullscreen mode.
Allow camera access when prompted.

To exit, simply close the window (ALT + F4 / ESC depending on OS).

🧩 Project Architecture
├── MeshFactory        # Procedural 3D mesh generation
├── WorldEngine        # Camera, projection, physics
├── VisionWorker       # Hand tracking thread (MediaPipe)
├── StarkOverlay       # UI rendering & interaction layer
├── MainWindow         # Application bootstrap


Each component is isolated and easy to extend.

🔧 Customization

You can easily:

Add new 3D shapes in MeshFactory.get_mesh()

Adjust camera physics and zoom sensitivity

Change grid density and color

Map new gestures or UI buttons

Integrate shaders or OpenGL later

⚠️ Notes & Known Limitations

Lighting conditions affect hand tracking accuracy

Extremely fast hand motion may reduce precision

Designed for single-user interaction

macOS may require manual camera permission setup

🚀 Future Ideas

OpenGL / Vulkan rendering backend

Gesture-based UI menus

Multi-object scene support

Voice + gesture hybrid controls

XR / AR integration

Recording & playback of interactions

📜 License

This project is released under the MIT License.
You are free to use, modify, distribute, and build upon it.

🙌 Credits

Built with:

MediaPipe Hands

OpenCV

PyQt6

NumPy
