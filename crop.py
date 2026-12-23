"""Cut the background away from a phone photo of a receipt: keep the area where the text is."""
import cv2
import numpy as np


def crop_text_area(image, margin=0.04):
    """Return the part of the photo that holds the printed text (RGB array), or None if that is nearly everything
    (a scan or screenshot) or nothing clear is found."""
    rgb = np.array(image)
    h, w = rgb.shape[:2]
    s = 900 / max(h, w) if max(h, w) > 900 else 1.0
    small = cv2.resize(rgb, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else rgb
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    bg = cv2.medianBlur(gray, 31)                        # local paper brightness
    ink = ((bg.astype(int) - gray.astype(int)) > 35).astype("uint8") * 255   # clearly darker than its surroundings
    sh, sw = ink.shape
    blobs = cv2.dilate(ink, cv2.getStructuringElement(cv2.MORPH_RECT, (max(15, sw // 25), max(9, sh // 70))))
    cnts, _ = cv2.findContours(blobs, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = [cv2.boundingRect(c) for c in cnts if cv2.contourArea(c) > 0.002 * sw * sh]
    if len(boxes) < 3:
        return None
    # keep text lines that sit together: start from the biggest blob and add blobs close to the group
    boxes.sort(key=lambda b: -b[2] * b[3])
    x0, y0, x1, y1 = boxes[0][0], boxes[0][1], boxes[0][0] + boxes[0][2], boxes[0][1] + boxes[0][3]
    gap = 0.08 * max(sw, sh)
    grew = True
    while grew:
        grew = False
        for x, y, bw, bh in boxes:
            if x < x1 + gap and x + bw > x0 - gap and y < y1 + gap and y + bh > y0 - gap:
                n = (min(x0, x), min(y0, y), max(x1, x + bw), max(y1, y + bh))
                if n != (x0, y0, x1, y1):
                    x0, y0, x1, y1, grew = *n, True
    mx, my = int(margin * sw), int(margin * sh)
    x0, y0, x1, y1 = max(0, x0 - mx), max(0, y0 - my), min(sw, x1 + mx), min(sh, y1 + my)
    if (x1 - x0) * (y1 - y0) > 0.85 * sw * sh or (x1 - x0) < 0.15 * sw or (y1 - y0) < 0.15 * sh:
        return None
    return rgb[int(y0 / s):int(y1 / s), int(x0 / s):int(x1 / s)]