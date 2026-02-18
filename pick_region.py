"""
Quick helper to get screen coordinates for --region in vhs_static_watcher.
Run this, then move your mouse to the corners of the OBS preview when prompted.
"""

try:
    import pyautogui
except ImportError:
    print("Missing dependency: pip install pyautogui")
    exit(1)

print("Move your mouse to the TOP-LEFT corner of the OBS preview area,")
input("then press Enter... ")
x1, y1 = pyautogui.position()
print(f"  Top-left: {x1}, {y1}\n")

print("Move your mouse to the BOTTOM-RIGHT corner of the OBS preview area,")
input("then press Enter... ")
x2, y2 = pyautogui.position()
print(f"  Bottom-right: {x2}, {y2}\n")

print("Use this with vhs_static_watcher:")
print(f"  --region {x1} {y1} {x2-x1} {y2-y1}")
