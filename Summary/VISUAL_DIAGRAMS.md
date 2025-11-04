# Visual Diagrams & Illustrations

This document provides ASCII art diagrams and visual representations to help understand the system.

---

## Table of Contents
1. [System Architecture](#system-architecture)
2. [Zone Detection Visualization](#zone-detection-visualization)
3. [Line Crossing Detection](#line-crossing-detection)
4. [Processing Pipeline](#processing-pipeline)
5. [Coordinate Systems](#coordinate-systems)
6. [Data Structures](#data-structures)
7. [Frame Annotation Layers](#frame-annotation-layers)

---

## System Architecture

### High-Level Component Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        USER INTERFACE                           │
│                    (Web Browser - Port 5000)                    │
└────────────────┬────────────────────────────────────────────────┘
                 │
                 │ HTTP/JSON
                 ↓
┌─────────────────────────────────────────────────────────────────┐
│                      FLASK WEB SERVER                           │
│  ┌──────────────┬──────────────┬──────────────┬─────────────┐  │
│  │   Upload     │   Process    │  Download    │   Static    │  │
│  │   Endpoint   │   Endpoint   │  Endpoint    │   Files     │  │
│  └──────────────┴──────────────┴──────────────┴─────────────┘  │
└────────────────┬────────────────────────────────────────────────┘
                 │
                 ↓
┌─────────────────────────────────────────────────────────────────┐
│                    VIDEO PROCESSING ENGINE                      │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                      Input Handler                        │  │
│  │  - Video file validation                                  │  │
│  │  - Metadata extraction (width, height, FPS)              │  │
│  │  - Frame-by-frame reader (OpenCV VideoCapture)           │  │
│  └────────────────────────┬─────────────────────────────────┘  │
│                            ↓                                     │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                   Detection Module                        │  │
│  │  ┌────────────────┐        ┌─────────────────┐          │  │
│  │  │  YOLO Model    │  ────→ │  ByteTrack      │          │  │
│  │  │  (yolo11n.pt)  │        │  Tracker        │          │  │
│  │  │  - Detect      │        │  - Assign IDs   │          │  │
│  │  │  - Classify    │        │  - Match across │          │  │
│  │  │  - Localize    │        │    frames       │          │  │
│  │  └────────────────┘        └─────────────────┘          │  │
│  └────────────────────────┬─────────────────────────────────┘  │
│                            ↓                                     │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                  Analysis Module                          │  │
│  │  ┌────────────────────┬───────────────────────┐          │  │
│  │  │  Zone Detection    │  Line Counting        │          │  │
│  │  │  - Point-in-poly   │  - Cross product      │          │  │
│  │  │  - Active status   │  - Direction detect   │          │  │
│  │  │  - ID tracking     │  - Duplicate prevent  │          │  │
│  │  └────────────────────┴───────────────────────┘          │  │
│  └────────────────────────┬─────────────────────────────────┘  │
│                            ↓                                     │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                 Visualization Module                      │  │
│  │  - Bounding boxes (Supervision BoxAnnotator)             │  │
│  │  - Labels (Supervision LabelAnnotator)                   │  │
│  │  - Centroids & trails (OpenCV drawing)                   │  │
│  │  - Zones (Polygon overlay)                               │  │
│  │  - Lines (Line drawing with labels)                      │  │
│  │  - Statistics panel (Text overlay)                       │  │
│  └────────────────────────┬─────────────────────────────────┘  │
│                            ↓                                     │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                   Output Handler                          │  │
│  │  - Frame writing (VideoWriter)                           │  │
│  │  - Codec: MP4V                                           │  │
│  │  - Statistics generation (JSON)                          │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                 │
                 ↓
┌─────────────────────────────────────────────────────────────────┐
│                       OUTPUT FILES                              │
│  - Processed video (MP4)                                        │
│  - Statistics JSON                                              │
└─────────────────────────────────────────────────────────────────┘
```

---

## Zone Detection Visualization

### Point-in-Polygon: Ray Casting Algorithm

```
Example: Is Point P inside Polygon?

Polygon (hexagon):
        A ───────── B
       ╱             ╲
      ╱               ╲
     F                 C
      ╲               ╱
       ╲             ╱
        E ───────── D

Test Point P: (50, 40)

Step 1: Cast ray from P to infinity (horizontal right)
        A ───────── B
       ╱      P→→→→→→╲→→→→→→→→→→→→→→→→→∞
      ╱               ╲
     F                 C
      ╲               ╱
       ╲             ╱
        E ───────── D

Step 2: Count intersections with polygon edges
        - Ray crosses edge B-C: ✓ (intersection 1)
        - Ray crosses edge C-D: ✓ (intersection 2)
        Total: 2 intersections

Step 3: Determine inside/outside
        2 = EVEN → Point is OUTSIDE

Alternative Point Q: (50, 50)
        A ───────── B
       ╱      Q→→→→→╲→→→→→→→→→→→→→→→→→∞
      ╱               ╲
     F                 C
      ╲               ╱
       ╲             ╱
        E ───────── D

        - Ray crosses edge B-C: ✓ (intersection 1)
        1 = ODD → Point is INSIDE ✓
```

### Zone Activation States

```
State 1: INACTIVE (No persons detected)
┌ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┐
│                                     │
│         EMPTY ZONE                  │  Display: RED overlay
│                                     │  Label: "Zone: NOT ACTIVE"
│                                     │  Color: (0, 0, 255) BGR
└ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┘

zone_ids['Zone'] = {}  (empty set)
is_active = False


State 2: ACTIVE (One person detected)
┌ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┐
│                                     │
│          ┌──────────┐               │  Display: GREEN overlay
│          │ PERSON   │  ID: 42       │  Label: "Zone: ACTIVE"
│          │   ●      │  ← Centroid   │  Color: (0, 255, 0) BGR
│          └──────────┘               │
│               ●      ← Bottom-center│
└ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┘

zone_ids['Zone'] = {42}
is_active = True


State 3: ACTIVE (Multiple persons)
┌ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┐
│   ┌──────┐        ┌──────┐         │
│   │  42  │        │  57  │         │  Display: GREEN overlay
│   │  ●   │        │  ●   │         │  Label: "Zone: ACTIVE"
│   └──────┘        └──────┘         │  IDs: {42, 57}
│      ●               ●              │
└ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┘

zone_ids['Zone'] = {42, 57}
is_active = True
```

### Bottom-Center Anchor Point Explained

```
Person Detection with Different Anchor Points:

Bounding Box:        Top-Center:         Center:           Bottom-Center:
┌─────────────┐      ┌─────────────┐     ┌─────────────┐   ┌─────────────┐
│             │      │      ●      │     │             │   │             │
│             │      │             │     │      ●      │   │             │
│   PERSON    │      │   PERSON    │     │   PERSON    │   │   PERSON    │
│             │      │             │     │             │   │             │
│             │      │             │     │             │   │      ●      │
└─────────────┘      └─────────────┘     └─────────────┘   └─────────────┘
                                                                   ↑
                                                    Used in this system!

Why Bottom-Center?
1. Represents "feet position" - where person stands
2. More stable across camera angles
3. Better for ground-level zones
4. Intuitive for "person is here" concept


Example with Zone Boundary:

Camera View (side angle):
                             ┌─ ─ ─ ─ ─ ─ ─ ─ ─ ─  Zone boundary
                             │
  Person partially in zone:  │  ┌──────────┐
                             │  │  HEAD    │  ← Top outside
                             │  │  TORSO   │  ← Center on border
                             │  │  LEGS    │  ← Bottom inside
                             │  └──────────┘
                             │       ●         ← Bottom-center INSIDE
                             │
Bottom-center is inside → Zone ACTIVE ✓

This matches human intuition: "The person is standing in the zone"
```

---

## Line Crossing Detection

### Cross Product Method

```
Line: from Point A (x1, y1) to Point B (x2, y2)
Person: at Point P (x0, y0)

Visual:
        B (x2, y2)
       ╱
      ╱
     ╱        P (x0, y0)  ← Person position
    ╱             ●
   ╱
  ╱
 A (x1, y1)


Vectors:
  AB = (x2 - x1, y2 - y1)  # Line direction vector
  AP = (x0 - x1, y0 - y1)  # Vector from A to P

Cross Product (2D):
  AB × AP = (x2 - x1) × (y0 - y1) - (y2 - y1) × (x0 - x1)

Result Interpretation:
  > 0  →  P is on the LEFT side of line AB
  < 0  →  P is on the RIGHT side of line AB
  = 0  →  P is exactly ON the line AB
```

### Crossing Detection Over Time

```
Frame Sequence showing person crossing line:

Frame 1 (t=0):                  Frame 2 (t=1):

    LEFT │ RIGHT                    LEFT │ RIGHT
         │                               │
    ●    │                          ●    │
   P1    │                         P1    │
    👤   │                         👤    │
         │                               │
         │                               │

old_side = +50 (LEFT)           new_side = +30 (LEFT)
Status: No crossing             Status: Still LEFT side


Frame 3 (t=2):                  Frame 4 (t=3):

    LEFT │ RIGHT                    LEFT │ RIGHT
         │                               │
         │ ●                             │    ●
         │ P1                            │    P1
         │ 👤                            │    👤
         │                               │
         │                               │

old_side = +30 (LEFT)           new_side = -40 (RIGHT)
new_side = -20 (RIGHT)
Status: ✓ CROSSING DETECTED!    old_side × new_side = (+30) × (-40) = -1200 < 0
Direction: LEFT → RIGHT         ✓ Person crossed from LEFT to RIGHT
Count: IN += 1                  ✓ Mark ID as counted


Frame 5 (t=4):
    LEFT │ RIGHT
         │
         │      ●
         │      P1
         │      👤
         │
         │

old_side = -40 (RIGHT)
new_side = -60 (RIGHT)
Status: Already counted, ignore
```

### Direction Determination

```
Horizontal Line (Entry/Exit):

Configuration 1: IN = crossing downward
                                        IN direction ↓
                                              ↓
                                              ↓
════════════════════════════════════════════════════════ Line
                                              ↑
                                              ↑
                                        OUT direction ↑

- Person moves from ABOVE line (side > 0)
- To BELOW line (side < 0)
- Result: IN count += 1

- Person moves from BELOW line (side < 0)
- To ABOVE line (side > 0)
- Result: OUT count += 1


Configuration 2: Vertical Line (Left/Right)

    IN ←        │        → OUT
    IN ←  Line  │  Line  → OUT
    IN ←        │        → OUT

- Person moves from LEFT (side > 0) to RIGHT (side < 0): IN += 1
- Person moves from RIGHT (side < 0) to LEFT (side > 0): OUT += 1
```

### Distance Verification

```
Why check distance?

Scenario 1: Person crosses near the line (VALID)

    ●P1 ─→ ─→ ─→│─→ ─→ ●P2
                │            Distance = 5 pixels
════════════════│════════════ Line
                │
         threshold = 45 pixels

distance (5) < threshold (45)  ✓ COUNT THIS CROSSING


Scenario 2: Person far from line (INVALID)

    ●P1 ─→ ─→ ─→ ─→ ─→ ●P2
                                Distance = 80 pixels

════════════════════════════ Line
         ↑
         threshold = 45 pixels

distance (80) > threshold (45)  ✗ IGNORE (false positive)

Reason: Person walked parallel to line but far away
        Side changed due to walking angle, not actual crossing
```

### Duplicate Prevention

```
Track State Management:

Person ID: 42

Frame 1: Approaching line
┌──────────────────────────────────┐
│ track_history[42] = (100, 150)   │  ← Previous position
│ track_counted[42] = False        │  ← Not counted yet
│ line_counts['in'] = 5            │  ← Current count
└──────────────────────────────────┘

Frame 2: Crossing detected!
┌──────────────────────────────────┐
│ track_history[42] = (100, 180)   │  ← New position (crossed)
│ track_counted[42] = True         │  ← Mark as counted!
│ line_counts['in'] = 6            │  ← Increment count
└──────────────────────────────────┘
✓ Person 42 counted as IN

Frame 3-10: Person still near line
┌──────────────────────────────────┐
│ track_counted[42] = True         │  ← Already counted
└──────────────────────────────────┘
Check: track_counted[42] == True
Action: SKIP (don't count again)

This prevents:
❌ Double counting when person stands on line
❌ Re-counting due to detection jitter
❌ Multiple counts from single crossing
```

---

## Processing Pipeline

### Frame-by-Frame Processing Flow

```
┌─────────────────────────────────────────────────────────────────┐
│  START: Open video file                                         │
└────────────────────────┬────────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────────┐
│  LOOP: For each frame in video                                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌────────────────────────────────────────────────────────┐    │
│  │ STEP 1: Read Frame                                      │    │
│  │   cap.read() → returns frame (numpy array)             │    │
│  │   If no frame: break loop                              │    │
│  └──────────────────────┬─────────────────────────────────┘    │
│                         ↓                                        │
│  ┌────────────────────────────────────────────────────────┐    │
│  │ STEP 2: YOLO Detection                                 │    │
│  │   Input: frame (H×W×3 RGB image)                       │    │
│  │   Process:                                             │    │
│  │     - Neural network inference                         │    │
│  │     - NMS (Non-Maximum Suppression)                    │    │
│  │     - Filter by confidence (>0.4)                      │    │
│  │   Output: List of bounding boxes                       │    │
│  │     [(x1,y1,x2,y2, conf, class), ...]                  │    │
│  └──────────────────────┬─────────────────────────────────┘    │
│                         ↓                                        │
│  ┌────────────────────────────────────────────────────────┐    │
│  │ STEP 3: Tracking (ByteTrack)                           │    │
│  │   Input: Current detections + previous tracks          │    │
│  │   Process:                                             │    │
│  │     - Match detections to existing tracks (IoU)        │    │
│  │     - Assign new IDs to new detections                 │    │
│  │     - Update track states (Kalman filter)              │    │
│  │   Output: Detections with persistent IDs               │    │
│  │     [(x1,y1,x2,y2, conf, class, track_id), ...]        │    │
│  └──────────────────────┬─────────────────────────────────┘    │
│                         ↓                                        │
│  ┌────────────────────────────────────────────────────────┐    │
│  │ STEP 4: Convert to Supervision Format                  │    │
│  │   sv.Detections.from_ultralytics(results)              │    │
│  │   Standardized format for annotation tools             │    │
│  └──────────────────────┬─────────────────────────────────┘    │
│                         ↓                                        │
│  ┌────────────────────────────────────────────────────────┐    │
│  │ STEP 5: For Each Detection                             │    │
│  │ ┌────────────────────────────────────────────────┐     │    │
│  │ │ A. Calculate Centroid                          │     │    │
│  │ │    cx = (x1 + x2) / 2                          │     │    │
│  │ │    cy = (y1 + y2) / 2                          │     │    │
│  │ │                                                │     │    │
│  │ │ B. Check Zone Containment                      │     │    │
│  │ │    For each zone:                              │     │    │
│  │ │      bottom_center = (cx, y2)                  │     │    │
│  │ │      if point_in_polygon(bottom_center, zone): │     │    │
│  │ │        zone_ids[zone].add(track_id)            │     │    │
│  │ │                                                │     │    │
│  │ │ C. Check Line Crossing                         │     │    │
│  │ │    For each line:                              │     │    │
│  │ │      old_side = cross_product(old_centroid)    │     │    │
│  │ │      new_side = cross_product(new_centroid)    │     │    │
│  │ │      if old_side × new_side < 0:               │     │    │
│  │ │        distance = point_to_line_distance()     │     │    │
│  │ │        if distance < threshold:                │     │    │
│  │ │          register_crossing(direction)          │     │    │
│  │ │                                                │     │    │
│  │ │ D. Update History                              │     │    │
│  │ │    track_history[track_id].append(centroid)    │     │    │
│  │ └────────────────────────────────────────────────┘     │    │
│  └──────────────────────┬─────────────────────────────────┘    │
│                         ↓                                        │
│  ┌────────────────────────────────────────────────────────┐    │
│  │ STEP 6: Draw Annotations                               │    │
│  │   - Bounding boxes (Supervision)                       │    │
│  │   - Labels with IDs (Supervision)                      │    │
│  │   - Centroids (OpenCV circles)                         │    │
│  │   - Motion trails (OpenCV lines)                       │    │
│  │   - Zones (OpenCV polygons with overlay)               │    │
│  │   - Counting lines (OpenCV lines + text)               │    │
│  │   - Statistics panel (OpenCV rectangles + text)        │    │
│  └──────────────────────┬─────────────────────────────────┘    │
│                         ↓                                        │
│  ┌────────────────────────────────────────────────────────┐    │
│  │ STEP 7: Write Frame to Output                          │    │
│  │   out.write(annotated_frame)                           │    │
│  └────────────────────────────────────────────────────────┘    │
│                                                                  │
│  ↑ Loop back to next frame ↑                                   │
└─────────────────────────────────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────────┐
│  END: Release video resources, return statistics                │
└─────────────────────────────────────────────────────────────────┘
```

---

## Coordinate Systems

### Video Frame Coordinate System

```
Pixel Coordinates (OpenCV/NumPy):
(0,0) ───────────────────────────── (width-1, 0)
  │                                       │
  │                                       │
  │            VIDEO FRAME                │
  │         (1920 × 1080 example)         │
  │                                       │
  │                                       │
(0, height-1) ──────────────────── (width-1, height-1)

X-axis: Left to Right (0 to width-1)
Y-axis: Top to Bottom (0 to height-1)
Origin: Top-left corner


Normalized Coordinates (API Input):
(0.0, 0.0) ──────────────────────── (1.0, 0.0)
     │                                    │
     │                                    │
     │         NORMALIZED SPACE           │
     │        (Resolution Independent)    │
     │                                    │
     │                                    │
(0.0, 1.0) ──────────────────────── (1.0, 1.0)

X-axis: 0.0 (left) to 1.0 (right)
Y-axis: 0.0 (top) to 1.0 (bottom)
```

### Coordinate Conversion

```
Function: normalized_to_pixel(norm_x, norm_y, width, height)

Example:
  Video: 1920×1080 pixels
  Normalized point: (0.5, 0.75)

  pixel_x = 0.5 × 1920 = 960
  pixel_y = 0.75 × 1080 = 810

  Result: (960, 810) in pixel coordinates


Visual Example:
Normalized (0.5, 0.75) → Center-horizontal, 3/4 down

(0,0) ──────────────────────────── (1920,0)
  │                                      │
  │            (0.5, 0.0)                │
  │               ↓                      │
  │         960 pixels from left         │
  │               ↓                      │
  │     ─ ─ ─ ─ ─ ● ← (960, 810)        │
  │         ↑                            │
  │    810 pixels from top               │
  │                                      │
(0,1080) ─────────────────────── (1920,1080)
```

### Bounding Box Coordinate Format

```
YOLO Output Format: xyxy (used in this system)

Bounding Box: (x1, y1, x2, y2)
  x1, y1 = Top-left corner
  x2, y2 = Bottom-right corner

Visual:
(x1, y1)
    ┌─────────────────────┐
    │                     │
    │      PERSON         │
    │                     │
    │                     │
    └─────────────────────┘
                    (x2, y2)

Example:
  Box: (100, 200, 140, 280)

  Width = x2 - x1 = 140 - 100 = 40 pixels
  Height = y2 - y1 = 280 - 200 = 80 pixels

  Centroid:
    cx = (100 + 140) / 2 = 120
    cy = (200 + 280) / 2 = 240

  Bottom-center anchor:
    anchor_x = (100 + 140) / 2 = 120
    anchor_y = 280  (bottom y-coordinate)


Alternative Formats (NOT used here):
  - xywh: (center_x, center_y, width, height)
  - cxcywh: Same as xywh but normalized
```

---

## Data Structures

### Detection Object Structure

```python
# After YOLO detection and ByteTrack tracking
detection = {
    'xyxy': [x1, y1, x2, y2],      # Bounding box coordinates
    'confidence': 0.87,             # Detection confidence (0-1)
    'class_id': 0,                  # Class ID (0 = person)
    'tracker_id': 42,               # Persistent tracking ID
}

# Supervision Detections format
detections = sv.Detections(
    xyxy=np.array([[x1, y1, x2, y2], ...]),    # Nx4 array
    confidence=np.array([0.87, ...]),          # Nx1 array
    class_id=np.array([0, ...]),               # Nx1 array
    tracker_id=np.array([42, ...])             # Nx1 array (optional)
)
```

### Zone Data Structure

```python
# User input (normalized coordinates)
zone = {
    'name': 'Entry Zone',
    'points': [
        {'x': 0.1, 'y': 0.2},     # Polygon vertex 1
        {'x': 0.3, 'y': 0.2},     # Polygon vertex 2
        {'x': 0.3, 'y': 0.8},     # Polygon vertex 3
        {'x': 0.1, 'y': 0.8}      # Polygon vertex 4
    ],
    'color': [0, 255, 0]           # BGR color
}

# Internal representation (pixel coordinates)
sv_zone = sv.PolygonZone(
    polygon=np.array([
        [192, 216],    # Converted to pixels (1920×1080)
        [576, 216],
        [576, 864],
        [192, 864]
    ]),
    frame_resolution_wh=(1920, 1080)
)

# Runtime tracking
zone_ids = {
    'Entry Zone': {42, 57, 83}     # Set of tracker IDs in zone
}
```

### Line Data Structure

```python
# User input (normalized coordinates)
line = {
    'name': 'Main Counter',
    'start': {'x': 0.0, 'y': 0.5},    # Line start point
    'end': {'x': 1.0, 'y': 0.5},      # Line end point
    'color': [0, 255, 255]             # BGR color
}

# Internal representation (pixel coordinates)
line_data = {
    'Main Counter': {
        'start': (0, 540),             # Pixel coordinates
        'end': (1920, 540),
        'color': [0, 255, 255],
        'track_history': {             # Previous centroids
            42: (450, 520),            # ID 42's last position
            57: (800, 560)             # ID 57's last position
        },
        'track_counted': {             # Already counted IDs
            42: True,
            57: False
        },
        'counts': {
            'in': 25,                  # People crossed in
            'out': 18                  # People crossed out
        }
    }
}
```

### Tracking History Structure

```python
# Motion trail tracking (separate from line crossing history)
track_history = {
    42: [                              # Tracker ID 42
        (450, 520),                    # Centroid 30 frames ago
        (455, 525),                    # Centroid 29 frames ago
        (460, 530),                    # ...
        # ... (up to 30 points)
        (600, 650)                     # Current centroid
    ],
    57: [                              # Tracker ID 57
        (800, 560),
        (805, 565),
        # ...
    ]
}

# Usage: Draw motion trails
for track_id, points in track_history.items():
    for i in range(1, len(points)):
        cv2.line(frame, points[i-1], points[i], (255, 0, 255), thickness)
```

---

## Frame Annotation Layers

### Layered Rendering Order (Bottom to Top)

```
┌─────────────────────────────────────────────────────────────────┐
│                                                                  │
│  LAYER 0: Original Video Frame (Background)                     │
│  ═══════════════════════════════════════════                    │
│  RGB image from video file                                      │
│  No modifications                                               │
│                                                                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  LAYER 1: Zone Overlays (Semi-transparent)                      │
│  ═══════════════════════════════════════════                    │
│  ┌ ─ ─ ─ ─ ─ ─ ─ ─ ┐                                           │
│  │  Green/Red fill │  ← 30% opacity                             │
│  │  with border    │  ← 3px thickness                           │
│  └ ─ ─ ─ ─ ─ ─ ─ ─ ┘                                           │
│  Method: cv2.fillPoly() + cv2.addWeighted()                     │
│                                                                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  LAYER 2: Counting Lines                                        │
│  ═══════════════════════════════════════════                    │
│  ────────────────────  ← Cyan/yellow line, 3px                  │
│  Method: cv2.line()                                             │
│                                                                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  LAYER 3: Motion Trails                                         │
│  ═══════════════════════════════════════════                    │
│      ●                                                           │
│     ╱│╲     ← Magenta lines, fading thickness                   │
│    ╱ │ ╲                                                         │
│   ╱  │  ╲                                                        │
│  Method: cv2.line() for each segment                            │
│                                                                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  LAYER 4: Bounding Boxes                                        │
│  ═══════════════════════════════════════════                    │
│  ┌────────────┐                                                 │
│  │  Green box │  ← 2px thickness                                │
│  └────────────┘                                                 │
│  Method: sv.BoxAnnotator.annotate()                             │
│                                                                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  LAYER 5: Centroids                                             │
│  ═══════════════════════════════════════════                    │
│       ⊚    ← Magenta filled circle (6px radius)                 │
│            + White border (8px radius, 2px thickness)           │
│  Method: cv2.circle() (2 calls per centroid)                    │
│                                                                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  LAYER 6: Text Labels                                           │
│  ═══════════════════════════════════════════                    │
│  ┌───────────────┐                                              │
│  │ ID:42 0.87    │  ← Detection labels                          │
│  └───────────────┘                                              │
│  ┌───────────────┐                                              │
│  │ Zone: ACTIVE  │  ← Zone status labels                        │
│  └───────────────┘                                              │
│      IN  ← Line direction labels                                │
│     OUT                                                          │
│  Method: sv.LabelAnnotator.annotate() + cv2.putText()           │
│                                                                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  LAYER 7: Statistics Panel (Top-left)                           │
│  ═══════════════════════════════════════════                    │
│  ┌────────────────┐                                             │
│  │ IN:  25   🟢   │  ← Black background (75% opacity)           │
│  │ OUT: 18   🔴   │  ← White text                               │
│  │ Inside: 7      │  ← 320×140 pixels                           │
│  └────────────────┘                                             │
│  Method: cv2.rectangle() + cv2.addWeighted() + cv2.putText()    │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘

Final Result: Composite frame written to output video
```

### Drawing Order Code Flow

```python
# Pseudo-code showing annotation order

frame = read_frame()

# Layer 0: Original frame (already loaded)

# Layer 1: Zones
for zone in zones:
    overlay = frame.copy()
    cv2.fillPoly(overlay, zone_polygon, color)
    cv2.addWeighted(overlay, 0.3, frame, 0.7, 0, frame)
    cv2.polylines(frame, zone_polygon, True, color, 3)

# Layer 2: Lines
for line in lines:
    cv2.line(frame, line.start, line.end, (0, 255, 255), 3)

# Layer 3: Trails
for track_id, points in track_history.items():
    for i in range(1, len(points)):
        cv2.line(frame, points[i-1], points[i], (255, 0, 255), thickness)

# Layer 4: Bounding boxes
frame = box_annotator.annotate(frame, detections)

# Layer 5: Centroids
for centroid in centroids:
    cv2.circle(frame, centroid, 6, (255, 0, 255), -1)      # Fill
    cv2.circle(frame, centroid, 8, (255, 255, 255), 2)     # Border

# Layer 6: Labels
frame = label_annotator.annotate(frame, detections, labels)
for zone in zones:
    cv2.putText(frame, zone_label, position, font, ...)
for line in lines:
    cv2.putText(frame, "IN", position_in, font, ...)
    cv2.putText(frame, "OUT", position_out, font, ...)

# Layer 7: Statistics panel
overlay = frame.copy()
cv2.rectangle(overlay, (0, 0), (320, 140), (0, 0, 0), -1)
cv2.addWeighted(overlay, 0.75, frame, 0.25, 0, frame)
cv2.putText(frame, f"IN: {in_count}", (15, 40), font, ...)
cv2.putText(frame, f"OUT: {out_count}", (15, 85), font, ...)
cv2.putText(frame, f"Inside: {inside}", (15, 125), font, ...)

# Write final composite frame
out.write(frame)
```

---

## Performance Profiling

### Processing Time Breakdown

```
Single Frame Processing (1920×1080, 10 people detected):

┌─────────────────────────────────────────────────────────┐
│                                                          │
│  YOLO Inference               █████████████  45ms (69%)│
│  ─────────────────────────────────────────────────────  │
│  - Neural network forward pass                          │
│  - NMS (Non-Maximum Suppression)                        │
│  - Confidence filtering                                 │
│                                                          │
│  ByteTrack Matching          ██  6ms (9%)               │
│  ─────────────────────────────────────────────────────  │
│  - IoU calculation                                      │
│  - Hungarian algorithm                                  │
│  - Kalman filter update                                 │
│                                                          │
│  Zone/Line Checking          ██  5ms (8%)               │
│  ─────────────────────────────────────────────────────  │
│  - Point-in-polygon × zones × detections                │
│  - Cross product × lines × detections                   │
│                                                          │
│  Annotation Drawing          ███  9ms (14%)             │
│  ─────────────────────────────────────────────────────  │
│  - Supervision annotations                              │
│  - OpenCV drawing operations                            │
│  - Text rendering                                       │
│                                                          │
│  ──────────────────────────────────────────────────────│
│  Total per frame:            █████████████████  65ms    │
│  Processing FPS:             15.4 FPS                   │
│  Real-time factor:           0.51× (slower than real-time)│
└─────────────────────────────────────────────────────────┘

Note: Times are approximate and vary based on:
- Number of detections
- Video resolution
- Hardware (GPU model)
- Number of zones/lines configured
```

---

This visual diagrams document complements the other documentation files with ASCII art representations of system concepts!

**Related Documents:**
- [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) - Complete technical documentation
- [ZONE_ACTIVATION_EXPLAINED.md](ZONE_ACTIVATION_EXPLAINED.md) - Zone detection details
- [QUICK_REFERENCE.md](QUICK_REFERENCE.md) - Fast lookup guide
