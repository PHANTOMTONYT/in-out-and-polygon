# OpenCV Person Counter with IN/OUT Tracking and Polygon Zones

A powerful computer vision application for counting people crossing custom lines and detecting people within polygon zones using YOLO v11 and OpenCV. Includes both a Flask web interface and a standalone Python application.

![Person Counter](download.png)

## Features

### Line Counting
- **Custom Counting Lines**: Draw lines at any angle to count people crossing
- **Bi-directional Counting**: Track IN and OUT movements separately
- **Real-time Statistics**: Live count of people entering, exiting, and currently inside
- **Smart Tracking**: Uses ByteTrack algorithm to prevent duplicate counts

### Polygon Zones
- **Custom Zone Detection**: Define polygon zones of any shape
- **Active Status**: Visual feedback when people are inside zones
- **Multiple Zones**: Support for multiple detection zones simultaneously

### Advanced Tracking
- **YOLO v11**: State-of-the-art object detection
- **Persistent IDs**: Track individuals across frames with unique IDs
- **Centroid Tracking**: Visual trails showing movement paths
- **Confidence Scores**: Display detection confidence for each person

### Dual Interfaces
- **Web Application**: User-friendly Flask interface for video upload and processing
- **Standalone Script**: Command-line tool for direct video processing

## Installation

### Prerequisites
- Python 3.8 or higher
- pip package manager

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Required Packages
- opencv-python >= 4.8.0
- numpy >= 1.24.0
- ultralytics >= 8.0.0 (YOLO v11)
- torch >= 2.0.0
- torchvision >= 0.15.0
- flask >= 2.3.0
- werkzeug >= 2.3.0
- supervision >= 0.16.0

## Usage

### Option 1: Web Application

1. **Start the Flask server**:
   ```bash
   python app.py
   ```

2. **Open your browser** and navigate to:
   ```
   http://localhost:5000
   ```

3. **Upload your video** and define:
   - Counting lines (for IN/OUT tracking)
   - Polygon zones (for area detection)

4. **Process and download** the annotated video

### Option 2: Standalone Script

```bash
python person_counter_yolo.py <video_path> [model] [output_path]
```

**Examples**:
```bash
# Basic usage with default model
python person_counter_yolo.py video.mp4

# Specify model and output path
python person_counter_yolo.py video.mp4 yolo11s.pt output.mp4

# Windows path with spaces
python person_counter_yolo.py "C:/Videos/people walking.mp4" yolo11n.pt "C:/Videos/output.mp4"
```

**Available YOLO Models** (speed vs accuracy):
- `yolo11n.pt` - Nano (fastest, real-time capable)
- `yolo11s.pt` - Small (balanced)
- `yolo11m.pt` - Medium (more accurate)
- `yolo11l.pt` - Large (high accuracy)
- `yolo11x.pt` - Extra Large (highest accuracy, slowest)

### Standalone Script Controls

| Key | Action |
|-----|--------|
| **SPACE** | Pause/Resume video playback |
| **R** | Redraw counting line |
| **S** | Reset counters to zero |
| **Q** | Quit application |

## How It Works

### Detection Pipeline

1. **YOLO v11 Detection**: Detects persons in each frame
2. **ByteTrack Tracking**: Assigns persistent IDs to tracked individuals
3. **Centroid Calculation**: Computes center points for each detection
4. **Line Crossing Detection**: Monitors when centroids cross defined lines
5. **Zone Detection**: Checks if centroids are within polygon boundaries

### Line Counting Algorithm

The application uses a **cross-product based algorithm** to detect line crossings:

1. **Side Determination**: Calculate which side of the line each centroid is on
2. **Crossing Detection**: Detect when a person's centroid switches sides
3. **Direction Classification**: Determine if crossing is IN or OUT based on direction
4. **Duplicate Prevention**: Track counted IDs to prevent double counting

### Polygon Zone Detection

- Uses **ray casting algorithm** to determine point-in-polygon
- Displays **ACTIVE/NOT ACTIVE** status in real-time
- Visual feedback with color-coded borders (green when active, red when inactive)

## Visual Elements

### On-Screen Display

**Top-Left Panel**:
- `IN`: Total people who entered (green)
- `OUT`: Total people who exited (red)
- `Inside`: Net count (IN - OUT)

**Detection Markers**:
- **Bounding boxes**: Around each detected person
- **Centroids**: Magenta circles with white borders
- **Tracking trails**: Movement paths in magenta
- **ID labels**: Unique tracking IDs with confidence scores

**Lines and Zones**:
- **Counting lines**: Cyan/yellow lines with IN/OUT labels
- **Polygon zones**: Semi-transparent overlays with status labels
- **Direction indicators**: Visual cues showing which side is IN vs OUT

## Configuration

### Adjustable Parameters

In [app.py](app.py) or [person_counter_yolo.py](person_counter_yolo.py):

| Parameter | Default | Description |
|-----------|---------|-------------|
| `conf_threshold` | 0.4 | Minimum confidence for detection |
| `iou_threshold` | 0.5 | IoU threshold for NMS |
| `line_offset` | 15 | Detection zone around line (pixels) |
| `tracker` | bytetrack.yaml | Tracking algorithm configuration |

### Video Output Settings

