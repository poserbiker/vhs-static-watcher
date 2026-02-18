"""
VHS Static Watcher - Auto-stop OBS recording when tape runs out

Watches a region of your screen and detects VHS static/snow (which appears
when the tape runs out). When static is detected for a sustained period,
automatically stops the OBS recording so you don't have to babysit each tape.

Setup:
1. Enable OBS WebSocket in OBS: Tools -> obs-websocket Settings
2. Set a password (or leave blank) and note the port (default 4455)
3. Run this script - it will auto-start recording when video appears (new tape or after static)
"""

import time
import argparse
import sys
from pathlib import Path

try:
    import mss
    import mss.tools
except ImportError:
    print("Missing dependency: pip install mss")
    sys.exit(1)

try:
    import cv2
    import numpy as np
except ImportError:
    print("Missing dependency: pip install opencv-python numpy")
    sys.exit(1)

try:
    import obsws_python as obs
except ImportError:
    print("Missing dependency: pip install obsws-python")
    sys.exit(1)


def is_static_frame(image, saturation_threshold=0.15, saturation_pct_threshold=0.5):
    """
    Detect VHS static/snow using HSV saturation.
    Real video has color (high saturation), static is grayscale (low saturation).
    
    Returns True if frame appears to be static.
    """
    if image is None or image.size == 0:
        return True  # Treat empty/bad frames as static
    
    # Handle different input formats (BGR from cv2, BGRA from mss)
    if len(image.shape) == 3 and image.shape[2] == 4:
        image = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
    
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    s = cv2.calcHist([hsv], [1], None, [256], [0, 256])
    
    # Percentage of pixels with saturation >= threshold (0-1 scale -> 0-255)
    p = saturation_threshold
    s_perc = np.sum(s[int(p * 255):]) / np.prod(image.shape[0:2])
    
    # Low saturation = mostly grayscale = static
    return s_perc < saturation_pct_threshold


def is_black_frame(image, brightness_threshold=0.08):
    """
    Detect black/dark screen (no signal).
    Returns True if frame is mostly black (very low brightness).
    """
    if image is None or image.size == 0:
        return True
    
    if len(image.shape) == 3 and image.shape[2] == 4:
        image = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
    
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    mean_brightness = np.mean(hsv[:, :, 2]) / 255.0  # V channel, 0-1
    
    return mean_brightness < brightness_threshold


def has_video_content(image, saturation_threshold, saturation_pct_threshold, brightness_threshold=0.08):
    """Returns True if frame has actual video (not static, not black)."""
    return not is_static_frame(image, saturation_threshold, saturation_pct_threshold) and not is_black_frame(image, brightness_threshold)


