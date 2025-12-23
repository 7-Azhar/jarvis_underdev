import sys
import cv2
import numpy as np
import mediapipe as mp
import math
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget
from PyQt6.QtCore import QThread, pyqtSignal, Qt, QPoint, QRect
from PyQt6.QtGui import QImage, QPainter, QPen, QColor, QFont, QBrush, QPixmap

# --- SYSTEM CONFIG ---
APP_NAME = "STARK ENGINE v4.0 // INFINITE WORKSPACE"
res_w, res_h = 1920, 1080
BG_COLOR = QColor(10, 10, 15)
GRID_COLOR = QColor(255, 255, 255, 30)

# --- MATH CORE: PROCEDURAL MESH FACTORY ---
class MeshFactory:
    @staticmethod
    def get_mesh(shape_type):
        verts, edges = [], []
        
        if shape_type == "CUBE":
            # Simple Cube
            s = 100
            verts = np.array([[-s,-s,-s], [s,-s,-s], [s,s,-s], [-s,s,-s],
                              [-s,-s,s], [s,-s,s], [s,s,s], [-s,s,s]])
            edges = [(0,1),(1,2),(2,3),(3,0), (4,5),(5,6),(6,7),(7,4),
                     (0,4),(1,5),(2,6),(3,7)]
            
        elif shape_type == "SPHERE":
            # UV Sphere
            lat, lon, r = 16, 16, 120
            for i in range(lat + 1):
                theta = i * np.pi / lat
                for j in range(lon + 1):
                    phi = j * 2 * np.pi / lon
                    x = r * np.sin(theta) * np.cos(phi)
                    y = r * np.cos(theta)
                    z = r * np.sin(theta) * np.sin(phi)
                    verts.append([x, y, z])
            verts = np.array(verts)
            # Edges
            for i in range(lat):
                for j in range(lon):
                    p1 = i * (lon + 1) + j
                    p2 = p1 + lon + 1
                    edges.append((p1, p1 + 1))
                    edges.append((p1, p2))

        elif shape_type == "CYLINDER":
            segments, r, h = 16, 100, 200
            # Top and Bottom circles
            for i in range(segments):
                theta = i * 2 * np.pi / segments
                x = r * np.cos(theta)
                z = r * np.sin(theta)
                verts.append([x, -h/2, z])
                verts.append([x, h/2, z])
            verts = np.array(verts)
            for i in range(0, len(verts), 2):
                verts_idx = len(verts)
                # Connect top/bottom
                edges.append((i, i+1))
                # Connect ring
                next_i = (i + 2) % verts_idx
                edges.append((i, next_i))
                edges.append((i+1, next_i+1))

        elif shape_type == "TORUS":
            # Donut
            major, minor, rings, sectors = 140, 60, 24, 16
            for r in range(rings + 1):
                theta = r * 2 * np.pi / rings
                for s in range(sectors + 1):
                    phi = s * 2 * np.pi / sectors
                    x = (major + minor * np.cos(theta)) * np.cos(phi)
                    y = (major + minor * np.cos(theta)) * np.sin(phi)
                    z = minor * np.sin(theta)
                    verts.append([x, y, z])
            verts = np.array(verts)
            for r in range(rings):
                for s in range(sectors):
                    cur = r * (sectors + 1) + s
                    next_r = ((r + 1) % rings) * (sectors + 1) + s
                    next_s = r * (sectors + 1) + ((s + 1) % sectors)
                    edges.append((cur, next_r))
                    edges.append((cur, next_s))

        return verts, edges

# --- THE WORLD ENGINE (CAMERA & OBJECTS) ---
class WorldEngine:
    def __init__(self):
        self.cam_pos = np.array([0.0, 0.0]) # Camera X, Y (Infinite Pan)
        self.zoom = 1.0
        
        # Current Object
        self.verts, self.edges = MeshFactory.get_mesh("TORUS")
        self.rotation = np.array([0.5, 0.5, 0.0]) # Pitch, Yaw, Roll
        self.obj_velocity = np.array([0.002, 0.002]) # Spin Momentum

    def set_mesh(self, type_name):
        self.verts, self.edges = MeshFactory.get_mesh(type_name)

    def rotate(self, dx, dy):
        # Arcball-ish rotation
        speed = 0.005
        self.rotation[1] += dx * speed
        self.rotation[0] -= dy * speed
        self.obj_velocity = np.array([-dy * speed * 0.1, dx * speed * 0.1])

    def pan(self, dx, dy):
        # Move camera opposite to hand drag
        self.cam_pos[0] -= dx
        self.cam_pos[1] -= dy

    def update_physics(self, is_grabbed):
        if not is_grabbed:
            self.rotation[0] += self.obj_velocity[0]
            self.rotation[1] += self.obj_velocity[1]
            self.obj_velocity *= 0.98 # Friction

    def get_projected_points(self):
        # 1. Rotation Matrix
        rx, ry, rz = self.rotation
        c, s = np.cos(rx), np.sin(rx); Rx = np.array([[1,0,0],[0,c,-s],[0,s,c]])
        c, s = np.cos(ry), np.sin(ry); Ry = np.array([[c,0,s],[0,1,0],[-s,0,c]])
        R = Ry @ Rx

        # 2. Transform & Scale
        transformed = (self.verts * self.zoom) @ R.T
        
        # 3. Project to Screen (Perspective)
        focal = 800
        z_offset = 600
        
        # Center of screen + Camera Offset
        cx = res_w / 2 - self.cam_pos[0]
        cy = res_h / 2 - self.cam_pos[1]

        points_2d = []
        for v in transformed:
            z = v[2] + z_offset
            if z <= 0.1: z = 0.1
            
            x = (v[0] * focal) / z + cx
            y = (v[1] * focal) / z + cy
            points_2d.append(QPoint(int(x), int(y)))
            
        return points_2d

