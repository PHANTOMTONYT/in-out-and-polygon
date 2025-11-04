import os
import cv2
import numpy as np
from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.utils import secure_filename
from ultralytics import YOLO
import supervision as sv
import json
from pathlib import Path

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['OUTPUT_FOLDER'] = 'outputs'
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max file size

# Create necessary folders
Path(app.config['UPLOAD_FOLDER']).mkdir(exist_ok=True)
Path(app.config['OUTPUT_FOLDER']).mkdir(exist_ok=True)
Path('static').mkdir(exist_ok=True)

ALLOWED_EXTENSIONS = {'mp4', 'avi', 'mov', 'mkv'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def point_in_polygon(point, polygon):
    """Check if a point is inside a polygon using ray casting algorithm"""
    x, y = point
    n = len(polygon)
    inside = False

    p1x, p1y = polygon[0]
    for i in range(n + 1):
        p2x, p2y = polygon[i % n]
        if y > min(p1y, p2y):
            if y <= max(p1y, p2y):
                if x <= max(p1x, p2x):
                    if p1y != p2y:
                        xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                    if p1x == p2x or x <= xinters:
                        inside = not inside
        p1x, p1y = p2x, p2y

    return inside

def which_side_of_line(point, line_start, line_end):
    """Determine which side of the line a point is on"""
    x0, y0 = point
    x1, y1 = line_start
    x2, y2 = line_end
    return ((x2 - x1) * (y0 - y1) - (y2 - y1) * (x0 - x1))

def point_to_line_distance(point, line_start, line_end):
    """Calculate perpendicular distance from point to line"""
    x0, y0 = point
    x1, y1 = line_start
    x2, y2 = line_end

    num = abs((y2 - y1) * x0 - (x2 - x1) * y0 + x2 * y1 - y2 * x1)
    den = np.sqrt((y2 - y1)**2 + (x2 - x1)**2)

    if den == 0:
        return 0
    return num / den

def check_line_crossing(track_id, new_centroid, line_start, line_end, track_history, track_counted, line_counts, line_offset=15):
    """Check if track crossed the counting line - ORIGINAL WORKING LOGIC"""
    # Check if already counted
    if track_counted.get(track_id, False):
        return

    # Get previous centroid
    if track_id not in track_history:
        # First time seeing this track, store it
        track_history[track_id] = new_centroid
        return

    old_centroid = track_history[track_id]

    # Calculate which side of the line each centroid is on
    old_side = which_side_of_line(old_centroid, line_start, line_end)
    new_side = which_side_of_line(new_centroid, line_start, line_end)

    # Update history
    track_history[track_id] = new_centroid

    # Check if crossed the line (sign changed)
    if old_side * new_side < 0:
        # Verify the crossing is near the line (not far away)
        dist = point_to_line_distance(new_centroid, line_start, line_end)

        if dist < line_offset * 3:  # Within reasonable distance
            # Determine direction of crossing
            if old_side > 0 and new_side < 0:
                line_counts['in'] += 1
                track_counted[track_id] = True
                print(f"✓ Person IN  [ID: {track_id}] - Total IN: {line_counts['in']}")
            elif old_side < 0 and new_side > 0:
                line_counts['out'] += 1
                track_counted[track_id] = True
                print(f"✓ Person OUT [ID: {track_id}] - Total OUT: {line_counts['out']}")

def process_video(video_path, zones, lines, output_path):
    """Process video with zone detection and line counting using Supervision"""

    # Initialize YOLO model
    model = YOLO('yolo11n.pt')

    # Open video
    cap = cv2.VideoCapture(video_path)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = int(cap.get(cv2.CAP_PROP_FPS))
    if fps == 0:
        fps = 30

    # Video writer
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))

    # Initialize Supervision annotators
    box_annotator = sv.BoxAnnotator(thickness=2)
    label_annotator = sv.LabelAnnotator(text_thickness=2, text_scale=0.6)

    # Create Supervision zones
    sv_zones = {}
    zone_annotators = {}
    for zone in zones:
        polygon_points = np.array([[int(p['x'] * width), int(p['y'] * height)] for p in zone['points']], dtype=np.int32)
        sv_zones[zone['name']] = sv.PolygonZone(polygon=polygon_points)
        zone_annotators[zone['name']] = sv.PolygonZoneAnnotator(
            zone=sv_zones[zone['name']],
            color=sv.Color(r=zone['color'][2], g=zone['color'][1], b=zone['color'][0]),  # BGR to RGB
            thickness=3,
            text_thickness=2,
            text_scale=0.8
        )

    # Create line counting data structures - ORIGINAL WORKING LOGIC
    line_data = {}
    for line in lines:
        line_data[line['name']] = {
            'start': (int(line['start']['x'] * width), int(line['start']['y'] * height)),
            'end': (int(line['end']['x'] * width), int(line['end']['y'] * height)),
            'color': line['color'],
            'track_history': {},  # Store previous centroids for each track
            'track_counted': {},  # Track if ID already counted
            'counts': {'in': 0, 'out': 0}  # IN/OUT counts
        }

    # Tracking data
    zone_ids = {zone['name']: set() for zone in zones}
    track_history = {}  # Store centroid history for trails (separate from line counting)

    frame_count = 0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    print(f"Processing video: {total_frames} frames with Supervision")

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame_count += 1
        if frame_count % 30 == 0:
            print(f"Processing frame {frame_count}/{total_frames}")

        # Run YOLO tracking
        results = model.track(
            frame,
            persist=True,
            conf=0.4,
            iou=0.5,
            classes=[0],  # Only persons
            verbose=False,
            tracker="bytetrack.yaml"
        )

        # Convert YOLO results to Supervision detections
        if results and len(results) > 0:
            detections = sv.Detections.from_ultralytics(results[0])

            # Annotate frame with boxes and labels
            if len(detections) > 0:
                labels = []
                for i in range(len(detections)):
                    tracker_id = detections.tracker_id[i] if detections.tracker_id is not None else None
                    conf = detections.confidence[i]
                    label = f"ID:{tracker_id} {conf:.2f}" if tracker_id else f"Person {conf:.2f}"
                    labels.append(label)

                # Draw boxes and labels using Supervision
                frame = box_annotator.annotate(scene=frame, detections=detections)
                frame = label_annotator.annotate(scene=frame, detections=detections, labels=labels)

                # Draw centroids and tracking trails
                for i in range(len(detections)):
                    # Get bounding box
                    x1, y1, x2, y2 = detections.xyxy[i].astype(int)

                    # Calculate centroid
                    centroid_x = (x1 + x2) // 2
                    centroid_y = (y1 + y2) // 2
                    centroid = (centroid_x, centroid_y)

                    # Draw centroid as a circle
                    cv2.circle(frame, centroid, 6, (255, 0, 255), -1)  # Magenta circle
                    cv2.circle(frame, centroid, 8, (255, 255, 255), 2)  # White border

                    # Draw tracking trail if tracker_id exists
                    if detections.tracker_id is not None:
                        tracker_id = int(detections.tracker_id[i])

                        # Update history
                        if tracker_id not in track_history:
                            track_history[tracker_id] = []
                        track_history[tracker_id].append(centroid)

                        # Keep only last 30 points for trail
                        if len(track_history[tracker_id]) > 30:
                            track_history[tracker_id] = track_history[tracker_id][-30:]

                        # Draw trail
                        points = track_history[tracker_id]
                        if len(points) > 1:
                            for j in range(1, len(points)):
                                # Calculate thickness based on age (newer = thicker)
                                thickness = max(1, int(3 * (j / len(points))))
                                cv2.line(frame, points[j-1], points[j], (255, 0, 255), thickness)

                # Process zones with Supervision - handle different zone types
                for zone in zones:
                    zone_name = zone['name']
                    zone_type = zone.get('type', 'customer')  # Default to customer if not specified
                    sv_zone = sv_zones[zone_name]

                    zone_ids[zone_name] = set()

                    if zone_type == 'staff':
                        # Staff Zone: Use centroid-based detection
                        if detections.tracker_id is not None:
                            for idx in range(len(detections)):
                                x1, y1, x2, y2 = detections.xyxy[idx].astype(int)
                                centroid_x = (x1 + x2) // 2
                                centroid_y = (y1 + y2) // 2
                                centroid = (centroid_x, centroid_y)

                                # Check if centroid is in zone
                                polygon_points = [[int(p['x'] * width), int(p['y'] * height)] for p in zone['points']]
                                if point_in_polygon(centroid, polygon_points):
                                    zone_ids[zone_name].add(int(detections.tracker_id[idx]))
                    else:
                        # Customer Zone: Use full bounding box detection (original behavior)
                        mask = sv_zone.trigger(detections=detections)
                        if detections.tracker_id is not None:
                            for idx, in_zone in enumerate(mask):
                                if in_zone:
                                    zone_ids[zone_name].add(int(detections.tracker_id[idx]))

                # Process line crossings with ORIGINAL WORKING LOGIC
                for i in range(len(detections)):
                    if detections.tracker_id is not None:
                        tracker_id = int(detections.tracker_id[i])

                        # Get bounding box
                        x1, y1, x2, y2 = detections.xyxy[i].astype(int)

                        # Calculate centroid
                        centroid_x = (x1 + x2) // 2
                        centroid_y = (y1 + y2) // 2
                        centroid = (centroid_x, centroid_y)

                        # Check crossing for each line
                        for line_name, line_info in line_data.items():
                            check_line_crossing(
                                tracker_id,
                                centroid,
                                line_info['start'],
                                line_info['end'],
                                line_info['track_history'],
                                line_info['track_counted'],
                                line_info['counts']
                            )

        # Draw zones with custom ACTIVE/NOT ACTIVE status
        for zone in zones:
            zone_name = zone['name']
            polygon = [(int(p['x'] * width), int(p['y'] * height)) for p in zone['points']]
            pts = np.array(polygon, np.int32)
            pts = pts.reshape((-1, 1, 2))

            # Count people in zone
            people_count = len(zone_ids[zone_name])
            zone_type = zone.get('type', 'customer')

            # Choose color based on people count
            if people_count > 0:
                border_color = (0, 255, 0)  # Green when people present
                fill_color = (0, 255, 0)
            else:
                border_color = (0, 0, 255)  # Red when empty
                fill_color = (0, 0, 255)

            # Draw semi-transparent zone
            overlay = frame.copy()
            cv2.fillPoly(overlay, [pts], fill_color)
            cv2.addWeighted(overlay, 0.3, frame, 0.7, 0, frame)

            # Draw zone border
            cv2.polylines(frame, [pts], True, border_color, 3)

            # Zone label with different display based on zone type
            type_label = "STAFF" if zone_type == 'staff' else "CUSTOMER"
            detection_method = "(Centroid)" if zone_type == 'staff' else "(Full Body)"

            # Different label for staff vs customer zones
            if zone_type == 'staff':
                # Staff Zone: Show ACTIVE/NOT ACTIVE status
                status = "ACTIVE" if people_count > 0 else "NOT ACTIVE"
                label = f"{zone_name}: {status}"
            else:
                # Customer Zone: Show people count
                if people_count == 1:
                    label = f"{zone_name}: {people_count} Person"
                else:
                    label = f"{zone_name}: {people_count} People"

            label2 = f"{type_label} {detection_method}"

            # Calculate label position at top of polygon
            label_pos = polygon[0]

            # Add background to label for better visibility
            (label_w, label_h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2)
            (label2_w, label2_h), _ = cv2.getTextSize(label2, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)

            # Draw main label
            cv2.rectangle(frame,
                         (label_pos[0] - 5, label_pos[1] - label_h - 15),
                         (label_pos[0] + max(label_w, label2_w) + 5, label_pos[1] - 5),
                         border_color, -1)
            cv2.putText(frame, label, (label_pos[0], label_pos[1] - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

            # Draw zone type label below main label
            cv2.rectangle(frame,
                         (label_pos[0] - 5, label_pos[1] + 5),
                         (label_pos[0] + label2_w + 5, label_pos[1] + label2_h + 10),
                         border_color, -1)
            cv2.putText(frame, label2, (label_pos[0], label_pos[1] + label2_h + 5),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

        # Draw counting lines with ORIGINAL WORKING LOGIC visual style
        for line_name, line_info in line_data.items():
            start = line_info['start']
            end = line_info['end']

            # Draw main counting line (yellow/cyan color)
            cv2.line(frame, start, end, (0, 255, 255), 3)

            # Calculate midpoint
            mid_x = (start[0] + end[0]) // 2
            mid_y = (start[1] + end[1]) // 2

            # Get current counts
            in_count = line_info['counts']['in']
            out_count = line_info['counts']['out']

            # Draw IN label above the line (GREEN)
            cv2.rectangle(frame, (mid_x + 10, mid_y - 35), (mid_x + 80, mid_y - 5), (0, 0, 0), -1)
            cv2.putText(frame, "IN", (mid_x + 20, mid_y - 12),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

            # Draw OUT label below the line (RED)
            cv2.rectangle(frame, (mid_x + 10, mid_y + 5), (mid_x + 100, mid_y + 40), (0, 0, 0), -1)
            cv2.putText(frame, "OUT", (mid_x + 20, mid_y + 30),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

        # Draw summary panel at top-left corner - ORIGINAL WORKING STYLE
        if lines:  # Only if we have counting lines
            panel_height = 140
            panel_width = 320

            # Calculate total IN and OUT from original logic
            total_in = sum(line_info['counts']['in'] for line_info in line_data.values())
            total_out = sum(line_info['counts']['out'] for line_info in line_data.values())
            total_inside = total_in - total_out

            # Semi-transparent background at top-left
            overlay = frame.copy()
            cv2.rectangle(overlay, (0, 0), (panel_width, panel_height), (0, 0, 0), -1)
            cv2.addWeighted(overlay, 0.75, frame, 0.25, 0, frame)

            # Draw counts with large text
            cv2.putText(frame, f"IN:  {total_in}", (15, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.3, (0, 255, 0), 3)
            cv2.putText(frame, f"OUT: {total_out}", (15, 85),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.3, (0, 0, 255), 3)
            cv2.putText(frame, f"Inside: {total_inside}", (15, 125),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)

        # Write frame
        out.write(frame)

    cap.release()
    out.release()

    # Get line counts from ORIGINAL WORKING LOGIC
    final_line_counts = {}
    for line_name, line_info in line_data.items():
        final_line_counts[line_name] = {
            'in': int(line_info['counts']['in']),
            'out': int(line_info['counts']['out'])
        }

    print("\n" + "=" * 70)
    print("VIDEO PROCESSING COMPLETE")
    print("=" * 70)
    for line_name, counts in final_line_counts.items():
        print(f"{line_name}: IN={counts['in']} | OUT={counts['out']}")
    print("=" * 70)

    return {
        'zones': {name: list(ids) for name, ids in zone_ids.items()},
        'lines': final_line_counts,
        'total_frames': total_frames
    }

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_video():
    if 'video' not in request.files:
        return jsonify({'error': 'No video file'}), 400

    file = request.files['video']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        # Get video info
        cap = cv2.VideoCapture(filepath)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = int(cap.get(cv2.CAP_PROP_FPS))
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        # Get first frame for preview
        ret, frame = cap.read()
        if ret:
            preview_path = os.path.join('static', 'preview.jpg')
            cv2.imwrite(preview_path, frame)
        cap.release()

        return jsonify({
            'success': True,
            'filename': filename,
            'width': width,
            'height': height,
            'fps': fps,
            'frames': frame_count,
            'preview': '/static/preview.jpg'
        })

    return jsonify({'error': 'Invalid file type'}), 400

@app.route('/process', methods=['POST'])
def process():
    data = request.json
    filename = data.get('filename')
    zones = data.get('zones', [])
    lines = data.get('lines', [])

    if not filename:
        return jsonify({'error': 'No filename provided'}), 400

    input_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    output_filename = 'processed_' + filename
    output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)

    try:
        # Process video
        stats = process_video(input_path, zones, lines, output_path)

        return jsonify({
            'success': True,
            'output': output_filename,
            'stats': stats
        })
    except Exception as e:
        print(f"Error processing video: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/download/<filename>')
def download(filename):
    filepath = os.path.join(app.config['OUTPUT_FOLDER'], filename)
    return send_file(filepath, as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
