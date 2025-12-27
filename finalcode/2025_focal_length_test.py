import cv2
import apriltag
import numpy as np


def measure_focal_length(known_distance_mm, object_width_mm, camera_index=0):
    cap = cv2.VideoCapture(camera_index)
    if not cap.isOpened():
        print("Error: Unable to open camera.")
        return None

    print("Place the AprilTag at the known distance and press 'q' to capture the image.")
    print("Press 'esc' to exit without capturing.")
    while True:
        ret, frame = cap.read()
        if not ret:
            print("Failed to grab frame.")
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        detector = apriltag.Detector(apriltag.DetectorOptions(families='tag36h11'))
        tags = detector.detect(gray)

        for tag in tags:
            for idx, corner in enumerate(tag.corners):
                cv2.circle(frame, tuple(corner.astype(int)), 4, (0, 255, 0), -1)
            cv2.putText(frame, f"ID: {tag.tag_id}", tuple(tag.corners[0].astype(int)), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

        cv2.imshow("Capture", frame)

        key = cv2.waitKey(1)
        if key & 0xFF == ord('q'):
            break
        elif key & 0xFF == 27:
            print("Exiting without capturing.")
            cap.release()
            cv2.destroyAllWindows()
            return None

    cap.release()
    cv2.destroyAllWindows()

    if tags:
        tag = tags[0]
        print(f"Detected AprilTag ID: {tag.tag_id}")
        print(f"Corners: {tag.corners}")

        object_width_pixels = np.linalg.norm(tag.corners[0] - tag.corners[1])
        print(f"AprilTag width in pixels: {object_width_pixels:.2f}")

        focal_length_pixels = (object_width_pixels * known_distance_mm) / object_width_mm
        print(f"Measured Focal Length: {focal_length_pixels:.2f} pixels")
        return focal_length_pixels
    else:
        print("No AprilTag detected. Please ensure the tag is in the frame.")
        return None


if __name__ == '__main__':
    known_distance_mm = float(input("Enter the known distance to the AprilTag (in mm): "))
    object_width_mm = float(input("Enter the actual width of the AprilTag (in mm): "))
    camera_index = int(input("Enter the camera index (default is 0): ") or 0)

    focal_length = measure_focal_length(known_distance_mm, object_width_mm, camera_index)
    if focal_length:
        print(f"Camera Focal Length: {focal_length:.2f} pixels")
    else:
        print("Failed to measure focal length.")