- **Format**: MP4 (MPEG-4)
- **Codec**: mp4v
- **FPS**: Matches source video
- **Resolution**: Matches source video

## API Endpoints (Web App)

### `GET /`
Returns the main interface page

### `POST /upload`
Upload a video file for processing

**Request**:
- `video`: Video file (multipart/form-data)

**Response**:
```json
{
  "success": true,
  "filename": "video.mp4",
  "width": 1920,
  "height": 1080,
  "fps": 30,
  "frames": 1500,
  "preview": "/static/preview.jpg"
}
```

### `POST /process`
Process uploaded video with zones and lines

**Request**:
```json
{
  "filename": "video.mp4",
  "zones": [
    {
      "name": "Zone 1",
      "points": [{"x": 0.1, "y": 0.1}, {"x": 0.9, "y": 0.9}],
      "color": [0, 255, 0]
    }
  ],
  "lines": [
    {
      "name": "Line 1",
      "start": {"x": 0.2, "y": 0.5},
      "end": {"x": 0.8, "y": 0.5},
      "color": [0, 255, 255]
    }
  ]
}
```

**Response**:
```json
{
  "success": true,
  "output": "processed_video.mp4",
  "stats": {
    "zones": {"Zone 1": [1, 2, 3]},
    "lines": {"Line 1": {"in": 10, "out": 5}},
    "total_frames": 1500
  }
}
```

### `GET /download/<filename>`
Download processed video

## Tips for Best Results

### Camera Setup
- Use a **static camera** (no movement or shaking)
- Position camera to have **clear view** of people
- Ensure **adequate lighting** for good detection

### Line Placement
- Draw lines **perpendicular** to movement direction
- Place in areas with **minimal shadows**
- Avoid areas where people **cluster or overlap**

### Zone Definition
- Define zones in **well-lit areas**
- Avoid zones with **reflective surfaces**
- Keep zones within **camera field of view**

### Video Quality
- **Higher resolution** improves detection accuracy
- **30 FPS or higher** recommended for smooth tracking
- Avoid **highly compressed** videos

## Troubleshooting

### Low Detection Rate
- Decrease `conf_threshold` (e.g., 0.3 instead of 0.4)
- Use a more accurate model (yolo11m.pt or yolo11l.pt)
- Improve video lighting/quality

### False Positives
- Increase `conf_threshold` (e.g., 0.5 or 0.6)
- Check for shadows causing false detections
- Adjust zone boundaries

### Inaccurate Counts
- Ensure line is perpendicular to movement
- Increase `line_offset` for larger detection zone
- Check that people are fully visible when crossing

### Performance Issues
- Use smaller model (yolo11n.pt for fastest speed)
- Reduce video resolution before processing
- Process on GPU if available (PyTorch with CUDA)

## Project Structure

```
OpenCV/
├── app.py                      # Flask web application
├── person_counter_yolo.py      # Standalone counter script
├── requirements.txt            # Python dependencies
├── .gitignore                  # Git ignore rules
├── README.md                   # This file
├── templates/                  # HTML templates for web app
│   └── index.html
├── static/                     # Static files (CSS, JS, images)
├── uploads/                    # Uploaded videos (gitignored)
├── outputs/                    # Processed videos (gitignored)
└── yolo11n.pt                  # YOLO model weights (gitignored)
```

## Technical Details

### Dependencies
- **OpenCV**: Video I/O and image processing
- **YOLO v11 (Ultralytics)**: Person detection
- **Supervision**: Zone detection and annotations
- **ByteTrack**: Object tracking across frames
- **Flask**: Web framework for UI
- **NumPy**: Numerical computations

### Algorithms
- **Person Detection**: YOLO v11 CNN architecture
- **Object Tracking**: ByteTrack with Kalman filtering
- **Line Crossing**: Cross-product geometry
- **Zone Detection**: Ray casting point-in-polygon
- **Background Subtraction**: MOG2 (in earlier versions)

## Performance

### Processing Speed (approximate, on CPU)
- **yolo11n.pt**: 15-20 FPS (720p video)
- **yolo11s.pt**: 10-15 FPS (720p video)
- **yolo11m.pt**: 5-10 FPS (720p video)

*GPU acceleration significantly improves performance*

## Limitations

- Requires mostly **static camera**
- Works best with **clear visibility** of people
- May struggle with **heavy occlusion** or crowding
- Requires **sufficient lighting** for detection

## Future Enhancements

- [ ] Multi-camera support
- [ ] Real-time RTSP stream processing
- [ ] Database storage for analytics
- [ ] Heat map generation
- [ ] Export statistics to CSV/Excel
- [ ] Social distancing violation detection
- [ ] Dwell time analysis in zones

## Contributing

Contributions are welcome! Please feel free to submit issues or pull requests.

## License

This project is open source and available for personal and commercial use.

## Acknowledgments

- **Ultralytics YOLO**: Object detection framework
- **OpenCV**: Computer vision library
- **ByteTrack**: Multi-object tracking algorithm
- **Supervision**: Computer vision utilities

## Contact

For questions or support, please open an issue on GitHub.

---

**Note**: The first time you run the application, it will download the YOLO model weights (~6MB for yolo11n.pt). Subsequent runs will use the cached model.
