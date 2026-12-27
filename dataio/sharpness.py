"""Sharpness of an image: used to pick a video's sharpest frames (dataio/formats/video.py) and to drop blurry images
(core/filter.py)."""

WIDTH = 640  # images are scored at this width: fast, and the same scale for every image


def sharpness(image):
    """How strong an image's edges are (variance of its Laplacian; colour or gray): high when sharp, low when blurry.
    Only comparable between images of similar views: leaves score higher than a road."""
    import cv2
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    small = cv2.resize(gray, (WIDTH, max(1, round(h * WIDTH / w))), interpolation=cv2.INTER_AREA)
    return cv2.Laplacian(small, cv2.CV_64F).var()