# --- THREAD 1: VISION BACKEND ---
class VisionWorker(QThread):
    update_signal = pyqtSignal(np.ndarray, object, object)

    def __init__(self):
        super().__init__()
        self.running = True
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(min_detection_confidence=0.8, min_tracking_confidence=0.8, max_num_hands=2)
        self.cap = cv2.VideoCapture(0)
        self.cap.set(3, 1280); self.cap.set(4, 720)
        
        # Smoothing buffers
        self.prev_r, self.prev_l = np.array([0,0]), np.array([0,0])

    def smooth(self, prev, curr):
        # Dynamic smoothing: Fast movement = less smooth, Slow = more smooth
        dist = np.linalg.norm(curr - prev)
        alpha = min(0.8, 0.2 + dist / 100.0)
        return prev + alpha * (curr - prev)

    def run(self):
        while self.running:
            success, frame = self.cap.read()
            if not success: continue
            
            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self.hands.process(rgb)
            
            r_hand, l_hand = None, None

            if results.multi_hand_landmarks:
                for hand_lms, handedness in zip(results.multi_hand_landmarks, results.multi_handedness):
                    label = handedness.classification[0].label
                    
                    # Coords
                    raw = np.array([hand_lms.landmark[8].x * res_w, hand_lms.landmark[8].y * res_h])
                    
                    # Pinch Logic
                    idx = np.array([hand_lms.landmark[8].x, hand_lms.landmark[8].y])
                    thb = np.array([hand_lms.landmark[4].x, hand_lms.landmark[4].y])
                    dist = np.linalg.norm(idx - thb)
                    pinched = dist < 0.05
                    
                    data = {'pinched': pinched}

                    if label == "Right":
                        self.prev_r = self.smooth(self.prev_r, raw)
                        data['pos'] = (int(self.prev_r[0]), int(self.prev_r[1]))
                        r_hand = data
                    else:
                        self.prev_l = self.smooth(self.prev_l, raw)
                        data['pos'] = (int(self.prev_l[0]), int(self.prev_l[1]))
                        l_hand = data

            self.update_signal.emit(frame, r_hand, l_hand)

    def stop(self):
        self.running = False; self.cap.release()

