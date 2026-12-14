import sys
import numpy as np
from PIL import Image

# Ordered from darkest/lightest depending on background; here dark-on-light or light-on-dark ramp
BRIGHTNESS_RAMP = " .:-=+*#%@"


def image_to_curve_ascii(image_path: str, width: int = 100, aspect_ratio: float = 0.5) -> str:
    # Load image and convert to grayscale float32
    img = Image.open(image_path).convert("L")
    orig_w, orig_h = img.size
    height = max(1, int(orig_h * (width / orig_w) * aspect_ratio))
    gray = np.asarray(img.resize((width, height), Image.Resampling.LANCZOS), dtype=np.float32)

    # Normalize brightness to [0, 1]
    norm = gray / 255.0

    # Compute gradients (gx = horizontal change, gy = vertical change)
    gx = np.zeros_like(norm)
    gy = np.zeros_like(norm)
    gx[:, 1:-1] = (norm[:, 2:] - norm[:, :-2]) * 0.5
    gy[1:-1, :] = (norm[2:, :] - norm[:-2, :]) * 0.5

    magnitude = np.hypot(gx, gy)
    # Angle in degrees [-180, 180]
    angle = np.degrees(np.arctan2(gy, gx)) % 180.0

    edge_threshold = 0.14
    lines = []

    for r in range(height):
        row_chars = []
        for c in range(width):
            mag = magnitude[r, c]
            if mag >= edge_threshold:
                ang = angle[r, c]
                # Gradient points perpendicular to the edge:
                # If gradient is mostly horizontal (ang near 0 or 180), edge is vertical ('|')
                # If gradient is mostly vertical (ang near 90), edge is horizontal ('-')
                if ang < 22.5 or ang >= 157.5:
                    ch = "|"
                elif 22.5 <= ang < 67.5:
                    ch = "/"
                elif 67.5 <= ang < 112.5:
                    ch = "-"
                else:
                    ch = "\\"
            else:
                idx = min(len(BRIGHTNESS_RAMP) - 1, int(norm[r, c] * len(BRIGHTNESS_RAMP)))
                ch = BRIGHTNESS_RAMP[idx]
            row_chars.append(ch)
        lines.append("".join(row_chars))

    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python gradient.py <path_to_image> [width]")
        sys.exit(1)

    path = sys.argv[1]
    out_width = int(sys.argv[2]) if len(sys.argv) > 2 else 100
    print(image_to_curve_ascii(path, width=out_width))