def main():
    parser = argparse.ArgumentParser(
        description="Watch for VHS static and auto-stop OBS recording",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Use defaults (full screen, 5 sec static before stop):
  python vhs_static_watcher.py

  # Watch a specific region (x, y, width, height - e.g. OBS preview area):
  python vhs_static_watcher.py --region 100 100 640 480

  # Stricter detection, stop after 3 seconds of static:
  python vhs_static_watcher.py --duration 3 --saturation 0.2
        """
    )
    
    parser.add_argument(
        "--host", default="localhost",
        help="OBS WebSocket host (default: localhost)"
    )
    parser.add_argument(
        "--port", type=int, default=4455,
        help="OBS WebSocket port (default: 4455)"
    )
    parser.add_argument(
        "--password", default="",
        help="OBS WebSocket password (leave empty if not set)"
    )
    parser.add_argument(
        "--region", type=int, nargs=4, metavar=("X", "Y", "W", "H"),
        help="Screen region to watch (x y width height). Omit for full screen."
    )
    parser.add_argument(
        "--duration", type=float, default=5.0,
        help="Seconds of continuous static before stopping (default: 5)"
    )
    parser.add_argument(
        "--check-interval", type=float, default=0.5,
        help="How often to check for static in seconds (default: 0.5)"
    )
    parser.add_argument(
        "--saturation", type=float, default=0.15,
        help="Saturation threshold 0-1; lower = stricter static detection (default: 0.15)"
    )
    parser.add_argument(
        "--saturation-pct", type=float, default=0.5,
        help="Min %% of pixels needing color to count as video (default: 0.5)"
    )
    parser.add_argument(
        "--no-stop", action="store_true",
        help="Don't actually stop OBS - just print when static would trigger"
    )
    parser.add_argument(
        "--no-auto-resume", action="store_true",
        help="Don't auto-start recording when video comes back after static"
    )
    parser.add_argument(
        "--resume-duration", type=float, default=2.0,
        help="Seconds of video before auto-resuming (default: 2)"
    )
    parser.add_argument(
        "--brightness", type=float, default=0.08,
        help="Brightness threshold for black screen 0-1; lower = stricter (default: 0.08)"
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true",
        help="Print status every check"
    )
    
    args = parser.parse_args()
    
    # Connect to OBS
    print("Connecting to OBS WebSocket...")
    try:
        cl = obs.ReqClient(
            host=args.host,
            port=args.port,
            password=args.password,
            timeout=5
        )
        # Quick test
        cl.get_version()
        print("Connected to OBS!")
    except Exception as e:
        print(f"Failed to connect to OBS: {e}")
        print("\nMake sure:")
        print("  1. OBS Studio is running")
        print("  2. obs-websocket is enabled (Tools -> obs-websocket Settings)")
        print("  3. Port and password match your settings")
        sys.exit(1)
    
    # Get initial recording status
    try:
        status = cl.get_record_status()
        is_recording = getattr(status, "output_active", None) or getattr(status, "outputActive", False)
    except Exception:
        is_recording = False
    
    # Determine capture region
    with mss.mss() as sct:
        if args.region:
            mon = {
                "left": args.region[0],
                "top": args.region[1],
                "width": args.region[2],
                "height": args.region[3],
            }
            print(f"Watching region: {args.region[0]}x{args.region[1]} "
                  f"{args.region[2]}x{args.region[3]}")
        else:
            mon = sct.monitors[0]  # Full primary monitor
            print(f"Watching full screen: {mon['width']}x{mon['height']}")
    
    # Downscale for faster processing (we don't need full res to detect static)
    scale = 0.25  # 1/4 size is plenty for static detection
    
    print(f"\nStatic detection active. Will stop recording after {args.duration}s of static.")
    if not args.no_auto_resume:
        print(f"Auto-start: will start recording when video appears (new tape or after static), after {args.resume_duration}s.")
    if args.no_stop:
        print("(Dry run - will NOT actually stop OBS)\n")
    else:
        print()
    
    static_start = None
    required_checks = int(args.duration / args.check_interval)
    static_count = 0
    video_content_count = 0
    required_resume_checks = int(args.resume_duration / args.check_interval)
    
    try:
        with mss.mss() as sct:
            while True:
                # Capture screen
                screenshot = sct.grab(mon)
                img = np.array(screenshot)
                
                # Resize for faster processing
                small = cv2.resize(
                    img,
                    (int(img.shape[1] * scale), int(img.shape[0] * scale)),
                    interpolation=cv2.INTER_AREA
                )
                
                if is_static_frame(
                    small,
                    saturation_threshold=args.saturation,
                    saturation_pct_threshold=args.saturation_pct
                ):
                    video_content_count = 0  # Reset - we're seeing static, not video
                    static_count += 1
                    if static_count == 1:
                        static_start = time.time()
                    
                    if args.verbose:
                        print(f"  Static detected ({static_count}/{required_checks})", end="\r")
                    
                    if static_count >= required_checks:
                        elapsed = time.time() - static_start
                        print(f"\n>>> Static detected for {elapsed:.1f}s - stopping OBS recording!")
                        
                        did_stop = False
                        if not args.no_stop:
                            try:
                                status = cl.get_record_status()
                                # output_active (snake_case) or outputActive (camelCase)
                                is_recording = getattr(status, "output_active", None) or getattr(status, "outputActive", False)
                                if is_recording:
                                    cl.stop_record()
                                    print(">>> Recording stopped successfully.")
                                    did_stop = True
                                    is_recording = False
                                else:
                                    print(">>> OBS is not recording - nothing to stop.")
                            except Exception as e:
                                # 501 = OutputNotRunning (not recording)
                                if "501" in str(e):
                                    print(">>> OBS is not recording - nothing to stop.")
                                else:
                                    print(f">>> Error stopping recording: {e}")
                        
                        # Reset and watch for video (either first tape or resume)
                        static_count = 0
                        static_start = None
                        video_content_count = 0
                        if not args.no_auto_resume:
                            if did_stop:
                                print(">>> Watching for video...")
                        else:
                            time.sleep(10)  # Cooldown when auto-resume disabled
                else:
                    static_count = 0
                    static_start = None
                    
                    # Auto-start when video appears (new tape or after static) - when not recording
                    if not is_recording and not args.no_auto_resume and not args.no_stop:
                        if has_video_content(
                            small,
                            args.saturation,
                            args.saturation_pct,
                            args.brightness
                        ):
                            video_content_count += 1
                            if args.verbose:
                                print(f"  Video detected ({video_content_count}/{required_resume_checks}) - starting soon...", end="\r")
                            if video_content_count >= required_resume_checks:
                                try:
                                    status = cl.get_record_status()
                                    still_not_recording = not (getattr(status, "output_active", None) or getattr(status, "outputActive", False))
                                    if still_not_recording:
                                        cl.start_record()
                                        print(f"\n>>> Video detected for {args.resume_duration}s - recording started!")
                                        is_recording = True
                                    else:
                                        print("\n>>> Already recording.")
                                        is_recording = True
                                    video_content_count = 0
                                except Exception as e:
                                    if "500" in str(e) or "OutputRunning" in str(e):
                                        is_recording = True  # User started manually
                                        video_content_count = 0
                                    else:
                                        print(f"\n>>> Error starting recording: {e}")
                        else:
                            video_content_count = 0  # Black/static appeared again, reset
                    elif is_recording and args.verbose:
                        print("  Video detected (OK)        ", end="\r")
                
                time.sleep(args.check_interval)
                
    except KeyboardInterrupt:
        print("\nStopped by user.")


if __name__ == "__main__":
    main()