# --- THREAD 2: UI FRONTEND ---
class StarkOverlay(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setGeometry(0, 0, res_w, res_h)
        
        self.bg_frame = None
        self.r_hand, self.l_hand = None, None
        
        # Engine
        self.world = WorldEngine()
        
        # Interaction Memory
        self.last_r_pos = None
        self.last_l_pos = None
        self.initial_pinch_dist = None
        self.initial_zoom = 1.0
        
        # UI
        self.buttons = [
            (QRect(20, 100, 120, 50), "CUBE"),
            (QRect(20, 160, 120, 50), "SPHERE"),
            (QRect(20, 220, 120, 50), "CYLINDER"),
            (QRect(20, 280, 120, 50), "TORUS"),
            (QRect(20, 340, 120, 50), "RESET VIEW"),
        ]

    def process(self, frame, r_hand, l_hand):
        # Update BG
        h, w, ch = frame.shape
        img = QImage(frame.data, w, h, ch*w, QImage.Format.Format_RGB888)
        self.bg_frame = img.scaled(res_w, res_h, Qt.AspectRatioMode.KeepAspectRatioByExpanding)
        
        self.r_hand = r_hand
        self.l_hand = l_hand
        
        # --- UI INTERACTION (Right Hand Click) ---
        if r_hand and r_hand['pinched']:
            cx, cy = r_hand['pos']
            for rect, label in self.buttons:
                if rect.contains(cx, cy):
                    if label == "RESET VIEW": 
                        self.world.cam_pos = np.array([0.0, 0.0])
                        self.world.zoom = 1.0
                    else: self.world.set_mesh(label)

        # --- GESTURE LOGIC ---
        
        # 1. TWO-HAND ZOOM (Pinch Both)
        if r_hand and l_hand and r_hand['pinched'] and l_hand['pinched']:
            p1 = np.array(r_hand['pos'])
            p2 = np.array(l_hand['pos'])
            curr_dist = np.linalg.norm(p1 - p2)
            
            if self.initial_pinch_dist is None:
                self.initial_pinch_dist = curr_dist
                self.initial_zoom = self.world.zoom
            else:
                # Calculate Scale Factor
                ratio = curr_dist / self.initial_pinch_dist
                # Smooth Zoom
                self.world.zoom = self.initial_zoom * ratio
                
            # Reset single-hand trackers to prevent conflict
            self.last_r_pos = None
            self.last_l_pos = None

        else:
            self.initial_pinch_dist = None
            
            # 2. RIGHT HAND: ROTATE (Grab & Spin)
            if r_hand and r_hand['pinched']:
                curr = np.array(r_hand['pos'])
                if self.last_r_pos is not None:
                    dx, dy = curr - self.last_r_pos
                    self.world.rotate(dx, dy)
                    self.world.update_physics(is_grabbed=True)
                self.last_r_pos = curr
            else:
                self.last_r_pos = None
                self.world.update_physics(is_grabbed=False)

            # 3. LEFT HAND: PAN (Grab & Drag World)
            if l_hand and l_hand['pinched']:
                curr = np.array(l_hand['pos'])
                if self.last_l_pos is not None:
                    dx, dy = curr - self.last_l_pos
                    self.world.pan(dx, dy)
                self.last_l_pos = curr
            else:
                self.last_l_pos = None

        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # 1. Background
        if self.bg_frame:
            painter.drawImage(0, 0, self.bg_frame)
            painter.fillRect(0, 0, res_w, res_h, QColor(5, 5, 10, 220)) # Dark tint

        # 2. Infinite Grid (Projected)
        self.draw_infinite_grid(painter)

        # 3. 3D Object
        pts = self.world.get_projected_points()
        pen = QPen(QColor(0, 255, 255), 2)
        painter.setPen(pen)
        for s, e in self.world.edges:
            if s < len(pts) and e < len(pts):
                painter.drawLine(pts[s], pts[e])

        # 4. UI & Cursors
        self.draw_ui(painter)
        self.draw_cursors(painter)

    def draw_infinite_grid(self, painter):
        # A simple visual trick: Draw a grid that offsets based on camera pos
        painter.setPen(QPen(GRID_COLOR, 1))
        
        # Grid spacing scales with zoom
        spacing = int(100 * self.world.zoom)
        if spacing < 20: spacing = 20
        
        offset_x = int(self.world.cam_pos[0]) % spacing
        offset_y = int(self.world.cam_pos[1]) % spacing
        
        # Center grid on screen
        cx, cy = res_w // 2, res_h // 2
        
        # Draw Lines
        for i in range(-cx + offset_x, res_w + cx, spacing):
            painter.drawLine(i, 0, i, res_h)
        for i in range(-cy + offset_y, res_h + cy, spacing):
            painter.drawLine(0, i, res_w, i)

    def draw_ui(self, painter):
        painter.setPen(QColor(0, 255, 255))
        painter.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        painter.drawText(20, 60, "MESH FACTORY")
        
        for rect, text in self.buttons:
            # Check Hover (Simple mouse-free approximation via color)
            painter.setBrush(QColor(0, 0, 0, 150))
            painter.setPen(QPen(QColor(0, 255, 255), 2))
            painter.drawRoundedRect(rect, 5, 5)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    def draw_cursors(self, painter):
        for h, c in [(self.r_hand, QColor(0,255,255)), (self.l_hand, QColor(255,0,255))]:
            if h:
                x, y = h['pos']
                # Reticle
                painter.setPen(QPen(c, 2))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawLine(x-10, y, x+10, y)
                painter.drawLine(x, y-10, x, y+10)
                
                # Active State
                if h['pinched']:
                    painter.setBrush(QColor(c.red(), c.green(), c.blue(), 100))
                    painter.drawEllipse(QPoint(x, y), 25, 25)

# --- MAIN ---
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.gui = StarkOverlay()
        self.setCentralWidget(self.gui)
        self.showFullScreen()
        
        self.thread = VisionWorker()
        self.thread.update_signal.connect(self.gui.process)
        self.thread.start()

    def closeEvent(self, e):
        self.thread.stop(); e.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = MainWindow()
    sys.exit(app.exec())