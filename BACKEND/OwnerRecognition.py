# BACKEND/OwnerRecognition.py
"""
Local, privacy-first owner face recognition for Sumi.
Camera is ONLY opened on explicit user request (Learn My Face / Recognize Me).
Stores a compact local descriptor in Data/owner_face.npz (never uploaded anywhere).
"""

from __future__ import annotations

import os
import time
from typing import Optional

import cv2
import numpy as np

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OWNER_FACE_FILE = os.path.join(PROJECT_ROOT, "Data", "owner_face.npz")
CASCADE_PATH = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")


def _extract_descriptor(gray_face: np.ndarray) -> np.ndarray:
    """Compute a normalized illumination-tolerant face descriptor (resized LBP-like gradients + histogram)."""
    resized = cv2.resize(gray_face, (96, 96), interpolation=cv2.INTER_AREA)
    eq = cv2.equalizeHist(resized).astype(np.float32) / 255.0
    # Combine downsampled spatial face layout with local region histograms for fast offline matching
    spatial = cv2.resize(eq, (24, 24), interpolation=cv2.INTER_AREA).flatten()
    spatial = (spatial - spatial.mean()) / (spatial.std() + 1e-6)
    hists = []
    for r in range(0, 96, 32):
        for c in range(0, 96, 32):
            patch = (eq[r:r + 32, c:c + 32] * 255).astype(np.uint8)
            h = cv2.calcHist([patch], [0], None, [16], [0, 256]).flatten()
            h = h / (h.sum() + 1e-6)
            hists.append(h)
    vec = np.concatenate([spatial, np.concatenate(hists) * 4.0]).astype(np.float32)
    vec /= (np.linalg.norm(vec) + 1e-6)
    return vec


def _capture_face_frame(max_attempts: int = 8) -> tuple[Optional[np.ndarray], Optional[str]]:
    """Open webcam briefly, grab the clearest detected face, and close camera immediately."""
    if not os.path.exists(CASCADE_PATH):
        return None, "Face detector cascade unavailable."
    cascade = cv2.CascadeClassifier(CASCADE_PATH)
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        return None, "Camera unavailable or permission denied. Allow Camera access in System Settings."

    try:
        # Warm up camera sensor briefly
        for _ in range(4):
            cap.read()
        for _ in range(max_attempts):
            ok, frame = cap.read()
            if not ok or frame is None:
                time.sleep(0.08)
                continue
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(80, 80))
            if len(faces) > 0:
                # Pick largest centered face
                x, y, fw, fh = max(faces, key=lambda b: b[2] * b[3])
                face_crop = gray[y:y + fh, x:x + fw]
                return face_crop, None
            time.sleep(0.1)
        return None, "No face detected clearly. Please look toward the camera with good light!"
    finally:
        cap.release()


def has_owner_profile() -> bool:
    return os.path.exists(OWNER_FACE_FILE)


def enroll_owner(owner_name: str) -> dict:
    """Save owner's local face descriptor so Sumi can recognize them."""
    face, err = _capture_face_frame()
    if face is None:
        return {"ok": False, "message": err or "Could not capture your face."}

    desc = _extract_descriptor(face)
    os.makedirs(os.path.dirname(OWNER_FACE_FILE), exist_ok=True)
    np.savez(OWNER_FACE_FILE, descriptor=desc, name=owner_name.strip() or "Master", enrolled_at=time.time())
    return {
        "ok": True,
        "name": owner_name.strip() or "Master",
        "message": f"Got it! Maine aapka chehra yaad kar liya hai, {owner_name.strip() or 'Master'}. Ab main aapko pehchan jaungi!",
    }


def recognize_owner() -> dict:
    """Capture one frame on demand and check whether it matches the enrolled owner."""
    if not has_owner_profile():
        return {
            "ok": False,
            "recognized": False,
            "needs_enrollment": True,
            "message": "Abhi maine aapka chehra save nahi kiya hai. Menu se Learn My Face click karo ya bolo 'remember my face', phir main aapko hamesha pehchan lungi!",
        }

    face, err = _capture_face_frame()
    if face is None:
        return {"ok": False, "recognized": False, "message": err or "Could not see your face right now."}

    data = np.load(OWNER_FACE_FILE, allow_pickle=False)
    saved_vec = data["descriptor"].astype(np.float32)
    saved_name = str(data["name"])
    live_vec = _extract_descriptor(face)
    score = float(np.dot(saved_vec, live_vec))

    if score >= 0.72:
        return {
            "ok": True,
            "recognized": True,
            "name": saved_name,
            "confidence": round(score, 3),
            "message": f"Haan! Aap {saved_name} ho! Maine aapko pehchan liya, welcome back!",
        }
    return {
        "ok": True,
        "recognized": False,
        "confidence": round(score, 3),
        "message": "Hmm, aapka chehra thoda different lag raha hai. Agar lighting low hai ya yeh koi naya hai, toh phir se check karte hain!",
    }
